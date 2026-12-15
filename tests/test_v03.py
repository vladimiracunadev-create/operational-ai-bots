import json
import os
import sqlite3
import tempfile
import threading
import unittest
import zipfile
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from ubf import actions
from ubf.runtime import Runtime, load_bots


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / 'bots.json'

    def make(self, action):
        self.config.write_text(json.dumps([{'id': 'b', 'triggers': [{'type': 'manual'}], 'actions': [action]}]))
        rt = Runtime(self.root, self.config)
        self.addCleanup(rt.close)
        return rt

    def execute(self, rt):
        eid = rt.manual('b', {})
        rt.work()
        trace = rt.trace(eid)
        return trace['runs'][0], trace


class HttpCheck(Base):
    def setUp(self):
        super().setUp()
        test = self
        self.status = 200
        self.paths = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                test.paths.append(self.path)
                self.send_response(test.status)
                if test.status == 302:
                    self.send_header('Location', '/elsewhere')
                self.send_header('Content-Length', '0')
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = patch.dict(os.environ, {'no_proxy': '127.0.0.1', 'NO_PROXY': '127.0.0.1'})
        env.start()
        self.addCleanup(env.stop)
        self.rt = self.make({'type': 'http_check', 'url': f'http://127.0.0.1:{server.server_port}/health',
                             'emit_down': 'service.down', 'emit_up': 'service.up'})

    def emitted(self, status):
        self.status = status
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded')
        return [e['type'] for e in trace['events'] if e['source'] == 'bot']

    def test_healthy_first_observation_is_silent(self):
        self.assertEqual(self.emitted(200), [])

    def test_down_first_observation_alerts(self):
        self.assertEqual(self.emitted(503), ['service.down'])

    def test_only_transitions_alert(self):
        self.assertEqual([self.emitted(s) for s in (200, 500, 500, 200, 200)],
                         [[], ['service.down'], [], ['service.up'], []])

    def test_state_survives_restart(self):
        self.emitted(500)
        self.rt.close()
        self.rt = Runtime(self.root, self.config)
        self.addCleanup(self.rt.close)
        self.assertEqual(self.emitted(500), [])

    def test_redirects_are_not_followed(self):
        self.assertEqual(self.emitted(302), ['service.down'])
        self.assertEqual(self.paths, ['/health'])

    def test_connection_error_is_down(self):
        with patch('urllib.request.OpenerDirector.open', side_effect=TimeoutError):
            result = actions.http_check({'url': 'http://127.0.0.1/'}, lambda: None)
        self.assertEqual((result['ok'], result['error']), (False, 'TimeoutError'))


class Etl(Base):
    def setUp(self):
        super().setUp()
        self.rt = self.make({'type': 'csv_to_sqlite', 'name': 'ventas', 'source': 'ventas.csv', 'table': 'ventas',
                             'columns': {'producto': 'text', 'cantidad': 'int', 'precio': 'float'}})
        self.csv = self.rt.data / 'ventas.csv'

    def test_loads_valid_rows_and_reports_bad_ones(self):
        self.csv.write_text('producto,cantidad,precio\ncafé,2,1500.5\nté,muchos,900\npan,3,\njugo,1,1200\nx,1,nan\n', encoding='utf-8')
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded')
        result = json.loads(trace['actions'][0]['result'])
        self.assertEqual((result['loaded'], result['rejected']), (2, 3))
        self.assertEqual([e['line'] for e in result['errors']], [3, 4, 6])
        with closing(sqlite3.connect(self.rt.artifacts / result['artifact'])) as db:
            self.assertEqual(db.execute('SELECT * FROM ventas').fetchall(), [('café', 2, 1500.5), ('jugo', 1, 1200.0)])

    def test_missing_column_fails_without_leftovers(self):
        self.csv.write_text('producto,cantidad\ncafé,2\n', encoding='utf-8')
        run, _ = self.execute(self.rt)
        self.assertEqual(run['status'], 'failed')
        self.assertIn('Faltan columnas', run['error'])
        self.assertEqual(list(self.rt.artifacts.iterdir()), [])

    def test_source_is_untouched(self):
        raw = b'producto,cantidad,precio\npan,1,500\n'
        self.csv.write_bytes(raw)
        self.execute(self.rt)
        self.assertEqual(self.csv.read_bytes(), raw)


class Backup(Base):
    def setUp(self):
        super().setUp()
        self.rt = self.make({'type': 'backup', 'name': 'docs', 'source': 'docs'})
        self.src = self.rt.data / 'docs'
        (self.src / 'sub').mkdir(parents=True)
        (self.src / 'a.txt').write_text('uno')
        (self.src / 'sub' / 'b.bin').write_bytes(os.urandom(4096))

    def test_zip_is_verified_and_complete(self):
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded')
        result = json.loads(trace['actions'][0]['result'])
        self.assertTrue(result['verified'])
        with zipfile.ZipFile(self.rt.artifacts / result['artifact']) as z:
            self.assertEqual(sorted(z.namelist()), ['a.txt', 'sub/b.bin'])
            self.assertEqual(z.read('sub/b.bin'), (self.src / 'sub' / 'b.bin').read_bytes())

    @unittest.skipIf(os.name == 'nt', 'crear symlinks en Windows requiere privilegios')
    def test_symlinks_are_not_followed(self):
        outside = self.root / 'secreto.txt'
        outside.write_text('fuera')
        (self.src / 'link.txt').symlink_to(outside)
        _, trace = self.execute(self.rt)
        result = json.loads(trace['actions'][0]['result'])
        self.assertEqual((result['files'], result['skipped']), (2, 1))

    @unittest.skipIf(os.name == 'nt', 'crear symlinks en Windows requiere privilegios')
    def test_source_symlink_outside_data_is_rejected(self):
        outside = self.root / 'fuera'
        outside.mkdir()
        self.src.rename(self.rt.data / 'viejo')
        self.src.symlink_to(outside, target_is_directory=True)
        run, _ = self.execute(self.rt)
        self.assertEqual(run['status'], 'failed')
        self.assertIn('sale de data/', run['error'])

    def test_cancel_midway_leaves_nothing(self):
        def beat():
            raise InterruptedError('cancelado')
        with self.assertRaises(InterruptedError):
            actions.backup({'source': 'docs'}, self.rt.data, self.rt.artifacts, 'x', beat)
        self.assertEqual(list(self.rt.artifacts.iterdir()), [])


class Validation(Base):
    def test_rejects_unsafe_definitions(self):
        csv_base = {'type': 'csv_to_sqlite', 'name': 'n', 'source': 'a.csv', 'table': 't', 'columns': {'a': 'text'}}
        cases = [
            {'type': 'http_check', 'url': 'file:///etc/passwd'},
            {'type': 'http_check', 'url': 'https://user:pw@example.com'},
            {'type': 'http_check', 'url': 'https://example.com', 'request_timeout': 600},
            {'type': 'backup', 'name': 'n', 'source': '/etc'},
            {'type': 'backup', 'name': 'n', 'source': '../fuera'},
            {'type': 'backup', 'name': 'n', 'source': 'C:\\Users'},
            {**csv_base, 'table': 't"; DROP TABLE x; --'},
            {**csv_base, 'columns': {'a"b': 'text'}},
            {**csv_base, 'columns': {'a': 'blob'}},
        ]
        for action in cases:
            self.config.write_text(json.dumps([{'id': 'b', 'triggers': [{'type': 'manual'}], 'actions': [action]}]))
            with self.subTest(action=action), self.assertRaises(ValueError):
                load_bots(self.config)


if __name__ == '__main__':
    unittest.main()
