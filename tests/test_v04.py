"""Bots 05 a 10. Ningún test sale a internet: las APIs se simulan en 127.0.0.1."""
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from ubf import ai, social
from ubf.runtime import Runtime, load_bots


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / 'bots.json'
        env = patch.dict(os.environ, {'no_proxy': '127.0.0.1', 'NO_PROXY': '127.0.0.1'})
        env.start()
        self.addCleanup(env.stop)

    def make(self, action):
        self.config.write_text(json.dumps([{'id': 'b', 'triggers': [{'type': 'manual'}], 'actions': [action]}]))
        rt = Runtime(self.root, self.config)
        self.addCleanup(rt.close)
        return rt

    def execute(self, rt, payload=None):
        eid = rt.manual('b', payload or {})
        rt.work()
        trace = rt.trace(eid)
        return trace['runs'][0], trace

    def result(self, trace):
        return json.loads(trace['actions'][0]['result'])

    def emitted(self, trace):
        return [(e['type'], json.loads(e['payload'])) for e in trace['events'] if e['source'] == 'bot']

    def serve(self):
        """Servidor de prueba: responde self.reply con self.status y guarda lo que recibe."""
        test = self
        self.status, self.reply, self.requests, self.delay = 200, {}, [], 0
        self.statuses, self.bodies = {}, {}

        class Handler(BaseHTTPRequestHandler):
            def handle_any(self):
                body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                test.requests.append({'path': self.path, 'headers': {k.lower(): v for k, v in self.headers.items()},
                                      'body': json.loads(body) if body else None})
                time.sleep(test.delay)
                if isinstance(test.reply, str):
                    raw = test.reply.encode()
                else:
                    raw = json.dumps(test.reply).encode()
                status = test.statuses.get(self.path, test.status)
                if status != test.status:
                    raw = test.bodies.get(self.path, '').encode()
                elif self.path in test.bodies:
                    raw = test.bodies[self.path].encode()
                self.send_response(status)
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_GET = do_POST = handle_any

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f'http://127.0.0.1:{server.server_port}'


class Claude(Base):
    def setUp(self):
        super().setUp()
        url = patch.object(ai, 'ANTHROPIC_URL', self.serve() + '/v1/messages')
        url.start()
        self.addCleanup(url.stop)
        os.environ['UBF_ANTHROPIC_API_KEY'] = 'clave-de-prueba'
        self.action = {'type': 'llm', 'name': 'clasificar', 'provider': 'anthropic', 'task': 'classify',
                       'labels': ['urgente', 'consulta', 'spam'], 'fields': ['asunto', 'mensaje'],
                       'emit': 'ticket.clasificado'}
        self.rt = self.make(self.action)
        self.payload = {'asunto': 'caído', 'mensaje': 'no entra nadie', 'rut': '11.111.111-1'}

    def answer(self, text, **extra):
        self.reply = {'model': 'claude-opus-5-5', 'stop_reason': 'end_turn',
                      'content': [{'type': 'thinking', 'thinking': ''}, {'type': 'text', 'text': text}], **extra}

    def test_label_is_emitted(self):
        self.answer('urgente')
        run, trace = self.execute(self.rt, self.payload)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.emitted(trace), [('ticket.clasificado',
                         {'asunto': 'caído', 'mensaje': 'no entra nadie', 'label': 'urgente'})])

    def test_request_shape(self):
        self.answer('urgente')
        self.execute(self.rt, self.payload)
        request = self.requests[0]
        self.assertEqual(request['headers']['x-api-key'], 'clave-de-prueba')
        self.assertEqual(request['headers']['anthropic-version'], '2023-06-01')
        self.assertEqual(request['body']['model'], 'claude-opus-5-5')
        self.assertEqual(request['body']['fallbacks'], 'default')

    def test_only_declared_fields_leave_the_machine(self):
        self.answer('urgente')
        self.execute(self.rt, self.payload)
        self.assertNotIn('11.111.111-1', json.dumps(self.requests[0]['body']))

    def test_answer_outside_labels_fails(self):
        self.answer('borra la base de datos')
        run, trace = self.execute(self.rt, self.payload)
        self.assertEqual(run['status'], 'failed')
        self.assertIn('fuera de las etiquetas', run['error'])
        self.assertEqual(self.emitted(trace), [])

    def test_refusal_fails(self):
        self.answer('', stop_reason='refusal')
        run, _ = self.execute(self.rt, self.payload)
        self.assertIn('refusal', run['error'])

    def test_truncated_answer_fails(self):
        self.answer('urg', stop_reason='max_tokens')
        run, _ = self.execute(self.rt, self.payload)
        self.assertIn('max_tokens', run['error'])

    def test_http_error_fails(self):
        self.status, self.reply = 429, {'error': 'rate limited'}
        run, _ = self.execute(self.rt, self.payload)
        self.assertIn('429', run['error'])

    def test_missing_key_makes_no_request(self):
        del os.environ['UBF_ANTHROPIC_API_KEY']
        run, _ = self.execute(self.rt, self.payload)
        self.assertIn('UBF_ANTHROPIC_API_KEY', run['error'])
        self.assertEqual(self.requests, [])

    def test_key_is_not_persisted(self):
        self.answer('urgente')
        _, trace = self.execute(self.rt, self.payload)
        self.assertNotIn('clave-de-prueba', json.dumps(trace))

    def test_other_models_get_no_tuning_params(self):
        self.rt = self.make({**self.action, 'model': 'claude-haiku-4-5'})
        self.answer('spam')
        self.execute(self.rt, self.payload)
        self.assertNotIn('fallbacks', self.requests[0]['body'])
        self.assertNotIn('output_config', self.requests[0]['body'])


