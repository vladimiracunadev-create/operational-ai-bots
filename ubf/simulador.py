"""Simulador de los bots del catálogo: `python -m ubf simular`.

Cada escenario usa el motor real y el `bots.json` real de `bots/NN-*/`, en una carpeta temporal.
Lo externo se reemplaza por un servidor falso en 127.0.0.1 y los bots que actúan hacia afuera
se fuerzan a `dry_run`. No necesita cuentas ni claves, y nada sale a internet.
"""
import json
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from . import ai
from .runtime import Runtime

BOTS = Path(__file__).resolve().parent.parent / 'bots'
LOCK = threading.Lock()


class Falso:
    """Servidor HTTP local que hace de sitio web, API de precios, Claude y Ollama."""

    def __init__(self):
        self.salud = 200
        self.precio = 649990
        falso = self

        class Handler(BaseHTTPRequestHandler):
            def responder(self, status, cuerpo):
                raw = cuerpo.encode('utf-8')
                self.send_response(status)
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                paginas = {'/': 'Inicio', '/precios.html': 'Nuestros precios', '/privado.html': 'Privado'}
                if self.path == '/health':
                    self.responder(falso.salud, 'estado')
                elif self.path == '/precio.json':
                    self.responder(200, json.dumps({'producto': {'precio': falso.precio}}))
                elif self.path == '/robots.txt':
                    self.responder(200, 'User-agent: *\nDisallow: /privado.html\n')
                elif self.path in paginas:
                    self.responder(200, f'<title>{paginas[self.path]}</title>')
                else:
                    self.responder(404, 'no existe')

            def do_POST(self):
                self.rfile.read(int(self.headers.get('Content-Length') or 0))
                if self.path == '/v1/messages':
                    data = {'model': 'claude-simulado', 'stop_reason': 'end_turn',
                            'content': [{'type': 'text', 'text': 'urgente'}]}
                else:
                    resumen = ('- Congelar cambios del 21 de diciembre al 4 de enero\n'
                               '- Camila: alerta de disco antes del miércoles 16\n'
                               '- Diego: mover los respaldos esta semana')
                    data = {'model': 'modelo-simulado',
                            'choices': [{'message': {'content': resumen}, 'finish_reason': 'stop'}]}
                self.responder(200, json.dumps(data))

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def cerrar(self):
        self.server.shutdown()
        self.server.server_close()


class Escena:
    """Una corrida de un tipo de bot: ejecuta pasos y anota qué pasó en cada uno."""

    def __init__(self, carpeta, tmp, falso):
        self.origen = BOTS / carpeta
        self.falso = falso
        bots = json.loads((self.origen / 'bots.json').read_text(encoding='utf-8'))
        for bot in bots:
            for a in bot['actions']:
                if a['type'] in ('notify', 'linkedin_post', 'mastodon_like', 'youtube_like', 'whatsapp_notify'):
                    a['dry_run'] = True
                if a['type'] == 'http_check':
                    a['url'] = falso.url + '/health'
                if a['type'] == 'json_watch':
                    a['url'] = falso.url + '/precio.json'
                if a['type'] == 'web_visit':
                    a['delay_seconds'] = 1
                    a['urls'] = [falso.url + p for p in ('/', '/precios.html', '/no-existe.html', '/privado.html')]
                if a['type'] == 'llm' and a['provider'] == 'local':
                    a['base_url'] = falso.url + '/v1'
        config = Path(tmp) / 'bots.json'
        config.write_text(json.dumps(bots), encoding='utf-8')
        self.rt = Runtime(Path(tmp) / 'root', config)
        self.pasos = []
        self.vistos = set()
        self.auditoria = 0

    def copiar(self, nombre):
        origen = self.origen / nombre
        if origen.is_dir():
            shutil.copytree(origen, self.rt.data / nombre)
        else:
            shutil.copy(origen, self.rt.data / nombre)

    def manual(self, titulo, bot):
        self.rt.manual(bot, {})
        self._anotar(titulo)

    def evento(self, titulo, tipo, payload):
        self.rt.emit(tipo, payload, source='simulador')
        self._anotar(titulo)

    def _anotar(self, titulo):
        self.rt.work()
        filas = self.rt.rows('SELECT * FROM audit WHERE id>? ORDER BY id', (self.auditoria,))
        paso = {'titulo': titulo, 'eventos': [], 'acciones': [], 'errores': [], 'archivos': []}
        for fila in filas:
            self.auditoria = fila['id']
            detalle = json.loads(fila['detail'])
            if fila['kind'] == 'event.captured':
                paso['eventos'].append(detalle['type'])
            elif fila['kind'] == 'step.completed':
                paso['acciones'].append({'accion': detalle['action'], 'resultado': detalle['result']})
            elif fila['kind'] == 'run.error':
                paso['errores'].append(detalle['error'])
        for archivo in sorted(self.rt.artifacts.iterdir()):
            if archivo.name in self.vistos:
                continue
            self.vistos.add(archivo.name)
            if archivo.suffix in ('.zip', '.sqlite'):
                texto = f'(archivo binario, {archivo.stat().st_size} bytes)'
            else:
                texto = archivo.read_text(encoding='utf-8')[:4000]
            paso['archivos'].append({'nombre': archivo.name.split('-', 2)[-1], 'contenido': texto})
        self.pasos.append(paso)


