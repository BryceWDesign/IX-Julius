import unittest
from fractions import Fraction
from copy import deepcopy
from julius.core import ContractError
from julius.growth import Capability,mapping
from julius.reconstruct import DOMAIN,transform
from julius.sequence import roughness,simple
from study14 import learn,apply
from worlds14 import suite
from score14 import width,inverses


class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source,cls.tasks,_=suite(143101)
        cls.record=learn(cls.source)['chain']

    def test_pair_bijection(self):
        a,b=Capability(self.record).program()
        outputs=mapping((a,b))
        self.assertEqual(set(outputs),set(DOMAIN))
        self.assertEqual(tuple(transform(transform(x,b),a) for x in outputs),DOMAIN)

    def test_disable_and_restore(self):
        c=Capability(self.record)
        old=c.program()
        c.remove()
        self.assertEqual(c.ablate(),((),old[1]))
        with self.assertRaises(ContractError):c.compile()
        with self.assertRaises(ContractError):c.program()
        with self.assertRaises(ContractError):c.restore(dict(self.record['parent'],ties=999))
        with self.assertRaises(ContractError):c.program()
        c.restore(self.record['parent'])
        self.assertEqual(old,c.program())

    def test_binding(self):
        bad=deepcopy(self.record)
        bad['parent']['receipt']='altered'
        with self.assertRaises(ContractError):Capability(bad)

    def test_compilation(self):
        c=Capability(self.record)
        before,last=apply(self.tasks[0],c.program())
        flat,_=apply(self.tasks[0],c.compile(),True)
        for k in ['train','audit']:
            self.assertEqual([(transform(x,last),y) for x,y in before[k]],flat[k])
        self.assertEqual([transform(x,last) for x in before['target']],flat['target'])

    def test_all_input_width(self):
        self.assertEqual(width([sum(x)%2 for x in DOMAIN],range(64)),6)
        self.assertEqual(width([0]*64,range(64)),0)
        self.assertEqual(min(width([x[0]^(x[1]&x[2]) for x in DOMAIN],a) for a in inverses()),1)

    def test_roughness(self):
        self.assertEqual(roughness([(x,x[3]) for x in DOMAIN]),Fraction(1,6))
        self.assertEqual(roughness([(x,sum(x)%2) for x in DOMAIN]),1)
        with self.assertRaises(ContractError):roughness([(DOMAIN[0],False)])

    def test_guard(self):
        self.assertTrue(simple([(x,x[0]^x[5]) for x in DOMAIN]))
        self.assertFalse(simple([(x,sum(x)%2) for x in DOMAIN]))

    def test_no_audit_selection(self):
        altered=deepcopy(self.source)
        for group in altered:
            for t in group:t['audit']=[(x,1-y) for x,y in t['audit']]
        self.assertEqual(learn(altered)['chain'],self.record)

    def test_source_order_invariance_within_block(self):
        self.assertEqual(learn([block[::-1] for block in self.source])['chain']['child']['code'],
                         self.record['child']['code'])

    def test_grouping_budget(self):
        from julius.grouping import discover
        data=[t['train'] for group in self.source for t in group]
        result=discover(data)
        self.assertEqual(result['partitions'],44685)
        self.assertEqual(len(set(result['group'])),3)
        with self.assertRaises(ContractError):discover(data[:5])
