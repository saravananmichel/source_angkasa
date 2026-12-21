using System.Net;
using System.Net.Http.Headers;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Http.Features;
using Npgsql;
using NpgsqlTypes;

static class OcrIntake
{
    const int Limit = 12*1024*1024;
    static readonly HttpClient Http=new(new HttpClientHandler{AllowAutoRedirect=false}){Timeout=TimeSpan.FromSeconds(315)};
    public static async Task<IResult> Extract(HttpContext ctx, NpgsqlDataSource db, IConfiguration configuration, Actor actor, CancellationToken ct)
    {
        if(actor.Role is not ("officer" or "admin")) return Results.StatusCode(403);
        if(!configuration.GetValue<bool>("Ocr:Enabled")) return Results.Json(new{error="OCR intake is not enabled on this environment."},statusCode:503);
        var configured=configuration["Ocr:WorkerUrl"];
        if(!Uri.TryCreate(configured,UriKind.Absolute,out var worker)||worker.Scheme!="https"||
           !worker.Host.EndsWith(".run.app",StringComparison.Ordinal)||worker.AbsolutePath!="/"||
           !string.IsNullOrEmpty(worker.Query)||!string.IsNullOrEmpty(worker.UserInfo)||!string.IsNullOrEmpty(worker.Fragment)||!worker.IsDefaultPort)
            return Results.Json(new{error="OCR worker configuration unavailable."},statusCode:503);
        if(ctx.Request.ContentLength is null || ctx.Request.ContentLength < 5 || ctx.Request.ContentLength > Limit ||
           ctx.Request.ContentType != "application/pdf") return Results.BadRequest(new{error="Upload a PDF of up to 12 MB."});
        var size=ctx.Features.Get<IHttpMaxRequestBodySizeFeature>();
        if(size is {IsReadOnly:false})size.MaxRequestBodySize=Limit;
        try{
            using var identityRequest=new HttpRequestMessage(HttpMethod.Get,
                "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience="+Uri.EscapeDataString(worker.GetLeftPart(UriPartial.Authority)));
            identityRequest.Headers.Add("Metadata-Flavor","Google");
            using var identity=await Http.SendAsync(identityRequest,ct);
            if(!identity.IsSuccessStatusCode)return Results.Json(new{error="Worker identity unavailable."},statusCode:503);
            var token=await identity.Content.ReadAsStringAsync(ct);
            using var request=new HttpRequestMessage(HttpMethod.Post,new Uri(worker,"/extract"));
            request.Headers.Authorization=new AuthenticationHeaderValue("Bearer",token);
            request.Content=new StreamContent(ctx.Request.Body);
            request.Content.Headers.ContentType=new MediaTypeHeaderValue("application/pdf");
            request.Content.Headers.ContentLength=ctx.Request.ContentLength;
            using var response=await Http.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,ct);
            if(response.StatusCode==HttpStatusCode.TooManyRequests)return Results.Json(new{error="OCR worker busy. Try again shortly."},statusCode:429);
            if((int)response.StatusCode is 400 or 422)return Results.BadRequest(new{error="Unable to recognise the aligned three-page template. Use manual entry."});
            if(!response.IsSuccessStatusCode)return Results.Json(new{error="OCR worker unavailable or timed out."},statusCode:503);
            if(response.Content.Headers.ContentLength is null or >1024*1024)return Results.BadRequest(new{error="Unexpected extraction response size."});
            var data=JsonNode.Parse(await response.Content.ReadAsStringAsync(ct))!.AsObject();
            if(data["fields"] is not JsonObject || data["reviewFlags"] is not JsonArray)
                return Results.BadRequest(new{error="Invalid extraction output."});
            await using var cmd=db.CreateCommand("INSERT INTO angkasa.ocr_intake(created_by,proposed_data) VALUES(@uid,@data) RETURNING id");
            cmd.Parameters.AddWithValue("uid",actor.Uid);
            cmd.Parameters.AddWithValue("data",NpgsqlDbType.Jsonb,data.ToJsonString());
            var intakeId=(Guid)(await cmd.ExecuteScalarAsync(ct))!;
            data["intakeId"]=intakeId.ToString();
            return Results.Json(data);
        }catch(HttpRequestException){return Results.Json(new{error="OCR worker unavailable."},statusCode:503);}
        catch(OperationCanceledException) when(!ct.IsCancellationRequested){return Results.Json(new{error="OCR worker timed out."},statusCode:504);}
    }
}