def _jobs(e):
    e.manual('Son las 09:00 de un día hábil: corre el informe', 'informe-habil')


def _monitoreo(e):
    for titulo, estado in (('El sitio responde 200', 200), ('El sitio se cae: 503', 503),
                           ('Un minuto después sigue caído', 503), ('El sitio vuelve: 200', 200)):
        e.falso.salud = estado
        e.manual(titulo, 'monitor-web')


def _etl(e):
    e.copiar('ventas.csv')
    e.manual('Llega ventas.csv con una fila mala', 'etl-ventas')


def _backup(e):
    carpeta = e.rt.data / 'documentos'
    carpeta.mkdir()
    (carpeta / 'notas.txt').write_text('contenido importante\n', encoding='utf-8')
    e.manual('Son las 03:00: respaldar data/documentos', 'backup-documentos')


def _ia_api(e):
    e.evento('Un cliente escribe: "No puedo entrar y tengo gente esperando"', 'ticket.nuevo',
             {'asunto': 'No puedo entrar', 'mensaje': 'El sistema da error desde las 9 y tengo gente esperando'})


def _ia_local(e):
    e.copiar('acta.txt')
    e.manual('Alguien deja el acta de la reunión para resumir', 'resumen-acta')


def _archivos(e):
    e.copiar('contratos')
    e.manual('Primera pasada: se toma la línea base', 'vigia-contratos')
    e.manual('Cinco minutos después, nadie tocó nada', 'vigia-contratos')
    with (e.rt.data / 'contratos' / 'arriendo.txt').open('a', encoding='utf-8') as f:
        f.write('Monto: 520000\n')
    e.manual('Alguien cambia el monto del arriendo', 'vigia-contratos')


def _valor(e):
    for titulo, precio in (('El notebook cuesta $649.990', 649990), ('Baja a $479.990', 479990),
                           ('Sigue en $479.990', 479990), ('Termina la oferta: $649.990', 649990)):
        e.falso.precio = precio
        e.manual(titulo, 'vigia-precio')


def _informes(e):
    e.copiar('ventas.sqlite')
    e.manual('Lunes 08:00: informe de ventas', 'informe-ventas')


def _notificador(e):
    e.evento('El sistema de pedidos avisa de un atraso', 'pedido.atrasado',
             {'pedido': 'A-1042', 'cliente': 'Ferretería Sur', 'dias': 3})


def _linkedin(e):
    e.copiar('post.txt')
    e.manual('Aprobaste el texto y lanzas la publicación (en simulación)', 'publicar-linkedin')


def _mastodon(e):
    e.manual('Lanzas el bot con tu lista de publicaciones (en simulación)', 'me-gusta')


def _visitas(e):
    e.manual('Son las 07:00: revisar las páginas del sitio', 'visitar-mi-sitio')


def _youtube(e):
    e.manual('Tú, a mano, lanzas el bot con tus videos elegidos (en simulación)', 'me-gusta-youtube')


def _whatsapp(e):
    e.evento('Un pedido lleva 3 días de atraso', 'pedido.atrasado',
             {'pedido': 'A-1042', 'cliente': 'Ferretería Sur', 'dias': 3})


