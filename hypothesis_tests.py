"""Counterfactual and full-world oracle tests using real authorized acquisitions."""
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from collections import Counter
import json,subprocess,sys,tempfile,unittest
from julius import knowledge, unified
from julius.core import fingerprint,canonical,ContractError
from julius.hypothesis import evaluate,history,portfolio,MAX_HYPOTHESES,MAX_GROUPS,MAX_CLAIMS,MAX_EVIDENCE
from julius.unified_store import UnifiedStore,decode,read_state
from julius.cognitive_workspace import project
from julius.conversation import Conversations
from julius.targeted_inquiry import forecast,audit
from knowledge_tests import corpus,typed
from unified_fixture import make_fixture

Q='What is the color of token847?'


def fact(s,r,o,evidence,scope='general',polarity=True):
    return typed(s,r,o,evidence=evidence,scope=scope,polarity=polarity)


def hyp(name='probe',q=Q,n=2):return dict(id=name,kind='hypothesis',question=q,withdrawals=n)


def full_world(k,question,groups):
    return knowledge.query(dict(k,evidence=[e for e in k['evidence'] if e['group'] not in groups]),question)


def signature(q,question):
    # Oracle uses only the prior knowledge engine, never the candidate's projection or relevance filter.
    if q['status']=='inferred':
        s=knowledge.query_spec(question)
        c=knowledge.claim(s['subject'],'is_a',s['object'],True,s['scope'])
        conclusions=[(knowledge.claim_id(c),'inferred')]
    else:conclusions=sorted((row['id'],row['status']) for row in q['entries'])
    return q['status'],conclusions


class HypothesisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_temp=tempfile.TemporaryDirectory();cls.base,_,_=make_fixture(Path(cls.base_temp.name)/'base')
    @classmethod
    def tearDownClass(cls):cls.base_temp.cleanup()
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name);self.path=self.root/'state.db'
    def host(self,rows):
        directory=self.root/'sources';directory.mkdir(exist_ok=True)
        return unified.Hosts(corpus(directory,rows),self.base.curriculum,self.base.world)
    def seed(self,h,steps=None):
        k=knowledge.initial(h.corpus,'scheduled')
        for _ in range(len(h.corpus.passages) if steps is None else steps):self.assertTrue(knowledge.step(k,h.corpus))
        return k
    def colors(self):
        return self.host([('a.jsonl','alpha',[fact('token847','attribute:color','red','a red')]),
                          ('b.jsonl','beta',[fact('token847','attribute:color','red','b red')]),
                          ('c.jsonl','gamma',[fact('token847','attribute:color','blue','c blue')]),
                          ('d.jsonl','delta',[fact('token847','attribute:color','blue','d blue')])])
    def run_eval(self,k,q=Q,n=2):
        original=canonical(k);a,r=evaluate(k,q,n)
        self.assertEqual(a,fingerprint(k));self.assertEqual(canonical(k),original)
        return r
    def check_oracle(self,k,q,r):
        for w in r['worlds']:
            x=full_world(k,q,w['withdrawn']);a=r['outcomes'][w['outcome']]['assessment']
            self.assertEqual(signature(x,q),(a['status'],[(v['claim'],v['status']) for v in a['conclusions']]))
            self.assertEqual(w['query_anchor'],fingerprint(x))
        self.assertEqual(sum(o['world_count'] for o in r['outcomes'].values()),len(r['worlds']))
    def test_joint_withdrawals_expose_competing_conclusions(self):
        h=self.colors();k=self.seed(h);r=self.run_eval(k)
        self.assertEqual(r['classification'],'sensitive');self.assertEqual(r['minimum_verdict_change'],2)
        self.assertEqual(r['minimum_conclusion_change'],2);self.assertEqual(len(r['worlds']),11)
        self.assertEqual(r['outcomes'][r['baseline']]['assessment']['status'],'disputed')
        self.assertEqual({tuple(w['withdrawn']) for w in r['worlds'] if w['outcome']!=r['baseline']},
                         {('alpha','beta'),('delta','gamma')})
        self.check_oracle(k,Q,r)
    def test_single_bound_not_joint_bound(self):
        r=self.run_eval(self.seed(self.colors()),n=1)
        self.assertEqual(r['classification'],'invariant_within_bound');self.assertEqual(len(r['worlds']),5)
        self.assertIsNone(r['minimum_conclusion_change'])
    def test_support_changes_without_conclusion_changes(self):
        h=self.host([('a.jsonl','a',[fact('token847','attribute:color','red','a')]),
                     ('b.jsonl','b',[fact('token847','attribute:color','red','b')])]);k=self.seed(h)
        r=self.run_eval(k,n=1);self.assertEqual(r['minimum_verdict_change'],1)
        self.assertTrue(r['conclusions_invariant']);self.check_oracle(k,Q,r)
    def test_group_duplicates_removed_together(self):
        h=self.host([('a.jsonl','shared',[fact('token847','attribute:color','red','a')]),
                     ('b.jsonl','shared',[fact('token847','attribute:color','red','b')]),
                     ('c.jsonl','other',[fact('token847','attribute:color','blue','c')])]);k=self.seed(h)
        r=self.run_eval(k);self.assertEqual(len(r['groups']),2);self.assertEqual(len(r['worlds']),4)
        self.assertEqual(next(g['sources'] for g in r['groups'] if g['group']=='shared'),['a','b'])
        self.check_oracle(k,Q,r)
    def test_revoked_and_other_scope_excluded(self):
        h=self.host([('a.jsonl','a',[fact('token847','attribute:color','red','a')]),
                     ('b.jsonl','b',[fact('token847','attribute:color','blue','b')]),
                     ('c.jsonl','c',[fact('token847','attribute:color','black','c','other')])]);k=self.seed(h)
        k['revoked']['b']='test';r=self.run_eval(k);self.assertEqual([g['group'] for g in r['groups']],['a'])
        self.check_oracle(k,Q,r);self.check_oracle(k,Q+' | scope=other',self.run_eval(k,Q+' | scope=other'))
    def test_absence_is_not_false(self):
        k=knowledge.initial(self.colors().corpus);r=self.run_eval(k)
        self.assertEqual(r['classification'],'no_relevant_evidence');self.assertIsNone(r['verdict_invariant'])
        self.assertEqual(r['outcomes'][r['baseline']]['assessment'],dict(status='unknown',conclusions=[]))
    def test_disputed_direct_blocks_then_exposes_inference(self):
        q='Is vex a beast?';h=self.host([
          ('a.jsonl','a',[fact('vex','is_a','bird','a1'),fact('bird','is_a','beast','a2')]),
          ('b.jsonl','b',[fact('vex','is_a','bird','b1'),fact('bird','is_a','beast','b2')]),
          ('c.jsonl','c',[fact('vex','is_a','beast','c',polarity=False)]),
          ('d.jsonl','d',[fact('vex','is_a','noise','d'),fact('noise','is_a','deadend','d2')])]);k=self.seed(h)
        r=self.run_eval(k,q);self.assertEqual([g['group'] for g in r['groups']],['a','b','c'])
        w=next(w for w in r['worlds'] if w['withdrawn']==['c'])
        self.assertEqual(r['outcomes'][w['outcome']]['assessment']['status'],'inferred')
        self.assertTrue(set(w['premise_claims'])<=r['claims'].keys());self.check_oracle(k,q,r)
    def test_latent_conflicted_edge_can_become_corroborated(self):
        q='Is vex a beast?';h=self.host([
          ('a.jsonl','a',[fact('vex','is_a','bird','a1'),fact('bird','is_a','beast','a2')]),
          ('b.jsonl','b',[fact('vex','is_a','bird','b1'),fact('bird','is_a','beast','b2')]),
          ('c.jsonl','c',[fact('bird','is_a','beast','c',polarity=False)])]);k=self.seed(h)
        r=self.run_eval(k,q);self.assertEqual(r['outcomes'][r['baseline']]['assessment']['status'],'unknown')
        w=next(w for w in r['worlds'] if w['withdrawn']==['c']);self.assertEqual(r['outcomes'][w['outcome']]['assessment']['status'],'inferred')
        self.check_oracle(k,q,r)
    def test_path_bound_and_cycles(self):
        q='Is x0 a x9?';rows=[]
        for g in ('a','b'):
            rows.append((g+'.jsonl',g,[fact('x'+str(i),'is_a','x'+str(i+1),g+str(i)) for i in range(9)]+[fact('x2','is_a','x0',g+'cycle')]))
        k=self.seed(self.host(rows));r=self.run_eval(k,q)
        self.assertEqual(r['classification'],'no_relevant_evidence');self.check_oracle(k,q,r)
        q='Is x0 a x8?';r=self.run_eval(k,q);self.assertEqual(r['outcomes'][r['baseline']]['assessment']['status'],'inferred');self.check_oracle(k,q,r)
    def test_lookup_multiple_attributes(self):
        h=self.host([('a.txt','a',['The color of token847 is red.','Token847 uses power.']),
                     ('b.txt','b',['The size of token847 is small.','Token847 has a grip.'])]);k=self.seed(h)
        r=self.run_eval(k,'Lookup token847');self.check_oracle(k,'Lookup token847',r)
        self.assertEqual(len(r['claims']),4)
    def test_group_cap_withholds_without_truncation(self):
        rows=[(f's{i}.jsonl',f'g{i}',[fact('token847','attribute:color','red',f'e{i}')]) for i in range(MAX_GROUPS+1)]
        r=self.run_eval(self.seed(self.host(rows)));self.assertEqual(r['status'],'withheld');self.assertEqual(r['worlds'],[]);self.assertIsNone(r['verdict_invariant'])
    def test_exact_group_cap(self):
        rows=[(f's{i}.jsonl',f'g{i}',[fact('token847','attribute:color','red',f'e{i}')]) for i in range(MAX_GROUPS)]
        k=self.seed(self.host(rows));r=self.run_eval(k);self.assertEqual(len(r['worlds']),56);self.check_oracle(k,Q,r)
    def test_claim_cap(self):
        rows=[('a.jsonl','a',[fact('token847','property',f'p{i}',f'e{i}') for i in range(MAX_CLAIMS+1)])]
        r=self.run_eval(self.seed(self.host(rows)),'Lookup token847');self.assertEqual(r['status'],'withheld')
    def test_evidence_cap(self):
        rows=[('a.jsonl','a',[fact('token847','attribute:color','red',f'e{i}') for i in range(MAX_EVIDENCE+1)])]
        r=self.run_eval(self.seed(self.host(rows)));self.assertEqual(r['status'],'withheld')
    def test_input_validation(self):
        k=self.seed(self.colors())
        for question,n in [('What should I do?',2),(Q,True),(Q,3),('',1),(Q,0)]:
            with self.subTest(question=question,n=n),self.assertRaises(ContractError):evaluate(k,question,n)
    def init(self,h,steps=0,requests=()):
        with UnifiedStore(self.path) as db:
            db.initialize(h,research_limit=0,knowledge_seed=self.seed(h,steps) if steps else None,policy='adaptive')
            if requests:db.submit(list(requests))
        return read_state(self.path)
    def test_real_mission_and_historical_replay(self):
        h=self.colors();s=self.init(h,2,[hyp()]);first=canonical(s['knowledge'])
        with UnifiedStore(self.path) as db:db.run(h,steps=1,planned=True)
        s=read_state(self.path);m=deepcopy(s['missions']['probe']);self.assertEqual(canonical(s['knowledge']),first)
        self.assertEqual(m['result']['outcomes'][m['result']['baseline']]['assessment']['status'],'corroborated')
        with UnifiedStore(self.path) as db:
            db.inquire(h,steps=2);db.submit([hyp('later')]);db.run(h,steps=1,regulated=True)
        after=read_state(self.path);self.assertEqual(after['missions']['probe'],m);self.assertTrue(history(after)['missions'][0]['stale'])
        self.assertEqual(after['missions']['later']['result']['minimum_verdict_change'],2)
        self.assertEqual(audit(after,h)['verified_actions'],2)
    def test_pending_hypothesis_guides_inquiry(self):
        h=self.colors();s=self.init(h,requests=[hyp()]);self.assertEqual(forecast(s,h)['selected']['goal']['origin']['id'],'probe')
        with UnifiedStore(self.path) as db:db.inquire(h,steps=4);db.run(h,steps=1,planned=True)
        s=read_state(self.path);self.assertEqual(s['missions']['probe']['result']['minimum_verdict_change'],2)
    def test_tamper_rehashed_receipt_is_rejected(self):
        h=self.colors();self.init(h,4,[hyp()]);
        with UnifiedStore(self.path) as db:db.run(h,steps=1,planned=True)
        s=read_state(self.path);m=s['missions']['probe'];m['result']['minimum_verdict_change']=1
        m['receipt']=fingerprint([m['request'],m['source_anchor'],m['result'],m['completed_at']]);event=s['trace'][-1]
        event['detail']['receipt']=m['receipt'];event['after']=fingerprint(m)
        with self.assertRaisesRegex(ContractError,'hypothesis replay mismatch'):decode((canonical(s),fingerprint(s)))
    def test_capacity_atomic_submission(self):
        h=self.colors();s=self.init(h)
        with UnifiedStore(self.path) as db:
            with self.assertRaises(ContractError):db.submit([hyp(str(i)) for i in range(MAX_HYPOTHESES+1)])
        self.assertEqual(read_state(self.path),s)
    def test_workspace_chat_cli_read_only(self):
        h=self.colors();self.init(h,4,[hyp()]);
        with UnifiedStore(self.path) as db:db.run(h,steps=1,planned=True)
        s=read_state(self.path);before=self.path.read_bytes();v=history(s)
        self.assertEqual(project(s)['hypotheses'],v)
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','hypothesis-history',str(self.path)])
        self.assertEqual(json.loads(raw),v)
        c=Conversations(self.root/'chat.db',unified=self.path);chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=0,text='Hypothesis status'))
        self.assertEqual(chat['turns'][-1]['hypotheses'],v);self.assertEqual(self.path.read_bytes(),before)
    def test_internal_candidate_admission_no_duplicate_and_no_dispatch(self):
        h=self.colors();s=self.init(h,4);before=self.path.read_bytes()
        p=portfolio(s);self.assertEqual(p['selected'][0]['origin']['kind'],'memory');self.assertEqual(p['selected'][0]['observed_status'],'disputed')
        self.assertEqual(json.loads(subprocess.check_output([sys.executable,'-B','-m','julius','unified','hypothesis-plan',str(self.path)])),p)
        self.assertEqual(self.path.read_bytes(),before)
        with UnifiedStore(self.path) as db:
            admission=db.queue_hypotheses();self.assertEqual(admission['actions'],0)
            self.assertEqual(len(admission['queued']),1);self.assertEqual(db.queue_hypotheses()['queued'],[])
            db.run(h,steps=1,planned=True)
        self.assertEqual(portfolio(read_state(self.path))['selected'],[])
    def test_readmission_only_after_relevant_evidence_change(self):
        h=self.colors();self.init(h,1)
        with UnifiedStore(self.path) as db:
            first=db.queue_hypotheses()['queued'][0]['id'];db.run(h,steps=1,planned=True)
            self.assertEqual(db.queue_hypotheses()['queued'],[])
            db.inquire(h,steps=1);second=db.queue_hypotheses()['queued'][0]['id']
            self.assertNotEqual(first,second);db.run(h,steps=1,planned=True)
        self.assertEqual(len(history(read_state(self.path))['missions']),2)
    def test_single_withdrawal_does_not_suppress_pair_proposal(self):
        h=self.colors();self.init(h,4,[hyp(n=1)])
        with UnifiedStore(self.path) as db:
            db.run(h,steps=1,planned=True)
            second=db.queue_hypotheses()['queued'][0];self.assertEqual(second['withdrawals'],2)
            db.run(h,steps=1,planned=True)
        self.assertEqual(read_state(self.path)['missions'][second['id']]['result']['minimum_verdict_change'],2)
    def test_failure_during_simulation_rolls_back(self):
        from unittest.mock import patch
        h=self.colors();s=self.init(h,4,[hyp()]);before=self.path.read_bytes()
        with UnifiedStore(self.path) as db:
            with patch('julius.hypothesis.evaluate',side_effect=RuntimeError('injected failure')):
                with self.assertRaises(RuntimeError):db.run(h,steps=1,planned=True)
        self.assertEqual(read_state(self.path),s);self.assertEqual(self.path.read_bytes(),before)
    def test_all_minimal_assumptions_are_inclusion_minimal(self):
        k=self.seed(self.colors());r=self.run_eval(k)
        for key,o in r['outcomes'].items():
            rows=[w['withdrawn'] for w in r['worlds'] if w['outcome']==key]
            expected=[r for r in rows if not any(set(x)<set(r) for x in rows)]
            self.assertEqual(o['minimal_assumptions'],expected)

if __name__=='__main__':unittest.main()
