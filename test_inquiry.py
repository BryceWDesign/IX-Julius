import unittest
from random import Random
from julius.core import ContractError
from julius.inquiry import plan,execute,candidates,POLICIES
from julius.polarity import uncertain
from worlds7 import generate
from score10 import optima


def row(bits,value):
    return tuple(bits)+(None,)*(12-len(bits))+(value,)*8


class InquiryTests(unittest.TestCase):
    def setUp(self):
        # The answer to question zero determines which of two tests matters.
        self.rows=tuple(row(bits,0)[:12]+tuple(int(i%4==j) for i in range(8)) for j,bits in enumerate(
                        [(0,0,0),(0,1,0),(1,0,0),(1,0,1)]))

    def test_contingent(self):
        tree=plan(self.rows,'active')
        self.assertEqual(tree['index'],0)
        self.assertEqual([a['index'] for a in tree['children']],[1,2])
        self.assertLess(tree['cost'],plan(self.rows,'pair')['cost'])
        for r in self.rows:
            ans=execute(self.rows,tree,r.__getitem__)
            self.assertEqual(ans['answer'],r[12:])

    def test_zero_budget(self):
        for policy in POLICIES:
            ans=execute(self.rows,plan(self.rows,policy,0),self.fail,0)
            self.assertEqual(ans['trace'],[])
            self.assertEqual(ans['answer'],(None,)*8)

    def test_reduced_grant(self):
        calls=[]
        with self.assertRaises(ContractError):
            execute(self.rows,plan(self.rows,'active'),lambda i:calls.append(i) or 0,1)
        self.assertEqual(calls,[0])

    def test_ineligible(self):
        for i in (-1,3,12,True):
            with self.assertRaises(ContractError):execute(self.rows,{'index':i},self.fail)

    def test_repeat(self):
        tree={'index':0,'children':[{'index':0},None]}
        calls=[]
        with self.assertRaises(ContractError):execute(self.rows,tree,lambda i:calls.append(i) or 0)
        self.assertEqual(calls,[0])

    def test_contradiction(self):
        rows=(row([0],1),)
        ans=execute(rows,plan(rows,'first'),lambda i:1)
        self.assertEqual(ans['status'],'contradiction')
        self.assertEqual(ans['answer'],(None,)*8)

    def test_invalid_response(self):
        with self.assertRaises(ContractError):execute(self.rows,plan(self.rows,'active'),lambda i:True)

    def test_invalid_leaf(self):
        with self.assertRaises(ContractError):execute(self.rows,{'answer':[0]*8},self.fail)

    def test_blind(self):
        d,_,_=generate(123,'chain')
        rows=candidates(d['pool'],d['target'],[0]*20,'blind')
        tree=plan(rows,'active')
        for a,b in zip(rows[::2],rows[1::2]):
            self.assertEqual(a[:12],b[:12])
            self.assertNotEqual(a[12],b[12])
            self.assertIsNone(execute(rows,tree,a.__getitem__)['answer'][0])

    def test_constant_indistinguishable(self):
        rows=uncertain((row([0]*12,0),row([1]*12,1)))
        self.assertEqual(plan(rows,'active')['answer'],(None,)*8)

    def test_no_supported_pool(self):
        rows=(row([],1),row([],0))
        self.assertEqual(plan(rows,'active')['calls'],0)

    def test_duplicate_input(self):
        with self.assertRaises(ContractError):candidates([(0,)*6]*12,[(1,)*6]*8,[0]*20,'radius')

    def test_exhaustive_cost(self):
        rng=Random(101)
        for _ in range(16):
            rows=tuple(tuple(rng.randrange(2) for i in range(20)) for j in range(7))
            for method,best in zip(('active','pair'),optima(rows)):
                t=plan(rows,method)
                self.assertEqual((t['cost'],t['calls']),best)

    def test_inversion_preserves_targets(self):
        extended=uncertain(self.rows)
        for a,b in zip(self.rows,extended[len(self.rows):],strict=True):
            self.assertEqual(a[12:],b[12:])
            self.assertEqual(b[:12],tuple(None if v is None else 1-v for v in a[:12]))
