import unittest,json
from unittest.mock import patch
from copy import deepcopy
from julius.compat import build,resume,receipt
from julius.core import canonical,ContractError
from fresh20 import batch
from compare import read
from study21 import CTX,ROOT


class Boundary(unittest.TestCase):
    def setUp(self):
        name,self.r,_=next(batch())
        self.d=read(ROOT/'fresh20.gz')[name]
        self.p=build(self.r,self.d,*CTX,1)
        self.a=receipt(self.p)

    def restore(self,p=None):
        return resume(self.p if p is None else p,self.a,self.r,*CTX,1)

    def test_predictions_are_conditional(self):
        values,g=self.restore()
        self.assertTrue(any(v is not None for v in values['julius']))
        for x in self.r['targets']:self.assertIsNone(g.recall(x))

    def test_wrong_engine(self):
        self.d['engines']['zero']='changed'
        with self.assertRaises(ContractError):build(self.r,self.d,*CTX,1)

    def test_code_change(self):
        with patch('julius.compat.implementation',return_value='different'):
            with self.assertRaises(ContractError):self.restore()

    def test_cross_generation(self):
        with self.assertRaises(ContractError):resume(self.p,self.a,self.r,*CTX,2)

    def test_bool_generation(self):
        with self.assertRaises(ContractError):build(self.r,self.d,*CTX,True)

    def test_missing_decision(self):
        self.d['decisions'].pop()
        with self.assertRaises(ContractError):build(self.r,self.d,*CTX,1)

    def test_inconsistent_answer(self):
        self.d['decisions'][0]['julius']=42
        with self.assertRaises(ContractError):build(self.r,self.d,*CTX,1)

    def test_reordered_probes(self):
        self.d['probes'].reverse()
        with self.assertRaises(ContractError):build(self.r,self.d,*CTX,1)

    def test_receipt_from_other_packet(self):
        q=build(self.r,self.d,*CTX,1,[0])
        with self.assertRaises(ContractError):self.restore(q)

    def test_replayed_graph(self):
        broken=json.loads(self.p)
        broken['events'][1].pop()
        p=canonical(broken)
        with self.assertRaises(ContractError):resume(p,receipt(p),self.r,*CTX,1)

    def test_withdraw_dependency(self):
        for i in (0,len(self.r['train']),len(self.r['train'])+len(self.r['audit'])):
            q=build(self.r,self.d,*CTX,2,[i])
            values,g=resume(q,receipt(q),self.r,*CTX,2)
            self.assertTrue(all(v is None for row in values.values() for v in row))
            self.assertTrue(all(g.recall(x,predictions=True) is None for x in self.r['targets']))

    def test_truncated(self):
        with self.assertRaises(ValueError):self.restore(self.p[:-5])

    def test_extra_state(self):
        malformed=dict(json.loads(self.p),phase='running')
        q=canonical(malformed)
        with self.assertRaises(ContractError):resume(q,receipt(q),self.r,*CTX,1)

    def test_unused_pool(self):
        r=deepcopy(self.r)
        for i,pair in enumerate(r['pool']):
            if i not in self.d['probes']:pair[1]=None
        self.assertEqual(self.p,build(r,self.d,*CTX,1))

    def test_injected_targets(self):
        self.r['answers']=[]
        with self.assertRaises(ContractError):self.restore()

    def test_reused_target(self):
        self.r['targets'][0]=self.r['audit'][0][0]
        with self.assertRaises(ContractError):self.restore()