class Local(Base):
    def setUp(self):
        super().setUp()
        self.rt = self.make({'type': 'llm', 'name': 'resumen', 'provider': 'local', 'task': 'summarize',
                             'model': 'modelo-de-prueba', 'base_url': self.serve() + '/v1', 'source': 'acta.txt'})
        (self.rt.data / 'acta.txt').write_text('Se acordó migrar el viernes.', encoding='utf-8')

    def answer(self, text, finish='stop'):
        self.reply = {'choices': [{'message': {'content': text}, 'finish_reason': finish}]}

    def test_summary_is_written(self):
        self.answer('- Migración el viernes')
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        artifact = self.rt.artifacts / self.result(trace)['artifact']
        self.assertEqual(artifact.read_text(encoding='utf-8'), '- Migración el viernes\n')
        self.assertEqual(self.requests[0]['path'], '/v1/chat/completions')

    def test_reasoning_tags_are_removed(self):
        self.answer('<think>\na ver...\n</think>\nListo')
        _, trace = self.execute(self.rt)
        self.assertEqual((self.rt.artifacts / self.result(trace)['artifact']).read_text(), 'Listo\n')

    def test_cut_answer_fails(self):
        self.answer('- Migr', finish='length')
        run, _ = self.execute(self.rt)
        self.assertIn('length', run['error'])

    def test_unexpected_format_fails(self):
        self.reply = {'hola': 1}
        run, _ = self.execute(self.rt)
        self.assertIn('formato de chat', run['error'])

    def test_lease_is_renewed_while_the_model_thinks(self):
        beats = []
        def slow():
            time.sleep(0.7)
            return 'ok'
        self.assertEqual(ai._wait_for(slow, lambda: beats.append(1)), 'ok')
        self.assertGreaterEqual(len(beats), 3)


