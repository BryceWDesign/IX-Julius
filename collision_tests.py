import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from analogy_audit import case
from causal_audit import check
from julius.collision import Monitor, Watch, intervene, replay
from julius.core import ContractError
from julius.modes import create


class Supervising(unittest.TestCase):
    def setUp(self):
        self.req, self.truth = case(43001, 'late_exception', 'numbers', 'grids')

    def test_prequential(self):
        stable, labels = case(43001, 'local', 'numbers', 'grids')
        self.assertEqual(stable, self.req)
        self.assertEqual(replay(stable, [])['upcoming'], replay(self.req, [])['upcoming'])
        a, b = (replay(self.req, ys)['trace'] for ys in (labels, self.truth))
        self.assertEqual(a[0]['answer'], b[0]['answer'])
        self.assertEqual(b[0]['event'], 'suspend')
        self.assertEqual(b[3]['event'], 'propose')
        self.assertEqual(b[7]['event'], 'promote')
        self.assertTrue(all(r['answer'] is None for r in b[1:8]))
        self.assertTrue(all(r['answer']==r['observed'] for r in b[8:]))

    def test_failed_challenge(self):
        ys = self.truth[:8]
        ys[-1] ^= 1
        r = replay(self.req, ys)
        self.assertEqual(r['trace'][-1]['event'], 'reject')
        self.assertIsNone(r['upcoming']['answer'])

    def test_rollback(self):
        r = replay(self.req, self.truth[:8]+[1-self.truth[8]])
        self.assertEqual(r['trace'][-1]['event'], 'rollback')
        self.assertIsNone(r['active'])

    def test_prefix_invariance(self):
        t = replay(self.req, self.truth)['trace']
        for n in [0,1,3,4,7,8,20]:
            prefix = replay(self.req, self.truth[:n])
            self.assertEqual(prefix['trace'], t[:n])
            self.assertEqual(prefix['upcoming']['answer'], t[n]['answer'])

    def test_bounds(self):
        for values in [[True], [2], self.truth+[1]]:
            with self.assertRaises(ContractError):
                replay(self.req, values)

    def test_no_mutation_on_invalid(self):
        m = Monitor(self.req)
        first = m.next()
        with self.assertRaises(ContractError):
            m.observe(False)
        self.assertEqual(m.next(), first)

    def test_durable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'watch.db'
            create(path, 23)
            db = Watch(path)
            control = db.switch('experimental', db.status()['anchor'])
            r = db.step('a', control['anchor'], request=self.req)
            stale = r['receipt']
            for y in self.truth:
                db = Watch(path)
                self.assertEqual(db.inspect('a'), r)
                r = db.step('a', db.status()['anchor'], receipt=r['receipt'], label=y)
                if len(r['trace']) == 1:
                    with self.assertRaises(ContractError):
                        db.step('a', db.status()['anchor'], receipt=stale, label=0)
            self.assertEqual(r['trace'], replay(self.req, self.truth)['trace'])
            self.assertEqual(db.status()['mode'], 'resting')
            con = sqlite3.connect(path)
            with con:
                con.execute("UPDATE watches SET anchor='wrong'")
            con.close()
            with self.assertRaises(ContractError):
                db.inspect('a')

    def test_cli(self):
        def call(*args):
            return json.loads(subprocess.check_output([sys.executable, '-B','-m','julius','collision',*args]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.db'
            create(path)
            db = Watch(path)
            db.switch('experimental', db.status()['anchor'])
            a = call('start', path, 'r', 'example-watch.json')
            b = call('observe', path, 'r', a['receipt'], str(self.truth[0]))
            self.assertEqual(call('show', path, 'r'), b)
            self.assertEqual(b['trace'][0]['event'], 'suspend')


class Causal(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(Path('example-causal.json').read_bytes())

    def test_side_effect(self):
        result = intervene(self.spec)
        self.assertEqual(result['minimal'], [{'backup':1}])
        self.assertTrue(any(t['goal_met'] and t['violations']==['heater'] for t in result['attempts']))

    def test_downstream_clamp(self):
        self.spec['allowed'] = ['power','heater']
        self.assertEqual(intervene(self.spec)['minimal'], [{'heater':0,'power':1}])

    def test_impossible_and_unnecessary(self):
        self.spec['allowed'] = ['power']
        self.assertEqual(intervene(self.spec)['minimal'], [])
        self.spec['goal']['pump'] = 0
        self.assertEqual(intervene(self.spec)['minimal'], [{}])

    def test_bad_models(self):
        for field, value in [('parents',['pump']),('parents',['unknown']),('table',[1,True])]:
            old = self.spec['equations'][0][field]
            self.spec['equations'][0][field] = value
            with self.assertRaises(ContractError):
                intervene(self.spec)
            self.spec['equations'][0][field] = old
        self.spec['allowed'] = ['pump']
        with self.assertRaises(ContractError):
            intervene(self.spec)

    def test_oracle(self):
        for seed in range(44500,44540):
            check(seed)
