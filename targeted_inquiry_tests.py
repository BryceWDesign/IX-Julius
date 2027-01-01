"""Actual native question selection, acquisition, boundaries, and replay controls."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import knowledge,unified
from julius.core import canonical,fingerprint,ContractError
from julius.unified_store import UnifiedStore,read_state,decode
from julius.targeted_inquiry import (forecast,project,history,goals,audit,
                                     MAX_INQUIRY_ACTIONS,MAX_RUN_STEPS)
from julius.cognitive_workspace import project as workspace
from julius.conversation import Conversations
from julius.metacognition import project as reflection
from knowledge_tests import corpus,typed
from unified_fixture import make_fixture

Q='What is the color of artifact847?'


def sem(name='question',q=Q):
    return dict(id=name,kind='semantic',question=q)


class InquiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.base,_,_=make_fixture(Path(cls.temp.name)/'base')
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/'state.db'

    def host(self,rows):
        root=self.root/'sources';root.mkdir(exist_ok=True)
        return unified.Hosts(corpus(root,rows),self.base.curriculum,self.base.world)

    def init(self,h,seed_steps=0,requests=(),policy='fixed'):
        k=knowledge.initial(h.corpus,mode='scheduled') if seed_steps else None
        for _ in range(seed_steps):self.assertTrue(knowledge.step(k,h.corpus))
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0,knowledge_seed=k,policy=policy)
            if requests:db.submit(list(requests))
        return read_state(self.path)

    def invoke(self,h,n=1):
        with UnifiedStore(self.path) as db:return db.inquire(h,steps=n)

    def two_colors(self):
        return self.host([
            ('a.txt','one',['The color of artifact847 is red.']),
            ('b.txt','two',['The color of artifact847 is blue.']),
            ('c.txt','three',['The size of artifact847 is large.','Box is a container.']),
        ])

    def test_unanswered_mission_guides_actual_evidence_acquisition(self):
        h=self.two_colors();s=self.init(h,requests=[sem()])
        p=project(s,h);self.assertEqual(p['selected']['passage'],'a:1:0')
        self.assertEqual(p['selected']['goal']['assessment']['status'],'unknown')
        self.assertEqual(s['knowledge']['evidence'],[])
        result=self.invoke(h,2);s=read_state(self.path)
        self.assertEqual(result['actions_this_run'],2)
        self.assertEqual([t['lane'] for t in s['trace']],['knowledge','knowledge'])
        self.assertEqual(s['missions']['question']['status'],'pending')
        self.assertEqual(s['knowledge']['seen'],['a:1:0','b:1:0'])
        self.assertEqual([t['inquiry']['outcome'] for t in s['trace']],['new_evidence','conflict_detected'])
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'disputed')
        self.assertEqual(audit(s,h)['verified_actions'],2)
        with UnifiedStore(self.path) as db:db.run(h,steps=1,planned=True)
        self.assertEqual(read_state(self.path)['missions']['question']['result']['status'],'disputed')

    def test_earlier_answer_immutable_and_later_review_integrates(self):
        h=self.two_colors();self.init(h,requests=[sem()])
        with UnifiedStore(self.path) as db:db.run(h,steps=1,planned=True)
        original=read_state(self.path)['missions']['question']
        self.assertEqual(original['result']['status'],'unknown')
        self.invoke(h,2);s=read_state(self.path)
        self.assertEqual(s['missions']['question'],original)
        self.assertEqual(reflection(s)['rows'][0]['recommendation'],'review_candidate')
        with UnifiedStore(self.path) as db:
            queued=db.queue_reviews()['queued']
            self.assertEqual(len(queued),1)
            db.run(h,steps=16,planned=True)
        final=read_state(self.path)
        self.assertEqual(final['missions']['question'],original)
        self.assertEqual(reflection(final)['rows'][0]['effective']['status'],'disputed')
        self.assertEqual(audit(final,h)['verified_actions'],2)

    def test_independent_origin_preferred_over_same_group(self):
        h=self.host([
            ('a.txt','one',['The color of artifact847 is red.']),
            ('b.jsonl','one',[typed('artifact847','attribute:color','red',evidence='Same observer recollection.')]),
            ('c.jsonl','two',[typed('artifact847','attribute:color','red',evidence='Separate observer measurement.')])
        ])
        s=self.init(h,1,[sem()]);p=forecast(s,h)
        self.assertEqual(p['selected']['passage'],'c:1:0')
        self.assertEqual(p['selected']['rank'][3],1)
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'corroborated')
        p=forecast(s,h)
        self.assertEqual(p['selected']['passage'],'b:1:0')
        self.assertEqual(p['selected']['goal']['purpose'],'coverage_audit')

    def test_memory_generates_related_question_without_mission(self):
        h=self.host([
            ('a.txt','one',['Zorfin is a flier.']),
            ('b.txt','two',['Flier means a flying creature.']),
            ('c.txt','three',['Rain is a process.'])
        ])
        s=self.init(h,1)
        self.assertEqual(s['missions'],{})
        p=forecast(s,h)
        self.assertEqual(p['selected']['goal']['question'],'Define flier')
        self.assertEqual(p['selected']['goal']['origin']['kind'],'related')
        self.assertEqual(p['selected']['goal']['assessment']['status'],'unknown')
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(s['missions'],{})
        self.assertEqual(knowledge.query(s['knowledge'],'Define flier')['status'],'provisional')
        self.assertEqual(history(s)['history'][0]['outcome'],'new_evidence')
        self.assertEqual(forecast(s,h)['reason'],'no_target')

    def test_uncertain_memory_claim_generates_corroboration_question(self):
        h=self.host([
            ('a.txt','one',['The color of artifact847 is red.']),
            ('b.jsonl','two',[typed('artifact847','attribute:color','red',evidence='Independent spectrometer reading.')])
        ])
        s=self.init(h,1)
        p=forecast(s,h)
        self.assertEqual(p['selected']['goal']['origin']['kind'],'memory')
        self.assertEqual(p['selected']['goal']['purpose'],'seek_independent_support')
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(history(s)['history'][0]['outcome'],'support_status_changed')
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'corroborated')

    def test_current_dispute_prioritized_among_mission_goals(self):
        h=self.host([
            ('a.txt','one',['The color of artifact847 is red.']),
            ('b.txt','two',['The color of artifact847 is blue.']),
            ('c.txt','three',['The color of artifact847 is green.']),
            ('d.txt','four',['The color of artifact849 is amber.']),
        ])
        s=self.init(h,2,[sem('unknown','What is the color of artifact849?'),sem('disputed')])
        p=forecast(s,h)
        self.assertEqual(p['selected']['goal']['origin']['id'],'disputed')
        self.assertEqual(p['selected']['goal']['purpose'],'compare_conflict')
        self.invoke(h)
        self.assertEqual(forecast(read_state(self.path),h)['selected']['goal']['origin']['id'],'unknown')

    def test_scope_and_relation_lexical_filters(self):
        h=self.host([
            ('a.jsonl','a',[typed('artifact847','attribute:color','green')]),
            ('b.jsonl','b',[typed('artifact847','attribute:size','large',scope='lab-alpha')]),
            ('c.jsonl','c',[typed('artifact847','attribute:color','red',scope='lab-alpha')]),
        ])
        q=Q+' | scope=lab-alpha'
        s=self.init(h,requests=[dict(id='scope',kind='knowledge',question=q)])
        p=forecast(s,h);self.assertEqual(p['selected']['passage'],'c:1:0')
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(knowledge.query(s['knowledge'],q)['status'],'provisional')
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'unknown')
        self.assertEqual(forecast(s,h)['reason'],'no_target')

    def test_untrusted_lexical_hit_does_not_create_evidence(self):
        h=self.host([
            ('a.txt','one',['Perhaps the color of artifact847 is orange.']),
            ('b.txt','two',['The color of artifact847 is red.']),
        ])
        self.init(h,requests=[sem()])
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(s['knowledge']['seen'],['a:1:0'])
        self.assertEqual(s['knowledge']['evidence'],[])
        self.assertEqual(history(s)['history'][0]['outcome'],'no_relevant_change')
        self.invoke(h);s=read_state(self.path)
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'provisional')

    def test_no_goal_no_target_zero_budget_and_readonly(self):
        h=self.two_colors();s=self.init(h)
        before=self.path.read_bytes()
        self.assertEqual(project(s,h)['reason'],'no_target')
        self.assertEqual(self.invoke(h,3)['actions_this_run'],0)
        self.assertEqual(self.path.read_bytes(),before)
        with UnifiedStore(self.path) as db:
            db.submit([sem('unsupported','How could a unicorn build a castle?')])
        self.assertEqual(self.invoke(h,2)['actions_this_run'],0)
        with UnifiedStore(self.path) as db:db.submit([sem()])
        before=self.path.read_bytes()
        self.assertEqual(self.invoke(h,0)['actions_this_run'],0)
        self.assertEqual(self.path.read_bytes(),before)

    def test_explicit_bounds_and_lifetime_pause(self):
        h=self.two_colors();self.init(h,requests=[sem()])
        self.assertEqual(MAX_RUN_STEPS,32)
        self.assertEqual(MAX_INQUIRY_ACTIONS,64)
        with UnifiedStore(self.path) as db:
            for n in (-1,33,True):
                with self.assertRaises(ContractError):db.inquire(h,steps=n)
            with patch('julius.targeted_inquiry.MAX_INQUIRY_ACTIONS',1):
                self.assertEqual(db.inquire(h,steps=3)['actions_this_run'],1)
                before=canonical(db.load())
                self.assertEqual(db.inquire(h,steps=2)['stop_reason'],'inquiry_budget')
                self.assertEqual(canonical(db.load()),before)
        self.assertEqual(read_state(self.path)['actions'],1)

    def test_revoke_import_excludes_withdrawn_passage(self):
        h=self.two_colors()
        from julius.knowledge_store import KnowledgeStore
        with KnowledgeStore(self.root/'knowledge.db') as kd:
            kd.run(h.corpus,steps=1,mode='scheduled')
            kd.revoke('b','Observer withdrew the source.')
            k=kd.load()
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0,knowledge_seed=k)
            db.submit([sem()])
            before=canonical(db.load())
            self.assertEqual(db.inquire(h,steps=2)['actions_this_run'],0)
            self.assertEqual(canonical(db.load()),before)
        self.assertEqual(knowledge.query(read_state(self.path)['knowledge'],Q)['status'],'provisional')

    def test_transaction_rollback_on_failed_observation(self):
        h=self.two_colors();self.init(h,requests=[sem()])
        before=self.path.read_bytes();original=knowledge.step
        def fail(*args,**kw):
            original(*args,**kw)
            raise RuntimeError('forced interruption')
        with UnifiedStore(self.path) as db:
            with patch('julius.knowledge.step',side_effect=fail):
                with self.assertRaisesRegex(RuntimeError,'forced interruption'):db.inquire(h,steps=1)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.invoke(h)['actions_this_run'],1)

    def test_offline_replay_rejects_forged_receipt_and_removed_marker(self):
        h=self.two_colors();self.init(h,requests=[sem()]);self.invoke(h)
        s=read_state(self.path)
        bad=deepcopy(s);bad['trace'][0]['inquiry']['after']['status']='corroborated'
        with self.assertRaisesRegex(ContractError,'inquiry evidence transition replay'):
            decode((canonical(bad),fingerprint(bad)))
        bad=deepcopy(s);del bad['trace'][0]['inquiry'];del bad['trace'][0]['scheduling']['admission']
        with self.assertRaisesRegex(ContractError,'inquiry acquisition inventory'):
            decode((canonical(bad),fingerprint(bad)))

    def test_host_audit_checks_ranking_beyond_offline_bookkeeping(self):
        h=self.two_colors();self.init(h,requests=[sem()]);self.invoke(h)
        s=read_state(self.path)
        bad=deepcopy(s);bad['trace'][0]['inquiry']['selected']['rank'][1]=1
        # Type/anchor/transition consistency alone cannot inspect unread text.
        decode((canonical(bad),fingerprint(bad)))
        with self.assertRaisesRegex(ContractError,'inquiry host ranking replay'):audit(bad,h)

    def test_late_submission_and_mixed_foreground_modes_replay(self):
        h=self.two_colors();self.init(h,requests=[sem()])
        self.invoke(h)
        with UnifiedStore(self.path) as db:
            db.submit([sem('later','What is the size of artifact847?')])
            db.run(h,steps=1,planned=True,priorities=['question'])
            db.inquire(h,steps=2)
            db.run(h,steps=2,regulated=True)
        s=read_state(self.path)
        self.assertEqual(audit(s,h)['verified_actions'],3)
        self.assertEqual(s['missions']['question']['result']['status'],'provisional')
        self.assertEqual(knowledge.query(s['knowledge'],Q)['status'],'disputed')
        self.assertEqual(s['missions']['later']['result']['status'],'provisional')

    def test_readonly_history_workspace_chat_and_cli(self):
        h=self.two_colors();self.init(h,requests=[sem()]);self.invoke(h)
        s=read_state(self.path);before=self.path.read_bytes();v=history(s)
        self.assertEqual(workspace(s)['inquiry']['actions'],1)
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','inquiry-history',str(self.path)])
        self.assertEqual(json.loads(raw),v)
        c=Conversations(self.root/'chat.db',unified=self.path);chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text='Inquiry status'))
        self.assertIn('unknown to provisional',chat['turns'][-1]['text'])
        self.assertEqual(chat['turns'][-1]['inquiry_actions'],1)
        self.assertEqual(self.path.read_bytes(),before)

    def test_source_identity_mismatch_and_corrupt_source(self):
        h=self.two_colors();self.init(h,requests=[sem()])
        # Changed bytes never become a valid authorized source under the manifest.
        from julius.knowledge_sources import Corpus
        p=self.root/'sources'/'a.txt'
        p.write_text('The color of artifact847 is green.')
        with self.assertRaises(ContractError):Corpus(h.corpus.manifest)
        with self.assertRaises(ContractError):
            self.invoke(self.base)

    def test_imported_inquiry_history_keeps_original_lineage(self):
        h=self.two_colors();self.init(h,requests=[sem()]);self.invoke(h)
        old=read_state(self.path)
        other=self.root/'another.db'
        with UnifiedStore(other) as db:
            db.initialize(h,research_limit=0,knowledge_seed=old['knowledge'])
            self.assertEqual(history(db.load())['actions'],0)
            db.submit([sem()])
            db.inquire(h,steps=1)
            final=db.load()
        self.assertEqual(history(final)['actions'],1)
        self.assertEqual(audit(final,h)['verified_actions'],1)
        self.assertEqual(final['knowledge']['trace'][:len(old['knowledge']['trace'])],
                         old['knowledge']['trace'])
        self.assertEqual(knowledge.query(final['knowledge'],Q)['status'],'disputed')

    def test_internal_goal_cap_and_explicit_priority(self):
        h=self.host([('a.jsonl','one',[typed('object'+str(i),'attribute:color','red')
                                      for i in range(140)]),
                     ('b.txt','two',['The color of artifact847 is amber.'])])
        s=self.init(h,140,[sem()])
        rows=goals(s)
        self.assertEqual(len(rows),128)
        self.assertEqual(rows[0]['origin']['kind'],'mission')
        self.assertEqual(forecast(s,h)['selected']['goal']['origin']['id'],'question')

    def test_taxonomy_bridge_recruits_actual_intermediate_questions(self):
        h=self.host([
            ('a.jsonl','one',[typed('artifact847','is_a','midclass',evidence='First classification.')]),
            ('b.jsonl','two',[typed('artifact847','is_a','midclass',evidence='Second classification.')]),
            ('c.jsonl','three',[typed('midclass','is_a','targetclass',evidence='First taxonomy.')]),
            ('d.jsonl','four',[typed('midclass','is_a','targetclass',evidence='Second taxonomy.')]),
            ('e.txt','five',['The color of artifact847 is green.','The size of artifact847 is small.'])
        ])
        q='Is artifact847 a targetclass?'
        self.init(h,requests=[dict(id='chain',kind='knowledge',question=q)])
        self.invoke(h,4);s=read_state(self.path)
        self.assertEqual(knowledge.query(s['knowledge'],q)['status'],'inferred')
        self.assertEqual(set(s['knowledge']['seen']),{'a:1:0','b:1:0','c:1:0','d:1:0'})
        events=history(s)['history']
        bridges=[t['selected']['goal'] for t in events if t['selected']['goal']['origin']['kind']=='bridge']
        self.assertTrue(any(g['question']=='Is midclass a targetclass?' for g in bridges))
        self.assertTrue(any(g['question']=='Is artifact847 a midclass?' for g in bridges))
        self.assertEqual(audit(s,h)['verified_actions'],4)

    def test_disputed_premise_does_not_spawn_positive_bridge(self):
        h=self.host([
            ('a.jsonl','one',[typed('artifact847','is_a','midclass',evidence='First report.')]),
            ('b.jsonl','two',[typed('artifact847','is_a','midclass',polarity=False,evidence='Negative report.')]),
            ('c.jsonl','three',[typed('midclass','is_a','targetclass',evidence='Taxonomy report.')])
        ])
        s=self.init(h,2,[dict(id='chain',kind='knowledge',question='Is artifact847 a targetclass?')])
        rows=goals(s)
        self.assertFalse(any(g['origin']['kind']=='bridge' and g['question']=='Is midclass a targetclass?' for g in rows))
        self.assertEqual(knowledge.query(s['knowledge'],'Is artifact847 a midclass?')['status'],'disputed')

    def test_parser_shared_with_query(self):
        s=knowledge.query_spec('What is the COLOR of Artifact847? | scope=LAB-ALPHA')
        self.assertEqual(s,dict(subject='artifact847',relation='attribute:color',object=None,scope='lab-alpha'))
        self.assertEqual(knowledge.query_spec('Is Zorfin a flier?')['object'],'flier')
        self.assertIsNone(knowledge.query_spec('How is this possible?'))


if __name__=='__main__':unittest.main()