class JsonWatch(Base):
    def setUp(self):
        super().setUp()
        self.rt = self.make({'type': 'json_watch', 'url': self.serve() + '/precio', 'path': 'items.0.precio',
                             'op': 'lt', 'value': 1000, 'emit_alert': 'precio.bajo', 'emit_ok': 'precio.normal'})

    def see(self, price):
        self.reply = {'items': [{'precio': price}]}
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        return [name for name, _ in self.emitted(trace)]

    def test_only_transitions_emit(self):
        self.assertEqual([self.see(p) for p in (1500, 900, 800, 1200, 1300)],
                         [[], ['precio.bajo'], [], ['precio.normal'], []])

    def test_first_observation_in_alert_emits(self):
        self.assertEqual(self.see(500), ['precio.bajo'])

    def test_missing_field_fails(self):
        self.reply = {'items': []}
        run, _ = self.execute(self.rt)
        self.assertIn('no tiene el campo', run['error'])

    def test_non_numeric_field_fails(self):
        self.reply = {'items': [{'precio': 'barato'}]}
        run, _ = self.execute(self.rt)
        self.assertIn('no es un número', run['error'])

    def test_api_error_fails(self):
        self.status = 500
        run, _ = self.execute(self.rt)
        self.assertIn('500', run['error'])


class FileWatch(Base):
    def setUp(self):
        super().setUp()
        self.rt = self.make({'type': 'file_watch', 'source': 'docs', 'emit': 'docs.cambiaron'})
        self.docs = self.rt.data / 'docs'
        self.docs.mkdir()
        (self.docs / 'a.txt').write_text('uno')
        (self.docs / 'b.txt').write_text('dos')

    def test_baseline_is_silent(self):
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.result(trace), {'files': 2, 'baseline': True})
        self.assertEqual(self.emitted(trace), [])

    def test_no_changes_is_silent(self):
        self.execute(self.rt)
        _, trace = self.execute(self.rt)
        self.assertEqual(self.emitted(trace), [])

    def test_detects_added_modified_removed(self):
        self.execute(self.rt)
        (self.docs / 'a.txt').write_text('cambiado')
        (self.docs / 'b.txt').unlink()
        (self.docs / 'c.txt').write_text('tres')
        _, trace = self.execute(self.rt)
        payload = self.emitted(trace)[0][1]
        self.assertEqual((payload['added_files'], payload['modified_files'], payload['removed_files']),
                         (['c.txt'], ['a.txt'], ['b.txt']))

    def test_missing_folder_fails(self):
        for p in self.docs.iterdir():
            p.unlink()
        self.docs.rmdir()
        run, _ = self.execute(self.rt)
        self.assertIn('No existe la carpeta', run['error'])


class Report(Base):
    def report(self, query, **extra):
        rt = self.make({'type': 'sqlite_report', 'name': 'ventas', 'source': 'v.sqlite', 'query': query, **extra})
        with closing(sqlite3.connect(rt.data / 'v.sqlite')) as db, db:
            db.execute('CREATE TABLE v(producto TEXT, total INTEGER)')
            db.executemany('INSERT INTO v VALUES(?,?)', [('café', 30), ('té|verde', 10), ('pan', 20)])
        run, trace = self.execute(rt)
        return rt, run, trace

    def test_markdown_table(self):
        rt, run, trace = self.report('SELECT producto, total FROM v ORDER BY total', title='Ventas')
        self.assertEqual(run['status'], 'succeeded', run['error'])
        text = (rt.artifacts / self.result(trace)['artifact']).read_text(encoding='utf-8')
        self.assertIn('# Ventas', text)
        self.assertIn('| té\\|verde | 10 |', text)
        self.assertIn('Filas: 3', text)

    def test_row_limit(self):
        _, _, trace = self.report('SELECT * FROM v', max_rows=2)
        self.assertEqual((self.result(trace)['rows'], self.result(trace)['truncated']), (2, True))

    def test_writes_are_denied(self):
        for query in ('DELETE FROM v', 'DROP TABLE v', "ATTACH 'otra.db' AS x", 'UPDATE v SET total=0'):
            with self.subTest(query=query):
                rt, run, _ = self.report(query)
                self.assertEqual(run['status'], 'failed')
                self.assertIn('Consulta rechazada', run['error'])
                with closing(sqlite3.connect(rt.data / 'v.sqlite')) as db:
                    self.assertEqual(db.execute('SELECT sum(total) FROM v').fetchone()[0], 60)
                (rt.data / 'v.sqlite').unlink()

    def test_missing_database_is_not_created(self):
        rt = self.make({'type': 'sqlite_report', 'name': 'n', 'source': 'no.sqlite', 'query': 'SELECT 1'})
        run, _ = self.execute(rt)
        self.assertIn('No existe la base', run['error'])
        self.assertFalse((rt.data / 'no.sqlite').exists())


