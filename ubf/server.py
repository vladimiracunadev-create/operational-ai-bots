"""Panel local de lectura y webhook autenticado. Sin dependencias externas.
No publicar directamente en Internet. El servidor y el worker comparten un hilo.
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import hmac
import html
import json
import time
from urllib.parse import urlsplit, parse_qs
from .runtime import MAX_PAYLOAD, dump

def dashboard(status):
    esc=lambda s: html.escape(str(s))
    bots=''.join(f'<tr><td>{esc(b["id"])}</td><td>{"Activo" if b["enabled"] else "Pausado"}</td><td>{esc(dump(b["triggers"]))}</td></tr>' for b in status['bots'])
    runs=''.join(f'<tr><td>{esc(r["bot_id"])}</td><td>{esc(r["status"])}</td><td>{r["attempts"]}</td><td>{esc(r["event_id"])}</td><td>{esc(r["error"] or "")}</td></tr>' for r in status['runs'])
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Universal Bot Manager</title><style>body{{font:16px system-ui;margin:2rem auto;max-width:1100px;padding:0 1rem;background:#f5f7fa;color:#182435}}table{{border-collapse:collapse;width:100%;background:white}}td,th{{padding:.65rem;border-bottom:1px solid #ddd;text-align:left;overflow-wrap:anywhere}}.scroll{{overflow:auto}}h1{{font-size:1.8rem}}code{{overflow-wrap:anywhere}}</style><h1>Universal Bot Manager</h1><p>Panel local de solo lectura · v0.1.0 · <a href="/">Actualizar</a> · <a href="/api/status">JSON</a></p><h2>Bots ({len(status['bots'])})</h2><div class="scroll"><table><tr><th>Bot</th><th>Estado</th><th>Disparadores</th></tr>{bots}</table></div><h2>Últimas ejecuciones</h2><div class="scroll"><table><tr><th>Bot</th><th>Estado</th><th>Intentos</th><th>Evento</th><th>Error</th></tr>{runs}</table></div><p>Para controlar bots o consultar una cadena causal, utiliza la CLI.</p></html>'''

def serve(rt,port,poll,token):
    if not 1<=port<=65535: raise ValueError('Puerto inválido')
    if token and len(token)<16: raise ValueError('Token debe tener al menos 16 caracteres')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(5)
        def send_body(self,status,body,content_type='application/json'):
            raw=body.encode('utf-8'); self.send_response(status); self.send_header('Content-Type',content_type+'; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            url=urlsplit(self.path)
            if url.path=='/': self.send_body(200,dashboard(rt.status()),'text/html')
            elif url.path=='/api/status': self.send_body(200,dump(rt.status()))
            elif url.path=='/api/trace':
                if not token or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()): self.send_body(401,'{"error":"token requerido"}'); return
                self.send_body(200,dump(rt.trace(parse_qs(url.query).get('id',[''])[0])))
            else: self.send_body(404,'{"error":"ruta desconocida"}')
        def do_POST(self):
            if self.path!='/api/events': self.send_body(404,'{"error":"ruta desconocida"}'); return
            if not token or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()): self.send_body(401,'{"error":"token requerido"}'); return
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=MAX_PAYLOAD: raise ValueError('Tamaño inválido')
                body=json.loads(self.rfile.read(n)); eid=rt.emit(body['type'],body.get('payload',{}),'webhook',body.get('id'),body.get('correlation_id')); self.send_body(202,dump({'event_id':eid}))
            except (ValueError,KeyError,TypeError,RecursionError) as e: self.send_body(400,dump({'error':str(e)}))
    with HTTPServer(('127.0.0.1',port),Handler) as server:
        server.timeout=min(poll,.5); next_tick=0
        print(f'Panel: http://127.0.0.1:{port} | webhook: {"habilitado" if token else "deshabilitado"}',flush=True)
        while True:
            if time.monotonic()>=next_tick: rt.tick(); next_tick=time.monotonic()+poll
            server.handle_request()
