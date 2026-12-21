import json
import tempfile
import unittest
from pathlib import Path
from julius.core import ContractError
from julius.consolidation import Memory, replay
from julius.experiment import Simulations
from julius.questions import Questions
from julius.modes import create
from julius.rehearsal import transfer, merge
from julius.curiosity import DOMAIN

A, B, C, D = DOMAIN[:4]


class Filter(unittest.TestCase):
    def test_conflict(self):
        with self.assertRaises(ContractError):
            merge([[(A, 0)], [(A, 1)]])
        self.assertEqual(transfer([(A, 1), (B, 1)], 'v', [(A, 0)], 'v', [C]), ([(A, 0)], 'contradiction'))

    def test_protected(self):
        rows, status = transfer([(A, 0), (B, 1), (C, 1)], 'v', [(D, 0)], 'v', [A], [B])
        self.assertEqual(rows, [(D, 0), [list(C), 1]])
        self.assertEqual(status, 'reused')

    def test_version(self):
        self.assertEqual(transfer([(A, 1)], 'v1', [], 'v2', [B]), ([], 'version_changed'))

    def test_incompatible(self):
        history = [(x, sum(x)%2) for x in DOMAIN[:-1]]
        self.assertEqual(transfer(history, 'v', [], 'v', DOMAIN[-1:]), ([], 'incompatible'))


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'store.db'
        create(self.path)
        self.m = Memory(self.path)
        self.spec = json.loads(Path(__file__).with_name('example25.json').read_bytes())
        self.study('old')

    def anchor(self):
        return self.m.status()['anchor']

    def mode(self, mode):
        self.m.switch(mode, self.anchor())

    def study(self, key, source='demo-v1'):
        db = Simulations(self.path)
        self.mode('exploratory')
        v = db.start(key, dict(self.spec, source=source), self.anchor())
        for y in (1, 0):
            v = db.answer(key, v['anchor'], source, y, self.anchor())

    def archive(self, keys=None):
        self.mode('consolidation')
        return self.m.archive('history', keys or ['old'], self.anchor())

    def start(self, a):
        self.mode('exploratory')
        return self.m.start('new', dict(source='demo-v1', known=[], targets=self.spec['targets'],
                                        memory='history', anchor=a), self.anchor())

    def test_dedupe(self):
        self.study('duplicate')
        r = self.archive(['old', 'duplicate'])
        self.assertEqual(r['observations'], 14)
        self.assertEqual(self.m.status()['spent']['consolidation'], 1)
        self.assertEqual(self.start(r['anchor'])['imported'], 14)

    def test_mixed(self):
        self.study('other', 'v2')
        with self.assertRaises(ContractError):
            self.archive(['old', 'other'])
        self.assertEqual(self.m.status()['spent']['consolidation'], 0)

    def test_pending(self):
        self.mode('exploratory')
        Simulations(self.path).start('pending', self.spec, self.anchor())
        self.mode('resting')
        with self.assertRaises(ContractError):
            self.archive(['pending'])

    def test_tamper(self):
        r = self.archive()
        with self.assertRaises(ContractError):
            self.start('invalid')
        v = self.start(r['anchor'])
        self.assertEqual(Memory(self.path).inspect('new'), v)
        with self.m.transaction(True) as ((db, _), _, _):
            db.execute("UPDATE questions SET anchor='changed' WHERE id='old'")
        with self.assertRaises(ContractError):
            self.m.inspect('new')
        with self.assertRaises(ContractError):
            self.m.answer('new', v['anchor'], v['source'], 0, self.anchor())

    def test_legacy(self):
        self.mode('exploratory')
        q = Questions(self.path)
        v = q.start('legacy', dict(self.spec, method='directed', limit=1), self.anchor())
        q.answer('legacy', v['anchor'], v['source'], 1, self.anchor())
        self.assertEqual(self.archive(['legacy'])['observations'], 13)

    def test_replay(self):
        with self.m.transaction() as (tx, _, _):
            d, _ = Questions._load(self.m, tx, 'old')
        self.assertEqual(len(replay(d)), 14)
        d['replies'][0][0] = d['targets'][0]
        with self.assertRaises(ContractError):
            replay(d)

    def test_receipt(self):
        a = self.archive()['anchor']
        v = self.start(a)
        with self.assertRaises(ContractError):
            self.m.answer('new', v['anchor'], 'changed', 1, self.anchor())
        self.assertEqual(v, self.m.inspect('new'))
        w = self.m.answer('new', v['anchor'], v['source'], 1, self.anchor())
        self.assertEqual(w, Memory(self.path).inspect('new'))