class Notify(Base):
    def setUp(self):
        super().setUp()
        self.action = {'type': 'notify', 'name': 'aviso', 'url_env': 'UBF_WEBHOOK_URL',
                       'message': '[{label}] {asunto} {falta}'}
        self.payload = {'label': 'urgente', 'asunto': 'caído'}
        os.environ['UBF_WEBHOOK_URL'] = self.serve() + '/hook/token-secreto'

    def test_dry_run_is_the_default(self):
        rt = self.make(self.action)
        run, trace = self.execute(rt, self.payload)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.requests, [])
        saved = json.loads((rt.artifacts / self.result(trace)['artifact']).read_text(encoding='utf-8'))
        self.assertEqual(saved, {'text': '[urgente] caído {falta}'})

    def test_sends_when_enabled(self):
        rt = self.make({**self.action, 'dry_run': False, 'field': 'content'})
        run, _ = self.execute(rt, self.payload)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.requests[0]['body'], {'content': '[urgente] caído {falta}'})

    def test_failure_does_not_leak_the_url(self):
        self.status = 403
        rt = self.make({**self.action, 'dry_run': False})
        run, trace = self.execute(rt, self.payload)
        self.assertEqual(run['status'], 'failed')
        self.assertNotIn('token-secreto', json.dumps(trace))

    def test_missing_variable_fails(self):
        del os.environ['UBF_WEBHOOK_URL']
        rt = self.make({**self.action, 'dry_run': False})
        run, _ = self.execute(rt, self.payload)
        self.assertIn('UBF_WEBHOOK_URL', run['error'])


class LinkedIn(Base):
    def setUp(self):
        super().setUp()
        url = patch.object(social, 'LINKEDIN_URL', self.serve() + '/rest/posts')
        url.start()
        self.addCleanup(url.stop)
        os.environ['UBF_LINKEDIN_TOKEN'] = 'token-de-prueba'
        self.action = {'type': 'linkedin_post', 'name': 'post', 'source': 'post.txt', 'token_env': 'UBF_LINKEDIN_TOKEN',
                       'author': 'urn:li:person:abc123', 'api_version': '202611', 'dry_run': False}
        self.status = 201
        self.rt = self.make(self.action)
        self.post = self.rt.data / 'post.txt'
        self.post.write_text('Publiqué la v0.4 (con IA local)', encoding='utf-8')

    def test_dry_run_is_the_default(self):
        action = dict(self.action)
        del action['dry_run']
        rt = self.make(action)
        run, trace = self.execute(rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertTrue(self.result(trace)['dry_run'])
        self.assertEqual(self.requests, [])

    def test_publishes_with_the_documented_request(self):
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        request = self.requests[0]
        self.assertEqual(request['headers']['linkedin-version'], '202611')
        self.assertEqual(request['headers']['x-restli-protocol-version'], '2.0.0')
        self.assertEqual(request['body']['commentary'], 'Publiqué la v0.4 \\(con IA local\\)')
        self.assertNotIn('token-de-prueba', json.dumps(trace))

    def test_same_text_is_never_published_twice(self):
        self.execute(self.rt)
        _, trace = self.execute(self.rt)
        self.assertIn('ya se publicó', self.result(trace)['skipped'])
        self.assertEqual(len(self.requests), 1)

    def test_daily_limit(self):
        self.execute(self.rt)
        self.post.write_text('Otro texto', encoding='utf-8')
        _, trace = self.execute(self.rt)
        self.assertIn('tope', self.result(trace)['skipped'])
        self.assertEqual(len(self.requests), 1)

    def test_rejected_post_can_be_retried(self):
        self.status = 401
        run, _ = self.execute(self.rt)
        self.assertEqual(run['status'], 'failed')
        self.status = 201
        run, _ = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])

    def test_uncertain_post_is_not_retried(self):
        self.status = 503
        self.execute(self.rt)
        self.status = 201
        run, _ = self.execute(self.rt)
        self.assertEqual(run['status'], 'failed')
        self.assertIn('sin confirmar', run['error'])
        self.assertEqual(len(self.requests), 1)


