"""Executable control, snapshot, integrity, and interoperability checks."""
from copy import deepcopy
from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import unified
from julius.cognitive_workspace import (
    ControlFrame, FORMAT, MAX_RECENT, project, validate, verify_control, describe,
)
from julius.core import ContractError, canonical, fingerprint
from julius.conversation import Conversations
from julius.unified_store import UnifiedStore, read_state
from unified_fixture import make_fixture


def send(store, chat, message):
    return store.call(dict(op='send', id=chat['id'], revision=len(chat['turns']), text=message))


def reference(policy, lanes, demand, age, reward, cursor):
    """Pre-existing policy, independently retained as a deterministic test oracle."""
    if not lanes:
        return None, {}
    order = ('knowledge', 'expansion', 'research', 'mission')
    if policy == 'fixed':
        ring = order[cursor:] + order[:cursor]
        return next(l for l in ring if l in lanes), dict(policy='fixed', eligible=lanes)
    scores = {l: 4 * min(8, demand.get(l, 0)) + reward[l] + age[l] for l in lanes}
    aged = [l for l in lanes if age[l] >= 6]
    choice = (max(aged, key=lambda l: (age[l], -order.index(l))) if aged
              else max(lanes, key=lambda l: (scores[l], -order.index(l))))
    return choice, dict(policy='adaptive', eligible=lanes,
                        demand=demand, scores=scores, aged=aged, fairness_override=bool(aged))


