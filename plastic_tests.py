import json
import unittest
from unittest.mock import patch
from julius.plastic import Network,Plastic,Ridge,jacobian,solve
from plastic_audit import case
from run_plastic import run,history,policy


class Plasticity(unittest.TestCase):
    def setUp(self):
        self.rows,self.req,self.inputs,_=case(691100,'product')

    def test_jacobian(self):
        net=Network(32,numeric=True)
        x=net.vector(self.inputs[0])
        signals=[u.encode(x) for u in net.units]
        u=net.units[0]
        h,tape=u.forward(signals,True)
        checked=0
        for e,j,a,b in jacobian(h,tape):
            for index,expected in ((j,a),(j+1,b)):
                curve=u.curves[e]
                before=curve[index]
                curve[index]=before+1e-5
                hi=u.forward(signals,False)[0]
                curve[index]=before-1e-5
                lo=u.forward(signals,False)[0]
                curve[index]=before
                self.assertAlmostEqual((hi-lo)/2e-5,expected,places=8)
                checked+=1
        self.assertEqual(checked,16)

    def test_centering_and_solver(self):
        x,y=solve([[2,1],[1,3]],[4,7])
        self.assertAlmostEqual(2*x+y,4)
        self.assertAlmostEqual(x+3*y,7)
        with self.assertRaises(ValueError):
            solve([[0]],[1])
        self.assertEqual(Ridge([[2],[2]],[1,1]).score([0]),1.)
        model=Ridge([[0,0],[1,1]],[-1,1])
        self.assertAlmostEqual(model.score([.5,.5]),0.)

    def test_direct_update_and_freeze(self):
        a=Plastic(self.rows,32,train=False)
        b=Plastic(self.rows,32)
        fresh=Network(32,numeric=True)
        for fixed,trained,initial in zip(a.net.units,b.net.units,fresh.units):
            self.assertEqual(fixed.curves,initial.curves)
            self.assertEqual(fixed.encoder,trained.encoder)
            self.assertEqual(fixed.peers,trained.peers)
        self.assertNotEqual(a.net.units[0].curves,b.net.units[0].curves)
        self.assertTrue(any((a.score(x)>0)!=(b.score(x)>0) for x in self.inputs))

    def test_replay_and_leakage(self):
        stub=dict(probes=[0,1],decisions=[dict(status='none',combined=None,
                                             julius=None,direct=None)]*8)
        with patch('run_plastic.infer',return_value=stub):
            prior=None
            for i in range(0,40,10):
                self.req['train']=self.rows[i:i+10]
                actual,prior=run(self.req,'fixed',prior,32)
                prior=json.loads(json.dumps(prior))
            self.assertEqual(actual['scores'],list(map(Plastic(self.rows,32).score,self.req['targets'])))
            with self.assertRaises(ValueError):
                history(self.req,'other',prior)
            self.req['targets'][0]=self.rows[0][0]
            with self.assertRaises(ValueError):
                history(self.req,'fixed',prior)

    def test_changed_label_and_tamper(self):
        from run_neural import checkpoint
        state=checkpoint(dict(format='plastic-1',source='s',rows=self.rows))
        self.req['train']=[(x,1-y) for x,y in self.req['train']]
        with self.assertRaisesRegex(ValueError,'changed observation'):
            history(self.req,'s',state)
        state['data']['rows'].pop()
        with self.assertRaisesRegex(ValueError,'invalid checkpoint'):
            history(self.req,'s',state)

    def test_gate(self):
        empty=dict(status='none',combined=None,julius=None,direct=None)
        stub=dict(probes=[1,4],decisions=[dict(empty,status='conflict'),
                   dict(empty,combined=0,direct=0)]+[empty]*6)
        scores=[2*y-1 for x,y in self.req['audit']+self.req['pool']]+[.8]*7+[.1]
        ok,out=policy(stub,self.req,scores)
        self.assertTrue(ok)
        self.assertEqual(out,[None,0,1,1,1,1,1,None])
        scores[5]=0.
        ok,out=policy(stub,self.req,scores)
        self.assertFalse(ok)
        self.assertEqual(out,[None,0]+[None]*6)

    def test_live(self):
        actual,state=run(self.req,'test',size=32)
        self.assertEqual(actual['rows'],10)
        self.assertEqual(len(actual['baseline']['decisions']),8)
        self.assertEqual(len(state['data']['rows']),10)
