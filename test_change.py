import unittest
from itertools import product
from julius.core import ContractError
from julius.change import run,plans,PATTERNS,library
from julius.reference import compare,select
from score11 import optima,episode,CHANNELS


def row(q,v):
    return tuple(q)+(None,)*(12-len(q))+(v,)*8


class ChangeTests(unittest.TestCase):
    def setUp(self):
        self.rows=(row([0,0,0],0),row([1,0,1],1),row([1,1,1],0))
        self.trees=plans(self.rows)

    def test_inventory(self):
        self.assertEqual(set(CHANNELS),set(PATTERNS))
        self.assertEqual(len(library(self.rows)),24)

    def test_four_readings(self):
        for key,t in self.trees.items():
            calls=[]
            out=run(self.rows,key,t,lambda i:calls.append(i) or 0)
            self.assertLessEqual(len(calls),4)
            self.assertEqual(len(out['trace']),len(calls))

    def test_exact_cost(self):
        for method,cost in zip(('active','fixed'),optima(self.rows)):
            actual=0
            for r,p in library(self.rows):
                _,counts=episode(self.rows,method,self.trees[method],list(r),p,'primary')
                actual+=counts['loss']
            self.assertEqual(actual,cost)

    def test_repetition(self):
        for p in PATTERNS:
            replies=iter(p)
            out=run(self.rows,'repeat',self.trees['repeat'],lambda i:next(replies))
            self.assertEqual(out['changed'],int(len(set(p))==2))
            self.assertEqual(out['alarm'],next((i+1 for i,x in enumerate(p) if x!=p[0]),None))

    def test_stable_unidentified(self):
        rows=(row([0],0),row([1],1))
        out=run(rows,'active',plans(rows)['active'],lambda i:0)
        self.assertEqual(out['changed'],0)
        self.assertIsNone(out['final_inverted'])
        self.assertEqual(out['answer'],[None]*8)

    def test_empty(self):
        rows=(row([],0),row([],1))
        out=run(rows,'active',plans(rows)['active'],self.fail)
        self.assertIsNone(out['changed'])
        self.assertIsNone(select(rows))

    def test_metadata(self):
        with self.assertRaises(ContractError):library(((False,)*20,))
        with self.assertRaises(ContractError):library(tuple())
        with self.assertRaises(ContractError):run(self.rows,'active',[6,None,None],self.fail)
        with self.assertRaises(ContractError):run(self.rows,'active',self.trees['active'],lambda i:True)
        with self.assertRaises(ContractError):run(self.rows,'active',None,self.fail)

    def test_impossible_sequence(self):
        it=iter([0,1,0,1])
        out=run(self.rows,'repeat',self.trees['repeat'],lambda i:next(it))
        self.assertEqual(out['remaining'],0)
        self.assertEqual(out['answer'],[None]*8)

    def test_world_source_collision(self):
        a,_=episode(self.rows,'active',self.trees['active'],list(self.rows[0]),(0,0,1,1),'primary')
        b,_=episode(self.rows,'active',self.trees['active'],list(self.rows[0]),(0,0,0,0),'world')
        self.assertEqual(a,b)

    def test_disagreement(self):
        out,c=episode(self.rows,'active',self.trees['active'],list(self.rows[0]),(0,0,1,1),'independent')
        self.assertTrue(out['quarantine'])
        self.assertEqual(c['readings'],6)
        self.assertEqual(c['held'],8)

    def test_reference(self):
        for a,b,w in product(range(2),repeat=3):
            result=compare(self.rows,0,1,lambda t,q:(1^a^(t*b),a^(t*b)^(t*w)))
            self.assertEqual((result['source'],result['world']),(b,w))
            self.assertEqual(result['answer'],[w]*8)

    def test_reference_scope(self):
        with self.assertRaises(ContractError):compare(self.rows,6,0,self.fail)
        with self.assertRaises(ContractError):compare(self.rows,1,0,lambda t,q:(0,2))
        with self.assertRaises(ContractError):compare(self.rows,1,False,self.fail)
