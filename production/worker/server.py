"""Private Cloud Run OCR worker; IAM at ingress, no database or storage permissions."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIMIT=12*1024*1024
SLOT=threading.BoundedSemaphore(1)
PARSER=Path(__file__).resolve().parents[1]/"ocr"/"membership_intake.py"
if not PARSER.exists(): PARSER=Path(__file__).resolve().parents[2]/"ocr"/"membership_intake.py"

class Worker(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,body):
        payload=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        if self.path=="/health": self.reply(200,{"status":"ok"})
        else: self.reply(404,{"error":"Not found"})
    def do_POST(self):
        if self.path!="/extract": return self.reply(404,{"error":"Not found"})
        try: length=int(self.headers.get("Content-Length","0"))
        except ValueError: length=0
        if self.headers.get("Content-Type")!="application/pdf" or not 5<=length<=LIMIT:
            return self.reply(400,{"error":"Expected PDF up to 12 MB."})
        if not SLOT.acquire(blocking=False): return self.reply(429,{"error":"OCR worker busy."})
        try:
            self.connection.settimeout(30)
            with tempfile.TemporaryDirectory(prefix="ocr-") as temp:
                root=Path(temp); source=root/"source.pdf"; output=root/"result.json"
                with source.open("wb") as stream:
                    remaining=length
                    while remaining:
                        chunk=self.rfile.read(min(remaining,65536))
                        if not chunk: return self.reply(400,{"error":"Incomplete upload."})
                        stream.write(chunk);remaining-=len(chunk)
                with source.open("rb") as stream:
                    if stream.read(5)!=b"%PDF-": return self.reply(400,{"error":"Invalid PDF signature."})
                env={"PATH":os.environ["PATH"],"HOME":temp,"TMPDIR":temp,"OMP_THREAD_LIMIT":"1","PYTHONUNBUFFERED":"1"}
                proc=subprocess.Popen([sys.executable,str(PARSER),str(source),"--result",str(output)],cwd=temp,env=env,
                                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                try: code=proc.wait(timeout=285)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                    return self.reply(504,{"error":"OCR timed out."})
                if code or not output.exists() or output.stat().st_size>1024*1024:
                    return self.reply(422,{"error":"Unable to recognise the aligned three-page template."})
                return self.reply(200,json.loads(output.read_text(encoding="utf-8")))
        except (OSError,ValueError):
            return self.reply(400,{"error":"Unable to process PDF."})
        finally: SLOT.release()

if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),Worker).serve_forever()
