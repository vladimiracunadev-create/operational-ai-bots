"""Acciones del catálogo: monitoreo, ETL, backup, vigilantes, informes y avisos.
La acción `llm` vive en `ai.py`. Solo biblioteca estándar.

URLs y rutas provienen de la configuración del bot, nunca del payload de un evento.
Las rutas son relativas a `<root>/data/`. Ninguna acción borra ni modifica sus orígenes.
Cada función corre fuera de la transacción SQLite del runtime y llama a `beat()` para
renovar el lease y atender timeout o cancelación.
"""
import csv
import hashlib
import json
import math
import operator
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit

from . import ai, social

OPS = {'lt': operator.lt, 'lte': operator.le, 'gt': operator.gt, 'gte': operator.ge,
       'eq': operator.eq, 'ne': operator.ne}
PLACEHOLDER = re.compile(r'\{([a-zA-Z0-9_.-]+)\}')
TYPES = {'text': 'TEXT', 'int': 'INTEGER', 'float': 'REAL'}
CHUNK = 1 << 20


def _check_source(source):
    if (not isinstance(source, str) or not source or PurePosixPath(source).is_absolute()
            or PureWindowsPath(source).anchor or '..' in PureWindowsPath(source).parts):
        raise ValueError('source debe ser una ruta relativa dentro de data/')


def _check_url(action, ident, events):
    url = urlsplit(action['url']) if isinstance(action['url'], str) else None
    if not url or url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
        raise ValueError('url debe ser http(s), con host y sin credenciales')
    timeout = action.get('request_timeout', 10)
    if type(timeout) not in (int, float) or not 0 < timeout <= 30:
        raise ValueError('request_timeout debe estar entre 0 y 30 segundos')
    for key in events:
        if key in action:
            ident(action[key])


def validate(action, ident):
    kind = action['type']
    if kind == 'http_check':
        _check_url(action, ident, ('emit_down', 'emit_up'))
        status = action.get('expect_status', 200)
        if type(status) is not int or not 100 <= status <= 599:
            raise ValueError('expect_status inválido')
    elif kind == 'json_watch':
        _check_url(action, ident, ('emit_alert', 'emit_ok'))
        ident(action['path'])
        if action.get('op') not in OPS:
            raise ValueError(f'op debe ser uno de {sorted(OPS)}')
        value = action.get('value')
        if type(value) not in (int, float, str, bool):
            raise ValueError('value debe ser número, texto o booleano')
        if action['op'] not in ('eq', 'ne') and type(value) not in (int, float):
            raise ValueError(f'op {action["op"]} requiere un value numérico')
    elif kind == 'file_watch':
        _check_source(action['source'])
        if 'emit' in action:
            ident(action['emit'])
    elif kind == 'sqlite_report':
        ident(action['name'])
        _check_source(action['source'])
        query = action['query']
        if not isinstance(query, str) or not query.strip() or len(query) > 10000:
            raise ValueError('query inválida')
        title = action.get('title', '')
        if not isinstance(title, str) or len(title) > 200:
            raise ValueError('title inválido')
        rows = action.get('max_rows', 500)
        if type(rows) is not int or not 1 <= rows <= 10000:
            raise ValueError('max_rows debe estar entre 1 y 10000')
    elif kind == 'notify':
        ident(action['name'])
        message = action['message']
        if not isinstance(message, str) or not message or len(message) > 4000:
            raise ValueError('message inválido')
        if not isinstance(action.get('dry_run', True), bool):
            raise ValueError('dry_run debe ser booleano')
        env = action.get('url_env')
        if not isinstance(env, str) or not ai.ENV_NAME.fullmatch(env):
            raise ValueError('url_env debe ser una variable de entorno que empiece con UBF_')
        ident(action.get('field', 'text'))
    elif kind == 'llm':
        ai.validate(action, ident, _check_source)
    elif kind in social.TYPES:
        social.validate(action, ident, _check_source)
    else:
        ident(action['name'])
        _check_source(action['source'])
        if kind == 'csv_to_sqlite':
            ident(action['table'])
            columns = action['columns']
            if not isinstance(columns, dict) or not columns or len(columns) > 64:
                raise ValueError('columns debe declarar entre 1 y 64 columnas')
            for column, type_name in columns.items():
                ident(column)
                if type_name not in TYPES:
                    raise ValueError(f'Tipo de columna no soportado: {type_name!r}')
            if len({c.lower() for c in columns}) != len(columns):
                raise ValueError('Columnas duplicadas')


def resolve(data, source):
    path = (data / source).resolve()
    if not path.is_relative_to(data.resolve()):
        raise ValueError('source sale de data/')
    return path


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http_check(action, beat):
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(action['url'], headers={'User-Agent': 'operational-ai-bots'})
    started, status, error = time.monotonic(), None, None
    try:
        with opener.open(request, timeout=action.get('request_timeout', 10)) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
    except Exception as exc:
        error = type(exc.reason if isinstance(exc, urllib.error.URLError) else exc).__name__
    beat()
    return {'ok': status == action.get('expect_status', 200), 'status': status, 'error': error,
            'latency_ms': round((time.monotonic() - started) * 1000)}


