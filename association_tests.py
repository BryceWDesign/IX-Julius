"""Executable integration, controls, capacity and evidence checks."""
from copy import deepcopy
from contextlib import closing
from pathlib import Path
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import association as a, knowledge, unified
from julius.core import ContractError, canonical, fingerprint
from julius.conversation import Conversations
from julius.cognitive_workspace import project
from julius.unified_store import UnifiedStore,read_state
from knowledge_tests import corpus,typed
from unified_fixture import make_fixture


def source_fixture(root):
    root.mkdir(parents=True)
    two=[
        ('anchor','uses','alpha','general',True),
        ('alpha','part_of','endpoint','general',True),
        ('anchor','uses','zeta','general',True),
        ('zeta','part_of','endpoint','general',True),
        ('endpoint','requires','resource','general',True),
        ('anchor','uses','denied','general',False),
        ('anchor','attribute:color','red','general',True),
        ('anchor','attribute:color','blue','general',True),
        ('anchor','contains','private','other',True),
    ]
    rows=lambda n:[typed(s,r,o,scope=sc,polarity=p,evidence=f'Independent observer {n}: {s} {r} {o}')
                   for s,r,o,sc,p in two]
    return corpus(root,[('first.jsonl','observer-a',rows(1)+[typed('anchor','uses','unsupported')]),
                        ('second.jsonl','observer-b',rows(2))])


