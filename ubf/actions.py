"""Acciones del catálogo: monitoreo, ETL y backup. Solo biblioteca estándar.

URLs y rutas provienen de la configuración del bot, nunca del payload de un evento.
Las rutas son relativas a `<root>/data/`. Ninguna acción borra ni modifica sus orígenes.
Cada función corre fuera de la transacción SQLite del runtime y llama a `beat()` para
renovar el lease y atender timeout o cancelación.
"""
import csv
import hashlib
import math
import os
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit

TYPES = {'text': 'TEXT', 'int': 'INTEGER', 'float': 'REAL'}
CHUNK = 1 << 20


def validate(action, ident):
    kind = action['type']
    if kind == 'http_check':
        url = urlsplit(action['url']) if isinstance(action['url'], str) else None
        if not url or url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password:
            raise ValueError('url debe ser http(s), con host y sin credenciales')
        status = action.get('expect_status', 200)
        if type(status) is not int or not 100 <= status <= 599:
            raise ValueError('expect_status inválido')
        timeout = action.get('request_timeout', 10)
        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            raise ValueError('request_timeout debe estar entre 0 y 30 segundos')
        for key in ('emit_down', 'emit_up'):
            if key in action:
                ident(action[key])
    else:
        ident(action['name'])
        source = action['source']
        if (not isinstance(source, str) or not source or PurePosixPath(source).is_absolute()
                or PureWindowsPath(source).anchor or '..' in PureWindowsPath(source).parts):
            raise ValueError('source debe ser una ruta relativa dentro de data/')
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
    request = urllib.request.Request(action['url'], headers={'User-Agent': 'universal-bot-framework'})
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