# carpeta, nombre, qué lo activa en la vida real, qué está simulado, guion
ESCENARIOS = [
    ('01-jobs', 'Jobs', 'El reloj: cron', 'Nada: corre tal cual', _jobs),
    ('02-monitoreo', 'Monitoreo', 'El reloj: cada 60 segundos', 'El sitio vigilado', _monitoreo),
    ('03-etl', 'ETL', 'Una persona, o cron cada noche', 'Nada: corre tal cual', _etl),
    ('04-backup', 'Backup', 'El reloj: cron a las 03:00', 'La carpeta a respaldar', _backup),
    ('05-ia-api', 'IA por API', 'Un evento o un webhook', 'La API de Claude: responde "urgente"', _ia_api),
    ('06-ia-local', 'IA local', 'Una persona, o cron', 'Ollama: responde un resumen fijo', _ia_local),
    ('07-archivos', 'Archivos', 'El reloj: cada 5 minutos', 'La carpeta vigilada', _archivos),
    ('08-valor-api', 'Valor en una API', 'El reloj: cada 15 minutos', 'La API de precios', _valor),
    ('09-informes', 'Informes', 'El reloj: lunes a las 08:00', 'La base de ventas', _informes),
    ('10-notificador', 'Notificador (Slack, Discord)', 'Un evento o un webhook', 'El envío: dry_run', _notificador),
    ('11-linkedin', 'LinkedIn', 'Una persona', 'La publicación: dry_run', _linkedin),
    ('12-me-gusta', 'Me gusta en Mastodon', 'Una persona', 'Las llamadas: dry_run', _mastodon),
    ('13-visitas-web', 'Visitas web', 'El reloj: cron a las 07:00', 'El sitio visitado', _visitas),
    ('14-youtube', 'Me gusta en YouTube', 'Solo una persona', 'Las llamadas: dry_run', _youtube),
    ('15-whatsapp', 'WhatsApp', 'Un evento o un webhook', 'El envío: dry_run', _whatsapp),
]


@contextmanager
def _entorno(falso):
    local = {'no_proxy': '127.0.0.1', 'NO_PROXY': '127.0.0.1', 'UBF_ANTHROPIC_API_KEY': 'clave-simulada'}
    with patch.dict(os.environ, local), patch.object(ai, 'ANTHROPIC_URL', falso.url + '/v1/messages'):
        yield


def simular(numero):
    """Corre el escenario de un bot ('01' a '15') y devuelve lo que pasó, paso a paso."""
    for carpeta, nombre, activa, simulado, guion in ESCENARIOS:
        if carpeta[:2] == numero:
            break
    else:
        raise ValueError(f'No hay un bot {numero!r}; usa de 01 a {len(ESCENARIOS):02d}')
    with LOCK, tempfile.TemporaryDirectory(prefix='ubf-simular-') as tmp:
        falso = Falso()
        escena = None
        try:
            with _entorno(falso):
                escena = Escena(carpeta, tmp, falso)
                guion(escena)
                return {'numero': numero, 'nombre': nombre, 'activa': activa,
                        'simulado': simulado, 'pasos': escena.pasos}
        finally:
            if escena:
                escena.rt.close()
            falso.cerrar()


def consola(numero=None):
    numeros = [numero] if numero else [e[0][:2] for e in ESCENARIOS]
    for n in numeros:
        r = simular(n)
        print(f"\n━━ {n} · {r['nombre']}\n   Lo activa: {r['activa']}   |   Simulado: {r['simulado']}")
        for paso in r['pasos']:
            print(f"   ▶ {paso['titulo']}")
            derivados = [t for t in paso['eventos'] if not t.startswith('job.')]
            if derivados:
                print('     eventos: ' + ', '.join(derivados))
            for error in paso['errores']:
                print(f'     ✗ {error}')
            for archivo in paso['archivos']:
                print(f"     archivo: {archivo['nombre']}")
            if not paso['errores'] and not paso['archivos'] and not derivados:
                print('     sin novedades')


