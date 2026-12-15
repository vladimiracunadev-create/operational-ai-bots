"""Servidor de mentira con la misma API que Ollama, para probar el bot sin instalar un modelo.
No resume nada: devuelve un texto fijo. Uso: python bots/06-ia-local/ia_simulada.py
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        text = body['messages'][-1]['content']
        answer = f'- Respuesta simulada: llegaron {len(text.split())} palabras al modelo.'
        raw = json.dumps({'model': 'simulado', 'choices': [{'message': {'content': answer}, 'finish_reason': 'stop'}]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == '__main__':
    print('IA simulada en http://127.0.0.1:8089 (Ctrl+C para detener)', flush=True)
    try:
        HTTPServer(('127.0.0.1', 8089), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