class ControlTests(unittest.TestCase):
    def test_legacy_policy_exact_across_generated_frames(self):
        rng = random.Random(310203)
        lanes = unified.LANES
        count = 0
        for policy in unified.POLICIES:
            for mask in range(16):
                eligible = [l for i, l in enumerate(lanes) if mask & (1 << i)]
                for _ in range(64):
                    age = {l:rng.randrange(20) for l in lanes}
                    reward = {l:rng.randrange(17) for l in lanes}
                    demand = {l:v for l in lanes if (v:=rng.randrange(12))}
                    cursor = rng.randrange(len(lanes))
                    state = dict(policy=policy, age=age, reward=reward, cursor=cursor)
                    frame = ControlFrame.from_state(state, eligible, demand)
                    expected = reference(policy, eligible, demand, age, reward, cursor)
                    self.assertEqual(frame.decision(), expected)
                    if expected[0] is not None:
                        lane = expected[0];gain = rng.randrange(12)
                        control = frame.advance(lane, gain)
                        after = reward.copy()
                        after[lane] = (3*reward[lane]+min(4,gain)*4)//4
                        self.assertEqual(control, dict(
                            age={l:age[l]+1 if l in eligible and l!=lane else 0 for l in lanes},
                            reward=after, cursor=(lanes.index(lane)+1)%len(lanes)))
                    count += 1
        self.assertEqual(count, 2048)

    def test_invalid_control_contract(self):
        for bad in [
            ('adaptive', ('unknown',), (0,)*4, (0,)*4, (0,)*4, 0),
            ('adaptive', ('knowledge','knowledge'), (0,)*4, (0,)*4, (0,)*4, 0),
            ('adaptive', ('knowledge',), (-1,0,0,0), (0,)*4, (0,)*4, 0),
            ('adaptive', ('knowledge',), (0,)*4, (False,0,0,0), (0,)*4, 0),
            ('adaptive', ('knowledge',), (0,)*4, (0,)*4, (0,)*4, 4),
            ('invented', ('knowledge',), (0,)*4, (0,)*4, (0,)*4, 0),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ContractError):
                ControlFrame(*bad)

    def test_progress_cannot_charge_another_lane(self):
        f = ControlFrame('fixed', ('knowledge','expansion'), (0,)*4, (0,)*4, (0,)*4, 0)
        with self.assertRaises(ContractError):f.advance('expansion',1)
        with self.assertRaises(ContractError):f.advance('knowledge',-1)


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.host,cls.requests,cls.oracle = make_fixture(cls.root/'sources')
        cls.complete = cls.root/'completed.db'
        with UnifiedStore(cls.complete) as db:
            db.initialize(cls.host,research_limit=8,per_source=3,internal_limit=2)
            db.submit(cls.requests)
            cls.full = db.run(cls.host,steps=256,seconds=120)
        cls.done = read_state(cls.complete)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.root2=Path(d.name);self.path=self.root2/'working.db'

    def blank(self,**kw):
        with UnifiedStore(self.path) as db:db.initialize(self.host,**kw)

    def test_fresh_workspace_and_pure_projection(self):
        self.blank(research_limit=0)
        s=read_state(self.path);before=canonical(s)
        w=project(s)
        self.assertEqual(w['format'],FORMAT)
        self.assertEqual(w['checkpoint_anchor'],fingerprint(s))
        self.assertEqual(w['lifecycle'],'ready')
        self.assertEqual(w['action'],0)
        self.assertEqual(w['recent_events'],[])
        self.assertEqual(w['focus']['next_lane'],unified.choose(s)[0])
        self.assertEqual(w['budget']['actions_remaining'],unified.MAX_ACTIONS)
        self.assertEqual(w['components']['research']['external_discoveries'],0)
        self.assertEqual(canonical(s),before)
        self.assertTrue(validate(s,json.loads(canonical(w))))

    def test_scheduler_consumes_actual_frame_and_commits_selected_focus(self):
        self.blank()
        with UnifiedStore(self.path) as db:
            db.submit(self.requests)
            for _ in range(5):
                s=db.load();w=project(s)
                self.assertEqual(w['focus']['next_lane'],unified.choose(s)[0])
                self.assertEqual(w['executive']['scheduling'],unified.choose(s)[1])
                self.assertEqual(db.run(self.host,steps=1)['actions_this_run'],1)
                next_state=db.load();event=next_state['trace'][-1]
                self.assertEqual(event['lane'],w['focus']['next_lane'])
                self.assertEqual(event['scheduling'],w['executive']['scheduling'])
                if event['lane']=='mission':
                    self.assertEqual(event['detail']['id'],w['focus']['next_mission'])
                self.assertTrue(verify_control(next_state))
                self.assertEqual(project(next_state)['recent_events'][-1]['event_anchor'],fingerprint(event))

    def test_pending_dependency_and_request_redaction(self):
        self.blank(research_limit=0)
        req=dict(id='private-question',kind='knowledge',question='Is confidential object a creature?')
        with UnifiedStore(self.path) as db:db.submit([req])
        w=project(read_state(self.path))
        self.assertEqual(w['executive']['demand']['knowledge'],1)
        self.assertFalse(w['missions'][0]['ready'])
        self.assertEqual(w['missions'][0]['request_anchor'],fingerprint(req))
        self.assertNotIn('confidential object',canonical(w).decode())
        self.assertNotIn('question',set(w['missions'][0]))

    def test_completed_receipts_and_model_relative_distinction(self):
        s=self.done;w=project(s)
        self.assertEqual(w['lifecycle'],'resting')
        self.assertIsNone(w['focus']['next_lane'])
        self.assertEqual(w['components']['mission']['completed'],len(self.requests))
        self.assertEqual(w['components']['expansion']['library_anchor'],fingerprint(s['expansion']['library']))
        self.assertEqual(w['components']['research']['capability_anchor'],w['components']['expansion']['library_anchor'])
        for item in w['missions']:
            m=s['missions'][item['id']]
            self.assertEqual(item['receipt'],m['receipt'])
            self.assertEqual(item['result_status'],m['result']['status'])
            self.assertNotIn('result',item)
        approved=[x for x in s['research']['sources'].values() if x['discovery'] is not None]
        self.assertEqual(w['components']['research']['external_discoveries'],sum(x['origin'] is None for x in approved))
        self.assertEqual(w['components']['research']['model_relative_discoveries'],sum(x['origin'] is not None for x in approved))
        self.assertLessEqual(len(w['recent_events']),MAX_RECENT)
        self.assertEqual(w['recent_events'][0]['action'],max(1,s['actions']-MAX_RECENT+1))
        self.assertEqual(w['recent_events'][-1]['action'],s['actions'])

    def test_detached_view_and_stale_even_without_action(self):
        self.blank();s=read_state(self.path);w=project(s)
        edited=deepcopy(w);edited['components']['mission']['pending']=10
        edited['workspace_anchor']=fingerprint({k:v for k,v in edited.items() if k!='workspace_anchor'})
        with self.assertRaises(ContractError):validate(s,edited)
        self.assertEqual(project(s),w)
        with UnifiedStore(self.path) as db:
            db.submit([self.requests[0]])
            after=db.load()
        self.assertEqual(after['actions'],s['actions'])
        with self.assertRaises(ContractError):validate(after,w)
        self.assertNotEqual(project(after)['workspace_anchor'],w['workspace_anchor'])

    def test_snapshot_reopen_cli_and_chat_identical_anchors(self):
        self.path.write_bytes(self.complete.read_bytes());before=self.path.read_bytes()
        w=project(read_state(self.path))
        run=subprocess.run([sys.executable,'-B','-m','julius','unified','workspace',str(self.path)],
                           check=True,capture_output=True,text=True)
        self.assertEqual(json.loads(run.stdout),w)
        c=Conversations(self.root2/'chat.db',unified=self.path)
        q=c.call({'op':'new'});q=send(c,q,'Cognitive workspace')
        result=q['turns'][-1]
        self.assertEqual(result['kind'],'Cognitive workspace')
        self.assertEqual(result['workspace_anchor'],w['workspace_anchor'])
        self.assertEqual(result['unified_snapshot'],w['checkpoint_anchor'])
        self.assertEqual(result['text'],describe(w))
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(project(read_state(self.path)),w)

    def test_corrupt_rehashed_control_counters_rejected(self):
        self.path.write_bytes(self.complete.read_bytes())
        s=read_state(self.path)
        s['cursor']=(s['cursor']+1)%4
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'executive counter continuity'):read_state(self.path)

    def test_rehashed_boolean_is_not_an_integer_counter(self):
        self.blank()
        s=read_state(self.path)
        s['cursor']=False
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'executive counter continuity'):
            read_state(self.path)

    def test_rehashed_boolean_score_is_not_numeric_score(self):
        self.blank()
        with UnifiedStore(self.path) as db:db.run(self.host,steps=1)
        s=read_state(self.path)
        self.assertEqual(s['trace'][0]['scheduling']['scores']['knowledge'],0)
        s['trace'][0]['scheduling']['scores']['knowledge']=False
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'executive receipt decision'):
            read_state(self.path)

    def test_corrupt_rehashed_receipt_rejected(self):
        self.path.write_bytes(self.complete.read_bytes())
        s=read_state(self.path)
        first=s['trace'][0]
        first['scheduling']['scores'][first['lane']]+=1
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'executive receipt decision'):read_state(self.path)

    def test_fixed_policy_checkpoint_replay(self):
        self.blank(policy='fixed',research_limit=0)
        with UnifiedStore(self.path) as db:
            db.submit([self.requests[0]])
            db.run(self.host,steps=3)
        s=read_state(self.path)
        self.assertEqual(s['policy'],'fixed')
        self.assertTrue(verify_control(s))
        self.assertEqual(project(s)['executive']['policy'],'fixed')

    def test_workspace_does_not_create_missing_checkpoint(self):
        c=Conversations(self.root2/'chat.db',unified=self.path)
        q=c.call({'op':'new'});q=send(c,q,'Cognitive workspace')
        self.assertEqual(q['turns'][-1]['kind'],'Unavailable')
        self.assertFalse(self.path.exists())

    def test_rollback_does_not_publish_speculative_workspace(self):
        self.blank()
        with UnifiedStore(self.path) as db:
            before=project(db.load());original=unified.step
            def fail(s,h,memo):
                original(s,h,memo)
                raise RuntimeError('abort after action')
            with patch('julius.unified.step',side_effect=fail),self.assertRaises(RuntimeError):
                db.run(self.host,steps=1)
            self.assertEqual(project(db.load()),before)
        self.assertEqual(project(read_state(self.path)),before)


if __name__=='__main__':unittest.main()
