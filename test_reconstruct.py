from copy import deepcopy
import unittest
from julius.core import ContractError
from julius.reconstruct import DOMAIN,transform,catalog,learn,search,Representation,training_scores
from julius.reuse import choose
from score13 import votes
from worlds13 import suite


class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.tasks,self.offers,_,_=suite(133123)
        self.support=[t['train'] for t in self.tasks]

    def test_full_catalog(self):
        maps=set()
        for code in catalog():
            values=tuple(transform(x,code) for x in DOMAIN)
            self.assertEqual(set(values),set(DOMAIN))
            self.assertEqual(tuple(transform(y,code) for y in values),DOMAIN)
            maps.add(values)
        self.assertEqual(len(maps),331)

    def test_bad_edits(self):
        for c in [(0,0,2,8),(0,1,2,3),(9,1,2,8),(0,1,True,8)]:
            with self.assertRaises(ContractError):transform(DOMAIN[0],c)

    def test_no_failures(self):
        rep=learn(self.support,[True,False,False])
        self.assertFalse(rep['enabled'])
        self.assertEqual(rep['selected'],0)

    def test_no_improvement(self):
        simple=[(x,x[0]^x[1]) for x in DOMAIN]
        self.assertEqual(learn([simple]*3,[True]*3)['selected'],0)

    def test_restore(self):
        record=learn(self.support,[True]*3)
        view=Representation(record)
        code=view.code()
        self.assertTrue(code)
        view.remove()
        self.assertEqual(view.code(),())
        with self.assertRaises(ContractError):view.restore(dict(record,provenance='other'))
        self.assertEqual(view.code(),())
        view.restore(record)
        self.assertEqual(view.code(),code)

    def test_order(self):
        self.assertEqual(search(self.support),search([t[::-1] for t in self.support[::-1]]))

    def test_unseen_points(self):
        hidden=set(self.offers[0]['target'])
        for t in self.tasks+self.offers:
            self.assertFalse(hidden.intersection(x for x,y in t['train']+t['audit']))

    def test_duplicate_rejected(self):
        with self.assertRaises(ContractError):training_scores(((DOMAIN[1],0),(DOMAIN[1],1)))

    def test_select_raw(self):
        record=learn(self.support,[True]*3)
        self.assertEqual(choose([(x,x[1]) for x in DOMAIN],record),('raw',()))

    def test_reader_conflict(self):
        record=dict(zero=[0]*16,vincent=[1,None]*8,audit=True,admitted=True)
        self.assertEqual(votes(record)['combined'],[None,0]*8)
        self.assertEqual(votes(record)['agreement'],[None]*16)
        record['audit']=False
        with self.assertRaises(ContractError):votes(record)

    def test_known_parity(self):
        train=tuple((x,x[0]^x[1]^x[2]) for x in DOMAIN)
        self.assertEqual(training_scores(train)[0],32)
        self.assertEqual(min(training_scores(train)),0)
