import unittest
from itertools import combinations
from julius.operation import Operation,discover,decide,DOMAIN
from julius.mixed import infer
from worlds16 import suite
from fresh16 import setup
from score16 import direct


class TestOperation(unittest.TestCase):
    def setUp(self):
        self.src,self.tasks,self.truth=suite(161000,'novel')
        self.spec=dict(cols=[1,4],bits=[0,1,1,0])

    def test_compile(self):
        self.assertEqual(Operation(self.spec).compile(),tuple(x[1]^x[4] for x in DOMAIN))

    def test_remove_restore(self):
        op=Operation(self.spec)
        op.remove()
        with self.assertRaises(ValueError):op.compile()
        with self.assertRaises(ValueError):op.restore(dict(self.spec,bits=[1]*4))
        with self.assertRaises(ValueError):op(DOMAIN[0])
        op.restore(self.spec)
        self.assertEqual(op(DOMAIN[-1]),0)

    def test_invalid_program(self):
        for cols,bits in [([True],[0,1]),([1],[False,1]),([1,1],[1]*4),([6],[1]*2),
                          ([0,1],[0]*3),([0,1,2,3,4],[0]*32)]:
            with self.assertRaises(ValueError):Operation(dict(cols=cols,bits=bits))

    def test_training_only(self):
        self.src[0]['target']=[]
        for fn in (discover,infer):
            with self.assertRaises(ValueError):fn(self.src)

    def test_audit_overlap(self):
        self.src[0]['audit'][0]=self.src[0]['train'][0]
        for fn in (discover,infer):
            with self.assertRaises(ValueError):fn(self.src)

    def test_missing_cells(self):
        for t in self.src:t['train']=t['train'][:1]
        self.assertIsNone(discover(self.src)[0])

    def test_hidden_truth(self):
        op,_=discover(self.src)
        self.assertEqual(list(Operation(op).compile()),self.truth()[0])
        self.assertEqual(discover(self.src),discover(self.src[::-1]))

    def test_source_damage(self):
        for k,status in [('unrelated','unsupported'),('corrupt','audit_failed')]:
            op,r=discover(suite(161000,k)[0])
            self.assertIsNone(op)
            self.assertEqual(r['status'],status)

    def test_skip(self):
        d=decide(suite(161000,'familiar')[0])
        self.assertIsNone(d['op'])
        self.assertEqual(d['search']['proposals'],0)

    def test_count_invariant(self):
        counts={sum((mask>>(2*x[a]+x[b]))&1 for x in DOMAIN)
                for a,b in combinations(range(6),2) for mask in range(16)}
        self.assertEqual(counts,{0,16,32,48,64})
        for y in self.truth()[1:3]:self.assertNotIn(sum(y),counts)

    def test_projection(self):
        t=dict(train=[(x,x[2]) for x in DOMAIN[:32]],audit=[(x,x[2]) for x in DOMAIN[32:]],target=DOMAIN)
        self.assertEqual(direct(t,None,2)['preds'],[x[2] for x in DOMAIN])
        t['audit'][0]=(DOMAIN[32],1)
        self.assertFalse(direct(t,None,2)['admitted'])

    def test_mixed_order(self):
        for s in range(162000,162010):
            src,_,truth=setup(s,'mixed')
            d=infer(src)
            self.assertEqual(d,infer(src[::-1]))
            if d['op']:
                self.assertEqual(list(Operation(d['op']).compile()),truth()[0])
                return
        self.fail('no mixed recovery')
