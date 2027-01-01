"""Prospective resource regulation: real dispatch, limits, recovery, and controls."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import unified
from julius.core import canonical, fingerprint, ContractError
from julius.regulation import forecast, project, describe, verify
from julius.unified_store import UnifiedStore, read_state, decode
from julius.conversation import Conversations
from unified_fixture import make_fixture


def semantic(name='quick'):
    return dict(id=name, kind='semantic',
                question='A neral is a purple instrument. What color is a neral?')


class RegulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.host, cls.requests, cls.oracle = make_fixture(cls.root/'sources')
        cls.know = next(q for q in cls.requests if q['kind']=='knowledge')
        cls.synth = cls.requests[0]
        cls.research = cls.requests[-1]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.path = Path(self.work.name)/'state.db'

    def init(self, policy='adaptive', **kwargs):
        with UnifiedStore(self.path) as db:
            db.initialize(self.host, policy=policy, **kwargs)
        return read_state(self.path)

    def run_queue(self, requests, steps, regulated=True):
        with UnifiedStore(self.path) as db:
            if requests:db.submit(requests)
            out=db.run(self.host,steps=steps,regulated=regulated)
        return out,read_state(self.path)

    def test_pure_forecast_bounds_and_shortest_route(self):
        self.init(research_limit=8)
        with UnifiedStore(self.path) as db:
            db.submit([self.know,self.synth,self.research,semantic()])
            s=db.load()
        body=canonical(s);v=project(s,4)
        self.assertEqual(v['checkpoint_anchor'],fingerprint(s))
        self.assertEqual(v['selected']['id'],'quick')
        o={x['id']:x for x in v['options']}
        self.assertEqual(o[self.know['id']]['minimum_actions'],17)
        self.assertEqual(o[self.know['id']]['status'],'blocked')
        self.assertEqual(o[self.synth['id']]['minimum_actions'],4)
        self.assertEqual(o[self.synth['id']]['maximum_actions'],4)
        self.assertEqual((o[self.research['id']]['minimum_actions'],
                          o[self.research['id']]['maximum_actions']),(5,12))
        self.assertEqual(o[self.research['id']]['status'],'blocked')
        self.assertEqual(canonical(s),body)
        self.assertEqual(project(s,4),v)
        self.assertNotIn('purple',canonical(v).decode())

    def test_fixed_policy_real_dispatch_vs_unregulated(self):
        self.init(policy='fixed',research_limit=0)
        out,s=self.run_queue([semantic()],1)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual(s['trace'][0]['lane'],'mission')
        self.assertEqual(s['trace'][0]['regulation']['selected'],'quick')
        self.assertEqual(s['missions']['quick']['result']['proof']['answer'],'purple')
        self.assertEqual(s['knowledge']['seen'],[])
        self.assertTrue(verify(s))
        other=self.path.with_name('control.db')
        with UnifiedStore(other) as db:
            db.initialize(self.host,policy='fixed',research_limit=0)
            db.submit([semantic()])
            control=db.run(self.host,steps=1)
            self.assertEqual(control['missions']['quick']['status'],'pending')
            self.assertEqual(db.load()['trace'][0]['lane'],'knowledge')
            self.assertNotIn('regulation',db.load()['trace'][0])

    def test_insufficient_budget_pauses_without_partial_work_or_mutation(self):
        self.init(research_limit=0)
        with UnifiedStore(self.path) as db:db.submit([self.know])
        before=self.path.read_bytes()
        out,s=self.run_queue([],16)
        self.assertEqual(out['stop_reason'],'regulation_budget')
        self.assertEqual(out['actions_this_run'],0)
        self.assertEqual(out['regulation']['options'][0]['minimum_actions'],17)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(s['actions'],0)

    def test_explicit_larger_budget_resumes_same_mission(self):
        self.init(research_limit=0)
        self.run_queue([self.know],4)
        out,s=self.run_queue([],17)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual(out['actions_this_run'],17)
        self.assertEqual([e['lane'] for e in s['trace']],['knowledge']*16+['mission'])
        self.assertEqual(s['missions'][self.know['id']]['result']['status'],self.oracle[self.know['id']]['status'])
        self.assertEqual([e['regulation']['requested_steps'] for e in s['trace']],list(range(17,0,-1)))

    def test_research_bounds_and_reforecast_after_actual_dispatch(self):
        self.init(research_limit=3,per_source=1,internal_limit=0)
        out,s=self.run_queue([self.research],5)
        self.assertEqual(s['trace'][0]['lane'],'expansion')
        self.assertEqual(s['expansion']['round'],3)
        # Whether ASC closes the intended source on its first step is observed,
        # not presumed. If pending, an insufficient budget cannot force an answer.
        self.assertLessEqual(out['actions_this_run'],5)
        self.assertTrue(verify(s))
        if s['missions'][self.research['id']]['status']=='pending':
            self.assertEqual(s['missions'][self.research['id']]['result'],None)
            self.assertIn(out['stop_reason'],('action_budget','regulation_budget'))
            out,s=self.run_queue([],4)
        self.assertEqual(s['missions'][self.research['id']]['status'],'complete')
        self.assertTrue(verify(s))

    def test_research_prefer_bounded_alternative(self):
        self.init(research_limit=10)
        with UnifiedStore(self.path) as db:
            db.submit([self.research,self.synth])
            p=forecast(db.load(),5)
        self.assertEqual(p['selected']['id'],self.synth['id'])
        self.assertEqual(p['options'][0]['status'],'uncertain_fit')

    def test_transfer_prerequisite_and_replay(self):
        self.init(research_limit=0)
        train=dict(id='mirror',kind='understanding',domain='grid',
                   train=[[[[1,0]],[[1,0,0,1]]],[[[2,3]],[[2,3,3,2]]]],targets=[[[4,5]]])
        reuse=dict(id='reuse',kind='understanding_transfer',source='mirror',targets=[[[6,7,8]]])
        with UnifiedStore(self.path) as db:
            db.submit([train]);db.submit([reuse])
            p=forecast(db.load(),5)
            self.assertEqual([x['minimum_actions'] for x in p['options']],[4,5])
            out=db.run(self.host,steps=5,regulated=True)
        s=read_state(self.path)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual([t['detail']['id'] for t in s['trace'] if t['lane']=='mission'],['mirror','reuse'])
        self.assertTrue(verify(s))

    def test_mixed_legacy_and_regulated_runs_preserve_replay(self):
        self.init(policy='fixed',research_limit=0)
        self.run_queue([self.know],3,False)
        out,s=self.run_queue([semantic('late')],1)
        self.assertEqual(out['actions_this_run'],1)
        self.assertEqual(s['missions']['late']['status'],'complete')
        self.assertEqual(s['missions'][self.know['id']]['status'],'pending')
        self.assertEqual([t['lane'] for t in s['trace']],['knowledge','expansion','knowledge','mission'])
        self.run_queue([],2,False)
        out,s=self.run_queue([],16)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertTrue(verify(s))

    def test_empty_queue_and_zero_allowance_never_dispatch(self):
        self.init()
        before=self.path.read_bytes()
        out,s=self.run_queue([],30)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertEqual(self.path.read_bytes(),before)
        out,s=self.run_queue([semantic()],0)
        self.assertEqual(out['stop_reason'],'action_budget')
        self.assertEqual(s['actions'],0)

    def test_lifetime_bound_projection_and_invalid_allowance(self):
        s=self.init()
        unified.submit(s,[semantic()])
        s['actions']=unified.MAX_ACTIONS-1
        self.assertEqual(forecast(s,300)['effective_steps'],1)
        s['actions']=unified.MAX_ACTIONS
        self.assertEqual(forecast(s,300)['reason'],'lifetime_budget')
        for bad in (True,-1,unified.MAX_ACTIONS+1,1.0):
            with self.assertRaises(ContractError):forecast(s,bad)

    def test_time_limit_after_load_starts_no_dispatch(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic()])
            # Deadline expires between entering the loop and dispatch.
            with patch('julius.unified_store.monotonic',side_effect=[0,0,2,2]):
                out=db.run(self.host,steps=4,seconds=1,regulated=True)
            self.assertEqual(out['actions_this_run'],0)
            self.assertEqual(out['stop_reason'],'time_budget')
        self.assertEqual(read_state(self.path)['actions'],0)

    def test_rollback_on_interrupted_dispatch(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic()])
            before=canonical(db.load());original=unified.step
            def fail(s,h,memo,**kwargs):
                self.assertTrue(original(s,h,memo,**kwargs))
                raise RuntimeError('injected failure before commit')
            with patch('julius.unified.step',side_effect=fail), self.assertRaises(RuntimeError):
                db.run(self.host,steps=1,regulated=True)
            self.assertEqual(canonical(db.load()),before)
            self.assertEqual(db.run(self.host,steps=1,regulated=True)['actions_this_run'],1)

    def test_rehashed_changed_receipt_rejected(self):
        self.init()
        _,s=self.run_queue([semantic()],1)
        for key,value in [('requested_steps',2),('requested_steps',True),
                          ('selected','wrong'),('plan_anchor','0'*64)]:
            with self.subTest(key=key,value=value):
                bad=deepcopy(s);bad['trace'][0]['regulation'][key]=value
                with self.assertRaisesRegex(ContractError,'regulation'):
                    decode((canonical(bad),fingerprint(bad)))

    def test_missing_regulation_receipt_cannot_relabel_action(self):
        self.init()
        _,s=self.run_queue([semantic()],1)
        self.assertEqual(s['trace'][0]['scheduling']['admission'],'regulated')
        for key in ('regulation','admission'):
            bad=deepcopy(s)
            if key=='regulation':del bad['trace'][0][key]
            else:del bad['trace'][0]['scheduling'][key]
            with self.assertRaisesRegex(ContractError,'executive receipt decision'):
                decode((canonical(bad),fingerprint(bad)))

    def test_readonly_cli_and_chat_exact_projection(self):
        self.init()
        with UnifiedStore(self.path) as db:db.submit([semantic()])
        before=self.path.read_bytes();v=project(read_state(self.path))
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','regulation',str(self.path)])
        self.assertEqual(json.loads(raw),v)
        c=Conversations(self.path.with_name('chat.db'),unified=self.path)
        chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text='Regulation status'))
        r=chat['turns'][-1]
        self.assertEqual(r['kind'],'Regulation status')
        self.assertEqual(r['regulation'],v)
        self.assertEqual(r['text'],describe(v))
        self.assertEqual(self.path.read_bytes(),before)

    def test_imported_expansion_and_research_forecast(self):
        self.init(research_limit=3,per_source=1,internal_limit=0)
        with UnifiedStore(self.path) as db:
            db.run(self.host,steps=28)
            seed=db.load()
        path=self.path.with_name('imported.db')
        with UnifiedStore(path) as db:
            db.initialize(self.host,research_limit=3,per_source=1,internal_limit=0,
                          expansion_seed=seed['expansion'],research_seed=seed['research'],
                          knowledge_seed=seed['knowledge'])
            db.submit([self.research,self.know])
            v=forecast(db.load(),2)
            self.assertEqual([x['minimum_actions'] for x in v['options']],[1,1])
            out=db.run(self.host,steps=2,regulated=True)
        self.assertEqual(out['stop_reason'],'missions_complete')
        self.assertTrue(verify(read_state(path)))


if __name__=='__main__':unittest.main()
