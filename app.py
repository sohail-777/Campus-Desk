"""Web page at http://127.0.0.1:8000 (standard library only)."""
import argparse, json
from http.server import BaseHTTPRequestHandler, HTTPServer

from rag import Index, MODEL

PAGE = """<!doctype html><meta charset="utf-8"><title>Campus Desk</title>
<style>body{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 16px}
input{width:75%;padding:10px}button{padding:10px 16px}
.a{font-size:20px;margin:24px 0;white-space:pre-wrap}
details{border-left:3px solid #2563eb;padding:6px 12px;margin:8px 0}</style>
<h1>Campus Desk</h1>
<p>Runs on this laptop with __MODEL__. Questions and document stay here.</p>
<form id="f"><input id="q" required placeholder="Ask about the document"> <button>Ask</button></form>
<div id="a" class="a"></div><div id="s"></div>
<script>
f.onsubmit=async e=>{e.preventDefault();a.textContent="Reading...";s.textContent="";
 try{const r=await (await fetch("/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({q:q.value})})).json();
 if(r.error)throw r.error;
 a.textContent=r.answer+"\\n\\n("+r.seconds.toFixed(1)+" s)";
 r.passages.forEach((p,i)=>{const d=document.createElement("details"),h=document.createElement("summary"),t=document.createElement("p");
  h.textContent="Source "+(i+1)+": PDF page "+p.page;t.textContent=p.text;d.append(h,t);d.open=i===0;s.append(d)})}
 catch(x){a.textContent="Error: "+x}}
</script>"""


def serve(index, port):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind):
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            self.send(PAGE.replace("__MODEL__", MODEL), "text/html")

        def do_POST(self):
            try:
                # JSON-only requests stop other websites from posting to this server.
                if self.headers.get("Content-Type") != "application/json":
                    raise ValueError("JSON only")
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                result = index.ask(body["q"])
            except Exception as error:
                result = {"error": str(error)}
            self.send(json.dumps(result), "application/json")

        def log_message(self, *args):
            pass

    print(f"Open http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--method", default="hybrid", choices=["bm25", "hybrid"])
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args()
    serve(Index(args.method), args.port)
