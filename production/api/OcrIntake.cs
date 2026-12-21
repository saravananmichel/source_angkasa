using System.Diagnostics;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Http.Features;
using Npgsql;
using NpgsqlTypes;

static class OcrIntake
{
    // Limit CPU/memory contention; production isolation and scanner are release gates.
    static readonly SemaphoreSlim Slot = new(1,1);
    const int Limit = 12*1024*1024;
    public static async Task<IResult> Extract(HttpContext ctx, NpgsqlDataSource db, IConfiguration configuration, Actor actor, CancellationToken ct)
    {
        if(actor.Role is not ("officer" or "admin")) return Results.StatusCode(403);
        if(!configuration.GetValue<bool>("Ocr:Enabled")) return Results.Json(new{error="OCR intake is not enabled on this environment."},statusCode:503);
        if(ctx.Request.ContentLength is null || ctx.Request.ContentLength < 5 || ctx.Request.ContentLength > Limit ||
           ctx.Request.ContentType != "application/pdf") return Results.BadRequest(new{error="Upload a PDF of up to 12 MB."});
        var size=ctx.Features.Get<IHttpMaxRequestBodySizeFeature>();
        if(size is { IsReadOnly:false })size.MaxRequestBodySize=Limit;
        if(!await Slot.WaitAsync(0,ct))return Results.Json(new{error="Another OCR request is running. Try again shortly."},statusCode:429);
        string? dir=null;
        try{
            dir=Directory.CreateTempSubdirectory("angkasa-intake-").FullName;
            var input=Path.Combine(dir,"source.pdf");var output=Path.Combine(dir,"result.json");
            await using(var stream=File.Create(input)){
                await ctx.Request.Body.CopyToAsync(stream,ct);
                if(stream.Length>Limit)return Results.BadRequest(new{error="PDF exceeds upload limit."});
            }
            await using(var file=File.OpenRead(input)){
                var prefix=new byte[5];
                if(await file.ReadAsync(prefix,ct)!=5||!prefix.AsSpan().SequenceEqual("%PDF-"u8))return Results.BadRequest(new{error="Invalid PDF signature."});
            }
            var start=new ProcessStartInfo("/opt/angkasa-ocr/bin/python"){
                UseShellExecute=false,RedirectStandardOutput=true,RedirectStandardError=true,WorkingDirectory=dir
            };
            start.Environment.Clear();
            start.Environment["PATH"]="/opt/angkasa-ocr/bin:/usr/local/bin:/usr/bin:/bin";
            start.Environment["HOME"]=dir;start.Environment["TMPDIR"]=dir;
            start.Environment["OMP_THREAD_LIMIT"]="1";
            start.ArgumentList.Add("/app/ocr/membership_intake.py");start.ArgumentList.Add(input);
            start.ArgumentList.Add("--result");start.ArgumentList.Add(output);
            using var p=Process.Start(start)??throw new InvalidOperationException("OCR process unavailable.");
            var drainOut=p.StandardOutput.BaseStream.CopyToAsync(Stream.Null);
            var drainErr=p.StandardError.BaseStream.CopyToAsync(Stream.Null);
            using var timeout=CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeout.CancelAfter(TimeSpan.FromSeconds(290));
            try{await p.WaitForExitAsync(timeout.Token);}
            catch(OperationCanceledException){
                try{p.Kill(entireProcessTree:true);}catch(InvalidOperationException){}
                await p.WaitForExitAsync(CancellationToken.None);
                if(ct.IsCancellationRequested)throw;
                return Results.Json(new{error="OCR timed out. Try manual entry."},statusCode:504);
            }
            finally{await Task.WhenAll(drainOut,drainErr);}
            if(p.ExitCode!=0||!File.Exists(output))return Results.BadRequest(new{error="Unable to recognise the aligned three-page ANGKASA template. Use manual entry."});
            if(new FileInfo(output).Length>1024*1024)return Results.BadRequest(new{error="Extraction exceeds the allowed size."});
            var data=JsonNode.Parse(await File.ReadAllTextAsync(output,ct))!.AsObject();
            if(data["fields"] is not JsonObject || data["reviewFlags"] is not JsonArray)
                return Results.BadRequest(new{error="Invalid extraction output."});
            await using var cmd=db.CreateCommand("INSERT INTO angkasa.ocr_intake(created_by,proposed_data) VALUES(@uid,@data) RETURNING id");
            cmd.Parameters.AddWithValue("uid",actor.Uid);
            cmd.Parameters.AddWithValue("data",NpgsqlDbType.Jsonb,data.ToJsonString());
            var intakeId=(Guid)(await cmd.ExecuteScalarAsync(ct))!;
            data["intakeId"]=intakeId.ToString();
            return Results.Json(data);
        }finally{
            try{if(dir is not null)Directory.Delete(dir,true);}finally{Slot.Release();}
        }
    }
}
