import unittest
from itertools import product
from julius.core import ContractError, Episode, Limits, Phase, normalize
from replay import execute, fixtures

ARMS={'zero':'z1','vincent':'v1','tree':'control'}
def episode(**updates):
    args=dict(context='a',domain='numbers',root='one',training=[([0,0],1)],
              inputs=[[0,i] for i in (1,2,3,4)],audit=[0],pool=[1,2],targets=[3],
              engines=ARMS,limits=Limits(3,3,1,4))
    return Episode(**dict(args,**updates))

def submit(e,arm,x):
    e.submit(arm,e.ticket(arm),x,{'steps':3},0.1)

def ready(z=(1,2,3,4),v=(1,2,3,4),t=(1,2,3,9),**kwargs):
    e=episode(**kwargs)
    for arm,x in zip(ARMS,(z,v,t)):submit(e,arm,x)
    return e

def decide(e):
    return e.seal(e.freeze([1]),{0:1,1:2})

class Contracts(unittest.TestCase):
    def test_exhaustive_binary_policy_logic(self):
        # For two engines, enumerate missing, matching and incorrect audit
        # answers crossed with abstention, negative, zero and positive forecasts.
        for a,b,x,y in product([None,1,2],[None,1,2],[None,-1,0,1],[None,-1,0,1]):
            r=decide(ready([a,2,3,x],[b,2,3,y]))['decisions'][0]
            allowed=[t for check,t in [(a,x),(b,y)] if check==1 and t is not None]
            expected=None if not allowed or min(allowed)!=max(allowed) else allowed[0]
            self.assertEqual(r['value'],expected)
            if expected is not None:self.assertEqual(r['support'],'conditional')

    def test_control_has_no_vote(self):
        r=decide(ready(v=[1,2,3,5],t=[1,2,3,4]))['decisions'][0]
        self.assertEqual((r['status'],r['value']),('conflict',None))

    def test_agreement_one_origin(self):
        r=decide(ready())['decisions'][0]
        self.assertEqual((r['origins'],r['status'],r['support']),(['one'],'agreement','conditional'))

    def test_distinguish_absence_and_refutation(self):
        a=decide(ready(z=[None,5,1,2]))['audit']['zero']
        self.assertEqual(a,dict(missing=[0],wrong=[1],passed=False))

    def test_missing_worker_blocks(self):
        e=episode()
        submit(e,'zero',[None]*4)
        with self.assertRaises(ContractError):e.freeze([1])

    def test_context_bound(self):
        for other in [episode(context='b'),episode(root='two'),episode(engines=dict(ARMS,zero='z2'))]:
            with self.assertRaises(ContractError):
                other.submit('zero',episode().ticket('zero'),[1]*4,{'steps':3},1)

    def test_duplicate_offer(self):
        with self.assertRaises(ContractError):submit(ready(),'zero',[1]*4)

    def test_wrong_arm_ticket(self):
        e=episode()
        with self.assertRaises(ContractError):e.submit('zero',e.ticket('vincent'),[1]*4,{'n':1},0)

    def test_request_isolation(self):
        x=episode().request()
        self.assertEqual(set(x),{'domain','training','inputs'})
        self.assertEqual(x,episode(root='other',targets=[2],pool=[1,3]).request())

    def test_duplicate_or_overlap(self):
        for args in [dict(targets=[2]),dict(inputs=[[0,0],[0,1],[0,2],[0,3]]),
                     dict(audit=[False]),dict(pool=[1,1,2]),dict(targets=[])]:
            with self.assertRaises(ContractError):episode(**args)

    def test_caps(self):
        for limits in [Limits(2,3,1,4),Limits(3,1,1,4),Limits(3,3,1,3),Limits(3,True,1,4)]:
            with self.assertRaises(ContractError):episode(limits=limits)
        with self.assertRaises(ContractError):ready(limits=Limits(3,2,1,4)).freeze([1])

    def test_probe_denials(self):
        for probes in [[1,2],[1,1],[0],[3],[-1],[True]]:
            with self.assertRaises(ContractError):ready().freeze(probes)

    def test_label_injection(self):
        for labels in [{0:1,1:2,3:5},{0:1},{0:1,2:2},{False:1,1:2},{0:1,1:True}]:
            e=ready()
            with self.assertRaises(ContractError):e.seal(e.freeze([1]),labels)
            self.assertEqual(e.phase,Phase.FROZEN)

    def test_bad_cost(self):
        for bad in [-1,float('nan'),float('inf'),True]:
            e=episode()
            with self.assertRaises(ContractError):e.submit('zero',e.ticket('zero'),[1]*4,{'n':1},bad)

    def test_invalid_outputs(self):
        for values in [[1]*3,[1,True,0,0],[0,1,2,'3'],[0,1,2,1.0]]:
            with self.assertRaises(ContractError):submit(episode(),'zero',values)

    def test_costs_shared_once(self):
        b=decide(ready())['budget']
        self.assertEqual((b['calls'],b['shared_labels'],b['probes']), (3,3,1))
        self.assertAlmostEqual(sum(b['cpu_seconds'].values()),0.3)

    def test_freeze_before_seal(self):
        e=ready()
        with self.assertRaises(ContractError):e.seal('x',{0:1,1:2})
        f=e.freeze([1])
        with self.assertRaises(ContractError):submit(e,'zero',[None]*4)
        with self.assertRaises(ContractError):e.seal('x',{0:1,1:2})
        e.seal(f,{0:1,1:2})
        with self.assertRaises(ContractError):e.seal(f,{0:1,1:2})

    def test_retirement(self):
        e=ready()
        f=e.freeze([1])
        e.retire('sensor change')
        with self.assertRaises(ContractError):e.seal(f,{0:1,1:2})
        self.assertEqual(e.phase,Phase.RETIRED)

    def test_snapshot(self):
        raw=[1,2,3,4]
        e=ready(z=raw)
        raw[3]=42
        self.assertEqual(decide(e)['decisions'][0]['status'],'agreement')

    def test_shape_validation(self):
        for v in [[],[[0],[1,2]],[[True]],[[10]],[[1.0]],None]:
            with self.assertRaises(ContractError):normalize('grids',v)

    def test_grid_normalization(self):
        self.assertEqual(normalize('grids',[[0,1]]),normalize('grids',((0,1),)))

    def test_replayed_decision_tampering(self):
        r=fixtures()[0]
        r['tracks']['projection']['expected']['union'][0]=12345
        with self.assertRaises(ContractError):execute(r,'projection')

    def test_bound_commitment(self):
        self.assertNotEqual(ready().freeze([1]),ready().freeze([2]))
        self.assertNotEqual(ready().freeze([1]),ready(z=[1,2,3,5]).freeze([1]))

    def test_result_wire_format(self):
        import json
        row=next(r for r in fixtures() if r['domain']=='grids' and r['tracks']['projection']['expected']['union'][0] is not None)
        result=execute(row,'projection')
        self.assertEqual(result,json.loads(json.dumps(result)))
        self.assertEqual(result['decisions'][0]['value'],row['tracks']['projection']['expected']['union'][0])
