"""Behavioral checks using actual native acquisitions and replayed worlds."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json, subprocess, sys, tempfile, unittest
from julius import knowledge, unified, evidence_challenge as ec, targeted_inquiry as iq
from julius.core import ContractError, canonical, fingerprint
from julius.unified_store import UnifiedStore, read_state, decode
from julius.cognitive_workspace import project
from julius.conversation import Conversations
from knowledge_tests import corpus
from hypothesis_tests import fact, hyp
from unified_fixture import make_fixture

Q='Is nodea a nodec?'
P='Is nodeb a nodec?'

def rows(weak=2,tail=None,scope='general'):
    seed=[]
    for i in range(4):
        a=[fact('nodea','is_a','nodeb',f'first observation {i}',scope)]
        if i<weak:a.append(fact('nodeb','is_a','nodec',f'last observation {i}',scope))
        seed.append((f'a{i}.jsonl',f'g{i}',a))
    return seed+(tail if tail is not None else [
        ('z2.jsonl','g2',[fact('nodeb','is_a','nodec','last observation 2',scope)]),
        ('z3.jsonl','g3',[fact('nodeb','is_a','nodec','last observation 3',scope)])])

def initialize(h,path,name='hyp',question=Q,withdrawals=2):
    k=knowledge.initial(h.corpus,'scheduled')
    for p in h.corpus.passages.values():
        if p.source.startswith('a'):
            knowledge.step(k,h.corpus,selection=(p,{'kind':'scheduled'}))
    with UnifiedStore(path) as db:
        db.initialize(h,research_limit=0,knowledge_seed=k,policy='adaptive')
        db.submit([hyp(name,question,withdrawals)])
        db.run(h,steps=1,planned=True,priorities=[name])
    return read_state(path)

class EvidenceChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base,_,_=make_fixture(Path(cls.tmp.name)/'base')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.path=self.root/'state.db'
    def host(self,records=None):
        d=self.root/'sources';d.mkdir(exist_ok=True)
        return unified.Hosts(corpus(d,rows() if records is None else records),self.base.curriculum,self.base.world)
    def setup_case(self,records=None,question=Q):
        h=self.host(records);s=initialize(h,self.path,question=question)
        self.assertEqual(s['missions']['hyp']['status'],'complete')
        return h,s
    def run_challenge(self,h,steps=4):
        with UnifiedStore(self.path) as db:return db.challenge(h,'hyp',steps=steps)
    def test_feedback_two_real_acquisitions(self):
        h,s=self.setup_case();p=ec.project(s,h,'hyp')
        self.assertEqual(p['reason'],'dispatch');self.assertEqual(p['selected']['probe']['question'],P)
        self.assertGreater(p['selected']['probe']['contrast'],0)
        r=self.run_challenge(h);after=read_state(self.path)
        self.assertEqual(r['actions_this_run'],2)
        self.assertEqual(r['challenge']['history'][0]['effect'],'minimum_withdrawal_change')
        self.assertEqual(r['challenge']['history'][1]['effect'],'sensitivity_class_changed')
        self.assertEqual(after['missions']['hyp'],s['missions']['hyp'])
        self.assertEqual(after['knowledge']['evidence'][:len(s['knowledge']['evidence'])],s['knowledge']['evidence'])
        self.assertEqual(len(after['knowledge']['evidence']),len(s['knowledge']['evidence'])+2)
        self.assertEqual(ec.audit(after,h)['verified_actions'],2)
    def test_preview_does_not_parse_unread(self):
        h,s=self.setup_case();before=self.path.read_bytes()
        with patch('julius.knowledge.extract',side_effect=AssertionError('unread extraction')):
            p=ec.project(s,h,'hyp')
        self.assertEqual(p['authorization'],'inspection_only');self.assertEqual(p['reason'],'dispatch')
        self.assertEqual(self.path.read_bytes(),before)
    def test_repeat_is_noop(self):
        h,_=self.setup_case();self.run_challenge(h);before=self.path.read_bytes()
        self.assertEqual(self.run_challenge(h)['actions_this_run'],0);self.assertEqual(self.path.read_bytes(),before)
    def test_invariant_with_unread_contrary(self):
        h,s=self.setup_case(rows(4,[('z.jsonl','g4',[fact('nodeb','is_a','nodec','negative',polarity=False)])]))
        self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'invariant_within_bound')
        self.assertEqual(self.run_challenge(h)['actions_this_run'],0)
        self.assertEqual(len(read_state(self.path)['knowledge']['seen']),8)
    def test_real_negative_changes_verdict(self):
        h,s=self.setup_case(rows(tail=[('z.jsonl','g4',[fact('nodeb','is_a','nodec','negative',polarity=False)])]))
        r=self.run_challenge(h);a=read_state(self.path)
        self.assertEqual(r['actions_this_run'],1);self.assertEqual(r['challenge']['history'][0]['effect'],'actual_verdict_changed')
        self.assertFalse(a['knowledge']['evidence'][-1]['claim']['polarity'])
        self.assertEqual(a['missions']['hyp'],s['missions']['hyp'])
    def test_lexical_decoy_does_not_create_evidence(self):
        h,s=self.setup_case(rows(tail=[('b.txt','g4',['Perhaps nodeb is a nodec.']),
          ('z.jsonl','g5',[fact('nodeb','is_a','nodec','independent third')])]))
        r=self.run_challenge(h);a=read_state(self.path)
        self.assertEqual(r['actions_this_run'],2)
        self.assertEqual(r['challenge']['history'][0]['effect'],'no_relevant_change')
        self.assertEqual(len(a['knowledge']['evidence']),len(s['knowledge']['evidence'])+1)
    def test_no_relevant_evidence(self):
        h,s=self.setup_case(question='Is unrelated a missing?')
        self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'no_relevant_evidence')
        self.assertEqual(self.run_challenge(h)['actions_this_run'],0)
    def test_no_matching_passage(self):
        h,s=self.setup_case(rows(tail=[('z.txt','g5',['Elsewhere is a region.'])]))
        self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'no_matching_passage')
        self.assertEqual(self.run_challenge(h)['actions_this_run'],0)
    def test_scope_filter(self):
        h,s=self.setup_case(rows(scope='lab',tail=[
            ('b.jsonl','g4',[fact('nodeb','is_a','nodec','wrong scope',scope='field')]),
            ('z.jsonl','g5',[fact('nodeb','is_a','nodec','third',scope='lab')])]),Q+' | scope=lab')
        self.assertEqual(ec.forecast(s,h,'hyp')['selected']['source'],'z')
    def test_invalid_parent_and_budget(self):
        h,s=self.setup_case();before=self.path.read_bytes()
        with UnifiedStore(self.path) as db:
            with self.assertRaises(ContractError):db.challenge(h,'missing')
            for n in (True,-1,9):
                with self.assertRaises(ContractError):db.challenge(h,'hyp',steps=n)
            self.assertEqual(db.challenge(h,'hyp',steps=0)['actions_this_run'],0)
        self.assertEqual(self.path.read_bytes(),before)
    def test_pending_parent(self):
        h=self.host()
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0);db.submit([hyp('hyp',Q)])
            with self.assertRaises(ContractError):db.challenge(h,'hyp')
    def test_transaction_rollback(self):
        h,s=self.setup_case();before=self.path.read_bytes()
        with patch('julius.evidence_challenge.receipt',side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError):self.run_challenge(h)
        self.assertEqual(read_state(self.path),s);self.assertEqual(self.path.read_bytes(),before)
    def test_tamper_receipt_rehashed(self):
        h,_=self.setup_case();self.run_challenge(h,1);s=read_state(self.path)
        s['trace'][-1]['challenge']['effect']='no_relevant_change'
        with self.assertRaisesRegex(ContractError,'challenge result replay'):decode((canonical(s),fingerprint(s)))
    def test_tamper_drop_receipt(self):
        h,_=self.setup_case();self.run_challenge(h,1);s=read_state(self.path)
        t=s['trace'][-1];t.pop('challenge');t['scheduling']['admission']='weighted'
        with self.assertRaises(ContractError):decode((canonical(s),fingerprint(s)))
    def test_host_index_tamper(self):
        h,_=self.setup_case();self.run_challenge(h,1);s=read_state(self.path)
        s['trace'][-1]['challenge']['index_anchor']='a'*64
        with self.assertRaisesRegex(ContractError,'challenge host ranking replay'):ec.audit(s,h)
    def test_mixed_inquiry_and_challenge(self):
        h,_=self.setup_case(rows(tail=[('b.txt','g4',['Perhaps nodea is a nodec.']),
            ('z2.jsonl','g2',[fact('nodeb','is_a','nodec','third')]),
            ('z3.jsonl','g3',[fact('nodeb','is_a','nodec','fourth')]),
            ('zz.txt','other',['Different is a thing.'])]))
        with UnifiedStore(self.path) as db:db.inquire(h,steps=1)
        self.run_challenge(h,1)
        with UnifiedStore(self.path) as db:db.inquire(h,steps=1)
        s=read_state(self.path);self.assertEqual(ec.audit(s,h)['verified_actions'],1)
        self.assertEqual(iq.audit(s,h)['verified_actions'],2)
    def test_readonly_interfaces(self):
        h,_=self.setup_case();self.run_challenge(h,1);s=read_state(self.path);b=self.path.read_bytes()
        self.assertEqual(project(s)['challenge']['actions'],1)
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','challenge-history',str(self.path)])
        self.assertEqual(json.loads(raw),ec.history(s))
        c=Conversations(self.root/'chat.db',unified=self.path);chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=0,text='Challenge status'))
        self.assertEqual(chat['turns'][-1]['challenge_actions'],1)
        self.assertEqual(self.path.read_bytes(),b)
    def test_contrast_recomputed(self):
        h,s=self.setup_case();p=ec.forecast(s,h,'hyp')['selected']['probe']
        self.assertEqual(p['contrast'],p['probe_changes_in_changed']*p['unchanged_parent_worlds']-
                         p['probe_changes_in_unchanged']*p['changed_parent_worlds'])
        self.run_challenge(h,1);p2=ec.forecast(read_state(self.path),h,'hyp')['selected']['probe']
        self.assertNotEqual(p,p2)
    def test_lifetime_action_cap(self):
        h,_=self.setup_case(rows(tail=[('z.txt','g4',['Perhaps nodeb is a nodec.']*20)]))
        self.assertEqual(self.run_challenge(h,8)['actions_this_run'],8)
        self.assertEqual(self.run_challenge(h,8)['actions_this_run'],8)
        before=self.path.read_bytes();r=self.run_challenge(h,8)
        self.assertEqual(r['actions_this_run'],0);self.assertEqual(r['stop_reason'],'challenge_budget')
        self.assertEqual(self.path.read_bytes(),before)
    def test_capacity_exceeded_abstains(self):
        from julius.hypothesis import MAX_GROUPS
        records=[(f'a{i:02}.jsonl',f'g{i}',[fact('nodea','is_a','nodec',f'independent {i}')]) for i in range(MAX_GROUPS+1)]
        records.append(('z.jsonl','fresh',[fact('nodea','is_a','nodec','extra')]))
        h,s=self.setup_case(records)
        self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'capacity_exceeded')
        self.assertEqual(self.run_challenge(h)['actions_this_run'],0)
    def test_group_novelty(self):
        h,s=self.setup_case(rows(tail=[
            ('b.jsonl','g0',[fact('nodeb','is_a','nodec','same group')]),
            ('z.jsonl','g4',[fact('nodeb','is_a','nodec','novel group')])]))
        self.assertEqual(ec.forecast(s,h,'hyp')['selected']['source'],'z')
    def test_revoked_authorization(self):
        h=self.host(rows(tail=[
            ('b.jsonl','g4',[fact('nodeb','is_a','nodec','revoked')]),
            ('z.jsonl','g5',[fact('nodeb','is_a','nodec','allowed')])]))
        from julius.knowledge_store import KnowledgeStore
        kpath=self.root/'knowledge.db'
        # Seed only the first six good passages via the public knowledge store.
        with KnowledgeStore(kpath) as kdb:
            kdb.run(h.corpus,steps=6,mode='scheduled')
            kdb.revoke('b','withdrawn')
            k=kdb.load()
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0,knowledge_seed=k,policy='adaptive')
            db.submit([hyp('hyp',Q)]);db.run(h,steps=1,planned=True)
        s=read_state(self.path)
        self.assertEqual(ec.forecast(s,h,'hyp')['selected']['source'],'z')
        self.run_challenge(h,1);self.assertEqual(ec.audit(read_state(self.path),h)['verified_actions'],1)
