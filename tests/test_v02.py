import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from ubf.runtime import Runtime, load_bots

ROOT = Path(__file__).resolve().parents[1]


def bot(actions, triggers=None, **extra):
    return {'id': 'b', 'triggers': triggers or [{'type': 'manual'}], 'actions': actions, **extra}


LOG = [{'type': 'log', 'message': 'ok'}]
WAIT = [{'type': 'wait', 'seconds': 120}]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = 1767225600.0  # 2026-01-01 00:00 UTC
        self.config = Path(self.tmp.name) / 'bots.json'
        self.open = []

    def tearDown(self):
        for rt in self.open:
            rt.close()
        self.tmp.cleanup()

    def make(self, definition):
        self.config.write_text(json.dumps([definition]))
        rt = Runtime(self.tmp.name, self.config, lambda: self.now)
        rt.sleep = self.advance
        self.open.append(rt)
        return rt

    def advance(self, seconds):
        self.now += seconds

    def run_of(self, rt):
        return rt.status()['runs'][0]


class CronTrigger(Base):
    def cron(self, **extra):
        return self.make(bot(LOG, [{'type': 'cron', 'expr': '0 * * * *', **extra}]))

    def test_fires_when_due(self):
        rt = self.cron()
        self.assertEqual(rt.schedule(), 0)
        self.now += 3600
        self.assertEqual(rt.schedule(), 1)
        self.assertEqual(rt.schedule(), 0)

    def test_fire_once_coalesces(self):
        rt = self.cron()
        self.now += 5 * 3600 + 900
        self.assertEqual(rt.schedule(), 1)
        self.assertEqual(rt.schedule(), 0)

    def test_skip_misfire(self):
        rt = self.cron(misfire='skip')
        self.now += 3600 + 900
        self.assertEqual(rt.schedule(), 0)
        kinds = [r['kind'] for r in rt.rows('SELECT kind FROM audit')]
        self.assertIn('schedule.misfired', kinds)

    def test_next_fire_survives_restart(self):
        self.cron()
        self.now += 3600
        self.assertEqual(self.cron().schedule(), 1)

    def test_invalid_config(self):
        for t in ({'expr': 'nope'}, {'expr': '* * * * *', 'misfire': 'x'}):
            self.config.write_text(json.dumps([bot(LOG, [{'type': 'cron', **t}])]))
            with self.subTest(t=t), self.assertRaises(ValueError):
                load_bots(self.config)


class TimeoutAndCancel(Base):
    def test_timeout_fails_attempt(self):
        rt = self.make(bot(WAIT, timeout_seconds=5))
        rt.manual('b', {})
        rt.work()
        self.assertEqual(self.run_of(rt)['status'], 'failed')
        self.assertIn('Tiempo máximo', self.run_of(rt)['error'])

    def test_heartbeat_keeps_long_action_alive(self):
        rt = self.make(bot(WAIT))
        rt.manual('b', {})
        rt.work()
        self.assertEqual(self.run_of(rt)['status'], 'succeeded')
        self.assertEqual(self.run_of(rt)['attempts'], 1)

    def test_cancel_running_from_another_connection(self):
        rt = self.make(bot(WAIT + LOG))
        other = Runtime(self.tmp.name, self.config, lambda: self.now)
        self.open.append(other)
        rt.manual('b', {})
        rid = self.run_of(rt)['id']
        answers = []

        def sleep(seconds):
            self.advance(seconds)
            if not answers:
                answers.append(other.cancel(rid))

        rt.sleep = sleep
        rt.work()
        self.assertEqual(answers, ['cancel_requested'])
        self.assertEqual(self.run_of(rt)['status'], 'cancelled')
        self.assertEqual(rt.rows('SELECT * FROM steps'), [])

    def test_expired_lease_honours_cancel(self):
        rt = self.make(bot(LOG, retry={'max_attempts': 3}))
        rt.manual('b', {})
        rt.cancel(rt._claim()['id'])
        self.now += 61
        self.assertIsNone(rt._claim())
        self.assertEqual(self.run_of(rt)['status'], 'cancelled')


