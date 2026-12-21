import unittest
import json
from julius.memory import Memory
from julius.core import ContractError,canonical
from julius.shared import combine,ingest

A,B,C,D=[tuple(map(int,format(i,'06b'))) for i in range(4)]
CTX=('problem','revision','bits')


class SharedEvidence(unittest.TestCase):
    def setUp(self):
        self.m=Memory(*CTX)
        self.a=self.m.record('observation','sensor',A,0)
        self.b=self.m.record('observation','sensor',B,1)

    def predict(self,owner,x,y,*parents):
        return self.m.record('prediction',owner,x,y,parents)

    def test_shared_origin(self):
        before=self.m.head
        self.assertEqual(self.m.record('observation','sensor',list(A),0),self.a)
        self.assertEqual(before,self.m.head)
        z=self.predict('zero',C,0,self.a)
        v=self.predict('vincent',C,0,self.a,self.a)
        f=self.predict('julius',C,0,z,v)
        self.assertEqual(self.m.roots(f),{self.a})
        self.assertEqual(self.m.recall(C,predictions=True)['sources'],['sensor'])
        self.assertIsNone(self.m.recall(C))
        with self.assertRaises(ContractError):self.m.observation(f)

    def test_disagree_then_refute(self):
        z=self.predict('zero',C,1,self.a)
        v=self.predict('vincent',C,0,self.b)
        d=self.predict('julius',D,0,z,v)
        self.assertIsNone(self.m.recall(C,predictions=True))
        self.m.record('observation','other',C,0)
        self.assertEqual(self.m.reason(z),'refuted')
        self.assertTrue(self.m.active(v))
        self.assertEqual(self.m.reason(d),'dependency')
        self.assertEqual(self.m.recall(C)['value'],0)

    def test_conflict_quarantine(self):
        z=self.predict('zero',C,1,self.a)
        other=self.m.record('observation','new',A,1)
        for k in (self.a,other,z):self.assertFalse(self.m.active(k))
        self.assertIsNone(self.m.recall(A))
        with self.assertRaises(ContractError):self.m.record('observation','third',A,0)
        self.assertTrue(self.m.active(self.b))

    def test_revoke_one_of_two(self):
        other=self.m.record('observation','second',A,0)
        self.assertEqual(len(self.m.recall(A)['sources']),2)
        self.m.withdraw(self.a,'bad calibration')
        self.assertEqual(self.m.recall(A)['roots'],[other])
        with self.assertRaises(ContractError):self.m.record('observation','sensor',A,0)

    def test_tamper_truncate_reorder(self):
        context,events=json.loads(self.m.dump())
        for e in [events[::-1],events[:1],events+[events[1]]]:
            with self.assertRaises(ContractError):Memory.restore(canonical([context,e]),CTX,self.m.head)
        events[0][4]=1
        with self.assertRaises(ContractError):Memory.restore(canonical([context,events]),CTX,self.m.head)

    def test_cross_scope(self):
        for ctx in [('other','revision','bits'),('problem','next','bits')]:
            with self.assertRaises(ContractError):Memory.restore(self.m.dump(),ctx,self.m.head)
            with self.assertRaises(ContractError):Memory(*ctx).record('prediction','zero',B,0,[self.a])

    def test_unsupported_claims(self):
        for deps in [[],['ghost'],[self.a,'ghost']]:
            with self.assertRaises(ContractError):self.predict('zero',C,0,*deps)
        with self.assertRaises(ContractError):self.predict('zero',A,1,self.b)
        with self.assertRaises(ContractError):self.m.record('observation','sensor',C,0,[self.a])

    def test_immutable_grid(self):
        g=Memory('grid','v1','grids')
        x=[[1,2]]
        k=g.record('observation','camera',x,x)
        x[0][0]=4
        self.assertEqual(g.observation(k)[1],((1,2),))

    def test_numeric(self):
        m=Memory('sequence','v1','numbers')
        m.record('observation','sensor',[-1,6],-42)
        self.assertEqual(m.recall((-1,6))['value'],-42)
        with self.assertRaises(ContractError):m.record('observation','sensor',[0,1],True)

    def test_full_atomic(self):
        self.m.LIMIT=2
        h=self.m.head
        with self.assertRaises(ContractError):self.m.withdraw(self.a,'late')
        self.assertTrue(self.m.active(self.a))
        self.assertEqual(self.m.head,h)

    def test_illegal_probe(self):
        with self.assertRaises(ContractError):ingest(self.m,CTX,[],[(D,0)],[C])

    def test_unanimity(self):
        target=[tuple(map(int,format(i,'06b'))) for i in range(2,10)]
        r=dict(zero=[1]*8,vincent=[1,0,None,1]*2)
        m=Memory(*CTX)
        keys=[m.record('observation','host',x,y) for x,y in [(A,0),(B,1)]]
        result,_=combine(m,keys,target,r)
        self.assertEqual(result,[1,None,None,1]*2)
