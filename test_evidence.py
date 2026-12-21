import unittest
from julius.evidence import Review,resolve,normalize_reports
from julius.similarity import nearby
from julius.core import ContractError
from worlds9 import panel

X=(0,)*6

def row(i,y=0,roots=None,flips=()):
    return dict(id=str(i),origins=roots or [str(i)],past=[int(j in flips) for j in range(24)],value=y)


class Evidence(unittest.TestCase):
    def test_duplicates_invariant(self):
        rows=[row(1),row(2,flips=[1]),row(3,1,flips=[2])]
        self.assertEqual(resolve(rows,'history'),resolve(rows[::-1]+[rows[2]]*20,'history'))

    def test_equivocation(self):
        with self.assertRaises(ContractError):resolve([row(1),row(1,1)],'history')

    def test_transitive(self):
        r=resolve([row(1,roots=['a']),row(2,roots=['b']),row(3,roots=['a','b'])],'declared')
        self.assertEqual(r['groups'],[['1','2','3']])
        self.assertIsNone(r['value'])

    def test_split(self):
        r=resolve([row(1),row(2,1),row(3,flips=[3])],'history')
        self.assertEqual(r['votes'],[None,0])
        self.assertIsNone(r['value'])

    def test_two_versus_two(self):
        self.assertIsNone(resolve([row(i,i%2) for i in range(4)],'declared')['value'])

    def test_copies(self):
        for w in ['hidden_copies','declared_copies']:
            r=panel(91000,'shell',w,0)
            self.assertEqual(resolve(r,'majority')['value'],1)
            self.assertEqual(resolve(r,'history')['value'],0)

    def test_similarity_cost(self):
        r=[row(1),row(2,flips=[1]),row(3,flips=[1,2,3])]
        self.assertEqual(resolve(r,'history')['value'],0)
        self.assertIsNone(nearby(r)['value'])

    def test_receipt_scope(self):
        r=Review('ctx',X,[row(1),row(2)],'declared')
        for ctx,x,k in [('ctx2',X,r.key),('ctx',(1,)*6,r.key),('ctx',X,'other'),('ctx',(False,)*6,r.key)]:
            with self.assertRaises(ContractError):r.release(ctx,x,k)

    def test_revoke_and_detach(self):
        rows=[row(1),row(2)]
        r=Review('ctx',X,rows,'declared')
        rows[0]['value']=1
        self.assertEqual(r.release('ctx',X,r.key),0)
        r.withdraw('1')
        self.assertIsNone(r.release('ctx',X,r.key))
        with self.assertRaises(ContractError):r.withdraw('ghost')

    def test_submitted_truth_rejected(self):
        for change in [dict(seed=1),dict(truth=0),dict(past=[0]*23),dict(value=True),dict(origins=[])]:
            with self.assertRaises(ContractError):normalize_reports([dict(row(1),**change)])

    def test_limits(self):
        for reports in [[],[row(1)]*65]:
            with self.assertRaises(ContractError):normalize_reports(reports)

    def test_inverted_consensus(self):
        r=panel(91003,'chain','common_inversion',1)
        self.assertEqual(resolve(r,'history')['value'],0)

class Bridge(unittest.TestCase):
    def test_source_to_joint_withdrawal(self):
        from julius.panel_memory import PanelMemory
        from julius.memory import Memory
        ctx=('a','v1','bits')
        m=Memory(*ctx)
        obs=m.record('observation','host',(1,)*6,1)
        p=PanelMemory(ctx,m.dump(),m.head,X,[row(1),row(2)],'declared')
        self.assertEqual(p.memory.observation(p.node),(X,0))
        x=(0,1,0,1,0,1)
        ids=[p.memory.record('prediction',owner,x,1,[p.node,obs]) for owner in ('zero','vincent')]
        joint=p.memory.record('prediction','julius',x,1,ids)
        p.withdraw('1')
        self.assertFalse(any(p.memory.active(k) for k in ids+[joint,p.node]))
        self.assertTrue(p.memory.active(obs))
        self.assertIsNone(m.recall(X))

    def test_declined_has_no_root(self):
        from julius.panel_memory import PanelMemory
        from julius.memory import Memory
        ctx=('a','v1','bits')
        m=Memory(*ctx)
        p=PanelMemory(ctx,m.dump(),m.head,X,[row(1),row(2)],'history')
        self.assertIsNone(p.node)
        self.assertEqual(p.memory.head,m.head)
