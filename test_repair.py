from copy import deepcopy
from itertools import product
import unittest
from julius.core import ContractError
from julius.repair import Repair,correct
from julius.publication import release

X=list(product(range(2),repeat=6))


def model(v):
    return dict(scope='test',data=[[x,v] for x in X[:44]],tools=['a','b'],
                native=dict(zero=[v]*20,vincent=[v]*20,audit=True))


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.r=Repair('test',X[44:],model(0))
        self.h=self.r.head

    def test_correction(self):
        for a,b in product(range(2),repeat=2):
            self.assertEqual(correct(a,a^b,[b,1^b]),[0,1])
        with self.assertRaises(ContractError):correct(1,True,[1])

    def test_rollback_cascade(self):
        self.r.stage(model(1),[1]*4)
        trial=self.r.head
        self.assertEqual(self.r.read(trial),[1]*8)
        self.r.review([0]*4)
        self.assertEqual(self.r.read(self.r.head),[0]*8)
        self.assertEqual(self.r.events[-1][2],'rollback')
        self.assertEqual(self.r.events[-1][-1][1],60)
        for k in (trial,self.h):
            with self.assertRaises(ContractError):self.r.read(k)

    def test_recover_after_isolation(self):
        self.r.stage(model(1),[1]*4)
        self.r.review([0,1,0,1])
        self.assertEqual(self.r.read(self.r.head),[None]*8)
        self.r.recover(model(1),[1]*4)
        self.assertEqual(self.r.read(self.r.head),[1]*8)
        self.assertEqual(self.r._retired,{'original','trial'})

    def test_final_fail_closed(self):
        self.r.stage(model(1),[1]*4)
        self.r.review([1]*4)
        self.r.recover(model(1),[0]*4)
        self.assertEqual(self.r.read(self.r.head),[None]*8)
        self.assertEqual(self.r._retired,{'original','trial','fresh'})

    def test_detached_fit(self):
        candidate=model(1)
        self.r.stage(candidate,[1]*4)
        candidate['native']['zero'][12]=0
        self.assertEqual(self.r.read(self.r.head),[1]*8)

    def test_missing_agreement(self):
        candidate=model(1)
        candidate['native']['vincent'][3]=None
        self.r.stage(candidate,[1]*4)
        self.assertEqual(self.r.read(self.r.head),[None]*8)

    def test_reject_foreign(self):
        bad=model(1)
        bad['scope']='other'
        with self.assertRaises(ContractError):self.r.stage(bad,[1]*4)
        self.assertEqual(self.r.head,self.h)

    def test_overlap(self):
        bad=model(1)
        bad['data'][0][0]=X[-1]
        with self.assertRaises(ContractError):self.r.stage(bad,[1]*4)

    def test_phase(self):
        with self.assertRaises(ContractError):self.r.review([1]*4)
        with self.assertRaises(ContractError):self.r.recover(model(0),[0]*4)
        self.r.stage(model(1),[1]*4)
        with self.assertRaises(ContractError):self.r.stage(model(0),[0]*4)

    def test_invalid_check(self):
        for check in [[0]*3,[False]*4,[2]*4]:
            with self.assertRaises(ContractError):self.r.stage(model(1),check)
        self.assertEqual(self.r.head,self.h)

    def test_delay(self):
        self.r.stage(model(1),[1]*4)
        self.assertEqual(release(self.r,self.r.head,'delay_trial'),[None]*8)
        with self.assertRaises(ContractError):release(self.r,self.h,'delay_all')
        self.r.review([1]*4)
        self.assertEqual(release(self.r,self.r.head,'delay_trial'),[1]*8)

    def test_no_unneeded_change(self):
        self.r.stage(model(1),[0]*4)
        self.assertEqual(release(self.r,self.r.head,'delay_trial'),[0]*8)
        self.assertEqual(release(self.r,self.r.head,'delay_all'),[None]*8)
        self.assertEqual(self.r.events[-1][2],'retain')
