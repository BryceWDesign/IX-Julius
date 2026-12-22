"""Tests for the separate paired-feature learner."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from discovery_audit import stream
from julius.factors import Discovery, PairHead, graph_fit, learn
from run_discover import snapshot, restore, run


class Paired(unittest.TestCase):
    def setUp(self):
        self.cases = list(stream(738119))
        self.mem = Discovery('abc',32)

    def test_symbolic_ambiguity(self):
        self.assertIsNone(graph_fit([(0,13,1),(0,13,-1)]))
        h = PairHead(self.mem.net,{})
        h.graphs = {(0,1):graph_fit([(6,19,1),(7,20,-1)])}
        self.assertEqual(h.symbolic([0]*6),1)
        self.assertIsNone(h.symbolic([0,1,0,0,0,0]))
        self.assertIsNone(h.symbolic([6]*6))

    def test_cycle(self):
        edges = [(0,13,1),(1,13,-1),(1,14,1),(0,14,1)]
        self.assertIsNone(graph_fit(edges))
        self.assertIsNone(learn(edges,0))

    def test_fit_and_replay(self):
        for req,truth,pair in self.cases:
            self.mem.observe(req['train'])
        self.assertFalse(self.mem.rules)
        state = snapshot(self.mem)
        clone = restore('abc',32,json.loads(json.dumps(state)))
        values,head = clone.proposals(req['targets'])
        self.assertEqual(list(head.fitted),[pair])
        self.assertEqual(values['neural'],truth)
        self.assertEqual(values,self.mem.proposals(req['targets'])[0])
        self.assertEqual(clone.net.steps,150)
        with self.assertRaises(ValueError):
            restore('wrong',32,state)
        state['data']['size']=33
        with self.assertRaises(ValueError):
            restore('abc',33,state)

    def test_disjoint(self):
        observed = set()
        protected = set()
        for req,_,(i,j) in self.cases:
            observed.update((x[i],x[j]) for x,y in req['train'])
            protected.update((x[i],x[j]) for x in req['targets'])
        self.assertEqual(len(observed),50)
        self.assertEqual(len(protected),40)
        self.assertFalse(observed & protected)

    def test_invalid(self):
        req = self.cases[0][0]
        self.mem.observe(req['train'])
        state = snapshot(self.mem)
        req['train'][0][1]^=1
        with self.assertRaises(ValueError):
            self.mem.observe(req['train'])
        self.assertEqual(snapshot(self.mem),state)
        other = self.cases[1][0]
        other['targets'][0]=req['train'][0][0]
        with self.assertRaisesRegex(ValueError,'leakage'):
            run(other,'abc',32,state)

    def test_audit_and_conflict(self):
        for req,_,_ in self.cases[:4]:
            self.mem.observe(req['train'])
        req,truth,_ = self.cases[-1]
        state = snapshot(self.mem)
        empty = dict(status='none',combined=None,direct=None,julius=None)
        stub = dict(probes=[0,1],decisions=[dict(empty,status='conflict')]+[empty]*7)
        with patch('run_discover.infer',return_value=stub):
            good,_=run(req,'abc',32,state)
            self.assertEqual([d['experimental'] for d in good['decisions']],[None]+truth[1:])
            req['pool'][0][1]^=1
            bad,rejected=run(req,'abc',32,state)
            self.assertTrue(bad['blocked'])
            self.assertIsNone(rejected)
            self.assertTrue(all(d['experimental'] is None for d in bad['decisions']))

    def test_live(self):
        a,state=run(self.cases[0][0],'a',32)
        self.assertEqual(a['rows'],10)
        self.assertEqual([d['experimental'] for d in a['decisions']],
                         [d['combined'] for d in a['baseline']['decisions']])
        self.assertEqual(state['data']['source'],'a')
