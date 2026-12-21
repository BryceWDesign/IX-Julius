import json
import shutil
import tempfile
import unittest
from pathlib import Path
from random import Random
from julius.core import ContractError
from julius.curiosity import DOMAIN
from julius.experiment import Simulations
from julius.nos import AcceleratedMemory, plan, original
from julius.consolidation import Memory
from study27 import setup, ROOT


class Partitions(unittest.TestCase):
    def test_sizes(self):
        rng = Random(27)
        for n in (0, 1, 3, 6, 9, 15, 23, 31, 50, 62):
            points = rng.sample(DOMAIN, 64)
            rows = [(x, x[1]^x[3]) for x in points[:n]]
            for k in (1, min(16, 64-n)):
                targets = points[n:n+k]
                self.assertEqual(original(rows, targets), plan(rows, targets))

    def test_no_pool(self):
        self.assertEqual(original([], DOMAIN), plan([], DOMAIN))

    def test_contract(self):
        for args in (([], []), ([], DOMAIN, [], True), ([], DOMAIN, [], 2, 0),
                     ([(DOMAIN[0], 1)], DOMAIN)):
            with self.assertRaises(ContractError):
                plan(*args)


class Cache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'store.db'
        setup(self.path)
        self.db = AcceleratedMemory(self.path, 1)

    def test_mutation(self):
        v = self.db.inspect('new')
        v['decision']['answers'].clear()
        self.assertEqual(self.db.inspect('second'), Memory(self.path).inspect('second'))
        self.assertEqual(self.db.stats(), dict(hits=1, misses=1, maxsize=1, currsize=1))
        self.db.clear()
        self.assertEqual(self.db.stats()['currsize'], 0)

    def test_eviction(self):
        q = Simulations(self.path)
        spec = json.loads((ROOT/'example25.json').read_bytes())
        v = q.start('short', dict(spec, limit=1), q.status()['anchor'])
        q.answer('short', v['anchor'], v['source'], 0, q.status()['anchor'])
        m = self.db
        m.inspect('new')
        m.switch('consolidation', m.status()['anchor'])
        m.archive('other', ['short'], m.status()['anchor'])
        m.inspect('new')
        self.assertEqual(m.stats(), dict(hits=0, misses=3, maxsize=1, currsize=1))

    def test_disabled(self):
        db = AcceleratedMemory(self.path, 0)
        self.assertEqual(db.inspect('new'), db.inspect('new'))
        self.assertEqual(db.stats()['misses'], 2)
        self.assertEqual(db.stats()['currsize'], 0)
        for bad in (True, -1, 129):
            with self.assertRaises(ContractError):
                AcceleratedMemory(self.path, bad)

    def test_warm_tamper(self):
        self.db.inspect('new')
        with self.db.transaction(True) as ((db, _), _, _):
            db.execute("UPDATE questions SET anchor='stale' WHERE id='old'")
        with self.assertRaises(ContractError):
            self.db.inspect('new')

    def test_missing(self):
        self.db.inspect('new')
        with self.db.transaction(True) as ((db, _), _, _):
            db.execute("DELETE FROM questions WHERE id='old'")
        with self.assertRaises(ContractError):
            self.db.inspect('second')

    def test_memory_drift(self):
        self.db.inspect('new')
        with self.db.transaction(True) as ((db, _), _, _):
            db.execute("UPDATE memories SET body=?", (b'{}',))
        with self.assertRaises(ContractError):
            self.db.inspect('new')

    def test_stale(self):
        v = self.db.inspect('new')
        self.db.answer('new', v['anchor'], v['source'], 0, self.db.status()['anchor'])
        with self.assertRaises(ContractError):
            self.db.answer('new', v['anchor'], v['source'], 0, self.db.status()['anchor'])

    def test_same_receipts(self):
        path = self.path.with_name('base.db')
        shutil.copyfile(self.path, path)
        base = Memory(path)
        for y in (1, 0):
            v = self.db.inspect('new')
            self.assertEqual(v, base.inspect('new'))
            if v['decision']['question'] is None:
                break
            args = ('new', v['anchor'], v['source'], y, self.db.status()['anchor'])
            self.assertEqual(base.answer(*args), self.db.answer(*args))
        self.assertEqual(base.status(), self.db.status())
