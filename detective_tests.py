import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from detective_audit import scene, trial
from julius.core import ContractError
from julius.detective import Case, Investigation
from julius.modes import create


def example():
    return json.loads(Path('example-case.json').read_bytes())


class InvestigationTests(unittest.TestCase):
    def test_ambiguity_and_localization(self):
        c = Case(example())
        d = c.explain([])
        self.assertEqual(len(d['alternatives']),3)
        self.assertEqual(d['branches'], [2,1])
        self.assertEqual(d['question'],'alarm')
        a = c.explain([['alarm',1]])
        self.assertEqual(a['incompatible_sources'],['panel'])
        self.assertEqual(a['answers'],dict(power=1,jam=1))
        self.assertEqual(a['cautious'],dict(power=None,jam=None))
        self.assertNotEqual(a['answers'],c.explain([['alarm',0]])['answers'])

    def test_counterfactual(self):
        plan = json.loads(Path('example-investigation-plan.json').read_bytes())
        c = Case(example())
        self.assertEqual(c.robust(**plan)['minimal'],[{'jam':0}])
        plan['replies'] = []
        self.assertEqual(c.robust(**plan)['minimal'],[{'backup':1,'jam':0}])
        plan['controls'] = ['power','jam']
        self.assertEqual(c.robust(**plan)['minimal'],[])

    def test_unreachable_evidence(self):
        c = Case(example())
        bad = [['motor',0],['flow',1]]
        a = c.explain(bad)
        self.assertEqual(a['status'],'impossible_measurements')
        self.assertFalse(a['alternatives'])
        with self.assertRaises(ContractError):
            c.robust(bad, {'flow':1}, [], ['jam'])

    def test_minimal_conflict(self):
        spec = example()
        spec['faults'] = 0
        spec['reports'].append(dict(source='other',node='motor',value=1))
        d = Case(spec).explain([])
        self.assertEqual(d['status'],'inconsistent')
        self.assertEqual(set(d['conflict_core']),{'panel','other'})
        self.assertTrue(all(x is None for x in d['answers'].values()))

    def test_unsupported_measurements(self):
        c = Case(example())
        for replies in [[['jam',1]], [['alarm',True]], [['motor',0],['motor',1]]]:
            with self.assertRaises(ContractError):
                c.explain(replies)

    def test_refuse_leakage_and_malformed_inputs(self):
        for field,value in [('budget',True),('roots',list('abcdefghi')),('allowed',['jam']),
                            ('targets',['unknown']),('faults',4),('truth',{'jam':1})]:
            with self.assertRaises(ContractError):
                Case(dict(example(),**{field:value}))

    def test_source_copy_invariance(self):
        for seed in range(45000,45003):
            a = trial(seed,'one_bad')
            b = trial(seed,'copies')
            self.assertEqual(a['scores'],b['scores'])
            self.assertEqual(a['scores']['planned']['wrong'],0)

    def test_branches_and_independent_oracle(self):
        for name in ('clean','two_bad','bad_probe'):
            for seed in range(45000,45003):
                r = trial(seed,name)
                self.assertEqual(r['scores']['cautious']['wrong'],0)

    def test_grouped_sources(self):
        spec = example()
        spec['reports'].append(dict(source='panel',node='motor',value=1))
        c = Case(spec)
        self.assertEqual(c.explain([])['incompatible_sources'],['panel'])
        self.assertTrue(c.explain([])['alternatives'])

    def test_exhaustion(self):
        self.assertEqual(Case(dict(example(),budget=0)).explain([])['status'],'budget')
        self.assertEqual(Case(dict(example(),allowed=[])).explain([])['status'],'indistinguishable')


class Durable(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'case.db'
        create(self.path,1)
        self.db = Investigation(self.path)
        self.control = self.db.switch('exploratory',self.db.status()['anchor'])['anchor']

    def test_last_reservation_and_reopen(self):
        d = self.db.step('lab',self.control,spec=example())
        self.assertEqual(Investigation(self.path).inspect('lab'),d)
        for node,receipt in [('alarm','stale'),('flow',d['receipt'])]:
            with self.assertRaises(ContractError):
                self.db.step('lab',self.db.status()['anchor'],receipt=receipt,node=node,value=0)
        end = self.db.step('lab',self.db.status()['anchor'],receipt=d['receipt'],node='alarm',value=0)
        self.assertIsNone(end['question'])
        self.assertEqual(self.db.status()['spent']['exploratory'],1)
        self.assertEqual(self.db.status()['mode'],'resting')

    def test_tamper(self):
        self.db.step('lab',self.control,spec=example())
        db = sqlite3.connect(self.path)
        with db:
            db.execute("UPDATE investigations SET anchor='changed'")
        db.close()
        with self.assertRaises(ContractError):
            self.db.inspect('lab')

    def test_cli(self):
        def call(*args):
            return json.loads(subprocess.check_output([sys.executable,'-B','-m','julius','detective',*args]))
        a = call('start',self.path,'lab','example-case.json')
        b = call('answer',self.path,'lab',a['receipt'],a['question'],'1')
        self.assertEqual(call('show',self.path,'lab'),b)
        self.assertEqual(call('demo')['conclusion']['answers'],b['answers'])
        self.assertEqual(call('plan','example-case.json','example-investigation-plan.json')['worlds'],1)
