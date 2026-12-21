import unittest
from julius.referee import arbitrate
from worlds17 import synthetic,arc
import blind17,dense17


class Referee(unittest.TestCase):
    def setUp(self):
        self.z=[0]*24
        self.v=[1]*24
        self.p=[0]*8

    def test_zero_wins(self):
        d=arbitrate(self.z,self.v,self.p)
        self.assertEqual(d['resolve'],[0]*16)
        self.assertEqual(d['combined'],[None]*16)

    def test_vincent_wins(self):
        self.assertEqual(arbitrate(self.v,self.z,self.p)['resolve'],[0]*16)

    def test_both_qualified(self):
        self.v[:8]=self.p
        self.assertEqual(arbitrate(self.z,self.v,self.p)['screened'],[None]*16)

    def test_both_rejected(self):
        self.p[0]=1
        d=arbitrate(self.z,self.v,self.p)
        self.assertEqual(d['resolve'],[None]*16)

    def test_singleton(self):
        self.z[:7]=[None]*7
        d=arbitrate(self.z,[None]*24,self.p)
        self.assertEqual(d['resolve'],[0]*16)
        self.assertEqual(d['screened'],[None]*16)
        self.z[6]=0
        self.assertEqual(arbitrate(self.z,self.v,self.p)['screened'],[0]*16)

    def test_invalid(self):
        for x in (False,2,0.0):
            with self.assertRaises(ValueError):arbitrate([x]+self.z[1:],self.v,self.p)
        with self.assertRaises(ValueError):arbitrate(self.z,self.v,self.p+[1])

    def test_agreement(self):
        d=arbitrate(self.z,self.z,[1]*8)
        self.assertEqual(d['combined'],[0]*16)
        self.assertEqual(d['screened'],[None]*16)

    def test_alias(self):
        _,cases,_=synthetic(171000,'alias')
        a,b=cases
        self.assertEqual(a[0]['target'],b[0]['target'])
        self.assertEqual(a[1]+a[2],[1-y for y in b[1]+b[2]])

    def test_grid_inventory(self):
        jobs=list(arc())
        self.assertEqual(len({k for k,*_ in jobs}),51)
        for _,t,p,y,_ in jobs:
            self.assertEqual(len(set(t['target']+[x for x,_ in t['train']+t['audit']])),48)
            self.assertEqual((len(p),len(y)),(8,16))

    def test_nested(self):
        for s in blind17.SEEDS:
            a,seen,p,y=blind17.make(s)
            b,more,q,z=dense17.make(s)
            self.assertEqual((p,y,a['audit'],a['target']),(q,z,b['audit'],b['target']))
            self.assertTrue(set(seen)<set(more))
            self.assertEqual(len(set(more+b['target'][8:])),64)

    def test_coverage(self):
        t,seen,_,_=dense17.make(172000)
        x=t['target'][8]
        self.assertTrue(blind17.covered(x,seen,3))
        self.assertFalse(blind17.covered(x,seen,4))
