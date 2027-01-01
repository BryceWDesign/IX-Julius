"""Native persistent neural adaptation, gradients and transactional integration."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from julius.core import fingerprint
from julius.neural_plasticity import (gradient,forward,pack_unit,load_unit,Resident,dependencies)
from julius.population import Population,Head
from julius.lifelong import clean,empty,evolve,apply_receipt,partition,recall,history,audit,check_queue
from run_population import validate

ROOT=Path(__file__).resolve().parent


def request(name='one',skill='bit-rule',size=128,example='example-bits.json'):
    return clean(dict(id=name,kind='lifelong',skill=skill,size=size,groups=4,
                      request=json.loads((ROOT/example).read_text())))


class GradientTests(unittest.TestCase):
    def test_native_gradient_finite_difference(self):
        net=Population(32,numeric=True);weights={0:.48,4:-.3,32:.12}
        x=[2,-3,4,-1,5,-4];y=1
        def loss():return .5*(forward(net,weights,x)[0]-(2*y-1))**2
        value,heads,enc,curves=gradient(net,weights,x,y)
        self.assertAlmostEqual(value,loss(),places=13)
        eps=1e-6
        for j,g in heads.items():
            old=weights[j];weights[j]=old+eps;a=loss();weights[j]=old-eps;b=loss();weights[j]=old
            self.assertAlmostEqual(g,(a-b)/(2*eps),places=6)
        for (j,k),g in enc.items():
            u=net.units[j]
            if k==6:
                old=u.bias;u.bias=old+eps;a=loss();u.bias=old-eps;b=loss();u.bias=old
            else:
                old=u.encoder[k];u.encoder[k]=old+eps;a=loss();u.encoder[k]=old-eps;b=loss();u.encoder[k]=old
            self.assertAlmostEqual(g,(a-b)/(2*eps),places=6)
        for (j,e,k),g in curves.items():
            curve=net.units[j].curves[e];old=curve[k]
            curve[k]=old+eps;a=loss();curve[k]=old-eps;b=loss();curve[k]=old
            self.assertAlmostEqual(g,(a-b)/(2*eps),places=6)
        self.assertTrue(any(abs(g)>1e-8 for g in enc.values()))
        self.assertTrue(any(abs(g)>1e-8 for g in curves.values()))

    def test_head_only_no_parameter_updates(self):
        from julius.neural_plasticity import update
        net=Population(32);head=Head(32,((0,.5),(3,.4),(32,.1)),True)
        before=[pack_unit(u) for u in net.units]
        update(net,head,request()['request']['train'][:8],plastic=False)
        self.assertEqual(before,[pack_unit(u) for u in net.units])

    def test_native_sparse_forward_equivalence(self):
        from julius.population import predict
        net=Population(40);head=Head(40,((3,.2),(38,.7),(40,-.1)),True)
        rows=request()['request']['targets']
        values,_=predict(net,head,rows)
        self.assertEqual(values,[min(1.,max(0.,.5+.5*forward(net,head.weights,x)[0])) for x in rows])


class AdaptationTests(unittest.TestCase):
    def test_persistent_actual_encoder_spline_changes(self):
        req=request();resident=Resident();original=empty(128)
        new,e=evolve(original,req,resident)
        self.assertEqual(e['selection'],'plastic')
        self.assertGreater(e['changed_encoder_units'],0)
        self.assertGreater(e['changed_spline_units'],0)
        self.assertGreater(len(new['weights']),0)
        self.assertNotEqual(original,new)
        old=Resident().get(original,'bits')
        for j,row in new['weights'].items():
            self.assertNotEqual(row,pack_unit(old.units[int(j)]))
        revived=Resident().get(new,'bits')
        self.assertEqual([pack_unit(u) for u in resident.net.units],[pack_unit(u) for u in revived.units])
        self.assertEqual(e['after_anchor'],fingerprint(new))
        self.assertEqual(resident.builds,1)

    def test_repeat_no_novel_guard_retains_without_screening(self):
        req=request();resident=Resident();a,e=evolve(empty(128),req,resident)
        b,f=evolve(a,dict(req,id='two'),resident)
        self.assertEqual(a,b)
        self.assertEqual(f['selection'],'retained')
        self.assertEqual(f['recruitment']['screened_units'],0)
        self.assertEqual(f['patch'],{})
        self.assertEqual(f['scores'],e['scores'])
        self.assertEqual(resident.builds,1)
        c,g=evolve(deepcopy(a),dict(req,id='three'),Resident())
        self.assertEqual(c,b);self.assertEqual(f,g)

    def test_new_skill_retention_and_shared_bank(self):
        resident=Resident();a,e=evolve(empty(128),request(),resident)
        b,f=evolve(a,request('two','numeric-rule',example='example-classification.json'),resident)
        self.assertEqual(resident.builds,1)
        self.assertIn('bit-rule',b['skills'])
        self.assertEqual(a['skills']['bit-rule'],b['skills']['bit-rule'])
        if f['selection']=='plastic':
            from julius.lifelong import safe
            self.assertTrue(safe(f['retention_plastic']['bit-rule'],f['retention_before']['bit-rule']))
        self.assertEqual(history({'neural_memory':b,'missions':{}})['population'],128)

    def test_validation_rejection_restores_actual_parameters(self):
        # The synthetic gate veto is injected AFTER native candidate training.
        req=request();resident=Resident();before=empty(128)
        with patch('julius.lifelong.better',return_value=False):
            new,e=evolve(before,req,resident)
        self.assertGreater(e['attempted_changed_units'],0)
        self.assertEqual(e['patch'],{})
        self.assertEqual(new['weights'],{})
        fresh=Resident().get(before,'bits')
        self.assertEqual([pack_unit(u) for u in resident.net.units],[pack_unit(u) for u in fresh.units])

    def test_no_audit_or_target_leakage(self):
        req=request();mut=deepcopy(req)
        for row in mut['request']['audit']+mut['request']['pool']:row[1]^=1
        a,e=evolve(empty(128),req);b,f=evolve(empty(128),mut)
        self.assertEqual(a,b);self.assertEqual(e,f)
        mut['request']['targets'].reverse()
        c,g=evolve(empty(128),mut)
        self.assertEqual(c,a)
        self.assertEqual(e['scores'][-8:],g['scores'][-8:][::-1])

    def test_conflicting_labels_and_queue_bound(self):
        a=request();b=deepcopy(a);b['id']='two';b['request']['train'][0][1]^=1
        with self.assertRaises(ValueError):check_queue([a,b])
        with self.assertRaises(ValueError):check_queue([a,dict(a,id='two',size=999)])
        with self.assertRaises(ValueError):check_queue([dict(a,id=str(i)) for i in range(17)])
        with self.assertRaises(ValueError):check_queue([dict(a,id=str(i),skill=str(i)) for i in range(13)])

    def test_guard_remains_excluded(self):
        req=request();a,_=evolve(empty(128),req)
        prior=a['skills']['bit-rule']
        fit,guard,train,fresh=partition(req,prior)
        self.assertFalse({tuple(x) for x,y in train}&{tuple(x) for x,y in guard})
        self.assertEqual(fresh,[])


class UnifiedLifelongTests(unittest.TestCase):
    def setUp(self):
        from unified_fixture import make_fixture
        from julius.unified_store import UnifiedStore
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.host,_,_=make_fixture(self.root/'src')
        self.db=self.root/'state.db'
        with UnifiedStore(self.db) as store:store.initialize(self.host,research_limit=0)

    def test_atomic_real_missions_replay_and_restart(self):
        from julius.unified_store import UnifiedStore,read_state
        from julius.cognitive_workspace import project
        from julius.conversation import Conversations
        from dialogue_tests import send
        a=request()
        with UnifiedStore(self.db) as store:
            store.submit([a,dict(a,id='repeat')])
            store.run(self.host,steps=2,planned=True,stop_on_missions=True)
            state=store.load();self.assertEqual(store.memo.lifelong_resident.builds,1)
        self.assertEqual(state['missions']['one']['status'],'complete')
        self.assertEqual(state['missions']['repeat']['status'],'complete')
        self.assertGreater(len(state['neural_memory']['weights']),0)
        before=self.db.read_bytes()
        reopened=read_state(self.db)
        self.assertEqual(reopened,state)
        self.assertEqual(project(reopened)['lifelong'],history(reopened))
        self.assertEqual(audit(reopened)['verified'],2)
        out=recall(reopened,'bit-rule',a['request']['targets'])
        self.assertEqual([x['score'] for x in out['scores']],state['missions']['one']['result']['evidence']['scores'][-8:])
        chat=Conversations(self.root/'chat.db',unified=self.db)
        session=chat.call(dict(op='new',title='Persistent neural status'))
        self.assertIn('Persistent neural bank',json.dumps(send(chat,session,'Lifelong status')))
        self.assertEqual(self.db.read_bytes(),before)

    def test_rollback_on_failed_execution(self):
        from julius.unified_store import UnifiedStore
        with UnifiedStore(self.db) as store:
            store.submit([request()])
            before=store.load()
            with patch('julius.bundled.infer',side_effect=RuntimeError('injected bundled failure')):
                with self.assertRaises(RuntimeError):store.run(self.host,steps=1,planned=True)
            self.assertEqual(before,store.load())
            # Resident cache cannot leak the provisional overlay into retry.
            store.run(self.host,steps=1,planned=True,stop_on_missions=True)
            state=store.load()
            self.assertEqual(audit(state)['verified'],1)

    def test_corrupt_overlay_and_rehashed_unsafe_gate_rejected(self):
        from julius.unified_store import UnifiedStore,decode
        from julius.core import canonical
        with UnifiedStore(self.db) as store:
            store.submit([request()])
            store.run(self.host,steps=1,planned=True)
            state=store.load()
        corrupt=deepcopy(state);w=corrupt['neural_memory']['weights'];j=next(iter(w));w[j][0][0]+=.001
        with self.assertRaises(ValueError):decode((canonical(corrupt),fingerprint(corrupt)))
        m=state['missions']['one'];r=deepcopy(m['result']);e=r['evidence'];e['plastic_validation']['wrong']=999
        e['freeze_anchor']=fingerprint({k:v for k,v in e.items() if k!='freeze_anchor'})
        r['receipt_anchor']=fingerprint({k:v for k,v in r.items() if k!='receipt_anchor'})
        with self.assertRaises(ValueError):apply_receipt(empty(128),m['request'],r)

    def test_queue_conflict_is_atomic(self):
        from julius.unified_store import UnifiedStore
        with UnifiedStore(self.db) as store:
            a=request();b=deepcopy(a);b['id']='two';b['request']['train'][0][1]^=1
            before=store.load()
            with self.assertRaises(ValueError):store.submit([a,b])
            self.assertEqual(before,store.load())


if __name__=='__main__':unittest.main()
