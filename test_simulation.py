import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from julius.core import ContractError, canonical
from julius.experiment import Simulations, Questions
from julius.modes import create
from julius.simulation import plan, select, DOMAIN
from study24 import world


class Search(unittest.TestCase):
    def test_enumerate_trees(self):
        # Enumerate distinct functions via explicit triples and truth tables.
        from itertools import combinations
        rows, targets, _ = world(251003, 'majority')
        pool = [x for x in DOMAIN if x not in targets and x not in dict(rows)]
        pool, blocked = pool[:6], pool[6:]
        models = set()
        for i, j, k in combinations(range(6), 3):
            def val(x):
                return table[4*x[i]+2*x[j]+x[k]]
            for table in product(range(2), repeat=8):
                if all(val(x) == y for x, y in rows):
                    models.add(tuple(map(val, DOMAIN)))
        def predict(m, x):
            return m[DOMAIN.index(x)]
        def loss(group):
            return 4*len(group)*sum(len({predict(m, x) for m in group}) > 1 for x in targets)
        def groups(group, x):
            return [[m for m in group if predict(m, x) == y] for y in (0, 1)]
        def branch(group, q):
            if q is None:
                return loss(group)
            return len(group)+sum(map(loss, groups(group, q)))
        for fixed in (True, False):
            optimum = loss(models)
            for first in pool:
                a, b = groups(models, first)
                for x, y in product(pool+[None], repeat=2):
                    if not fixed or x == y:
                        optimum = min(optimum, len(models)+branch(a, x)+branch(b, y))
            d = plan(rows, targets, blocked, fixed=fixed)
            self.assertEqual(len(models), d['models'])
            self.assertEqual(optimum, d['simulation']['projected4'])
            self.assertIn(d['question'], pool+[None])
            for h in d['simulation']['hypothetical']:
                self.assertIn(h['next'], pool+[None])

    def test_fork(self):
        rows, targets, _ = world(251003, 'majority')
        before = canonical(rows)
        d = plan(rows, targets)
        self.assertEqual(before, canonical(rows))
        self.assertEqual(d['answers'], select(rows, targets, method='none')['answers'])
        branches = d['simulation']['hypothetical']
        self.assertNotEqual(branches[0]['next'], branches[1]['next'])
        for h in branches:
            child = plan(rows+[(d['question'], h['reply'])], targets, depth=1)
            self.assertEqual((child['models'], child['question']), (h['models'], h['next']))

    def test_stops(self):
        self.assertEqual(plan([], DOMAIN)['reason'], 'no_net_gain')
        self.assertEqual(plan([], DOMAIN[:1], depth=0)['reason'], 'budget')
        rows = [(x, sum(x)%2) for x in DOMAIN[:-1]]
        self.assertEqual(plan(rows, DOMAIN[-1:])['reason'], 'inconsistent')
        self.assertEqual(plan([(x, 0) for x in DOMAIN[:-1]], DOMAIN[-1:])['reason'], 'resolved')

    def test_bounds(self):
        for depth in (True, -1, 3, 1.0):
            with self.assertRaises(ContractError):
                plan([], DOMAIN, depth=depth)
        with self.assertRaises(ContractError):
            plan([], DOMAIN, DOMAIN)


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'demo.db'
        create(self.path, allowance=2)
        self.db = Simulations(self.path)
        self.db.switch('exploratory', self.anchor())
        self.spec = json.loads(Path(__file__).with_name('example25.json').read_bytes())

    def anchor(self):
        return self.db.status()['anchor']

    def evidence(self):
        with self.db.transaction() as ((db, _), _, _):
            d = json.loads(db.execute('SELECT body FROM questions').fetchone()[0])
            self.assertEqual(d['known'], self.spec['known'])
            return d['replies']

    def test_restart(self):
        v = self.db.start('demo', self.spec, self.anchor())
        self.assertEqual(self.evidence(), [])
        self.assertEqual(self.db.status()['spent']['exploratory'], 1)
        self.assertEqual(Simulations(self.path).inspect('demo'), v)
        with self.assertRaises(ContractError):
            self.db.answer('demo', v['anchor'], 'wrong', 1, self.anchor())
        self.assertEqual(self.evidence(), [])
        w = self.db.answer('demo', v['anchor'], v['source'], 1, self.anchor())
        with self.assertRaises(ContractError):
            self.db.answer('demo', v['anchor'], v['source'], 0, self.anchor())
        self.assertEqual(self.evidence(), [[v['decision']['question'], 1]])
        z = self.db.answer('demo', w['anchor'], w['source'], 0, self.anchor())
        self.assertEqual(z['decision']['reason'], 'budget')
        self.assertEqual(self.db.status()['mode'], 'resting')
        self.assertEqual(self.evidence(), [[v['decision']['question'], 1], [w['decision']['question'], 0]])

    def test_shared_budget(self):
        self.db.start('a', dict(self.spec, limit=1), self.anchor())
        v = self.db.start('b', self.spec, self.anchor())
        self.assertEqual(v['decision']['simulation']['horizon'], 1)
        self.assertEqual(self.db.status()['spent']['exploratory'], 2)

    def test_reject_injection(self):
        for fields in (dict(tolerate=1), dict(replies=[]), dict(simulation={}), dict(method='split')):
            with self.assertRaises(ContractError):
                self.db.start('demo', dict(self.spec, **fields), self.anchor())
        self.assertEqual(self.db.status()['spent']['exploratory'], 0)

    def test_legacy(self):
        legacy = Questions(self.path)
        v = legacy.start('demo', dict(self.spec, method='directed'), self.anchor())
        with self.assertRaises(ContractError):
            self.db.answer('demo', v['anchor'], v['source'], 1, self.anchor())
        self.assertEqual(v, legacy.inspect('demo'))
