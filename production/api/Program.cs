using FirebaseAdmin;
using FirebaseAdmin.Auth;
using Google.Apis.Auth.OAuth2;
using Npgsql;
using NpgsqlTypes;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Http.Features;

var builder = WebApplication.CreateBuilder(args);
var firebaseProject = builder.Configuration["Firebase:ProjectId"] ?? throw new InvalidOperationException("Firebase project configuration required.");
var firebaseWebApiKey = builder.Configuration["Firebase:WebApiKey"] ?? throw new InvalidOperationException("Firebase web API key required.");
var dbConnection = builder.Configuration.GetConnectionString("Membership") ?? throw new InvalidOperationException("Membership DB connection required.");
var firebase = FirebaseApp.Create(new AppOptions { Credential = GoogleCredential.GetApplicationDefault(), ProjectId = firebaseProject });
builder.Services.AddSingleton(FirebaseAuth.GetAuth(firebase));
builder.Services.AddSingleton(NpgsqlDataSource.Create(dbConnection));
builder.Services.AddExceptionHandler<SafeExceptionHandler>();
builder.Services.AddProblemDetails();
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 1024 * 1024);
var app = builder.Build();
app.UseExceptionHandler();
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers["X-Content-Type-Options"] = "nosniff";
    ctx.Response.Headers["Referrer-Policy"] = "strict-origin-when-cross-origin";
    ctx.Response.Headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()";
    if (ctx.Request.Path.StartsWithSegments("/api")) ctx.Response.Headers.CacheControl = "no-store";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Text("OK"));