def mission(name,cue,target,**kw):
    return dict(id=name,kind='association',cue=cue,target=target,**kw)


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        c=source_fixture(Path(cls.tmp.name)/'sources')
        cls.k=knowledge.initial(c)
        while knowledge.step(cls.k,c): pass
        cls.entries=knowledge.catalog(cls.k)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def retrieve(self,cue,target,**kw):
        return a.retrieve(self.entries,a.request(cue,target,**kw),{})

    def test_shortest_mixed_relation_and_independent_evidence(self):
        r=self.retrieve('ANCHOR','resource')
        self.assertEqual(r['status'],'linked')
        self.assertEqual([e['claim']['relation'] for e in r['path']],['uses','part_of','requires'])
        self.assertEqual([e['destination'] for e in r['path']],['alpha','endpoint','resource'])
        for e in r['path']:
            entry=self.entries[e['claim_id']]
            self.assertEqual(e['claim'],entry['claim'])
            self.assertEqual(len(e['evidence']),2)
            self.assertNotEqual(e['evidence'][0]['group'],e['evidence'][1]['group'])
            self.assertNotEqual(e['evidence'][0]['digest'],e['evidence'][1]['digest'])
        self.assertIn('not entailment',r['interpretation'])

    def test_reverse_is_not_an_inverted_claim(self):
        r=self.retrieve('resource','anchor')
        self.assertEqual(r['status'],'linked')
        self.assertTrue(all(x['direction']=='reverse' for x in r['path']))
        self.assertEqual(r['path'][0]['claim']['subject'],'endpoint')
        self.assertEqual(r['path'][0]['origin'],'resource')

    def test_excluded_provisional_negative_disputed_and_scope(self):
        for target in ('unsupported','denied','red','blue','private','unseen'):
            with self.subTest(target=target):
                self.assertEqual(self.retrieve('anchor',target)['status'],'unknown')
        self.assertEqual(self.retrieve('anchor','private',scope='other')['status'],'linked')

    def test_hop_and_edge_budget_fail_closed(self):
        self.assertEqual(self.retrieve('anchor','resource',max_hops=2)['status'],'unknown')
        r=a.retrieve(self.entries,a.request('anchor','resource'),{},budget=1)
        self.assertEqual((r['status'],r['edge_visits'],r['path']),('withheld',1,[]))
        self.assertTrue(r['search_limited'])

    def test_input_contract(self):
        for args in [('a','a'),('a','b','general',True),('a','b','general',5),('a','b','general',0),
                     ('a'*161,'b'),('a','b','bad\n')]:
            with self.subTest(args=args),self.assertRaises(ContractError):a.request(*args)

    def test_activation_reorders_and_does_not_promote_unsupported(self):
        _,prime,memory=a.evaluate(self.k,a.empty(),a.request('anchor','zeta'),1)
        self.assertEqual(prime['status'],'linked')
        _,r,_=a.evaluate(self.k,memory,a.request('anchor','endpoint'),2)
        self.assertEqual(r['path'][0]['destination'],'zeta')
        self.assertEqual(r['active_links_used'],1)
        excluded=next(k for k,e in self.entries.items() if e['claim']['object']=='unsupported')
        forged=dict(format=a.FORMAT,links={excluded:dict(strength=8,last_action=1)})
        _,r,after=a.evaluate(self.k,forged,a.request('anchor','unsupported'),2)
        self.assertEqual(r['status'],'unknown')
        self.assertEqual(after['links'],{})

    def test_decay_uses_action_clock_not_peeks(self):
        _,r,mem=a.evaluate(self.k,a.empty(),a.request('anchor','zeta'),1)
        key=r['path'][0]['claim_id']
        self.assertEqual(a.effective(mem,4)[key]['strength'],2)
        _,_,after=a.evaluate(self.k,mem,a.request('anchor','missing'),5)
        self.assertEqual(after['links'][key]['last_action'],1)
        self.assertEqual(a.effective(after,8)[key]['strength'],1)
        self.assertEqual(a.effective(after,9),{})

    def test_reinforcement_saturates_and_bounded_eviction(self):
        result={'path':[dict(claim_id=f'link-{i:02d}') for i in range(20)]}
        mem=a.advance(a.empty(),result,1)
        self.assertEqual(len(mem['links']),a.MAX_ACTIVE)
        self.assertEqual(sorted(mem['links']),[f'link-{i:02d}' for i in range(16)])
        for i in range(2,20):mem=a.advance(mem,{'path':[dict(claim_id='link-00')]},i)
        self.assertEqual(mem['links']['link-00']['strength'],a.MAX_STRENGTH)
        self.assertLessEqual(len(mem['links']),a.MAX_ACTIVE)

    def test_revoked_source_cannot_be_rescued_by_activation(self):
        _,r,mem=a.evaluate(self.k,a.empty(),a.request('anchor','resource'),1)
        state=deepcopy(self.k);state['revoked']['second']='withdrawn'
        _,r,new=a.evaluate(state,mem,a.request('anchor','resource'),2)
        self.assertEqual(r['status'],'unknown')
        self.assertEqual(new['links'],{})


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        prior,*_=make_fixture(cls.root/'host')
        cls.host=unified.Hosts(source_fixture(cls.root/'associative'),prior.curriculum,prior.world)
        cls.blank=cls.root/'completed.db'
        with UnifiedStore(cls.blank) as db:
            db.initialize(cls.host,research_limit=0)
            db.run(cls.host,steps=256,seconds=120)
        cls.initial=read_state(cls.blank)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root2=Path(t.name)
        self.path=self.root2/'state.db';shutil.copyfile(self.blank,self.path)

    def run_jobs(self,jobs,steps=64):
        with UnifiedStore(self.path) as db:
            db.submit(jobs);db.run(self.host,steps=steps,seconds=120)
        return read_state(self.path)

    def test_legacy_without_feature_has_no_state_change_on_read(self):
        before=self.path.read_bytes();s=read_state(self.path)
        self.assertNotIn('association_memory',s)
        self.assertNotIn('association',project(s)['components'])
        r=a.peek(s,a.request('anchor','endpoint'))
        self.assertFalse(r['committed']);self.assertEqual(r['path'][0]['destination'],'alpha')
        self.assertEqual(self.path.read_bytes(),before)

    def test_dependency_and_atomic_submission(self):
        path=self.root2/'new.db'
        with UnifiedStore(path) as db:
            db.initialize(self.host,research_limit=0)
            with self.assertRaises(ContractError):
                db.submit([mission('good','anchor','endpoint'),mission('bad','anchor','endpoint',max_hops=True)])
            self.assertEqual(db.load()['missions'],{})
            db.submit([mission('valid','anchor','endpoint')])
            s=db.load();w=project(s)
            self.assertFalse(w['missions'][0]['ready'])
            self.assertEqual(w['executive']['demand']['knowledge'],1)
            self.assertEqual(a.peek(s,a.request('anchor','endpoint'))['status'],'withheld')
            db.run(self.host,steps=256)
        s=read_state(path)
        self.assertGreater(s['missions']['valid']['completed_at'],
                           max(t['action'] for t in s['trace'] if t['lane']=='knowledge'))

    def test_committed_memory_changes_later_retrieval_across_process_reopen(self):
        s=self.run_jobs([mission('prime','anchor','zeta')])
        self.assertEqual(s['missions']['prime']['result']['status'],'linked')
        self.assertEqual(a.view(s)['active_links'],1)
        s=self.run_jobs([mission('test','anchor','endpoint')])
        self.assertEqual(s['missions']['test']['result']['path'][0]['destination'],'zeta')
        self.assertEqual(s['missions']['test']['result']['active_links_used'],1)
        self.assertTrue(a.verify(s))
        self.assertEqual(project(s)['components']['association']['anchor'],fingerprint(s['association_memory']))

    def test_resume_exactly_matches_continuous_commit(self):
        other=self.root2/'other.db';shutil.copyfile(self.path,other)
        jobs=[mission('prime','anchor','zeta'),mission('test','anchor','endpoint'),
              mission('unknown','anchor','unsupported')]
        with UnifiedStore(self.path) as db:
            db.submit(jobs);db.run(self.host,steps=3)
        with UnifiedStore(other) as db:
            db.submit(jobs);db.run(self.host,steps=1)
        with UnifiedStore(other) as db:db.run(self.host,steps=2)
        self.assertEqual(canonical(read_state(self.path)),canonical(read_state(other)))

    def test_cli_chat_same_snapshot_and_foreground_only(self):
        s=self.run_jobs([mission('prime','anchor','zeta')])
        before=self.path.read_bytes()
        r=subprocess.run([sys.executable,'-B','-m','julius','unified','associate',str(self.path),'anchor','endpoint'],
                         check=True,capture_output=True,text=True)
        cli=json.loads(r.stdout)
        c=Conversations(self.root2/'chat.db',unified=self.path,internet=False)
        chat=c.call({'op':'new'})
        chat=c.call(dict(op='send',id=chat['id'],revision=0,text='Associate: anchor | endpoint'))
        turn=chat['turns'][-1]
        self.assertEqual(turn['association'],cli)
        self.assertEqual(turn['unified_snapshot'],fingerprint(s))
        self.assertFalse(cli['committed'])
        chat=c.call(dict(op='send',id=chat['id'],revision=1,text='Association memory'))
        self.assertEqual(chat['turns'][-1]['association_memory'],a.view(s))
        self.assertEqual(self.path.read_bytes(),before)

    def test_rehashed_pending_assoc_request_tampering_rejected(self):
        with UnifiedStore(self.path) as db:
            db.submit([mission('prime','anchor','zeta')])
        s=read_state(self.path);s['missions']['prime']['request']['max_hops']=True
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'association hop limit'):
            read_state(self.path)

    def test_rehashed_memory_tampering_rejected(self):
        s=self.run_jobs([mission('prime','anchor','zeta')])
        link=next(iter(s['association_memory']['links'].values()))
        link['strength']=True
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'association memory replay'):
            read_state(self.path)

    def test_rehashed_result_and_receipt_tampering_rejected(self):
        s=self.run_jobs([mission('prime','anchor','zeta')]);m=s['missions']['prime']
        m['result']['path'][0]['direction']='reverse'
        m['receipt']=fingerprint([m['request'],m['source_anchor'],m['result'],m['completed_at']])
        t=s['trace'][m['completed_at']-1];t['after']=fingerprint(m);t['detail']['receipt']=m['receipt']
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaisesRegex(ContractError,'association result or provenance mismatch'):
            read_state(self.path)

    def test_rollback_does_not_publish_activation(self):
        with UnifiedStore(self.path) as db:
            db.submit([mission('prime','anchor','zeta')]);before=canonical(db.load());step=unified.step
            def fail(s,h,memo):
                step(s,h,memo)
                raise RuntimeError('abort after associative action')
            with patch('julius.unified.step',side_effect=fail),self.assertRaises(RuntimeError):
                db.run(self.host,steps=1)
            self.assertEqual(canonical(db.load()),before)
        self.assertNotIn('association_memory',read_state(self.path))

if __name__=='__main__':unittest.main()
