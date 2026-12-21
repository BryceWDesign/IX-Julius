import unittest
from julius.challenger import Proposal,alternatives,consensus
from worlds19 import make,LAWS
from fresh19 import check
from random import Random


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        t,self.rows,self.outer,self.inner,self.test,self.law=make(191000)
        self.pool=self.outer+self.inner
        Random(57).shuffle(self.pool)
        self.read=lambda x:self.law(x,'whole')
        self.q=Proposal(self.rows,self.pool,self.test,self.read)

    def test_consensus(self):
        x=self.inner[0]
        self.assertIsNone(consensus([],x))
        self.assertIsNone(consensus([set(),{x}],x))
        self.assertEqual(consensus([{x}],x),1)

    def test_no_labels_in_choice(self):
        self.assertTrue(all(self.law(x,k)==y for x,y in self.rows for k in LAWS))

    def test_regions(self):
        self.assertTrue(set(self.inner+self.test)<=self.q.region)
        for m in alternatives(frozenset(x for x,y in self.rows)):
            self.assertTrue(m.isdisjoint(x for x,y in self.rows))

    def test_target_overlap(self):
        with self.assertRaises(ValueError):Proposal(self.rows,self.pool+self.test,self.test,self.read)

    def test_unknown_method(self):
        with self.assertRaises(ValueError):self.q.evaluate('truth',self.read)

    def test_invalid_check(self):
        with self.assertRaises(ValueError):self.q.evaluate('challenge',lambda x:False)

    def test_order(self):
        r=self.q.evaluate('challenge',self.read)
        self.q.evaluate('rival',self.read)
        self.assertEqual(self.q.evaluate('challenge',self.read),r)

    def test_veto(self):
        def contradict(x):
            return 1^self.q.base(x)^(self.q.checks[x] or 0)
        trace=self.q.evaluate('challenge',contradict)
        for row in trace:
            self.assertTrue(row['veto'])
            self.assertEqual(row['pred'],[None]*8)

    def test_blocked(self):
        q=Proposal(self.rows,self.outer,self.test,self.read)
        for row in q.evaluate('challenge',self.read):self.assertEqual(row['pred'],[None]*8)

    def test_fresh_budget(self):
        p,h=check(self.q,self.read)
        for last in h[2:]:
            probes=[r[0] for r in self.q.history]+[x for x,y in h[:2]+[last]]
            self.assertEqual(len(set(probes)),6)
            self.assertTrue(set(probes)<=set(self.pool))
        self.assertIn(p['confirm'],[p['five'],[None]*8])

    def test_native_split_equivalence(self):
        from julius.investigate import Inquiry
        q=Inquiry(self.rows,self.pool,self.test,'split')
        for _ in range(4):
            x=q.choose()
            q.observe(x,self.read(x))
        self.assertEqual(q.predict(),self.q.evaluate('continue',self.read)[0]['pred'])