app.MapGet("/ready", async (NpgsqlDataSource db,CancellationToken ct) =>{
    try{
        await using var cmd=db.CreateCommand("SELECT count(*) FROM angkasa.lookup_type");
        await cmd.ExecuteScalarAsync(ct);
        return Results.Text("READY");
    }catch{return Results.StatusCode(503);}
});
app.MapGet("/api/config", () => Results.Json(new { firebaseProject, firebaseWebApiKey }));
var api = app.MapGroup("/api");
api.AddEndpointFilter(async (ctx,next) =>
{
    // Cloud Run IAM/proxy uses Authorization. Application identity uses its own header.
    var header = ctx.HttpContext.Request.Headers["X-Angkasa-Session"].ToString();
    if(string.IsNullOrEmpty(header))header=ctx.HttpContext.Request.Headers.Authorization.ToString();
    if (!header.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)) return Results.Unauthorized();
    FirebaseToken token;
    try { token = await ctx.HttpContext.RequestServices.GetRequiredService<FirebaseAuth>().VerifyIdTokenAsync(header[7..], true); }
    catch (FirebaseAuthException) { return Results.Unauthorized(); }
    catch (ArgumentException) { return Results.Unauthorized(); }
    if (!token.Claims.TryGetValue("angkasa_role",out var value) || value is not string role ||
        role is not ("officer" or "approver" or "admin")) return Results.StatusCode(403);
    ctx.HttpContext.Items["actor"] = new Actor(token.Uid,role);
    return await next(ctx);
});
api.MapPost("/ocr/intake", (HttpContext ctx,NpgsqlDataSource db,IConfiguration config,CancellationToken ct)=>OcrIntake.Extract(ctx,db,config,GetActor(ctx),ct));
api.MapGet("/me", (HttpContext context) => Results.Json(GetActor(context)));
api.MapGet("/lookups", async (NpgsqlDataSource db, CancellationToken ct) =>
{
    await using var cmd=db.CreateCommand("SELECT t.code,v.id,v.code,v.label FROM angkasa.lookup_type t JOIN angkasa.lookup_value v ON v.lookup_type_id=t.id WHERE v.is_active ORDER BY t.code,v.id");
    await using var reader=await cmd.ExecuteReaderAsync(ct);
    var data=new Dictionary<string,List<object>>();
    while(await reader.ReadAsync(ct)){
      var type=reader.GetString(0); if(!data.TryGetValue(type,out var list))data[type]=list=new();
      list.Add(new {id=reader.GetInt64(1),code=reader.GetString(2),label=reader.GetString(3)});
    }
    return Results.Json(data);
});
api.MapGet("/applications", async (NpgsqlDataSource db, HttpContext ctx, CancellationToken ct) =>
{
    // Officers see their own cases; reviewers and administrators see the review register.
    var actor=GetActor(ctx);
    await using var cmd=db.CreateCommand("SELECT id,workflow,version,payload,created_at,updated_at FROM angkasa.application WHERE (@review OR created_by=@uid) ORDER BY updated_at DESC LIMIT 500");
    cmd.Parameters.AddWithValue("review",actor.Role is "approver" or "admin");
    cmd.Parameters.AddWithValue("uid",actor.Uid);
    await using var reader=await cmd.ExecuteReaderAsync(ct);
    var records=new List<JsonObject>();
    while(await reader.ReadAsync(ct)) records.Add(ReadRecord(reader));
    return Results.Json(records);
});
api.MapGet("/applications/{id:guid}", async (Guid id,NpgsqlDataSource db,HttpContext ctx,CancellationToken ct) =>
{
    await using var cmd=db.CreateCommand("SELECT id,workflow,version,payload,created_at,updated_at FROM angkasa.application WHERE id=@id AND (@review OR created_by=@uid)");
    var actor=GetActor(ctx);
    cmd.Parameters.AddWithValue("review",actor.Role is "approver" or "admin");
    cmd.Parameters.AddWithValue("uid",actor.Uid);
    cmd.Parameters.AddWithValue("id",id);
    await using var reader=await cmd.ExecuteReaderAsync(ct);
    return await reader.ReadAsync(ct)?Results.Json(ReadRecord(reader)):Results.NotFound();
});
api.MapPost("/applications", (SaveRequest req,NpgsqlDataSource db,HttpContext ctx,CancellationToken ct) => Save(null,req,db,GetActor(ctx),ct));
api.MapPut("/applications/{id:guid}", (Guid id,SaveRequest req,NpgsqlDataSource db,HttpContext ctx,CancellationToken ct) => Save(id,req,db,GetActor(ctx),ct));
api.MapPost("/applications/{id:guid}/decision", async (Guid id,DecisionRequest req,NpgsqlDataSource db,HttpContext ctx,CancellationToken ct) =>
{
    var actor=GetActor(ctx);
    if(actor.Role is not ("approver" or "admin"))return Results.StatusCode(403);
    if(req.Action is not ("approve" or "reject"))return Bad("Invalid decision.");
    await using var conn=await db.OpenConnectionAsync(ct);
    await using var tx=await conn.BeginTransactionAsync(ct);
    var existing=await LockApplication(conn,tx,id,ct);
    if(existing is null)return Results.NotFound();
    if(existing.Version!=req.Version||existing.Workflow!="Pending approval")return Results.Conflict(new{error="Application changed or is not pending approval."});
    if(existing.CreatedBy==actor.Uid||existing.UpdatedBy==actor.Uid)return Results.StatusCode(403);
    if(req.Action=="approve" && !await HasRequiredDocs(conn,tx,id,ct))return Bad("Required supporting documents are not recorded.");
    var status=req.Action=="approve"?"Approved":"Rejected";
    await using(var cmd=new NpgsqlCommand("UPDATE angkasa.application SET workflow=@status,version=version+1,updated_by=@actor,updated_at=now() WHERE id=@id",conn,tx)){
      cmd.Parameters.AddWithValue("status",status);cmd.Parameters.AddWithValue("actor",actor.Uid);cmd.Parameters.AddWithValue("id",id);
      await cmd.ExecuteNonQueryAsync(ct);
    }
    await Audit(conn,tx,id,actor,req.Action,existing.Workflow,status,existing.Version+1,ct);
    await tx.CommitAsync(ct);
    return Results.Json(new{id,workflow=status,version=existing.Version+1});
});
app.Run();