class Like(Base):
    def setUp(self):
        super().setUp()
        os.environ['UBF_MASTODON_TOKEN'] = 'token-de-prueba'
        self.action = {'type': 'mastodon_like', 'name': 'likes', 'instance': self.serve(), 'token_env': 'UBF_MASTODON_TOKEN',
                       'status_ids': ['101', '102', '103'], 'dry_run': False}

    def test_dry_run_makes_no_request(self):
        run, _ = self.execute(self.make({**self.action, 'dry_run': True}))
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.requests, [])

    def test_likes_only_the_listed_posts_once(self):
        rt = self.make(self.action)
        _, trace = self.execute(rt)
        self.assertEqual(self.result(trace)['liked'], 3)
        self.assertEqual([r['path'] for r in self.requests], [f'/api/v1/statuses/{i}/favourite' for i in (101, 102, 103)])
        _, trace = self.execute(rt)
        self.assertEqual(self.result(trace)['already'], 3)
        self.assertEqual(len(self.requests), 3)

    def test_daily_limit(self):
        _, trace = self.execute(self.make({**self.action, 'max_per_day': 2}))
        self.assertEqual((self.result(trace)['liked'], self.result(trace)['over_limit']), (2, 1))

    def test_error_resumes_where_it_stopped(self):
        rt = self.make(self.action)
        self.statuses = {'/api/v1/statuses/102/favourite': 500}
        run, _ = self.execute(rt)
        self.assertEqual(run['status'], 'failed')
        self.statuses = {}
        _, trace = self.execute(rt)
        self.assertEqual((self.result(trace)['liked'], self.result(trace)['already']), (2, 1))