def _convert(value, type_name):
    if value is None or not value.strip():
        raise ValueError('valor vacío')
    if type_name == 'int':
        number = int(value)
        if not -2**63 <= number < 2**63:
            raise ValueError('entero fuera de rango')
        return number
    if type_name == 'float':
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('número no finito')
        return number
    return value


def csv_to_sqlite(action, data, output, stem, beat):
    source = resolve(data, action['source'])
    columns = action['columns']
    final = output / f'{stem}.sqlite'
    tmp = output / f'{stem}.{uuid.uuid4().hex}.tmp'
    loaded, rejected, samples = 0, 0, []
    try:
        with closing(sqlite3.connect(tmp)) as db, source.open(newline='', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            missing = [c for c in columns if c not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f'Faltan columnas en el CSV: {missing}')
            # El snapshot de la definición ordena las claves; la tabla sigue el orden del CSV.
            columns = {c: columns[c] for c in reader.fieldnames if c in columns}
            quoted = ', '.join(f'"{c}" {TYPES[t]} NOT NULL' for c, t in columns.items())
            insert = f'INSERT INTO "{action["table"]}" VALUES ({", ".join("?" * len(columns))})'
            db.execute(f'CREATE TABLE "{action["table"]}" ({quoted})')
            for n, row in enumerate(reader, 1):
                if n % 1000 == 0:
                    beat()
                try:
                    values = [_convert(row[c], t) for c, t in columns.items()]
                except ValueError as exc:
                    rejected += 1
                    if len(samples) < 20:
                        samples.append({'line': reader.line_num, 'error': str(exc)})
                else:
                    db.execute(insert, values)
                    loaded += 1
            db.commit()
        beat()
        os.replace(tmp, final)
    finally:
        tmp.unlink(missing_ok=True)
    return {'artifact': final.name, 'loaded': loaded, 'rejected': rejected, 'errors': samples}


def _digest(stream, beat, sink=None):
    h = hashlib.sha256()
    while chunk := stream.read(CHUNK):
        h.update(chunk)
        if sink:
            sink.write(chunk)
        beat()
    return h.hexdigest()


def backup(action, data, output, stem, beat):
    source = resolve(data, action['source'])
    if not source.is_dir():
        raise ValueError(f'No existe la carpeta data/{action["source"]}')
    final = output / f'{stem}.zip'
    tmp = output / f'{stem}.{uuid.uuid4().hex}.tmp'
    hashes, skipped = {}, 0

    def fail(exc):
        raise exc

    try:
        with zipfile.ZipFile(tmp, 'x', zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            for folder, dirs, files in os.walk(source, onerror=fail):
                links = [d for d in dirs if (Path(folder) / d).is_symlink()]
                skipped += len(links)
                dirs[:] = sorted(d for d in dirs if d not in links)
                for name in sorted(files):
                    path = Path(folder) / name
                    if path.is_symlink() or not path.is_file():
                        skipped += 1
                        continue
                    arcname = path.relative_to(source).as_posix()
                    info = zipfile.ZipInfo.from_file(path, arcname, strict_timestamps=False)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    with path.open('rb') as src, archive.open(info, 'w', force_zip64=True) as dst:
                        hashes[arcname] = _digest(src, beat, dst)
        # Verificación: se vuelve a leer el ZIP ya cerrado y se compara cada huella.
        with zipfile.ZipFile(tmp) as archive:
            if sorted(archive.namelist()) != sorted(hashes):
                raise ValueError('El ZIP no contiene los archivos esperados')
            for arcname, expected in hashes.items():
                with archive.open(arcname) as stored:
                    if _digest(stored, beat) != expected:
                        raise ValueError(f'Huella distinta tras comprimir: {arcname}')
        with tmp.open('rb') as f:
            sha256 = _digest(f, beat)
        os.replace(tmp, final)
    finally:
        tmp.unlink(missing_ok=True)
    return {'artifact': final.name, 'files': len(hashes), 'skipped': skipped, 'sha256': sha256, 'verified': True}


def json_watch(action, beat):
    """Lee un campo de una respuesta JSON y evalúa la condición declarada."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(action['url'], headers={'User-Agent': 'operational-ai-bots'})
    try:
        with opener.open(request, timeout=action.get('request_timeout', 10)) as response:
            raw = response.read(CHUNK + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise RuntimeError(f'La API respondió {exc.code}') from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f'No se pudo conectar: {exc.reason}') from None
    beat()
    if len(raw) > CHUNK:
        raise ValueError('La respuesta supera 1 MiB')
    current = json.loads(raw)
    for key in action['path'].split('.'):
        try:
            current = current[int(key)] if isinstance(current, list) else current[key]
        except (KeyError, IndexError, ValueError, TypeError):
            raise ValueError(f'La respuesta no tiene el campo {action["path"]}') from None
    expected = action['value']
    numeric = type(expected) in (int, float)
    if numeric and (type(current) not in (int, float) or not math.isfinite(current)):
        raise ValueError(f'El campo {action["path"]} no es un número')
    if not numeric and type(current) is not type(expected):
        raise ValueError(f'El campo {action["path"]} no es del mismo tipo que value')
    return {'value': current, 'alert': bool(OPS[action['op']](current, expected))}


def file_watch(action, data, beat):
    """Huella SHA-256 de cada archivo; la comparación con la pasada anterior la hace el runtime."""
    source = resolve(data, action['source'])
    if not source.is_dir():
        raise ValueError(f'No existe la carpeta data/{action["source"]}')
    hashes = {}

    def fail(exc):
        raise exc

    for folder, dirs, files in os.walk(source, onerror=fail):
        dirs[:] = sorted(d for d in dirs if not (Path(folder) / d).is_symlink())
        for name in sorted(files):
            path = Path(folder) / name
            if path.is_symlink() or not path.is_file():
                continue
            if len(hashes) >= 10000:
                raise ValueError('La carpeta supera los 10000 archivos')
            with path.open('rb') as f:
                hashes[path.relative_to(source).as_posix()] = _digest(f, beat)
            beat()
    return {'snapshot': hashes}


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, bytes):
        return f'({len(value)} bytes)'
    return str(value).replace('|', '\\|').replace('\r', ' ').replace('\n', ' ')


def sqlite_report(action, data, output, stem, beat):
    """Ejecuta la consulta de la config en modo solo lectura y la escribe como tabla Markdown."""
    source = resolve(data, action['source'])
    if not source.is_file():
        raise ValueError(f'No existe la base data/{action["source"]}')
    limit = action.get('max_rows', 500)
    interrupted = []

    def progress():
        try:
            beat()
        except Exception as exc:
            interrupted.append(exc)
            return 1
        return 0

    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as db:
        def authorize(code, *_):
            allowed = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE)
            return sqlite3.SQLITE_OK if code in allowed else sqlite3.SQLITE_DENY
        db.set_authorizer(authorize)
        db.set_progress_handler(progress, 100000)
        try:
            cursor = db.execute(action['query'])
            if cursor.description is None:
                raise ValueError('La consulta no devuelve columnas')
            headers = [c[0] for c in cursor.description]
            rows = cursor.fetchmany(limit + 1)
        except sqlite3.Error as exc:
            if interrupted:
                raise interrupted[0]
            raise ValueError(f'Consulta rechazada: {exc}') from None
    truncated = len(rows) > limit
    rows = rows[:limit]
    lines = [f'# {action.get("title") or action["name"]}', '',
             '| ' + ' | '.join(_cell(h) for h in headers) + ' |',
             '|' + '---|' * len(headers)]
    lines += ['| ' + ' | '.join(_cell(v) for v in row) + ' |' for row in rows]
    lines += ['', f'Filas: {len(rows)}' + (f' (cortado en {limit})' if truncated else '')]
    final = output / f'{stem}.md'
    tmp = output / f'{stem}.{uuid.uuid4().hex}.tmp'
    try:
        tmp.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        os.replace(tmp, final)
    finally:
        tmp.unlink(missing_ok=True)
    return {'artifact': final.name, 'rows': len(rows), 'truncated': truncated}


def notify(action, event, output, stem, beat):
    """Arma el mensaje con campos del evento. Con dry_run (por defecto) lo deja en un archivo."""
    payload = event['payload']
    message = PLACEHOLDER.sub(lambda m: str(payload.get(m.group(1), m.group(0))), action['message'])
    body = {action.get('field', 'text'): message}
    if action.get('dry_run', True):
        final = output / f'{stem}.json'
        tmp = output / f'{stem}.{uuid.uuid4().hex}.tmp'
        try:
            tmp.write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            os.replace(tmp, final)
        finally:
            tmp.unlink(missing_ok=True)
        return {'dry_run': True, 'artifact': final.name}
    env = action['url_env']
    url = os.environ.get(env, '')
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError(f'La variable de entorno {env} no contiene una URL http(s)')
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method='POST',
                                     headers={'Content-Type': 'application/json', 'User-Agent': 'operational-ai-bots'})
    beat()
    # Los errores no incluyen la URL: en un webhook, la URL es el secreto.
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=10) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        exc.close()
        raise RuntimeError(f'El webhook de {env} respondió {exc.code}') from None
    except Exception as exc:
        raise RuntimeError(f'No se pudo llamar al webhook de {env}: {type(exc).__name__}') from None
    return {'dry_run': False, 'status': status}