class BackoffAndDlq(Base):
    def test_backoff_cap_and_jitter(self):
        rt = self.make(bot(LOG))
        policy = {'delay_seconds': 2, 'backoff': 2, 'max_delay_seconds': 10}
        self.assertEqual([rt.retry_delay(policy, n) for n in range(1, 6)], [2, 4, 8, 10, 10])
        rt.random = lambda: 1.0
        self.assertAlmostEqual(rt.retry_delay({**policy, 'jitter': 0.25}, 2), 3)

    def test_defaults_match_v01(self):
        rt = self.make(bot(LOG))
        self.assertEqual([rt.retry_delay({}, n) for n in (1, 2, 3)], [5, 5, 5])

    def failed(self):
        rt = self.make(bot(LOG + WAIT, timeout_seconds=5))
        rt.manual('b', {})
        rt.work()
        return rt, rt.dead_letters()[0]['id']

    def test_requeue_keeps_checkpoints(self):
        rt, rid = self.failed()
        first = rt.rows('SELECT completed FROM steps WHERE idx=0')
        rt.requeue(rid)
        self.assertEqual(rt.dead_letters(), [])
        self.assertEqual(self.run_of(rt)['attempts'], 0)
        rt.work()
        self.assertEqual(rt.rows('SELECT completed FROM steps WHERE idx=0'), first)

    def test_discard(self):
        rt, rid = self.failed()
        rt.discard(rid)
        self.assertEqual(rt.dead_letters(), [])
        with self.assertRaises(ValueError):
            rt.requeue(rid)


class MigrationCrashConcurrency(Base):
    def test_opens_a_v01_database(self):
        db = sqlite3.connect(Path(self.tmp.name) / 'runtime.db')
        db.execute('CREATE TABLE runs(id TEXT PRIMARY KEY, bot_id TEXT NOT NULL, event_id TEXT NOT NULL, definition TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, available REAL NOT NULL, lease_until REAL, owner TEXT, error TEXT, created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(bot_id,event_id))')
        db.commit()
        db.close()
        rt = self.make(bot(LOG))
        rt.manual('b', {})
        self.assertEqual(rt.work(), 1)

    def test_recovers_after_process_dies(self):
        rt = self.make(bot(LOG, retry={'max_attempts': 2}))
        rt.manual('b', {})
        code = ('import os,sys\nfrom ubf.runtime import Runtime\n'
                'rt=Runtime(sys.argv[1],sys.argv[2],lambda:float(sys.argv[3]))\n'
                'assert rt._claim()\nos._exit(17)\n')
        child = subprocess.run([sys.executable, '-B', '-c', code, self.tmp.name, str(self.config), str(self.now)], cwd=ROOT)
        self.assertEqual(child.returncode, 17)
        self.assertEqual(self.run_of(rt)['status'], 'running')
        self.now += 61
        self.assertEqual(rt.work(), 1)
        self.assertEqual(self.run_of(rt)['status'], 'succeeded')
        self.assertEqual(self.run_of(rt)['attempts'], 2)

    def test_two_workers_never_share_a_run(self):
        rt = self.make(bot(LOG))
        for _ in range(60):
            rt.manual('b', {})
        counts, errors = [], []

        def worker():
            local = None
            try:
                local = Runtime(self.tmp.name, self.config, time.time)
                counts.append(local.work(1000))
            except Exception as exc:
                errors.append(exc)
            finally:
                if local:
                    local.close()

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(sum(counts), 60)
        self.assertEqual(rt.rows("SELECT COUNT(*) n FROM runs WHERE status='succeeded' AND attempts=1")[0]['n'], 60)


if __name__ == '__main__':
    unittest.main()
