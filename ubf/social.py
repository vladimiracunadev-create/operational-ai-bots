"""Acciones que actúan hacia afuera en nombre de una persona: LinkedIn, me gusta y visitas web.

Decisiones de diseño comunes (ver docs/uso-responsable.md):

- Solo APIs oficiales, con el token de tu propia cuenta. Nada de automatizar el navegador.
- `dry_run` es true por defecto: hay que pedir de forma explícita que algo salga.
- Tope de acciones por 24 horas y registro de lo ya hecho, para no repetir.
- Qué se publica o se marca sale de la configuración, nunca del payload de un evento.
"""
import html
import json
import os
import re
import time
import urllib.error
import urllib.request
import urllib.robotparser
import uuid
from urllib.parse import urlsplit

from . import ai

LINKEDIN_URL = 'https://api.linkedin.com/rest/posts'
AGENT = 'operational-ai-bots'
TYPES = ('linkedin_post', 'mastodon_like', 'web_visit')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _open(request, timeout=15):
    return urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout)


def _web_url(value):
    url = urlsplit(value) if isinstance(value, str) else None
    if not url or url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
        raise ValueError('La URL debe ser http(s), con host y sin credenciales')
    return url


def validate(action, ident, check_source):
    kind = action['type']
    ident(action['name'])
    if kind == 'web_visit':
        urls = action.get('urls')
        if not isinstance(urls, list) or not 1 <= len(urls) <= 20:
            raise ValueError('urls debe listar entre 1 y 20 páginas')
        for url in urls:
            _web_url(url)
        if len(set(urls)) != len(urls):
            raise ValueError('urls no admite páginas repetidas')
        delay = action.get('delay_seconds', 2)
        if type(delay) not in (int, float) or not 1 <= delay <= 60:
            raise ValueError('delay_seconds debe estar entre 1 y 60')
        return
    if not isinstance(action.get('dry_run', True), bool):
        raise ValueError('dry_run debe ser booleano')
    env = action.get('token_env')
    if not isinstance(env, str) or not ai.ENV_NAME.fullmatch(env):
        raise ValueError('token_env debe ser una variable de entorno que empiece con UBF_')
    if kind == 'linkedin_post':
        check_source(action['source'])
        if not isinstance(action.get('author'), str) or not re.fullmatch(r'urn:li:person:[A-Za-z0-9_-]+', action['author']):
            raise ValueError('author debe tener la forma urn:li:person:<id>')
        if not isinstance(action.get('api_version'), str) or not re.fullmatch(r'20\d{2}(0[1-9]|1[0-2])', action['api_version']):
            raise ValueError('api_version debe tener formato YYYYMM')
        limit, ceiling = action.get('max_per_day', 1), 5
    else:
        url = _web_url(action.get('instance'))
        if url.scheme != 'https' and url.hostname not in ai.LOOPBACK:
            raise ValueError('instance debe usar https')
        ids = action.get('status_ids')
        if not isinstance(ids, list) or not 1 <= len(ids) <= 20 or not all(isinstance(i, str) and re.fullmatch(r'[0-9]{1,30}', i) for i in ids):
            raise ValueError('status_ids debe listar entre 1 y 20 IDs numéricos, como texto')
        limit, ceiling = action.get('max_per_day', 10), 30
    if type(limit) is not int or not 1 <= limit <= ceiling:
        raise ValueError(f'max_per_day debe estar entre 1 y {ceiling}')


def _save(output, name, text):
    final = output / name
    tmp = output / f'{name}.{uuid.uuid4().hex}.tmp'
    try:
        tmp.write_text(text, encoding='utf-8')
        tmp.replace(final)
    finally:
        tmp.unlink(missing_ok=True)
    return final.name


def _token(action):
    token = os.environ.get(action['token_env'])
    if not token:
        raise ValueError(f'Falta la variable de entorno {action["token_env"]} con el token')
    return token