PAGINA = r'''<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Simulador de bots</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#0d1117;color:#f0f6fc}
header{padding:20px 24px;border-bottom:1px solid #30363d}
h1{font-size:22px;margin:0 0 4px} header p{margin:0;color:#9da7b3;font-size:14px}
section{min-width:0}
main{display:grid;grid-template-columns:300px minmax(0,1fr);gap:20px;padding:20px 24px}
@media(max-width:760px){main{grid-template-columns:1fr}}
nav{display:flex;flex-direction:column;gap:6px}
button{font:inherit;text-align:left;color:#f0f6fc;background:#161b22;border:1px solid #30363d;border-radius:8px;padding:9px 12px;cursor:pointer}
button:hover{border-color:#58a6ff} button[aria-current]{border-color:#58a6ff;background:#1c2b41}
button:disabled{opacity:.5;cursor:wait}
.meta{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 16px}
.meta div{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:8px 12px;font-size:14px}
.meta b{display:block;color:#9da7b3;font-size:11px;letter-spacing:.06em;text-transform:uppercase}
.paso{background:#161b22;border:1px solid #30363d;border-left:3px solid #3fb950;border-radius:8px;padding:12px 14px;margin-bottom:12px}
.paso.error{border-left-color:#f85149}
.paso h3{margin:0 0 8px;font-size:15px}
.chip{display:inline-block;font-size:12px;border-radius:99px;padding:2px 9px;margin:2px 4px 2px 0;background:#21262d;color:#9da7b3}
.chip.evento{background:#3b2f0b;color:#e3b341}
pre{margin:8px 0 0;background:#0d1117;border:1px solid #30363d;border-radius:6px;padding:10px;font-size:12px;overflow-x:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.nota,.falla{color:#9da7b3;font-size:13px;margin-top:6px} .falla{color:#f85149}
#vacio{color:#9da7b3}
</style>
<header><h1>Simulador de bots</h1>
<p>Motor real, servicios falsos. Sin cuentas, sin claves y sin que salga nada a internet.</p></header>
<main><nav id="lista"></nav><section id="salida"><p id="vacio">Elige un bot para verlo correr.</p></section></main>
<script>
const bots = __BOTS__;
const lista = document.getElementById('lista'), salida = document.getElementById('salida');
function el(tag, texto, clase){const n=document.createElement(tag);if(texto!==undefined)n.textContent=texto;if(clase)n.className=clase;return n}
function pintar(r){
  salida.replaceChildren(el('h2', r.numero+' · '+r.nombre));
  const meta=el('div',undefined,'meta');
  for(const [k,v] of [['Qué lo activa en la vida real',r.activa],['Qué está simulado aquí',r.simulado]]){
    const d=el('div');d.append(el('b',k),document.createTextNode(v));meta.append(d)}
  salida.append(meta);
  r.pasos.forEach((p,i)=>{
    const c=el('div',undefined,'paso'+(p.errores.length?' error':''));
    c.append(el('h3',(i+1)+'. '+p.titulo));
    p.eventos.forEach(e=>c.append(el('span','evento: '+e,'chip evento')));
    p.acciones.forEach(a=>c.append(el('span','acción: '+a.accion,'chip')));
    p.errores.forEach(e=>c.append(el('div',e,'falla')));
    if(!p.archivos.length && !p.errores.length) c.append(el('div','No dejó ningún archivo en este paso.','nota'));
    p.archivos.forEach(f=>{c.append(el('div','Archivo generado: '+f.nombre,'nota'),el('pre',f.contenido))});
    salida.append(c)});
}
async function correr(b, boton){
  document.querySelectorAll('nav button').forEach(x=>{x.disabled=true;x.removeAttribute('aria-current')});
  boton.setAttribute('aria-current','true');
  salida.replaceChildren(el('p','Corriendo '+b.nombre+'…'));
  try{
    const res=await fetch('/correr/'+b.numero,{method:'POST'}), data=await res.json();
    if(!res.ok) throw new Error(data.error);
    pintar(data);
  }catch(e){salida.replaceChildren(el('p','No se pudo simular: '+e.message,'falla'))}
  document.querySelectorAll('nav button').forEach(x=>x.disabled=false);
}
for(const b of bots){const x=el('button',b.numero+'  '+b.nombre);x.onclick=()=>correr(b,x);lista.append(x)}
</script></html>'''


def servir(port):
    if not 1 <= port <= 65535:
        raise ValueError('Puerto inválido')
    bots = [{'numero': e[0][:2], 'nombre': e[1]} for e in ESCENARIOS]
    pagina = PAGINA.replace('__BOTS__', json.dumps(bots, ensure_ascii=False)).encode('utf-8')
    hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}

    class Handler(BaseHTTPRequestHandler):
        def responder(self, status, raw, tipo):
            self.send_response(status)
            self.send_header('Content-Type', tipo + '; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == '/' and self.headers.get('Host') in hosts:
                self.responder(200, pagina, 'text/html')
            else:
                self.responder(404, b'no existe', 'text/plain')

        def do_POST(self):
            origen = self.headers.get('Origin')
            if self.headers.get('Host') not in hosts or (origen and origen.removeprefix('http://') not in hosts):
                self.responder(403, b'{"error":"origen no permitido"}', 'application/json')
                return
            try:
                if not self.path.startswith('/correr/'):
                    raise ValueError('Ruta desconocida')
                status, data = 200, simular(self.path.removeprefix('/correr/'))
            except Exception as exc:
                status, data = 400, {'error': str(exc)}
            self.responder(status, json.dumps(data, ensure_ascii=False).encode('utf-8'), 'application/json')

        def log_message(self, *args):
            pass

    with HTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'Simulador de bots: http://127.0.0.1:{port}  (Ctrl+C para detener)', flush=True)
        server.serve_forever()
