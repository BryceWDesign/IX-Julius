"""Contention and hard exits around durable update boundaries."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
import os
import subprocess
import sys
import tempfile
import unittest
from julius.core import ContractError
from julius.adaptive_nos import AdaptiveMemory
from julius.nos import AcceleratedMemory
from julius.consolidation import Memory
from study28 import setup

CONTROLLERS = (Memory, AcceleratedMemory, AdaptiveMemory)


def crash(path, point):
    db = AdaptiveMemory(path)
    v = db.inspect('q0')
    if point == 'answer':
        with patch('julius.nos.save', lambda *_: os._exit(81)):
            db.answer('q0', v['anchor'], v['source'], 1, db.status()['anchor'])
    elif point == 'archive':
        with patch('julius.consolidation.save', lambda *_: os._exit(81)):
            db.archive('copy', ['world0'], db.status()['anchor'])
    elif point == 'committed':
        db.answer('q0', v['anchor'], v['source'], 1, db.status()['anchor'])
        os._exit(82)
    raise AssertionError(point)


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'stress.sqlite'
        setup(self.path, 1)
        self.db = AdaptiveMemory(self.path)

    def enter(self, mode):
        return self.db.switch(mode, self.db.status()['anchor'])

    def kill(self, point, code=81):
        p = subprocess.run([sys.executable, '-B', Path(__file__).resolve(), self.path, point], timeout=60)
        self.assertEqual(p.returncode, code)
        self.db = AdaptiveMemory(self.path)

    def test_archive_rollback(self):
        before = self.enter('consolidation')
        self.kill('archive')
        self.assertEqual(self.db.status(), before)
        self.db.archive('copy', ['world0'], before['anchor'])

    def test_answer_rollback(self):
        before = self.enter('exploratory')
        v = self.db.inspect('q0')
        self.kill('answer')
        self.assertEqual(self.db.status(), before)
        self.assertEqual(self.db.inspect('q0'), v)
        self.db.answer('q0', v['anchor'], v['source'], 1, before['anchor'])

    def test_commit_survives(self):
        before = self.enter('exploratory')
        v = self.db.inspect('q0')
        self.kill('committed', 82)
        w = self.db.inspect('q0')
        self.assertNotEqual(w['anchor'], v['anchor'])
        with self.assertRaises(ContractError):
            self.db.answer('q0', v['anchor'], v['source'], 1, before['anchor'])
        self.assertEqual(self.db.inspect('q0'), w)

    def race(self, action):
        gate = Barrier(12, timeout=30)
        def attempt(i):
            db = CONTROLLERS[i%3](self.path)
            gate.wait()
            try:
                return action(db)
            except ContractError:
                return None
        with ThreadPoolExecutor(12) as pool:
            winners = [v for v in pool.map(attempt, range(12)) if v is not None]
        self.assertEqual(len(winners), 1)
        return winners[0]

    def test_concurrent_answer(self):
        before = self.enter('exploratory')
        v = self.db.inspect('q0')
        winner = self.race(lambda db: db.answer('q0', v['anchor'], v['source'], 1, before['anchor']))
        self.assertEqual(self.db.inspect('q0'), winner)
        with self.db.transaction() as (tx, _, _):
            self.assertEqual(len(self.db._load(tx,'q0')[0]['replies']), 1)

    def test_concurrent_archive(self):
        before = self.enter('consolidation')
        winner = self.race(lambda db: db.archive('duplicate', ['world0'], before['anchor']))
        self.assertEqual(self.db.status()['spent']['consolidation'], before['spent']['consolidation']+1)
        with self.db.transaction() as (tx, _, _):
            self.db._read(tx, 'duplicate', winner['anchor'])


if __name__ == '__main__':
    crash(*sys.argv[1:])
