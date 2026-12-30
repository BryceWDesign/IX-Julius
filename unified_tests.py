"""Actual cooperative-runtime, boundary, failure and replay checks."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from unittest.mock import patch

from julius import unified
from julius.core import ContractError,canonical,fingerprint
from julius.unified_compute import ComputeMemo,CURRENT
from julius.unified_store import UnifiedStore,read_state,parts
from julius.expansion_programs import solve
from julius.conversation import Conversations
from julius.bundled import infer
from dialogue_tests import send
from unified_fixture import make_fixture


class MemoTests(unittest.TestCase):
    def setUp(self):
        self.rows=[[[0,1],1],[[2,3],5],[[4,0],4],[[1,9],10]]

    def test_exact_semantics_and_avoided_work(self):
        base=solve('numeric',[2],self.rows,mode='native')
        cache=ComputeMemo()
        with cache.scope():
            first=solve('numeric',[2],self.rows,mode='native')
            second=solve('numeric',[2],self.rows,mode='native')
        self.assertEqual(base,first);self.assertEqual(first,second)
        stats=cache.stats()
        self.assertEqual((stats['calls'],stats['hits'],stats['misses']),(2,1,1))
        self.assertEqual(stats['logical_candidates'],2*stats['executed_candidates'])
        self.assertEqual(stats['logical_fit_rows'],2*stats['executed_fit_rows'])
        self.assertIsNone(CURRENT.get())

    def test_key_changes_with_observations_budget_mode_and_schema_type(self):
        c=ComputeMemo()
        changed=deepcopy(self.rows);changed[0][1]=9
        with c.scope():
            solve('numeric',[2],self.rows,mode='native')
            solve('numeric',[2],changed,mode='native')
            solve('numeric',[2],self.rows,mode='native',budget=100)
            solve('numeric',[2],self.rows,mode='adaptive')
            solve('numeric',(2,),self.rows,mode='native')
        self.assertEqual(c.stats()['hits'],0)
        self.assertEqual(c.stats()['misses'],5)

    def test_result_mutation_does_not_poison_cache(self):
        c=ComputeMemo()
        with c.scope():
            a=solve('numeric',[2],self.rows,mode='native');before=deepcopy(a)
            a['models'].clear()
            b=solve('numeric',[2],self.rows,mode='native')
        self.assertEqual(before,b);self.assertTrue(b['models'])

    def test_capacity_and_bypass(self):
        small=ComputeMemo(entries=1,byte_limit=100)
        with small.scope():
            solve('numeric',[2],self.rows,mode='native')
            solve('numeric',[2],self.rows,mode='native')
        self.assertEqual(small.stats()['entries'],0)
        self.assertEqual(small.stats()['bypasses'],2)

    def test_lru_eviction(self):
        c=ComputeMemo(entries=1,byte_limit=2_000_000)
        with c.scope():
            solve('numeric',[2],self.rows,mode='native')
            solve('numeric',[2],self.rows,mode='adaptive')
            solve('numeric',[2],self.rows,mode='native')
        self.assertEqual(c.stats()['evictions'],2)
        self.assertEqual(c.stats()['entries'],1)
        self.assertEqual(c.stats()['hits'],0)

    def test_disabled_exact_control(self):
        c=ComputeMemo(enabled=False)
        with c.scope():
            a=solve('numeric',[2],self.rows,mode='native')
            b=solve('numeric',[2],self.rows,mode='native')
        self.assertEqual(a,b)
        s=c.stats()
        self.assertEqual(s['hits'],0)
        self.assertEqual(s['executed_fit_rows'],s['logical_fit_rows'])

    def test_scope_restored_after_exception(self):
        c=ComputeMemo()
        with self.assertRaises(RuntimeError):
            with c.scope():
                self.assertIs(CURRENT.get(),c)
                raise RuntimeError('injected')
        self.assertIsNone(CURRENT.get())


class UnifiedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        cls.host,cls.requests,cls.oracle=make_fixture(cls.root/'source')
        # Real autonomous run through all of the original engines.
        cls.full=cls.root/'completed.db'
        with UnifiedStore(cls.full) as db:
            db.initialize(cls.host,research_limit=8,per_source=3,internal_limit=2)
            db.submit(cls.requests)
            cls.report=db.run(cls.host,steps=256,seconds=120)
            cls.state=db.load()

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def setUp(self):
        self.work=tempfile.TemporaryDirectory();self.addCleanup(self.work.cleanup)
        self.path=Path(self.work.name)/'u.db'

    def blank(self,**kw):
        with UnifiedStore(self.path) as db:db.initialize(self.host,**kw)
        return self.path

    def copy_full(self):
        self.path.write_bytes(self.full.read_bytes());return self.path

    def test_coordinator_executes_all_native_lanes(self):
        self.assertEqual(set(self.report['lane_counts']),set(unified.LANES))
        self.assertEqual(self.report['stop_reason'],'resting')
        self.assertEqual(self.state['expansion']['round'],3)
        self.assertEqual(len(self.state['expansion']['library']),4)
        self.assertEqual(self.state['research']['capability_anchor'],fingerprint(self.state['expansion']['library']))
        handoffs=[t for t in self.state['trace'] if 'handoff' in t]
        self.assertEqual(len(handoffs),1)
        self.assertEqual(handoffs[0]['handoff']['library_anchor'],self.state['research']['capability_anchor'])

    def test_actual_mission_oracles(self):
        for name,expected in self.oracle.items():
            with self.subTest(name=name):
                m=self.state['missions'][name];self.assertEqual(m['status'],'complete')
                if 'values' in expected:
                    self.assertEqual([p['answer'] for p in m['result']['predictions']],expected['values'])
                else:self.assertEqual(m['result']['status'],expected['status'])

    def test_independent_gate_preserved(self):
        e=self.state['expansion']
        self.assertFalse(e['trace'][-1]['accepted'])
        self.assertEqual(e['trace'][-1]['prior'],e['trace'][-1]['next'])
        self.assertTrue(all(r['accepted']==(r['gate']['fresh']['newly_solved']>0 and r['gate']['fresh']['gains']>0
                         and not any(v['losses'] or v['new_errors'] for v in r['gate'].values()))
                         for t in e['trace'] for r in t['reviews']))

    def test_actual_cache_reuse_without_lost_missions(self):
        c=self.state['compute']
        self.assertGreater(c['hits'],0)
        self.assertGreater(c['logical_fit_rows'],c['executed_fit_rows'])
        self.assertGreater(c['logical_candidates'],c['executed_candidates'])

    def test_scheduler_aging_fairness(self):
        wait=dict.fromkeys(unified.LANES,0)
        for e in self.state['trace']:
            for lane in unified.LANES:
                wait[lane]=wait[lane]+1 if lane in e['scheduling']['eligible'] and lane!=e['lane'] else 0
                self.assertLessEqual(wait[lane],unified.FAIR_AGE+len(unified.LANES)-1)

    def test_read_snapshot_and_receipts(self):
        s=read_state(self.full)
        k,e=parts(s)
        self.assertEqual(k.checkpoint_anchor,e.checkpoint_anchor)
        self.assertEqual(k.checkpoint_anchor,fingerprint(s))
        for m in s['missions'].values():
            self.assertEqual(m['receipt'],fingerprint([m['request'],m['source_anchor'],m['result'],m['completed_at']]))

    def test_atomic_batch_rejects_extra_target_label_and_duplicate(self):
        self.blank()
        bad=deepcopy(self.requests[0]);bad['expected']=37
        with UnifiedStore(self.path) as db:
            before=fingerprint(db.load())
            with self.assertRaises(ContractError):db.submit([self.requests[0],bad])
            self.assertEqual(before,fingerprint(db.load()))
            with self.assertRaises(ContractError):db.submit([self.requests[0],self.requests[0]])
            self.assertEqual(before,fingerprint(db.load()))

    def test_training_target_overlap_rejected(self):
        self.blank();r=deepcopy(self.requests[0]);r['targets']=[r['train'][0][0]]
        with UnifiedStore(self.path) as db:
            with self.assertRaises(ContractError):db.submit([r])
            self.assertFalse(db.load()['missions'])

    def test_pause_resume_and_pinned_host(self):
        self.blank(policy='fixed',research_limit=3,per_source=3,internal_limit=1)
        with UnifiedStore(self.path) as db:
            out=db.run(self.host,steps=2);self.assertEqual(out['actions_this_run'],2)
        before=read_state(self.path)
        with UnifiedStore(self.path) as db:
            out=db.run(self.host,steps=2);self.assertEqual(out['actions'],4)
            after=db.load()
        self.assertEqual(before['trace'],after['trace'][:2])

    def test_changed_host_rejected(self):
        self.blank()
        alt,_,_=make_fixture(Path(self.work.name)/'alt',73116)
        with UnifiedStore(self.path) as db:
            before=fingerprint(db.load())
            with self.assertRaises(ContractError):db.run(alt,steps=1)
            self.assertEqual(before,fingerprint(db.load()))

    def test_atomic_action_rollback(self):
        self.blank()
        with UnifiedStore(self.path) as db:
            before=fingerprint(db.load())
            original=unified.step
            def fail(s,h,memo):
                original(s,h,memo)
                raise RuntimeError('injected after computation, before commit')
            with patch('julius.unified.step',side_effect=fail),self.assertRaises(RuntimeError):
                db.run(self.host,steps=1)
            self.assertEqual(before,fingerprint(db.load()))
            self.assertEqual(db.run(self.host,steps=1)['actions'],1)

    def test_invalid_checkpoint_type_rejected_without_mutation(self):
        c=Conversations(self.path);c.call({'op':'new'})
        before=self.path.read_bytes()
        with self.assertRaises(ContractError):UnifiedStore(self.path)
        self.assertEqual(before,self.path.read_bytes())

    def test_corrupt_checkpoint_rejected(self):
        self.copy_full()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE unified_state SET anchor='invalid'")
        with self.assertRaises(ContractError):read_state(self.path)

    def test_receipt_tamper_with_rehashed_outer_state_rejected(self):
        self.copy_full();s=read_state(self.path)
        first=next(iter(s['missions'].values()));first['result']['status']='fabricated'
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE unified_state SET body=?,anchor=?',(canonical(s),fingerprint(s)))
        with self.assertRaises(ContractError):read_state(self.path)

    def test_research_withheld_when_budget_zero(self):
        self.blank(research_limit=0)
        req=next(r for r in self.requests if r['kind']=='research')
        with UnifiedStore(self.path) as db:
            db.submit([req]);db.run(self.host,steps=1,stop_on_missions=True)
            m=db.load()['missions'][req['id']]
        self.assertEqual(m['result']['status'],'withheld')
        self.assertIsNone(m['result']['predictions'][0]['answer'])

    def test_no_background_work(self):
        self.blank()
        before=read_state(self.path)
        self.assertEqual(before['actions'],0)
        self.assertEqual(before['expansion']['round'],0)
        self.assertEqual(before['knowledge']['seen'],[])
        self.assertIsNone(before['research'])

    def test_stop_when_missions_complete(self):
        self.blank(research_limit=0)
        with UnifiedStore(self.path) as db:
            out=db.run(self.host,steps=3,stop_on_missions=True)
        self.assertEqual(out['actions_this_run'],0)
        self.assertEqual(out['stop_reason'],'missions_complete')

    def test_chat_reads_unified_snapshot_and_uses_library(self):
        self.copy_full();before=hashlib.sha256(self.path.read_bytes()).hexdigest()
        c=Conversations(Path(self.work.name)/'chat.db',unified=self.path);q=c.call({'op':'new'})
        a=send(c,q,'Is object73115 a creature?')
        self.assertEqual(a['status'],'inferred')
        self.assertTrue(any('Coherent unified checkpoint' in e for e in a['evidence']))
        self.assertEqual(send(c,q,'Unified status')['kind'],'Unified runtime')
        self.assertEqual(send(c,q,'Research: calibration')['status'],'recorded')
        self.assertEqual(send(c,q,'Mission: numeric-0')['status'],'answered')
        req=self.requests[0]
        send(c,q,'Learn a numeric pattern called imported')
        for x,y in req['train']:send(c,q,'For '+' and '.join(map(str,x))+' it gives '+str(y))
        x=req['targets'][0]
        first=send(c,q,'What does it give for '+' and '.join(map(str,x))+'?')
        second=send(c,q,'What does it give for '+' and '.join(map(str,x))+'?')
        self.assertEqual(first['text'],second['text'])
        self.assertIn('predict '+str(self.oracle[req['id']]['values'][0]),first['text'])
        self.assertEqual(c.memo.stats()['hits'],1)
        self.assertEqual(before,hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_chat_source_exclusivity_and_missing_checkpoint(self):
        self.blank()
        with self.assertRaises(ContractError):
            Conversations(Path(self.work.name)/'chat.db',knowledge=self.full,unified=self.path)
        with self.assertRaises(ContractError):
            Conversations(self.path,unified=self.path)
        c=Conversations(Path(self.work.name)/'chat.db',unified=Path(self.work.name)/'missing.db')
        q=c.call({'op':'new'})
        self.assertEqual(send(c,q,'Unified status')['kind'],'Unavailable')
        self.assertFalse((Path(self.work.name)/'missing.db').exists())

    def test_explicit_import_real_checkpoints_preserves_states(self):
        from julius.knowledge_store import KnowledgeStore,read_state as read_knowledge
        from julius.expansion_store import ExpansionStore,read_state as read_expansion
        from julius.asc_store import ResearchStore
        from julius.unified_store import read_research_seed
        root=Path(self.work.name)
        k,e,r=[root/n for n in ('k.db','e.db','r.db')]
        with KnowledgeStore(k) as db:
            db.save(self.state['knowledge']);db.db.commit()
        with ExpansionStore(e) as db:
            db.save(self.state['expansion']);db.db.commit()
        with ResearchStore(r) as db:db.save(self.state['research'])
        before=[p.read_bytes() for p in (k,e,r)]
        with UnifiedStore(self.path) as db:
            out=db.initialize(self.host,research_limit=8,per_source=3,internal_limit=2,
                    knowledge_seed=read_knowledge(k),expansion_seed=read_expansion(e),
                    research_seed=read_research_seed(r))
            self.assertEqual(set(out['imports']),{'knowledge','expansion','research'})
            self.assertEqual(db.load()['research'],self.state['research'])
            self.assertEqual(db.load()['knowledge'],self.state['knowledge'])
            self.assertEqual(db.load()['expansion'],self.state['expansion'])
            self.assertEqual(db.run(self.host,steps=10)['actions_this_run'],0)
        self.assertEqual(before,[p.read_bytes() for p in (k,e,r)])

    def test_import_revoked_source_does_not_reacquire(self):
        from julius.knowledge_store import KnowledgeStore,read_state as read_knowledge
        k=Path(self.work.name)/'knowledge.db'
        with KnowledgeStore(k) as db:
            db.run(self.host.corpus,steps=1)
            db.revoke('b','withdrawn')
        seed=read_knowledge(k)
        with UnifiedStore(self.path) as db:
            db.initialize(self.host,knowledge_seed=seed,research_limit=0,
                          expansion_seed=self.state['expansion'])
            db.run(self.host,steps=100)
            s=db.load()
        self.assertTrue(unified.knowledge_done(s))
        self.assertEqual(s['knowledge']['revoked'],{'b':'withdrawn'})
        self.assertFalse(any(key.startswith('b:') and key not in seed['seen'] for key in s['knowledge']['seen']))

    def test_import_rejects_incompatible_or_unpinned_state(self):
        with UnifiedStore(self.path) as db:
            with self.assertRaises(ContractError):db.initialize(self.host,research_seed=self.state['research'])
            self.assertIsNone(db.load())
            tampered=deepcopy(self.state['knowledge']);tampered['evidence'][0]['text']='untrue replacement'
            with self.assertRaises(ContractError):db.initialize(self.host,knowledge_seed=tampered)
            self.assertIsNone(db.load())

    def test_live_integrated_mission_preserves_real_engine_validation(self):
        self.blank(research_limit=0)
        request=json.loads(Path('example-bits.json').read_bytes())
        with UnifiedStore(self.path) as db:
            db.submit([dict(id='live',kind='integrated',request=request)])
            db.run(self.host,steps=1,stop_on_missions=True)
            m=db.load()['missions']['live']
        self.assertEqual(m['status'],'complete')
        direct=infer(request)
        self.assertEqual({k:v for k,v in m['result'].items() if k!='status'},direct)
        self.assertTrue(any(d['combined'] is not None for d in direct['decisions']))


if __name__=='__main__':unittest.main()
