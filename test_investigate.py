import unittest
from worlds18 import make,SEEDS,LAWS
from julius.investigate import Inquiry,masks,POINTS
from fresh18 import expanded


class Active(unittest.TestCase):
    def setUp(self):
        _,self.rows,self.outer,self.inner,self.test,self.label=make(SEEDS.start)

    def start(self):
        return Inquiry(self.rows,self.outer+self.inner,self.test,'split')

    def test_partition(self):
        for seed in SEEDS:
            _,rows,out,hidden,test,_=make(seed)
            self.assertEqual(set([x for x,y in rows]+out+hidden+test),POINTS)

    def test_no_scoring_access(self):
        with self.assertRaises(ValueError):Inquiry(self.rows,self.test,self.test,'random')

    def test_proposals(self):
        self.assertEqual(len(masks()),901)
        self.assertTrue(masks()<expanded())
        self.assertEqual(len(expanded()),2461)

    def test_blocked(self):
        q=Inquiry(self.rows,self.outer,self.test,'split')
        for _ in range(4):
            x=q.choose()
            q.observe(x,self.label(x,'whole'))
        self.assertEqual(q.predict(),[None]*12)

    def test_exhaustion(self):
        q=self.start()
        for _ in range(4):
            x=q.choose()
            q.observe(x,self.label(x,'whole'))
        with self.assertRaises(ValueError):q.choose()

    def test_reject_unsolicited(self):
        q=self.start()
        with self.assertRaises(ValueError):q.observe(self.test[0],0)
        x=q.choose()
        with self.assertRaises(ValueError):q.observe(x,False)
        with self.assertRaises(ValueError):q.observe(self.test[0],1)
        with self.assertRaises(ValueError):q.choose()
        with self.assertRaises(ValueError):q.predict()
        q.observe(x,0)
        with self.assertRaises(ValueError):q.observe(x,0)

    def test_no_parent_override(self):
        q=self.start()
        for _ in range(4):
            x=q.choose()
            q.observe(x,q.base(x))
        self.assertEqual(q.predict([None]*12),[None]*12)
        self.assertEqual(q.predict([1-q.base(x) for x in self.test]),[None]*12)

    def test_inconsistent(self):
        q=Inquiry(self.rows,self.outer,self.test,'random')
        x=q.choose()
        q.observe(x,1-q.base(x))
        self.assertEqual(q.predict(),[None]*12)

    def test_ambiguous_base(self):
        with self.assertRaises(ValueError):Inquiry(self.rows[:1],self.outer,self.test,'split')

    def test_visible_laws(self):
        for x,y in self.rows:
            self.assertEqual({self.label(x,k) for k in LAWS},{y})

    def test_correct_inside_class(self):
        for k in LAWS[:3]:
            q=self.start()
            for _ in range(4):
                x=q.choose()
                q.observe(x,self.label(x,k))
                for z,y in zip(self.test,q.predict()):
                    if y is not None:self.assertEqual(self.label(z,k),y)
