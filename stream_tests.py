"""Cross-request retention, source changes, admission and rollback."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from julius.continual import Memory, candidates, consensus, refine
from run_continual import restore, run, snapshot
from stream_audit import stream


class Streams(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(json.dumps([r for r,y in stream(120,'contrast')]))

    def test_interval(self):
        one=[('linear',(1,0,0,0,0,0),None,None)]
        x=lambda k:(k,0,0,0,0,0)
        rules=list(refine(one,[(x(-1),0),(x(2),1)]))
        self.assertEqual([consensus(rules,x(k)) for k in (-2,-1,0,1,2,3)],
                         [0,0,None,None,1,1])
        self.assertFalse(list(refine(rules,[(x(3),0)])))
        self.assertEqual(len(list(candidates())),2184)

    def test_continued_matches_replay(self):
        mem=Memory('A',32)
        sizes=[]
        for req in self.rows:
            mem.observe(req['train'])
            sizes.append(len(mem.rules))
            clone=restore(json.loads(json.dumps(snapshot(mem))),'A',32)
            self.assertEqual(mem.rules,clone.rules)
            self.assertEqual(mem.predict(req['targets']),clone.predict(req['targets']))
            self.assertEqual(mem.net.features(req['targets'][0]),clone.net.features(req['targets'][0]))
        self.assertEqual(sizes,sorted(sizes,reverse=True))
        self.assertLess(sizes[-1],sizes[0])
        self.assertEqual(mem.net.steps,180)
        self.assertEqual(len(mem.seen),60)
        self.assertEqual(mem.rules,list(refine(candidates(),list(mem.seen.items()))))
        for x,y in mem.seen.items():
            self.assertEqual(consensus(mem.rules,x),y)

    def test_drift_and_rollback(self):
        mem=Memory('A',12)
        for req in self.rows[:4]:
            mem.observe(req['train'])
        state=snapshot(mem)
        mem.observe(self.rows[0]['train'])
        self.assertEqual(snapshot(mem),state)
        for req in (self.rows[0],self.rows[4]):
            changed=deepcopy(req['train'])
            for row in changed:
                row[1]^=1
            with self.assertRaises(ValueError):
                mem.observe(changed)
            self.assertEqual(snapshot(mem),state)
        with self.assertRaises(ValueError):
            restore(state,'B',12)
        with self.assertRaises(ValueError):
            restore(state,'A',13)
        state['data']['source']='B'
        with self.assertRaises(ValueError):
            restore(state,'B',12)

    def test_budget(self):
        mem=Memory('A',12)
        for i in range(9):
            rows=[([j%3,i-4,j//3,0,0,0],int(j%3>0)) for j in range(10)]
            if i<8:
                mem.observe(rows)
            else:
                with self.assertRaises(ValueError):
                    mem.observe(rows)
        self.assertEqual(len(mem.seen),80)

    def test_cross_role_leakage(self):
        mem=Memory('A',16)
        mem.observe(self.rows[0]['train'])
        prior=snapshot(mem)
        for key in ('audit','pool','targets'):
            req=deepcopy(self.rows[1])
            req[key][0]=self.rows[0]['train'][0][0] if key=='targets' else self.rows[0]['train'][0]
            with self.assertRaisesRegex(ValueError,'leakage'):
                run(req,'A',16,prior)

    def test_admission(self):
        mem=Memory('A',32)
        for req in self.rows[:-1]:
            mem.observe(req['train'])
        state=snapshot(mem)
        req=deepcopy(self.rows[-1])
        stub=dict(probes=[0,1],decisions=[dict(status='conflict',combined=None,
                  direct=None,julius=None)]*8)
        with patch('run_continual.infer',return_value=stub):
            a,ok=run(req,'A',32,state)
            self.assertIsNotNone(ok)
            self.assertTrue(all(d['experimental'] is None for d in a['decisions']))
            req['audit'][0][1]^=1
            b,bad=run(req,'A',32,state)
            self.assertTrue(b['contradiction'])
            self.assertIsNone(bad)
            self.assertFalse(b['audit_pass'])

    def test_live(self):
        a,state=run(self.rows[0],'source',32)
        b,_=run(self.rows[1],'source',32,state)
        self.assertEqual((a['retained'],b['retained'],b['added']),(0,10,10))
        self.assertEqual(len(b['baseline']['decisions']),8)