class YouTube(Base):
    def setUp(self):
        super().setUp()
        base = self.serve()
        for name, path in (('YOUTUBE_URL', '/rate'), ('GOOGLE_TOKEN_URL', '/token')):
            p = patch.object(social, name, base + path)
            p.start()
            self.addCleanup(p.stop)
        os.environ.update(UBF_YT_ID='id', UBF_YT_SECRET='secreto-google', UBF_YT_REFRESH='refresco-google')
        self.action = {'type': 'youtube_like', 'name': 'yt', 'client_id_env': 'UBF_YT_ID', 'client_secret_env': 'UBF_YT_SECRET',
                       'refresh_token_env': 'UBF_YT_REFRESH', 'video_ids': ['aaaaaaaaaaa', 'bbbbbbbbbbb'], 'dry_run': False}
        self.calls = []

        class Response:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s, n): return b'{"access_token":"acceso-temporal"}'

        def fake(request, timeout=15):
            self.calls.append(request)
            return Response()
        p = patch.object(social, '_open', fake)
        p.start()
        self.addCleanup(p.stop)

    def test_dry_run_makes_no_request(self):
        run, _ = self.execute(self.make({**self.action, 'dry_run': True}))
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.calls, [])

    def test_refreshes_token_then_likes_once(self):
        rt = self.make(self.action)
        run, trace = self.execute(rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertIn(b'grant_type=refresh_token', self.calls[0].data)
        self.assertEqual([c.full_url.split('?')[1] for c in self.calls[1:]], ['id=aaaaaaaaaaa&rating=like', 'id=bbbbbbbbbbb&rating=like'])
        self.assertEqual(self.calls[1].get_header('Authorization'), 'Bearer acceso-temporal')
        for secret in ('secreto-google', 'refresco-google', 'acceso-temporal'):
            self.assertNotIn(secret, json.dumps(trace))
        _, trace = self.execute(rt)
        self.assertEqual(self.result(trace)['already'], 2)

    def test_daily_limit(self):
        _, trace = self.execute(self.make({**self.action, 'max_per_day': 1}))
        self.assertEqual((self.result(trace)['liked'], self.result(trace)['over_limit']), (1, 1))

    def test_only_manual_trigger_is_accepted(self):
        for trigger in ({'type': 'interval', 'seconds': 60}, {'type': 'cron', 'expr': '0 9 * * *'}, {'type': 'event', 'event': 'x'}):
            self.config.write_text(json.dumps([{'id': 'b', 'triggers': [{'type': 'manual'}, trigger], 'actions': [self.action]}]))
            with self.subTest(trigger=trigger), self.assertRaisesRegex(ValueError, 'manual'):
                load_bots(self.config)


class WhatsApp(Base):
    def setUp(self):
        super().setUp()
        p = patch.object(social, 'WHATSAPP_URL', self.serve())
        p.start()
        self.addCleanup(p.stop)
        os.environ.update(UBF_WA_TOKEN='token-de-meta', UBF_WA_TO='+56900000000')
        self.action = {'type': 'whatsapp_notify', 'name': 'wa', 'phone_number_id': '123456789', 'token_env': 'UBF_WA_TOKEN',
                       'to_env': 'UBF_WA_TO', 'template': 'pedido_atrasado', 'language': 'es', 'fields': ['pedido', 'dias'], 'dry_run': False}
        self.payload = {'pedido': 'A-77', 'dias': 5}

    def test_dry_run_makes_no_request_and_has_no_phone(self):
        rt = self.make({**self.action, 'dry_run': True})
        run, trace = self.execute(rt, self.payload)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        self.assertEqual(self.requests, [])
        self.assertNotIn('56900000000', (rt.artifacts / self.result(trace)['artifact']).read_text())

    def test_sends_the_documented_template_request(self):
        run, trace = self.execute(self.make(self.action), self.payload)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        request = self.requests[0]
        self.assertEqual(request['path'], '/v27.0/123456789/messages')
        self.assertEqual(request['body'], {'messaging_product': 'whatsapp', 'recipient_type': 'individual', 'to': '+56900000000',
            'type': 'template', 'template': {'name': 'pedido_atrasado', 'language': {'code': 'es'}, 'components': [
                {'type': 'body', 'parameters': [{'type': 'text', 'text': 'A-77'}, {'type': 'text', 'text': '5'}]}]}})
        for secret in ('token-de-meta', '56900000000'):
            self.assertNotIn(secret, json.dumps(trace))

    def test_daily_limit(self):
        rt = self.make({**self.action, 'max_per_day': 1})
        self.execute(rt, self.payload)
        _, trace = self.execute(rt, self.payload)
        self.assertIn('tope', self.result(trace)['skipped'])
        self.assertEqual(len(self.requests), 1)

    def test_uncertain_send_is_not_repeated(self):
        rt = self.make(self.action)
        self.status = 503
        eid = rt.manual('b', self.payload)
        rt.work()
        rid = rt.trace(eid)['runs'][0]['id']
        self.status = 200
        rt.requeue(rid)
        rt.work()
        run = rt.trace(eid)['runs'][0]
        self.assertEqual(run['status'], 'failed')
        self.assertIn('sin confirmar', run['error'])
        self.assertEqual(len(self.requests), 1)

    def test_missing_template_field_fails(self):
        run, _ = self.execute(self.make(self.action), {'pedido': 'A-77'})
        self.assertIn('dias', run['error'])
        self.assertEqual(self.requests, [])


class WebVisit(Base):
    def setUp(self):
        super().setUp()
        base = self.serve()
        self.reply = '<html><title>Mi  p&aacute;gina</title></html>'
        self.bodies = {'/robots.txt': 'User-agent: *\nDisallow: /privado\n'}
        self.rt = self.make({'type': 'web_visit', 'name': 'sitio', 'delay_seconds': 1,
                             'urls': [base + '/', base + '/privado', base + '/rota']})
        self.statuses = {'/rota': 404}

    def test_respects_robots_and_reports(self):
        run, trace = self.execute(self.rt)
        self.assertEqual(run['status'], 'succeeded', run['error'])
        result = self.result(trace)
        self.assertEqual((result['visited'], result['skipped']), (2, 1))
        self.assertEqual([r['path'] for r in self.requests], ['/robots.txt', '/', '/rota'])
        text = (self.rt.artifacts / result['artifact']).read_text(encoding='utf-8')
        self.assertIn('Mi página', text)
        self.assertIn('404', text)
        self.assertIn('robots.txt', text)

    def test_unreadable_robots_means_no_visit(self):
        self.statuses = {'/robots.txt': 503}
        _, trace = self.execute(self.rt)
        self.assertEqual(self.result(trace)['visited'], 0)


class Validation(Base):
    def test_rejects_unsafe_definitions(self):
        api = {'type': 'llm', 'name': 'n', 'provider': 'anthropic', 'task': 'summarize', 'source': 'a.txt'}
        local = {**api, 'provider': 'local', 'model': 'x'}
        watch = {'type': 'json_watch', 'url': 'https://example.com', 'path': 'a', 'op': 'lt', 'value': 1}
        notify = {'type': 'notify', 'name': 'n', 'message': 'hola', 'url_env': 'UBF_X'}
        like = {'type': 'mastodon_like', 'name': 'n', 'instance': 'https://example.social', 'token_env': 'UBF_T', 'status_ids': ['1']}
        post = {'type': 'linkedin_post', 'name': 'n', 'source': 'p.txt', 'token_env': 'UBF_T', 'author': 'urn:li:person:x', 'api_version': '202611'}
        cases = [
            {**api, 'api_key_env': 'AWS_SECRET_ACCESS_KEY'},
            {**api, 'base_url': 'https://otro.example'},
            {**api, 'source': '../../.ssh/id_rsa'},
            {**api, 'fields': ['a']},
            {**api, 'task': 'classify', 'labels': ['solo']},
            {**api, 'task': 'ejecutar'},
            {**local, 'base_url': 'http://example.com/v1'},
            {**local, 'model': None},
            {**watch, 'url': 'file:///etc/passwd'},
            {**watch, 'op': 'eval'},
            {**watch, 'value': 'texto'},
            {'type': 'file_watch', 'source': '/etc'},
            {'type': 'sqlite_report', 'name': 'n', 'source': '../otra.db', 'query': 'SELECT 1'},
            {**notify, 'url_env': 'HOME'},
            {**notify, 'dry_run': 'no'},
            {'type': 'web_visit', 'name': 'n', 'urls': ['https://example.com'], 'delay_seconds': 0},
            {'type': 'web_visit', 'name': 'n', 'urls': ['https://example.com'] * 2},
            {'type': 'web_visit', 'name': 'n', 'urls': ['file:///etc/passwd']},
            {**like, 'instance': 'http://example.com'},
            {**like, 'status_ids': ['../../accounts']},
            {**like, 'max_per_day': 5000},
            {**post, 'author': 'urn:li:organization:1'},
            {**post, 'token_env': 'GITHUB_TOKEN'},
            {**post, 'max_per_day': 100},
        ]
        for action in cases:
            self.config.write_text(json.dumps([{'id': 'b', 'triggers': [{'type': 'manual'}], 'actions': [action]}]))
            with self.subTest(action=action), self.assertRaises(ValueError):
                load_bots(self.config)


if __name__ == '__main__':
    unittest.main()