static Actor GetActor(HttpContext c)=>(Actor)c.Items["actor"]!;
static IResult Bad(string error)=>Results.BadRequest(new{error});
static string Value(JsonObject p,string key)=>p[key] is JsonValue v?v.ToString().Trim():"";
static bool IsTrue(JsonObject p,string key)=>p[key] is JsonValue v&&v.TryGetValue<bool>(out var b)&&b;
static JsonObject ReadRecord(NpgsqlDataReader r){
    var payload=JsonNode.Parse(r.GetString(3))!.AsObject();
    payload["documents"]=new JsonObject();
    payload["id"]=r.GetGuid(0).ToString();payload["workflow"]=r.GetString(1);payload["version"]=r.GetInt32(2);
    payload["date"]=r.GetFieldValue<DateTime>(4).ToString("yyyy-MM-dd");payload["updatedAt"]=r.GetFieldValue<DateTime>(5).ToString("O");
    return payload;
}
static async Task<Locked?> LockApplication(NpgsqlConnection c,NpgsqlTransaction t,Guid id,CancellationToken ct){
    await using var q=new NpgsqlCommand("SELECT workflow,version,created_by,updated_by FROM angkasa.application WHERE id=@id FOR UPDATE",c,t);
    q.Parameters.AddWithValue("id",id);await using var r=await q.ExecuteReaderAsync(ct);
    return await r.ReadAsync(ct)?new(r.GetString(0),r.GetInt32(1),r.GetString(2),r.GetString(3)):null;
}
static async Task<bool> HasRequiredDocs(NpgsqlConnection c,NpgsqlTransaction t,Guid id,CancellationToken ct){
    await using var q=new NpgsqlCommand("SELECT count(DISTINCT document_type) FROM angkasa.application_document WHERE application_id=@id AND active AND document_type IN ('SKM_CERTIFICATE','ENTRY_FEE_PROOF')",c,t);
    q.Parameters.AddWithValue("id",id);return (long)(await q.ExecuteScalarAsync(ct))! == 2;
}
static async Task Audit(NpgsqlConnection c,NpgsqlTransaction t,Guid id,Actor actor,string action,string? previous,string next,int version,CancellationToken ct){
    await using var q=new NpgsqlCommand("INSERT INTO angkasa.application_audit(application_id,actor_uid,action,previous_workflow,new_workflow,record_version) VALUES(@id,@actor,@action,@previous,@next,@version)",c,t);
    q.Parameters.AddWithValue("id",id);q.Parameters.AddWithValue("actor",actor.Uid);q.Parameters.AddWithValue("action",action);
    q.Parameters.Add("previous",NpgsqlDbType.Text).Value=(object?)previous??DBNull.Value;
    q.Parameters.AddWithValue("next",next);q.Parameters.AddWithValue("version",version);await q.ExecuteNonQueryAsync(ct);
}
static async Task<IResult> Save(Guid? id,SaveRequest req,NpgsqlDataSource db,Actor actor,CancellationToken ct){
    if(actor.Role is not ("officer" or "admin"))return Results.StatusCode(403);
    if(req.Data is null)return Bad("Application data required.");
    var p=req.Data.DeepClone().AsObject();
    // Reject malformed client payloads before persisting or returning them to the UI.
    foreach(var k in new[]{"functions","sectors","activities","groups"}){
      if(p[k] is not JsonArray a || a.Count>200 || a.Any(n=>n is not JsonValue v || !v.TryGetValue<string>(out var text) || text.Length>300))return Bad("Invalid selection list: "+k);
    }
    if(p["board"] is not JsonArray)return Bad("Invalid board member list.");
    foreach(var (k,v) in p){
      if(k is "functions" or "sectors" or "activities" or "groups" or "board" or "documents")continue;
      if(v is not null && (v is not JsonValue || v.ToString().Length>4000))return Bad("Invalid field: "+k);
    }
    if(p["name"] is not JsonValue nv || !nv.TryGetValue<string>(out _) || p["reg"] is not JsonValue rv || !rv.TryGetValue<string>(out _))return Bad("Invalid cooperative identity.");
    var name=Value(p,"name");var reg=Value(p,"reg");
    if(name.Length is <1 or >300||reg.Length is <1 or >100)return Bad("A valid cooperative name and SKM registration number are required.");
    var source=Value(p,"source");
    if(source is not ("" or "Online" or "OCR"))return Bad("Invalid application source.");
    var intakeRef=Value(p,"ocrIntakeId");
    Guid? intakeId=Guid.TryParse(intakeRef,out var parsedIntake)?parsedIntake:null;
    if(source=="OCR"&&intakeId is null)return Bad("OCR imports require a trusted intake reference.");
    if(source!="OCR"&&intakeRef!="")return Bad("Invalid OCR intake reference for online entry.");
    p["source"]=source=="OCR"?"OCR":"Online";p["name"]=name;p["reg"]=reg;
    foreach(var k in new[]{"id","workflow","version","date","updatedAt","documents","createdBy","updatedBy"})p.Remove(k);
    foreach(var k in new[]{"mm","mf","bm","bf","em","ef","basicCount","mediumCount"}){
      var s=Value(p,k);if(s!=""&&(!int.TryParse(s,out var n)||n<0))return Bad("Invalid count: "+k);
    }
    foreach(var k in new[]{"shares","assets","entryfees","paymentAmount"}){
      var s=Value(p,k);if(s!=""&&(!decimal.TryParse(s,System.Globalization.NumberStyles.Number,System.Globalization.CultureInfo.InvariantCulture,out var n)||n<0))return Bad("Invalid amount: "+k);
    }
    if(req.Submit&&(!DateOnly.TryParseExact(Value(p,"regdate"),"yyyy-MM-dd",out _)||new[]{"shares","assets","entryfees"}.Any(k=>Value(p,k)=="")||!IsTrue(p,"declaration")))return Bad("Registration date, financial amounts and declaration are required.");
    // Validate every selection against the shared active server master values.
    var selections=new Dictionary<string,string[]>{
      ["sector"]=ReadList(p,"sectors"),["function"]=ReadList(p,"functions"),["activity"]=ReadList(p,"activities"),["target_group"]=ReadList(p,"groups"),
      ["category"]=new[]{Value(p,"category")},["cluster"]=new[]{Value(p,"cluster")},["state_zone"]=new[]{Value(p,"state"),Value(p,"mailstate")}
    };
    if(p["board"] is JsonArray board){
      if(board.Count>100)return Bad("Maximum 100 board members per application.");
      foreach(var n in board){
        if(n is not JsonObject member || Value(member,"name").Length==0 || Value(member,"name").Length>300)return Bad("Each board member requires a valid name.");
        if(member.Any(x=>x.Value is not JsonValue v||!v.TryGetValue<string>(out var text)||text.Length>300))return Bad("Invalid board member details.");
        var identity=Value(member,"identity");
        if(identity!=""&&!System.Text.RegularExpressions.Regex.IsMatch(identity,@"^\d{12}$"))return Bad("Board identity number must contain 12 digits.");
      }
      selections["designation"]=board.Select(n=>Value(n!.AsObject(),"role")).ToArray();
    }
    await using var c=await db.OpenConnectionAsync(ct);
    await using var t=await c.BeginTransactionAsync(ct);
    // Validate the intake before accepting OCR provenance; only the extracting officer can
    // attach a fresh result. Preserve the original link on every subsequent edit.
    if(intakeId is not null){
      await using var check=new NpgsqlCommand("SELECT created_by,application_id FROM angkasa.ocr_intake WHERE id=@intake FOR UPDATE",c,t);
      check.Parameters.AddWithValue("intake",intakeId.Value);
      await using var row=await check.ExecuteReaderAsync(ct);
      if(!await row.ReadAsync(ct))return Bad("OCR intake not found.");
      var owner=row.GetString(0);Guid? linked=row.IsDBNull(1)?null:row.GetGuid(1);
      if(linked is null&&(id is not null||owner!=actor.Uid||!IsTrue(p,"ocrReviewed")))return Bad("Review the extraction before creating an OCR draft.");
      if(linked is not null&&linked!=id)return Bad("OCR intake is already attached.");
    }
    p.Remove("ocrReviewed");
    var lookupIds=new HashSet<long>();
    foreach(var (type,labels) in selections){
      foreach(var label in labels.Where(s=>s.Length>0).Distinct()){
        await using var q=new NpgsqlCommand("SELECT v.id FROM angkasa.lookup_value v JOIN angkasa.lookup_type t ON t.id=v.lookup_type_id WHERE t.code=@type AND v.label=@label AND v.is_active",c,t);
        q.Parameters.AddWithValue("type",type);q.Parameters.AddWithValue("label",label);
        var val=await q.ExecuteScalarAsync(ct);if(val is not long lookupId)return Bad("Invalid or inactive "+type+" selection.");lookupIds.Add(lookupId);
      }
    }
    var state=req.Submit?"Pending approval":"Draft";
    Guid appId;
    int version;
    string? previous=null;
    try{
      if(id is null){
        if(req.Submit)return Bad("Save a draft first and upload verified supporting documents.");
        await using var q=new NpgsqlCommand("INSERT INTO angkasa.application(registration_number,cooperative_name,workflow,payload,created_by,updated_by) VALUES(@reg,@name,@state,@payload,@actor,@actor) RETURNING id,version",c,t);
        AddPayload(q,actor,p,reg,name,state);await using var r=await q.ExecuteReaderAsync(ct);await r.ReadAsync(ct);appId=r.GetGuid(0);version=r.GetInt32(1);
      }else{
        appId=id.Value;var current=await LockApplication(c,t,appId,ct);if(current is null)return Results.NotFound();
        if(current.Workflow!="Draft"||current.Version!=req.Version)return Results.Conflict(new{error="This application is no longer an editable draft. Reload and try again."});
        if(current.CreatedBy!=actor.Uid&&actor.Role!="admin")return Results.StatusCode(403);
        await using(var origin=new NpgsqlCommand("SELECT id FROM angkasa.ocr_intake WHERE application_id=@id",c,t)){
          origin.Parameters.AddWithValue("id",appId);
          var old=await origin.ExecuteScalarAsync(ct);
          if((old is Guid oldId && oldId!=intakeId)||(old is null && intakeId is not null))return Bad("Original intake provenance cannot be changed.");
        }
        if(req.Submit&&!await HasRequiredDocs(c,t,appId,ct))return Bad("Verified SKM certificate and entry fee evidence are required before submission.");
        previous=current.Workflow;version=current.Version+1;
        await using var q=new NpgsqlCommand("UPDATE angkasa.application SET registration_number=@reg,cooperative_name=@name,workflow=@state,payload=@payload,updated_by=@actor,updated_at=now(),version=version+1 WHERE id=@id",c,t);
        AddPayload(q,actor,p,reg,name,state);q.Parameters.AddWithValue("id",appId);await q.ExecuteNonQueryAsync(ct);
      }
      await using(var clear=new NpgsqlCommand("DELETE FROM angkasa.application_lookup WHERE application_id=@id",c,t)){clear.Parameters.AddWithValue("id",appId);await clear.ExecuteNonQueryAsync(ct);}
      foreach(var mid in lookupIds){
        await using var q=new NpgsqlCommand("INSERT INTO angkasa.application_lookup(application_id,lookup_id) VALUES(@id,@lookup)",c,t);
        q.Parameters.AddWithValue("id",appId);q.Parameters.AddWithValue("lookup",mid);await q.ExecuteNonQueryAsync(ct);
      }
      if(id is null&&intakeId is not null){
        await using var link=new NpgsqlCommand("UPDATE angkasa.ocr_intake SET application_id=@app,reviewed_by=@uid,reviewed_at=now() WHERE id=@intake AND application_id IS NULL",c,t);
        link.Parameters.AddWithValue("app",appId);link.Parameters.AddWithValue("uid",actor.Uid);link.Parameters.AddWithValue("intake",intakeId.Value);
        if(await link.ExecuteNonQueryAsync(ct)!=1)return Results.Conflict(new{error="OCR intake already used."});
        await Audit(c,t,appId,actor,"ocr_review",null,state,version,ct);
      }
      await Audit(c,t,appId,actor,req.Submit?"submit":id is null?"create_draft":"update_draft",previous,state,version,ct);
      await t.CommitAsync(ct);
      return Results.Json(new{id=appId,workflow=state,version});
    }catch(PostgresException e) when(e.SqlState==PostgresErrorCodes.UniqueViolation){return Results.Conflict(new{error="A cooperative with this SKM registration number already exists."});}
}
static string[] ReadList(JsonObject p,string k)=>p[k] is JsonArray a?a.OfType<JsonValue>().Select(v=>v.ToString()).ToArray():Array.Empty<string>();
static void AddPayload(NpgsqlCommand q,Actor actor,JsonObject p,string reg,string name,string workflow){
    q.Parameters.AddWithValue("reg",reg);q.Parameters.AddWithValue("name",name);q.Parameters.AddWithValue("state",workflow);
    q.Parameters.AddWithValue("payload",NpgsqlDbType.Jsonb,p.ToJsonString());q.Parameters.AddWithValue("actor",actor.Uid);
}
record Actor(string Uid,string Role);
record Locked(string Workflow,int Version,string CreatedBy,string UpdatedBy);
record SaveRequest(JsonObject? Data,int? Version,bool Submit);
record DecisionRequest(string Action,int Version);
sealed class SafeExceptionHandler : Microsoft.AspNetCore.Diagnostics.IExceptionHandler {
    public async ValueTask<bool> TryHandleAsync(HttpContext context,Exception exception,CancellationToken cancellationToken){
      // Don't echo payloads, database error details or identity tokens back to the client.
      context.Response.StatusCode=500;await context.Response.WriteAsJsonAsync(new{error="Unexpected server error. Contact the administrator."},cancellationToken);return true;
    }
}
