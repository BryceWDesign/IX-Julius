import json
from pathlib import Path
import subprocess
import sys
import unittest
from copy import deepcopy
from unittest.mock import patch
from itertools import product
from julius.core import fingerprint
from julius.neural import Network
from julius.population import Population, group_features, learn, predict, recruit, screen
from run_population import admission, frozen, run, validate

ROOT = Path(__file__).resolve().parent


class PopulationTests(unittest.TestCase):
    def setUp(self):
        self.req=json.loads((ROOT/'example-bits.json').read_bytes())
        self.rows=self.req['train'][:12]

    def test_actual_population_and_group_locality(self):
        net=Population()
        self.assertEqual((len(net.units),len(net.groups)),(22000,595))
        self.assertEqual(len({id(u) for u in net.units}),22000)
        self.assertEqual(net.cost(),198000)
        self.assertEqual(list(range(22000)),[j for g in net.groups for j in g])
        for g in net.groups:
            members=set(g)
            for j in g:
                u=net.units[j]
                self.assertEqual(u.index,j)
                self.assertEqual(len(set(u.peers)),8)
                self.assertTrue(set(u.peers)<members and j not in u.peers)
                self.assertEqual(len(u.curves),8)
        self.assertEqual(set(u.mask for u in net.units),set(range(1,64)))
        self.assertRaises(ValueError,Population,22001)
        self.assertRaises(ValueError,Network,4097)

    def test_group_feature_exactness(self):
        net=Population(123)
        for x in [row[0] for row in self.rows]:
            full=net.features(x)
            self.assertEqual(group_features(net,x,[0,2]),[full[j] for g in (0,2) for j in net.groups[g]])

    def test_all_strategies_sparse_exactness(self):
        net=Population(160)
        for strategy in ('recruit','fixed','full'):
            head,info=learn(net,self.rows,2,strategy)
            ref=[]
            xs=list(product((0,1),repeat=6))
            for x in xs:
                f=net.features(x)
                z=sum(w*(1. if j==head.width else f[j]) for j,w in head.entries)
                ref.append(min(1.,max(0.,.5+.5*z)))
            scores,plan=predict(net,head,xs)
            self.assertEqual(scores,ref)
            self.assertEqual(info['model_anchor'],fingerprint({k:v for k,v in info.items() if k!='model_anchor'}))
            self.assertLessEqual(plan['outputs'],16)
            self.assertLessEqual(plan['encoders'],16*9)
            if strategy=='fixed':
                self.assertEqual(info['recruited_groups'],[0,2])
                self.assertEqual(info['screened_units'],74)
            else:
                self.assertEqual(info['screened_units'],160)
            if strategy=='recruit':
                self.assertLessEqual(len(info['recruited_groups']),2)

    def test_independent_residual_oracle(self):
        net=Population(120)
        rows=screen(net,self.rows,list(range(len(net.groups))))
        labels=[y for _,y in self.rows]
        chosen,history,_,_=recruit(net,rows,labels,3)
        residual=[2*(y-sum(labels)/len(labels)) for y in labels]
        available=set(range(len(net.groups)))
        # Independently enumerate residual SSE after each possible one-feature fit.
        for g,record in zip(chosen,history,strict=True):
            alternatives=[]
            for group in sorted(available):
                for j in net.groups[group]:
                    vec=[r[j] for r in rows]
                    avg=sum(vec)/len(vec)
                    vec=[v-avg for v in vec]
                    denom=sum(v*v for v in vec)
                    if denom<=1e-12:continue
                    w=sum(v*r for v,r in zip(vec,residual))/denom
                    after=[r-w*v for v,r in zip(vec,residual)]
                    alternatives.append((sum(v*v for v in after),group,j,after))
            best=min(alternatives,key=lambda r:r[0])
            self.assertEqual((g,record['neuron']),(best[1],best[2]))
            self.assertAlmostEqual(record['residual_after'],best[0],places=10)
            self.assertLess(record['residual_after'],record['residual_before'])
            residual=best[3]
            available.remove(g)

    def test_constant_task_and_zero_recruitment(self):
        net=Population(75)
        head,info=learn(net,[(x,1) for x,_ in self.rows],2)
        self.assertEqual(info['recruited_groups'],[])
        self.assertEqual(info['fitting_units'],0)
        scores,plan=predict(net,head,[self.rows[0][0]]*3)
        self.assertEqual(scores,[1.,1.,1.])
        self.assertEqual(plan['encoders'],0)
        self.assertEqual(plan['batch_hits'],2)

    def test_no_population_mutation(self):
        net=Population(75)
        before=[(u.curves,u.encoder,u.mask,u.readout,u.events) for u in net.units]
        snapshot=deepcopy(before)
        learn(net,self.rows,2)
        self.assertEqual(snapshot,[(u.curves,u.encoder,u.mask,u.readout,u.events) for u in net.units])
        self.assertEqual(net.steps,0)

    def test_holdout_and_pool_label_independence(self):
        a=frozen(self.req,75,2)
        changed=deepcopy(self.req)
        for row in changed['audit']+changed['pool']:row[1]^=1
        b=frozen(changed,75,2)
        self.assertEqual(a,b)
        changed['targets'].reverse()
        c=frozen(changed,75,2)
        self.assertEqual(a['model'],c['model'])
        self.assertEqual(a['scores'][-8:],c['scores'][-8:][::-1])

    def test_training_changes_model(self):
        a=frozen(self.req,75,2)
        self.req['train'][0][1]^=1
        b=frozen(self.req,75,2)
        self.assertNotEqual(a['model']['training_anchor'],b['model']['training_anchor'])
        self.assertNotEqual(a['freeze_anchor'],b['freeze_anchor'])

    def test_validation_before_allocation(self):
        mutations=[
            lambda r:r.update(target_labels=[0]*8),
            lambda r:r['targets'].__setitem__(0,r['train'][0][0]),
            lambda r:r['targets'].__setitem__(0,r['targets'][1]),
            lambda r:r['pool'][0].__setitem__(1,True),
            lambda r:r['train'][0][0].__setitem__(0,True),
            lambda r:r.update(domain='grids'),
            lambda r:r.update(pool=[]),
            lambda r:r.update(train=[]),
        ]
        for change in mutations:
            req=deepcopy(self.req);change(req)
            with patch('run_population.Population') as pop:
                with self.assertRaises(ValueError):frozen(req,22000,2)
                pop.assert_not_called()
        for size,groups,strategy in [(22001,2,'recruit'),(75,0,'recruit'),(75,33,'fixed'),(75,2,'bad')]:
            with self.assertRaises(ValueError):frozen(self.req,size,groups,strategy)

    def test_admission_never_overrides(self):
        n=len(self.req['audit'])+len(self.req['pool'])
        d=lambda status='none',combined=None,julius=None,direct=None:dict(status=status,combined=combined,julius=julius,direct=direct)
        base=dict(probes=[0,1],decisions=[d(),d('conflict'),d(combined=0,julius=0),
                    d(direct=0),d(),d(),d(),d()])
        evidence=dict(model={'training_consistent':True},
                      scores=[float(y) for _,y in self.req['audit']+self.req['pool']]+[.9]*4+[.5,.51,.1,.9])
        a=admission(self.req,evidence,base)
        self.assertTrue(a['audit_pass'])
        self.assertEqual([r['experimental'] for r in a['decisions']],[1,None,0,None,None,None,0,1])
        evidence['scores'][0]=.5
        b=admission(self.req,evidence,base)
        self.assertFalse(b['audit_pass'])
        self.assertEqual([r['experimental'] for r in b['decisions']],[None,None,0,None,None,None,None,None])
        evidence['scores'][0]=float(self.req['audit'][0][1])
        evidence['model']['training_consistent']=False
        self.assertTrue(all(r['neural'] is None for r in admission(self.req,evidence,base)['decisions']))

    def test_cli_replay_real_engines(self):
        import tempfile
        args=[sys.executable,'-B','-m','julius','population','example-bits.json','--size','75','--groups','2']
        output=subprocess.check_output(args,cwd=ROOT)
        receipt=json.loads(output)
        live=json.loads(subprocess.check_output([sys.executable,'-B','-m','julius','live','example-bits.json'],cwd=ROOT))
        self.assertEqual(receipt['baseline'],live)
        self.assertEqual(receipt['receipt_anchor'],fingerprint({k:v for k,v in receipt.items() if k!='receipt_anchor'}))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'receipt.json';p.write_bytes(output)
            self.assertEqual(json.loads(subprocess.check_output(args+['--verify-receipt',str(p)],cwd=ROOT)),receipt)
            receipt['scores'][0]=9
            p.write_text(json.dumps(receipt))
            self.assertNotEqual(subprocess.run(args+['--verify-receipt',str(p)],cwd=ROOT,capture_output=True).returncode,0)

    def test_numeric_domain(self):
        request=json.loads((ROOT/'example-classification.json').read_bytes())
        t,a,p,x=validate(request)
        self.assertEqual(len(t),10)
        model=frozen(request,75,2)
        self.assertEqual(model['model']['domain'],'numbers')
        self.assertEqual(len(model['scores']),len(a)+len(p)+len(x))
        request['train'][0][1]=2
        with self.assertRaises(ValueError):validate(request)

    def test_ordering_and_repeatability(self):
        net=Population(160)
        a,ai=learn(net,self.rows,3)
        b,bi=learn(Population(160),self.rows,3)
        self.assertEqual((a,ai),(b,bi))
        self.assertLessEqual(len({j for j,w in a.entries}),16)
        ids={j for g in ai['recruited_groups'] for j in net.groups[g]}
        self.assertTrue(all(j==a.width or j in ids for j,w in a.entries))


class UnifiedPopulationTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unified_fixture import make_fixture
        from julius.unified_store import UnifiedStore
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.host,_,_=make_fixture(self.root/'source')
        self.db=self.root/'state.db'
        with UnifiedStore(self.db) as store:store.initialize(self.host,research_limit=0)
        req=json.loads((ROOT/'example-bits.json').read_bytes())
        self.request=dict(id='neural-task',kind='population',request=req,size=75,groups=2)

    def test_planned_commit_history_and_replay(self):
        from julius.unified_store import UnifiedStore,read_state
        from julius.population_mission import audit,history
        from julius.cognitive_workspace import project
        from julius.conversation import Conversations
        from dialogue_tests import send
        with UnifiedStore(self.db) as store:
            store.submit([self.request])
            pending=store.load()
            self.assertEqual(history(pending)['pending'],1)
            self.assertEqual(project(pending)['population']['pending'],1)
            store.run(self.host,steps=1,planned=True,stop_on_missions=True)
        before=self.db.read_bytes();state=read_state(self.db)
        m=state['missions']['neural-task']
        self.assertEqual(m['status'],'complete')
        self.assertEqual(state['trace'][-1]['lane'],'mission')
        self.assertTrue(audit(state,'neural-task')['verified'])
        self.assertEqual(history(state),project(state)['population'])
        chat=Conversations(self.root/'chat.db',unified=self.db)
        session=chat.call(dict(op='new',title='Read status'))
        reply=send(chat,session,'Population status')
        self.assertIn('1 completed',json.dumps(reply))
        self.assertEqual(before,self.db.read_bytes())

    def test_batch_limit_and_bad_request_atomic(self):
        from julius.unified_store import UnifiedStore
        with UnifiedStore(self.db) as store:
            before=self.db.read_bytes()
            invalid=dict(self.request,id='bad',size=22001)
            with self.assertRaises(ValueError):store.submit([self.request,invalid])
            self.assertEqual(before,self.db.read_bytes())
            with self.assertRaises(ValueError):
                store.submit([dict(self.request,id=f'p-{i}') for i in range(9)])
            self.assertEqual(before,self.db.read_bytes())

    def test_dispatch_failure_rolls_back(self):
        from julius.unified_store import UnifiedStore
        with UnifiedStore(self.db) as store:
            store.submit([self.request])
            before=store.load()
            with patch('julius.population_mission.evaluate',side_effect=RuntimeError('injected failure')):
                with self.assertRaises(RuntimeError):
                    store.run(self.host,steps=1,planned=True,stop_on_missions=True)
            self.assertEqual(before,store.load())

    def test_rehashed_admission_is_rejected(self):
        from julius.unified_store import UnifiedStore
        from julius.population_mission import verify_mission
        with UnifiedStore(self.db) as store:
            store.submit([self.request])
            store.run(self.host,steps=1,regulated=True,stop_on_missions=True)
            m=store.load()['missions']['neural-task']
        # Rehash the result after forging a decision. Structural replay still rejects it.
        r=m['result'];r['decisions'][0]['experimental']=9
        r['receipt_anchor']=fingerprint({k:v for k,v in r.items() if k not in ('status','receipt_anchor')})
        with self.assertRaises(ValueError):verify_mission(m)


if __name__=='__main__':
    unittest.main()
