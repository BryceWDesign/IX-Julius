"""Independent combinatorial oracle and actual native executive dispatch checks."""
from copy import deepcopy
from pathlib import Path
from random import Random
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import unified
from julius.core import canonical,fingerprint,ContractError
from julius.executive import _plan,forecast,project,describe
from julius.unified_store import UnifiedStore,read_state,decode
from julius.conversation import Conversations
from unified_fixture import make_fixture
from regulation_tests import semantic


def brute(queue, k, e, r, ready, priorities, budget):
    """Independent subset enumeration, with no call into the planner's graph."""
    best=None;best_names=[]
    ids=[m['request']['id'] for m in queue]
    for mask in range(1<<len(queue)):
        names=[x for i,x in enumerate(ids) if mask & (1<<i)]
        chosen=set(names)
        use_k=use_e=use_r=False
        valid=True
        for m in queue:
            req=m['request'];kind=req['kind']
            if req['id'] not in chosen:continue
            if kind=='understanding_transfer' and req['source'] in ids:
                if req['source'] not in chosen:valid=False;break
                use_e=True
            elif kind in ('knowledge','association'):use_k=True
            elif kind in ('synthesis','understanding'):use_e=True
            elif kind=='research' and req['source'] not in ready:use_e=use_r=True
        if not valid:continue
        cost=len(names)+(k if use_k else 0)+(e if use_e else 0)+(r if use_r else 0)
        if cost>budget:continue
        rank=(tuple(p in chosen for p in priorities), len(names),-cost,
              tuple(-m['sequence'] for m in queue if m['request']['id'] in chosen))
        if best is None or rank>best:best,best_names=rank,names
    return best_names,best


def generated_cases(count=1000):
    rng=Random(316529)
    for i in range(count):
        n=rng.randint(1,9);k=rng.randrange(7);e=rng.randrange(5);r=rng.randrange(7)
        queue=[];sources=['completed-root'];ready=set()
        for seq in range(n):
            name=f'm{seq}'
            kind=rng.choice(['knowledge','association','semantic','integrated','synthesis',
                             'understanding','understanding_transfer','research'])
            req=dict(id=name,kind=kind)
            if kind=='understanding':sources.append(name)
            if kind=='understanding_transfer':req['source']=rng.choice(sources)
            if kind=='research':
                req['source']=f'research-{seq%2}'
                if r==0 or (e==0 and rng.randrange(2)==0):ready.add(req['source'])
            queue.append(dict(request=req,sequence=seq))
        available={m['request']['id'] for m in queue}|{'completed-root'}
        priorities=rng.sample(sorted(available),rng.randrange(len(available)+1))
        budget=rng.randrange(20)
        yield dict(queue=queue,k=k,e=e,r=r,ready=ready,available=available,
                   priorities=priorities,budget=budget)


class OracleTests(unittest.TestCase):
    def test_exact_bounded_priority_and_cost_over_independent_subsets(self):
        for i,c in enumerate(generated_cases()):
            expected,rank=brute(c['queue'],c['k'],c['e'],c['r'],c['ready'],c['priorities'],c['budget'])
            plan=_plan(0,c['budget'],c['k'],c['e'],c['r'],c['queue'],c['ready'],c['available'],c['priorities'])
            best=plan['selected']
            with self.subTest(case=i):
                self.assertLessEqual(len(plan['alternatives']),8)
                if expected:
                    self.assertEqual(best['status'],'bounded')
                    self.assertEqual(best['missions'],expected)
                    self.assertEqual(best['maximum_actions'],-rank[2])
                elif best is not None:
                    self.assertEqual(best['status'],'uncertain')
                    self.assertEqual(len(best['missions']),1)
                    self.assertLessEqual(best['minimum_actions'],c['budget'])
                    self.assertGreater(best['maximum_actions'],c['budget'])

    def test_full_mission_inventory_and_lifetime(self):
        qs=[dict(request=dict(id=f'm{i}',kind='semantic'),sequence=i) for i in range(64)]
        avail={f'm{i}' for i in range(64)}
        p=_plan(0,64,0,0,0,qs,set(),avail,list(reversed(sorted(avail))))
        self.assertEqual(len(p['selected']['missions']),64)
        self.assertEqual(p['selected']['maximum_actions'],64)
        self.assertEqual(len(p['alternatives']),1)
        p=_plan(unified.MAX_ACTIONS-1,100,0,0,0,qs,set(),avail,['m63'])
        self.assertEqual(p['effective_steps'],1)
        self.assertEqual(p['selected']['next_mission'],'m63')
        p=_plan(unified.MAX_ACTIONS,100,0,0,0,qs,set(),avail,[])
        self.assertEqual(p['reason'],'lifetime_budget')
        self.assertIsNone(p['selected'])


class ExecutiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.host,cls.requests,cls.oracle=make_fixture(Path(cls.tmp.name)/'sources',profile='knowledge-heavy')
        cls.known=[q for q in cls.requests if q['kind']=='knowledge']
        cls.synth=next(q for q in cls.requests if q['kind']=='synthesis')
        cls.research=next(q for q in cls.requests if q['kind']=='research')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'state.db'
    def init(self,**kwargs):
        with UnifiedStore(self.path) as db:db.initialize(self.host,**kwargs)
    def submit(self,qs):
        with UnifiedStore(self.path) as db:db.submit(qs)
    def run_plan(self,steps,priorities=(),**kw):
        with UnifiedStore(self.path) as db:out=db.run(self.host,steps=steps,planned=True,priorities=priorities,**kw)
        return out,read_state(self.path)

    def test_shared_gate_portfolio_beats_single_mission_greedy(self):
        self.init(research_limit=0,policy='fixed')
        self.submit([self.synth,*self.known])
        s=read_state(self.path);control=self.path.with_name('control.db')
        control.write_bytes(self.path.read_bytes())
        v=forecast(s,23)
        self.assertEqual(v['selected']['gates'],['knowledge'])
        self.assertEqual(v['selected']['missions'],[q['id'] for q in self.known])
        self.assertEqual(v['selected']['maximum_actions'],23)
        out,final=self.run_plan(23)
        with UnifiedStore(control) as db:old=db.run(self.host,steps=23,regulated=True)
        self.assertEqual(sum(m['status']=='complete' for m in old['missions'].values()),4)
        self.assertEqual(sum(m['status']=='complete' for m in out['missions'].values()),7)
        self.assertEqual(final['expansion']['round'],0)
        for q in self.known:
            self.assertEqual(final['missions'][q['id']]['result']['status'],self.oracle[q['id']]['status'])
        self.assertEqual(out['actions_this_run'],23)

    def test_priority_controls_actual_ready_mission(self):
        self.init(research_limit=0)
        self.submit([semantic('first'),semantic('second'),semantic('third')])
        out,s=self.run_plan(1,['third','second'])
        self.assertEqual(out['actions_this_run'],1)
        self.assertEqual(s['trace'][0]['detail']['id'],'third')
        self.assertEqual(s['trace'][0]['planning']['priorities'],['third','second'])
        self.assertEqual(s['missions']['third']['result']['proof']['answer'],'purple')
        self.assertEqual(s['missions']['first']['status'],'pending')
        out,s=self.run_plan(1,['second'])
        self.assertEqual(s['trace'][1]['detail']['id'],'second')

    def test_expensive_explicit_priority_beats_count(self):
        self.init(research_limit=0)
        self.submit([semantic('first'),semantic('second'),semantic('third'),self.known[0]])
        s=read_state(self.path);old=forecast(s,17);new=forecast(s,17,[self.known[0]['id']])
        self.assertEqual(len(old['selected']['missions']),3)
        self.assertEqual(new['selected']['missions'],[self.known[0]['id']])
        out,s=self.run_plan(17,[self.known[0]['id']])
        self.assertEqual(s['missions'][self.known[0]['id']]['status'],'complete')
        self.assertEqual(s['missions']['first']['status'],'pending')
        self.assertEqual(out['actions_this_run'],17)

    def test_priority_transfer_closure_shared_and_executed(self):
        self.init(research_limit=0)
        parent=dict(id='mirror',kind='understanding',domain='grid',
                    train=[[[[1,0]],[[1,0,0,1]]],[[[2,3]],[[2,3,3,2]]]],targets=[[[4,5]]])
        self.submit([semantic('first'),parent])
        self.submit([dict(id='reuse',kind='understanding_transfer',source='mirror',targets=[[[6,7,8]]]),
                     dict(id='reuse2',kind='understanding_transfer',source='mirror',targets=[[[9,8,7]]])])
        plan=forecast(read_state(self.path),6,['reuse2','reuse'])
        self.assertEqual(plan['selected']['missions'],['mirror','reuse','reuse2'])
        self.assertEqual(plan['selected']['goal'],'reuse2')
        self.assertEqual(plan['selected']['maximum_actions'],6)
        out,s=self.run_plan(6,['reuse2','reuse'])
        self.assertEqual([t['detail']['id'] for t in s['trace'] if t['lane']=='mission'],
                         ['mirror','reuse2','reuse'])
        self.assertEqual(s['missions']['first']['status'],'pending')
        self.assertEqual(out['actions_this_run'],6)
        self.assertEqual(s['missions']['reuse2']['status'],'complete')

    def test_uncertain_research_replans_after_actual_observations(self):
        self.init(research_limit=8,per_source=1,internal_limit=0)
        self.submit([self.research])
        p=forecast(read_state(self.path),5)
        self.assertEqual(p['selected']['status'],'uncertain')
        self.assertEqual((p['selected']['minimum_actions'],p['selected']['maximum_actions']),(5,12))
        out,s=self.run_plan(5)
        self.assertLessEqual(out['actions_this_run'],5)
        self.assertEqual(s['expansion']['round'],3)
        self.assertGreaterEqual(s['research']['step'],1)
        if s['missions'][self.research['id']]['status']=='pending':
            out,s=self.run_plan(9)
        self.assertEqual(s['missions'][self.research['id']]['status'],'complete')
        self.assertTrue(any(t['lane']=='research' for t in s['trace']))
        self.assertEqual(s['trace'][0]['planning']['status'],'uncertain')
        self.assertEqual(s['trace'][-1]['planning']['status'],'bounded')
        self.assertEqual(s['trace'][-1]['planning']['maximum_actions'],1)
        self.assertNotEqual(s['trace'][0]['planning']['plan_anchor'],s['trace'][-1]['planning']['plan_anchor'])

    def test_bounded_selection_exposes_uncertain_priority_tradeoff(self):
        self.init(research_limit=8)
        self.submit([self.research,semantic()])
        p=forecast(read_state(self.path),5,[self.research['id']])
        self.assertEqual(p['selected']['missions'],['quick'])
        self.assertEqual(p['selected']['status'],'bounded')
        self.assertEqual(p['uncertain_options'][0]['missions'],[self.research['id']])
        self.assertEqual(p['uncertain_options'][0]['priority_vector'],[True])

    def test_bounded_research_multi_subject_uses_one_allowance(self):
        self.init(research_limit=8,per_source=1,internal_limit=0)
        self.submit([dict(id='absolute',kind='research',source='absolute',targets=[[7]]),self.research])
        p=forecast(read_state(self.path),13)
        self.assertEqual(p['selected']['missions'],['absolute',self.research['id']])
        self.assertEqual(p['selected']['maximum_actions'],13)
        out,s=self.run_plan(13)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertLessEqual(out['actions_this_run'],13)
        self.assertEqual(s['missions']['absolute']['status'],'complete')

    def test_mixed_legacy_regulated_planned_history_and_late_submission(self):
        self.init(research_limit=0,policy='fixed')
        self.submit([self.known[0],semantic('first')])
        with UnifiedStore(self.path) as db:
            db.run(self.host,steps=1)
            db.run(self.host,steps=1,regulated=True)
        self.submit([semantic('late')])
        out,s=self.run_plan(1,['late'])
        self.assertEqual([t['lane'] for t in s['trace']],['knowledge','mission','mission'])
        self.assertEqual(s['trace'][1]['scheduling']['admission'],'regulated')
        self.assertEqual(s['trace'][2]['scheduling']['admission'],'planned')
        self.assertEqual(s['trace'][2]['detail']['id'],'late')
        self.assertEqual(out['actions_this_run'],1)
        with UnifiedStore(self.path) as db:db.run(self.host,steps=1)
        out,s=self.run_plan(20)
        self.assertEqual(out['stop_reason'],'missions_complete')

    def test_readonly_projection_cli_chat_same_anchor(self):
        self.init(research_limit=0)
        self.submit([semantic()])
        before=self.path.read_bytes();s=read_state(self.path);v=project(s)
        self.assertEqual(v['checkpoint_anchor'],fingerprint(s))
        self.assertEqual(self.path.read_bytes(),before)
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','plan',str(self.path)])
        self.assertEqual(json.loads(raw),v)
        c=Conversations(self.path.with_name('chat.db'),unified=self.path)
        chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text='Executive plan'))
        self.assertEqual(chat['turns'][-1]['planning'],v)
        self.assertEqual(chat['turns'][-1]['text'],describe(v))
        self.assertEqual(self.path.read_bytes(),before)
        self.assertNotIn('purple',canonical(v).decode())

    def test_priority_validation_and_mode_exclusivity(self):
        self.init(research_limit=0)
        self.submit([semantic()])
        before=self.path.read_bytes()
        for args in (dict(planned=True,priorities=['missing']),
                     dict(planned=True,priorities=['quick','quick']),
                     dict(planned=True,priorities=['quick',1]),
                     dict(planned=True,priorities='quick'),
                     dict(planned=True,regulated=True),
                     dict(priorities=['quick'])):
            with self.subTest(args=args),UnifiedStore(self.path) as db:
                with self.assertRaises(ContractError):db.run(self.host,steps=1,**args)
        self.assertEqual(self.path.read_bytes(),before)

    def test_tampered_receipt_and_admission_rejected(self):
        self.init(research_limit=0)
        self.submit([semantic('a'),semantic('b')])
        _,s=self.run_plan(1,['b'])
        for key,value in (('requested_steps',2),('priorities',['a']),('next_mission','a'),
                          ('plan_anchor','0'*64),('next_lane','knowledge'),('goal','a'),('target_count',True),('maximum_actions',2)):
            bad=deepcopy(s);bad['trace'][0]['planning'][key]=value
            with self.subTest(key=key),self.assertRaisesRegex(ContractError,'executive'):
                decode((canonical(bad),fingerprint(bad)))
        for key in ('planning','admission'):
            bad=deepcopy(s)
            if key=='planning':del bad['trace'][0][key]
            else:del bad['trace'][0]['scheduling'][key]
            with self.assertRaisesRegex(ContractError,'executive receipt decision'):
                decode((canonical(bad),fingerprint(bad)))
        bad=deepcopy(s);bad['trace'][0]['regulation']={}
        with self.assertRaisesRegex(ContractError,'exclusive executive receipts'):
            decode((canonical(bad),fingerprint(bad)))

    def test_no_mutation_for_unfunded_empty_or_zero_allowance(self):
        self.init(research_limit=0)
        out,s=self.run_plan(20)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual(s['actions'],0)
        self.submit([self.known[0]])
        before=self.path.read_bytes()
        out,s=self.run_plan(4)
        self.assertEqual(out['stop_reason'],'planning_budget')
        self.assertEqual(s['actions'],0)
        out,s=self.run_plan(0)
        self.assertEqual(out['stop_reason'],'action_budget')
        self.assertEqual(self.path.read_bytes(),before)

    def test_time_and_transaction_rollback(self):
        self.init(research_limit=0)
        self.submit([semantic()])
        with UnifiedStore(self.path) as db:
            before=canonical(db.load())
            with patch('julius.unified_store.monotonic',side_effect=[0,0,2,2]):
                out=db.run(self.host,steps=4,seconds=1,planned=True)
            self.assertEqual(out['stop_reason'],'time_budget')
            self.assertEqual(out['actions_this_run'],0)
            original=unified.step
            def fail(s,h,memo,**kw):
                self.assertTrue(original(s,h,memo,**kw))
                raise RuntimeError('rollback after native action')
            with patch('julius.unified.step',side_effect=fail),self.assertRaises(RuntimeError):
                db.run(self.host,steps=1,planned=True)
            self.assertEqual(canonical(db.load()),before)
        out,s=self.run_plan(1)
        self.assertEqual(s['missions']['quick']['status'],'complete')

    def test_imported_readiness_replays(self):
        self.init(research_limit=3,per_source=1,internal_limit=0)
        with UnifiedStore(self.path) as db:
            db.run(self.host,steps=28)
            seed=db.load()
        path=self.path.with_name('imported.db')
        with UnifiedStore(path) as db:
            db.initialize(self.host,research_limit=3,per_source=1,internal_limit=0,
                          knowledge_seed=seed['knowledge'],expansion_seed=seed['expansion'],
                          research_seed=seed['research'])
            db.submit([self.research,self.known[0]])
            p=forecast(db.load(),2,[self.known[0]['id']])
            self.assertEqual(p['selected']['maximum_actions'],2)
            out=db.run(self.host,steps=2,planned=True,priorities=[self.known[0]['id']])
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual(read_state(path)['trace'][0]['detail']['id'],self.known[0]['id'])


if __name__=='__main__':unittest.main()