def linkedin_post(action, path, output, stem, beat, ledger):
    text = path.read_text(encoding='utf-8').strip()
    if not 0 < len(text) <= 3000:
        raise ValueError('El texto de la publicación debe tener entre 1 y 3000 caracteres')
    if action.get('dry_run', True):
        return {'dry_run': True, 'artifact': _save(output, f'{stem}.txt', text + '\n')}
    token = _token(action)
    # LinkedIn interpreta estos caracteres en `commentary`; se escapan para publicar el texto tal cual.
    commentary = re.sub(r'([\\|{}@\[\]()<>*_~])', r'\\\1', text)
    body = {'author': action['author'], 'commentary': commentary, 'visibility': 'PUBLIC',
            'distribution': {'feedDistribution': 'MAIN_FEED', 'targetEntities': [], 'thirdPartyDistributionChannels': []},
            'lifecycleState': 'PUBLISHED', 'isReshareDisabledByAuthor': False}
    request = urllib.request.Request(LINKEDIN_URL, data=json.dumps(body).encode(), method='POST', headers={
        'Authorization': f'Bearer {token}', 'Content-Type': 'application/json', 'User-Agent': AGENT,
        'X-Restli-Protocol-Version': '2.0.0', 'Linkedin-Version': action['api_version']})
    beat()
    state = ledger.claim(action['author'] + '\n' + text, action.get('max_per_day', 1))
    if state == 'done':
        return {'dry_run': False, 'skipped': 'este texto ya se publicó'}
    if state == 'limit':
        return {'dry_run': False, 'skipped': 'tope de publicaciones por 24 horas'}
    if state == 'pending':
        raise RuntimeError('Un intento anterior de publicar este texto quedó sin confirmar. Revisa LinkedIn antes de hacer nada: no se reintenta solo')
    try:
        with _open(request) as response:
            post_id = response.headers.get('x-restli-id')
    except urllib.error.HTTPError as exc:
        exc.close()
        if 400 <= exc.code < 500:
            ledger.release()  # LinkedIn la rechazó: con certeza no se publicó.
        raise RuntimeError(f'LinkedIn respondió {exc.code}') from None
    except Exception as exc:
        raise RuntimeError(f'Sin respuesta de LinkedIn ({type(exc).__name__}). No se sabe si se publicó: revísalo') from None
    ledger.done()
    return {'dry_run': False, 'post_id': post_id}


def mastodon_like(action, output, stem, beat, ledger):
    base = action['instance'].rstrip('/')
    ids = action['status_ids']
    if action.get('dry_run', True):
        text = ''.join(f'POST {base}/api/v1/statuses/{i}/favourite\n' for i in ids)
        return {'dry_run': True, 'artifact': _save(output, f'{stem}.txt', text)}
    token = _token(action)
    liked, already, over_limit = 0, 0, 0
    for status_id in ids:
        beat()
        state = ledger.claim(f'{base}#{status_id}', action.get('max_per_day', 10))
        if state == 'done':
            already += 1
            continue
        if state == 'limit':
            over_limit += 1
            continue
        # `pending` se reintenta: marcar favorito es idempotente en Mastodon.
        request = urllib.request.Request(f'{base}/api/v1/statuses/{status_id}/favourite', data=b'', method='POST',
                                         headers={'Authorization': f'Bearer {token}', 'User-Agent': AGENT})
        try:
            with _open(request):
                pass
        except urllib.error.HTTPError as exc:
            exc.close()
            ledger.release()
            raise RuntimeError(f'La instancia respondió {exc.code} para la publicación {status_id}') from None
        except Exception as exc:
            ledger.release()
            raise RuntimeError(f'No se pudo llamar a la instancia: {type(exc).__name__}') from None
        ledger.done()
        liked += 1
    return {'dry_run': False, 'liked': liked, 'already': already, 'over_limit': over_limit}


def _robots(origin):
    parser = urllib.robotparser.RobotFileParser()
    request = urllib.request.Request(origin + '/robots.txt', headers={'User-Agent': AGENT})
    try:
        with _open(request, timeout=10) as response:
            parser.parse(response.read(512_000).decode('utf-8', 'replace').splitlines())
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code in (404, 410):
            parser.allow_all = True
        else:
            parser.disallow_all = True
    except Exception:
        parser.disallow_all = True  # Si no se pueden leer las reglas del sitio, no se visita.
    return parser


def web_visit(action, output, stem, beat, sleep=time.sleep):
    rules, rows, visited = {}, [], 0
    for url in action['urls']:
        beat()
        parts = urlsplit(url)
        origin = f'{parts.scheme}://{parts.netloc}'
        if origin not in rules:
            rules[origin] = _robots(origin)
        if not rules[origin].can_fetch(AGENT, url):
            rows.append((url, 'no visitada: robots.txt', '', ''))
            continue
        if visited:
            end = time.monotonic() + action.get('delay_seconds', 2)
            while (left := end - time.monotonic()) > 0:
                sleep(min(left, 0.2))
                beat()
        visited += 1
        started, status, title = time.monotonic(), '', ''
        try:
            with _open(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=10) as response:
                status = str(response.status)
                body = response.read(512_000).decode('utf-8', 'replace')
            found = re.search(r'<title[^>]*>(.*?)</title>', body, re.IGNORECASE | re.DOTALL)
            if found:
                title = ' '.join(html.unescape(found.group(1)).split())[:120].replace('|', '\\|')
        except urllib.error.HTTPError as exc:
            exc.close()
            status = str(exc.code)
        except Exception as exc:
            status = type(exc.reason if isinstance(exc, urllib.error.URLError) else exc).__name__
        rows.append((url, status, f'{round((time.monotonic() - started) * 1000)} ms', title))
    lines = [f'# Visita: {action["name"]}', '', '| Página | Estado | Tiempo | Título |', '|---|---|---|---|']
    lines += ['| ' + ' | '.join(row) + ' |' for row in rows]
    return {'artifact': _save(output, f'{stem}.md', '\n'.join(lines) + '\n'), 'visited': visited,
            'skipped': len(rows) - visited}
