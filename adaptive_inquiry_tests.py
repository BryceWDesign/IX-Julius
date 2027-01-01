"""Native adaptive investigation checks, including predecessor blind spots."""
from pathlib import Path
from unittest.mock import patch
import json,subprocess,sys,tempfile,unittest
from julius import knowledge,unified,adaptive_inquiry as ai,evidence_challenge as ec,targeted_inquiry as iq
from julius.core import canonical,fingerprint,ContractError
from julius.unified_store import UnifiedStore,read_state,decode
from julius.cognitive_workspace import project
from julius.conversation import Conversations
from julius.knowledge_store import KnowledgeStore
from knowledge_tests import corpus
from hypothesis_tests import fact,hyp
from unified_fixture import make_fixture
import evidence_challenge_tests as fixtures

Q='Is nodea a nodec?'
P='Is nodeb a nodec?'

class AdaptiveInquiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.base,_,_=make_fixture(Path(cls.tmp.name)/'base')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name);self.path=self.root/'state.db'
    def host(self,records):
        d=self.root/'sources';d.mkdir(exist_ok=True)
        return unified.Hosts(corpus(d,records),self.base.curriculum,self.base.world)
    def setup_case(self,records=None,question=Q):
        h=self.host(fixtures.rows() if records is None else records)
        s=fixtures.initialize(h,self.path,question=question);self.assertEqual(s['missions']['hyp']['status'],'complete')
        return h,s
    def run_investigation(self,h,steps=4):
        with UnifiedStore(self.path) as db:return db.investigate(h,'hyp',steps=steps)
    def test_invariant_hidden_contradiction(self):
        h,s=self.setup_case(fixtures.rows(4,[('z.jsonl','g4',[fact('nodeb','is_a','nodec','negative',polarity=False)])]))
        self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'invariant_within_bound')
        p=ai.forecast(s,h,'hyp');self.assertEqual(p['route'],'coverage');self.assertEqual(p['selected']['goal']['question'],P)
        r=self.run_investigation(h);a=read_state(self.path)
        self.assertEqual(r['actions_this_run'],1);self.assertEqual(r['investigation']['history'][0]['effect'],'actual_verdict_changed')
        self.assertEqual(a['missions']['hyp'],s['missions']['hyp']);self.assertFalse(a['knowledge']['evidence'][-1]['claim']['polarity'])
        self.assertEqual(ai.audit(a,h)['verified_actions'],1)
    def test_forward_missing_bridge(self):
        h,s=self.setup_case(fixtures.rows(0))
        p=ai.forecast(s,h,'hyp');self.assertEqual(p['selected']['goal']['kind'],'bridge_gap')
        self.assertEqual(p['selected']['goal']['question'],P);self.assertEqual(ec.forecast(s,h,'hyp')['reason'],'no_relevant_evidence')
        self.run_investigation(h);self.assertEqual(knowledge.query(read_state(self.path)['knowledge'],Q)['status'],'inferred')
    def test_reverse_missing_bridge(self):
        r=[('a0.jsonl','g0',[fact('nodeb','is_a','nodec','one')]),
           ('a1.jsonl','g1',[fact('nodeb','is_a','nodec','two')]),
           ('z0.jsonl','g2',[fact('nodea','is_a','nodeb','three')]),
           ('z1.jsonl','g3',[fact('nodea','is_a','nodeb','four')])]
        h,s=self.setup_case(r);p=ai.forecast(s,h,'hyp')
        self.assertIn('nodeb',p['model']['coverage']['frontiers']['backward'])
        self.assertEqual(p['selected']['goal']['question'],'Is nodea a nodeb?')
        self.assertEqual(p['selected']['goal']['kind'],'bridge_gap')
        self.run_investigation(h);self.assertEqual(knowledge.query(read_state(self.path)['knowledge'],Q)['status'],'inferred')
    def test_unseen_two_hop_path(self):
        r=[('a0.txt','other',['Unrelated is a specimen.']),
           ('b0.jsonl','g0',[fact('nodea','is_a','nodeb','first one')]),
           ('b1.jsonl','g1',[fact('nodea','is_a','nodeb','first two')]),
           ('c0.jsonl','g2',[fact('nodeb','is_a','nodec','second one')]),
           ('c1.jsonl','g3',[fact('nodeb','is_a','nodec','second two')])]
        h,s=self.setup_case(r);p=ai.forecast(s,h,'hyp')
        self.assertEqual(p['selected']['goal']['kind'],'open_frontier')
        self.assertEqual(p['model']['before']['classification'],'no_relevant_evidence')
        r=self.run_investigation(h,4)
        self.assertEqual(r['actions_this_run'],4);self.assertEqual(knowledge.query(read_state(self.path)['knowledge'],Q)['status'],'inferred')
        self.assertEqual(r['investigation']['history'][0]['frontier_before']['forward'],{'nodea':0})
    def test_contrast_first_then_breadth(self):
        h,s=self.setup_case();p=ai.forecast(s,h,'hyp')
        self.assertEqual(p['route'],'contrast');self.assertEqual(p['selected']['probe']['question'],P)
        r=self.run_investigation(h,2);self.assertEqual(r['investigation']['routes'],{'contrast':2})
        self.assertEqual(r['investigation']['history'][-1]['after']['classification'],'invariant_within_bound')
    def test_coverage_debt_replayed(self):
        r=[(f'a{i}.jsonl',f'g{i}',[fact('nodea','is_a','nodeb',f'first {i}'),fact('nodeb','is_a','nodec',f'second {i}')]) for i in range(2)]
        for i in (2,3):
            r.append((f'z{i}a.jsonl',f'g{i}',[fact('nodea','is_a','nodeb',f'first {i}')]))
            r.append((f'z{i}b.jsonl',f'g{i}',[fact('nodeb','is_a','nodec',f'second {i}')]))
        h,_=self.setup_case(r);r=self.run_investigation(h,2)
        self.assertIsNotNone(r['next_investigation']['options']['contrast'])
        self.assertEqual(r['next_investigation']['decision'],'coverage_due')
        r=self.run_investigation(h,1);self.assertEqual(r['investigation']['history'][-1]['route'],'coverage')
        self.assertEqual(ai.audit(read_state(self.path),h)['verified_actions'],3)
    def test_no_progress_recruits_coverage(self):
        h,s=self.setup_case(fixtures.rows(tail=[('b.txt','g4',['Perhaps nodeb is a nodec.']),
             ('z.jsonl','g5',[fact('nodeb','is_a','nodec','actual')])]))
        r=self.run_investigation(h,1);self.assertFalse(r['investigation']['history'][0]['productive'])
        self.assertEqual(r['next_investigation']['decision'],'contrast_no_progress')
        r=self.run_investigation(h,1);self.assertEqual(r['investigation']['history'][-1]['route'],'coverage')
        self.assertEqual(len(read_state(self.path)['knowledge']['evidence']),len(s['knowledge']['evidence'])+1)
    def test_coverage_failure_rotation(self):
        h,s=self.setup_case(fixtures.rows(4,[
            ('b.txt','g4',['Perhaps nodea is a nodec.','Perhaps nodea is a nodec.']),
            ('z.jsonl','g5',[fact('nodeb','is_a','nodec','negative',polarity=False)])]))
        r=self.run_investigation(h,1);v=r['investigation']['history'][0]
        self.assertEqual(v['options']['coverage']['goal']['kind'],'direct');self.assertFalse(v['productive'])
        p=r['next_investigation'];self.assertEqual(p['selected']['source'],'z')
        self.assertEqual(p['statistics']['coverage_failures'][v['options']['coverage']['goal']['id']],1)
    def test_preview_has_no_unread_extraction(self):
        h,s=self.setup_case();b=self.path.read_bytes()
        with patch('julius.knowledge.extract',side_effect=AssertionError('unread extraction')):
            p=ai.project(s,h,'hyp')
        self.assertEqual(p['authorization'],'inspection_only');self.assertEqual(b,self.path.read_bytes())
    def test_scope_exclusion(self):
        h,s=self.setup_case(fixtures.rows(scope='lab',tail=[
            ('b.jsonl','g4',[fact('nodeb','is_a','nodec','wrong',scope='field')]),
            ('z.jsonl','g5',[fact('nodeb','is_a','nodec','correct',scope='lab')])]),Q+' | scope=lab')
        r=self.run_investigation(h,8);self.assertEqual(r['actions_this_run'],1)
        self.assertEqual(read_state(self.path)['knowledge']['seen'][-1].split(':')[0],'z')
    def test_revoked_source_never_selected(self):
        h=self.host(fixtures.rows(tail=[('b.jsonl','g4',[fact('nodeb','is_a','nodec','revoked')]),
            ('z.jsonl','g5',[fact('nodeb','is_a','nodec','allowed')])]))
        with KnowledgeStore(self.root/'knowledge.db') as kd:
            kd.run(h.corpus,steps=6,mode='scheduled');kd.revoke('b','withdrawn');k=kd.load()
        with UnifiedStore(self.path) as db:
            db.initialize(h,knowledge_seed=k,research_limit=0);db.submit([hyp('hyp',Q)]);db.run(h,steps=1,planned=True)
        r=self.run_investigation(h,8);self.assertEqual(r['actions_this_run'],1)
        self.assertEqual(ai.audit(read_state(self.path),h)['verified_actions'],1)
        self.assertNotIn('b', [x.split(':')[0] for x in read_state(self.path)['knowledge']['seen']])
    def test_no_match_does_not_scan_unrelated(self):
        h,s=self.setup_case(fixtures.rows(tail=[('z.txt','g4',['Elsewhere is a region.'])]))
        before=self.path.read_bytes();r=self.run_investigation(h)
        self.assertEqual(r['stop_reason'],'no_matching_passage');self.assertEqual(r['actions_this_run'],0)
        self.assertEqual(self.path.read_bytes(),before)
    def test_global_action_limit_across_invocations(self):
        h,s=self.setup_case(fixtures.rows(tail=[('z.txt','g4',['Perhaps nodeb is a nodec.']*34)]))
        for _ in range(4):self.assertEqual(self.run_investigation(h,8)['actions_this_run'],8)
        b=self.path.read_bytes();r=self.run_investigation(h,8)
        self.assertEqual(r['stop_reason'],'investigation_budget');self.assertEqual(r['actions_this_run'],0);self.assertEqual(self.path.read_bytes(),b)
    def test_node_bound_marked(self):
        h=self.host([('a.jsonl','g0',[fact('nodea','is_a',f'node{i}',f'obs {i}') for i in range(35)])])
        k=knowledge.initial(h.corpus,'scheduled')
        while knowledge.step(k,h.corpus):pass
        g=ai.goals(k,dict(question=Q,withdrawals=2))
        self.assertTrue(g['truncated']);self.assertTrue(g['frontiers']['truncated'])
        self.assertEqual(len(g['frontiers']['forward']),ai.MAX_NODES);self.assertLessEqual(len(g['goals']),ai.MAX_GOALS)
    def test_budget_and_parent_validated(self):
        h,s=self.setup_case();b=self.path.read_bytes()
        with UnifiedStore(self.path) as db:
            for n in (-1,True,9):
                with self.assertRaises(ContractError):db.investigate(h,'hyp',steps=n)
            with self.assertRaises(ContractError):db.investigate(h,'missing')
            self.assertEqual(db.investigate(h,'hyp',steps=0)['actions_this_run'],0)
        self.assertEqual(self.path.read_bytes(),b)
    def test_pending_parent_rejected(self):
        h=self.host(fixtures.rows())
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0);db.submit([hyp('hyp',Q)])
            with self.assertRaises(ContractError):db.investigate(h,'hyp')
    def test_rollback(self):
        h,s=self.setup_case();b=self.path.read_bytes()
        with patch('julius.adaptive_inquiry.receipt',side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError):self.run_investigation(h,1)
        self.assertEqual(read_state(self.path),s);self.assertEqual(self.path.read_bytes(),b)
    def test_rehashed_feedback_tamper_rejected(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path)
        t=s['trace'][-1]['investigation'];t['productive']=not t['productive']
        with self.assertRaisesRegex(ContractError,'investigation feedback replay'):decode((canonical(s),fingerprint(s)))
    def test_rehashed_route_tamper_rejected(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path)
        s['trace'][-1]['investigation']['decision']='coverage_due'
        with self.assertRaisesRegex(ContractError,'investigation route replay'):decode((canonical(s),fingerprint(s)))
    def test_rehashed_rank_tamper_rejected(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path)
        s['trace'][-1]['investigation']['options']['contrast']['rank'][0]+=1
        with self.assertRaisesRegex(ContractError,'investigation candidate arithmetic'):decode((canonical(s),fingerprint(s)))
    def test_rehashed_removed_receipt_rejected(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path)
        t=s['trace'][-1];t.pop('investigation');t['scheduling'].pop('admission')
        with self.assertRaises(ContractError):decode((canonical(s),fingerprint(s)))
    def test_host_index_tamper_rejected(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path)
        s['trace'][-1]['investigation']['index_anchor']='a'*64
        with self.assertRaisesRegex(ContractError,'investigation host ranking replay'):ai.audit(s,h)
    def test_readonly_chat_and_cli(self):
        h,_=self.setup_case();self.run_investigation(h,1);s=read_state(self.path);b=self.path.read_bytes()
        self.assertEqual(project(s)['investigation']['actions'],1)
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','investigation-history',str(self.path)])
        self.assertEqual(json.loads(raw),ai.history(s))
        c=Conversations(self.root/'chat.db',unified=self.path);chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=0,text='Investigation status'))
        self.assertEqual(chat['turns'][-1]['investigation_actions'],1);self.assertEqual(self.path.read_bytes(),b)
    def test_old_and_new_actions_interoperate(self):
        h,_=self.setup_case(fixtures.rows(tail=[
            ('b.txt','g4',['Perhaps nodea is a nodec.']),
            ('z2.jsonl','g2',[fact('nodeb','is_a','nodec','third')]),
            ('z3.jsonl','g3',[fact('nodeb','is_a','nodec','fourth')]),
            ('zz.txt','g5',['Different is a thing.','Perhaps nodea is a nodec.'])]))
        with UnifiedStore(self.path) as db:db.inquire(h,steps=1);db.challenge(h,'hyp',steps=1)
        self.run_investigation(h,1)
        with UnifiedStore(self.path) as db:db.inquire(h,steps=1);db.run(h,steps=1)
        s=read_state(self.path)
        self.assertEqual(ai.audit(s,h)['verified_actions'],1);self.assertEqual(ec.audit(s,h)['verified_actions'],1)
        self.assertEqual(iq.audit(s,h)['verified_actions'],2)
