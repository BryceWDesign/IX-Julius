"""Real bounded review lifecycle, replay, admission, and planner controls."""
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from julius import knowledge, unified
from julius.core import canonical, fingerprint, ContractError
from julius.metacognition import (project, describe, historical_knowledge, recommendations,
                                  resolve_semantic, MAX_REVIEWS)
from julius.unified_store import UnifiedStore, read_state, decode
from julius.executive import forecast as plan, _plan
from julius.regulation import forecast as regulate
from julius.conversation import Conversations
from julius.cognitive_workspace import project as workspace
from unified_fixture import make_fixture
from knowledge_tests import corpus, typed


def semantic(name, question):
    return dict(id=name,kind='semantic',question=question)


def review(name, source):
    return dict(id=name,kind='review',source=source)


def rewrite_receipt(state, name):
    """Rehash a corrupted result and its public receipt, not merely outer bytes."""
    m=state['missions'][name];i=m['completed_at']
    m['receipt']=fingerprint([m['request'],m['source_anchor'],m['result'],i])
    event=state['trace'][i-1]
    event['detail'].update(id=name,source_anchor=m['source_anchor'],
                           result_status=m['result']['status'],receipt=m['receipt'])
    event['after']=fingerprint(m)


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.host,_,_=make_fixture(cls.root/'fixture')
        cls.q='What is the color of object73115?'

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.work=tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.path=Path(self.work.name)/'state.db'

    def init(self, partial=None, host=None, **kw):
        with UnifiedStore(self.path) as db:
            db.initialize(host or self.host,research_limit=0,knowledge_seed=partial,**kw)

    def partial(self, question=None, status='provisional'):
        k=knowledge.initial(self.host.corpus)
        while knowledge.query(k,question or self.q)['status']!=status:
            self.assertTrue(knowledge.step(k,self.host.corpus))
        return k

    def execute(self, requests=(), steps=32, **kw):
        with UnifiedStore(self.path) as db:
            if requests:db.submit(list(requests))
            return db.run(self.host,steps=steps,**kw)

    def early(self, name='original'):
        self.init(self.partial())
        self.execute([semantic(name,self.q)],1,planned=True)
        return read_state(self.path)

    def complete_review(self):
        old=self.early()
        self.execute([review('recheck','original')],32,planned=True)
        return old,read_state(self.path)

    def test_conflict_revises_effective_assessment_and_retains_original(self):
        old,s=self.complete_review()
        self.assertEqual(old['missions']['original'],s['missions']['original'])
        r=s['missions']['recheck']['result']
        self.assertEqual(r['outcome'],'conflict_detected')
        self.assertEqual(r['current']['status'],'disputed')
        self.assertEqual({e['claim']['object'] for e in r['current']['entries']},{'red','blue'})
        self.assertEqual(len(r['added_claims']),1)
        self.assertEqual(len(r['retained_claims']),1)
        self.assertEqual(r['previous_status'],'provisional')
        self.assertTrue(r['previous_source_binding_matches'])
        self.assertEqual(r['previous_knowledge_anchor'],fingerprint(old['knowledge']))
        self.assertEqual(r['current_knowledge_anchor'],fingerprint(s['knowledge']))
        v=project(s)['rows'][0]
        self.assertEqual(v['effective'],r['current'])
        self.assertTrue(v['effective_snapshot_current'])
        self.assertEqual(v['original_receipt'],old['missions']['original']['receipt'])
        self.assertEqual(v['effective_receipt'],s['missions']['recheck']['receipt'])

    def test_unknown_to_corroborated_native_evidence(self):
        self.init()
        q='Is object73115 a class73115?'
        self.execute([semantic('source',q)],1,planned=True)
        self.execute([review('recheck','source')],32,planned=True)
        r=read_state(self.path)['missions']['recheck']['result']
        self.assertEqual(r['previous_status'],'recorded')
        self.assertEqual(r['previous_assessment_status'],'unknown')
        self.assertEqual(r['current']['status'],'corroborated')
        self.assertEqual(r['outcome'],'new_acquired_answer')

    def test_provisional_to_corroborated_not_new_claim(self):
        q='Is object73115 a class73115?'
        self.init(self.partial(q))
        self.execute([semantic('source',q)],1,planned=True)
        self.execute([review('recheck','source')],32,planned=True)
        r=read_state(self.path)['missions']['recheck']['result']
        self.assertEqual(r['previous_status'],'provisional')
        self.assertEqual(r['current']['status'],'corroborated')
        self.assertEqual(r['outcome'],'support_status_changed')
        self.assertEqual(r['added_claims'],[])
        self.assertEqual(len(r['retained_claims']),1)

    def test_already_complete_corpus_no_change(self):
        k=knowledge.initial(self.host.corpus)
        while knowledge.step(k,self.host.corpus):pass
        self.init(k)
        self.execute([semantic('source',self.q)],1,planned=True)
        self.execute([review('recheck','source')],1,planned=True)
        s=read_state(self.path);r=s['missions']['recheck']['result']
        self.assertEqual(r['outcome'],'unchanged')
        self.assertFalse(r['direct_evidence']['changed'])
        self.assertEqual(r['current'],s['missions']['source']['result'])

    def test_unrelated_evidence_and_local_scenario_stay_unchanged(self):
        self.init()
        q='A neral is a purple instrument. What color is a neral?'
        self.execute([semantic('scenario',q)],1,planned=True)
        self.execute([review('r','scenario')],32,planned=True)
        r=read_state(self.path)['missions']['r']['result']
        self.assertEqual(r['outcome'],'unchanged')
        self.assertEqual(r['current']['proof']['answer'],'purple')
        self.assertFalse(r['direct_evidence']['changed'])

    def test_unsupported_question_does_not_gain_answer(self):
        self.init()
        self.execute([semantic('source','What is the size of object73115?')],1,planned=True)
        self.execute([review('r','source')],32,planned=True)
        r=read_state(self.path)['missions']['r']['result']
        self.assertEqual(r['current']['status'],'unknown')
        self.assertEqual(r['outcome'],'unchanged')

    def test_planned_pending_source_and_full_knowledge_gate(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic('source',self.q)])
            db.submit([review('r','source')])
            s=db.load();cost=s['knowledge_total']+2
            p=plan(s,cost,['r'])
            self.assertEqual(p['selected']['missions'],['source','r'])
            self.assertEqual(p['selected']['maximum_actions'],cost)
            self.assertEqual(p['selected']['next_mission'],'source')
            self.assertFalse(unified.ready(s,s['missions']['r']))
            self.assertEqual(workspace(s)['missions'][-1]['review_source'],'source')
            self.assertEqual(plan(s,cost-1,['r'])['selected']['missions'],['source'])
            db.run(self.host,steps=cost,planned=True,priorities=['r'])
        s=read_state(self.path)
        self.assertEqual(s['actions'],cost)
        self.assertEqual(s['trace'][0]['detail']['id'],'source')
        self.assertEqual(s['trace'][-1]['detail']['id'],'r')

    def test_regulated_pending_source_and_pause(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic('source',self.q)])
            db.submit([review('r','source')])
            s=db.load();cost=s['knowledge_total']+2
            opts={o['id']:o for o in regulate(s,cost)['options']}
            self.assertEqual(opts['r']['minimum_actions'],cost)
            self.assertEqual(opts['r']['next_lane'],'mission')
            db.run(self.host,steps=1,regulated=True)
            before=canonical(db.load())
            stop=db.run(self.host,steps=cost-2,regulated=True)
            self.assertEqual(stop['stop_reason'],'regulation_budget')
            self.assertEqual(canonical(db.load()),before)
            db.run(self.host,steps=cost-1,regulated=True)
        self.assertEqual(read_state(self.path)['missions']['r']['status'],'complete')

    def test_queue_candidates_direct_drift_not_unrelated_acquisition(self):
        self.init()
        self.execute([semantic('color',self.q),
                      semantic('unrelated','What is the size of neverrecorded?'),
                      semantic('class','Is object73115 a class73115?')],3,planned=True)
        before=read_state(self.path)
        self.assertEqual(recommendations(before),[])
        self.execute(steps=before['knowledge_total']+3)
        s=read_state(self.path)
        candidates=recommendations(s)
        self.assertEqual([r['source'] for r in candidates],['color','class'])
        self.assertEqual(recommendations(s,1),candidates[:1])
        with UnifiedStore(self.path) as db:
            z=db.queue_reviews(1)
            self.assertEqual(z['queued'],candidates[:1])
            self.assertEqual(z['actions'],s['actions'])
            z2=db.queue_reviews(4)
            self.assertEqual([r['source'] for r in z2['queued']],['class'])
            before=canonical(db.load())
            self.assertEqual(db.queue_reviews()['queued'],[])
            self.assertEqual(canonical(db.load()),before)
            db.run(self.host,steps=2,planned=True)
        rows={r['id']:r for r in project(read_state(self.path))['rows']}
        self.assertEqual(rows['unrelated']['recommendation'],'snapshot_changed_no_direct_drift')
        self.assertFalse(rows['unrelated']['effective_snapshot_current'])
        self.assertEqual(rows['color']['effective']['status'],'disputed')
        self.assertEqual(rows['class']['effective']['status'],'corroborated')

    def test_no_review_auto_dispatch_or_original_mutation(self):
        old=self.early()
        self.execute(steps=20)
        s=read_state(self.path)
        self.assertEqual(set(s['missions']),{'original'})
        self.assertEqual(s['missions']['original'],old['missions']['original'])
        self.assertEqual(project(s)['rows'][0]['recommendation'],'review_candidate')

    def test_historical_knowledge_reconstruction_import_and_resume(self):
        old,s=self.complete_review()
        past=historical_knowledge(s,old['missions']['original']['completed_at'])
        self.assertEqual(past,old['knowledge'])
        self.assertEqual(resolve_semantic(past,self.q)[1],old['missions']['original']['result'])
        self.assertEqual(read_state(self.path),s)

    def test_bad_admission_is_atomic(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic('s',self.q),dict(id='k',kind='knowledge',question=self.q)])
            for batch in ([review('r','missing')],[review('r','k')],
                          [review('r','s'),review('r2','s')],
                          [dict(review('r','s'),question='replacement?')],
                          [semantic('later',self.q),review('r','later')]):
                before=canonical(db.load())
                with self.assertRaises(ContractError):db.submit(batch)
                self.assertEqual(canonical(db.load()),before)
            db.submit([review('r','s')])
            with self.assertRaises(ContractError):db.submit([review('r2','s')])
            with self.assertRaises(ContractError):db.queue_reviews(0)

    def test_review_capacity_and_lifetime_capacity(self):
        self.init()
        with UnifiedStore(self.path) as db:
            db.submit([semantic('s'+str(i),self.q) for i in range(MAX_REVIEWS+1)])
            db.submit([review('r'+str(i),'s'+str(i)) for i in range(MAX_REVIEWS)])
            before=canonical(db.load())
            with self.assertRaises(ContractError):db.submit([review('overflow','s'+str(MAX_REVIEWS))])
            self.assertEqual(canonical(db.load()),before)
            self.assertEqual(project(db.load())['remaining_review_slots'],0)

    def test_forged_recomputed_review_receipt_fails_replay(self):
        _,s=self.complete_review()
        for change in (
            lambda r:r.update(outcome='unchanged'),
            lambda r:r['current'].update(text='invented evidence'),
            lambda r:r.update(previous_receipt='wrong'),
            lambda r:r.update(current_knowledge_anchor='wrong'),
            lambda r:r['direct_evidence'].update(changed=False),
        ):
            altered=deepcopy(s)
            change(altered['missions']['recheck']['result'])
            rewrite_receipt(altered,'recheck')
            with self.assertRaisesRegex(ContractError,'review replay mismatch'):
                decode((canonical(altered),fingerprint(altered)))

    def test_transaction_rolls_back_if_review_fails(self):
        self.early()
        with UnifiedStore(self.path) as db:
            db.submit([review('r','original')])
            remaining=db.load()['knowledge_total']-len(db.load()['knowledge']['seen'])
            # Ordinary acquisition or another lane may progress; run exact
            # planned allowance to finish the gate, then fail the next dispatch.
            db.run(self.host,steps=remaining,regulated=False)
            while not unified.knowledge_done(db.load()):db.run(self.host,steps=1)
            before=canonical(db.load())
            self.assertEqual(db.load()['missions']['r']['status'],'pending')
            with patch('julius.metacognition.evaluate',side_effect=RuntimeError('forced')):
                with self.assertRaisesRegex(RuntimeError,'forced'):
                    db.run(self.host,steps=1,planned=True)
            self.assertEqual(canonical(db.load()),before)
            db.run(self.host,steps=1,planned=True)
        self.assertEqual(read_state(self.path)['missions']['r']['status'],'complete')

    def test_readonly_cli_and_chat_use_effective_assessment(self):
        _,s=self.complete_review()
        before=self.path.read_bytes()
        raw=subprocess.check_output([sys.executable,'-B','-m','julius','unified','reflection',str(self.path)])
        self.assertEqual(json.loads(raw),project(s))
        c=Conversations(self.path.with_name('chat.db'),unified=self.path)
        chat=c.call(dict(op='new'))
        chat=c.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text='Metacognitive status'))
        self.assertEqual(chat['turns'][-1]['text'],describe(project(s)))
        self.assertEqual(chat['turns'][-1]['reflection_anchor'],project(s)['reflection_anchor'])
        chat=c.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text='Review: original'))
        self.assertEqual(chat['turns'][-1]['status'],'disputed')
        self.assertIn('Reviewed assessment:',chat['turns'][-1]['text'])
        self.assertIn(s['missions']['recheck']['receipt'],str(chat['turns'][-1]['evidence']))
        self.assertEqual(self.path.read_bytes(),before)


class ReviewPlannerOracle(unittest.TestCase):
    def test_mixed_dependency_portfolios_against_independent_subsets(self):
        rng=Random(676031)
        for i in range(300):
            n=rng.randint(1,9);k=rng.randrange(6);e=rng.randrange(5)
            rows=[];semantic_ids=['completed'];understand_ids=['completed-u']
            for j in range(n):
                name='m'+str(j)
                kind=rng.choice(('semantic','knowledge','review','understanding','understanding_transfer'))
                q=dict(id=name,kind=kind)
                if kind=='review':q['source']=rng.choice(semantic_ids)
                if kind=='understanding_transfer':q['source']=rng.choice(understand_ids)
                if kind=='semantic':semantic_ids.append(name)
                if kind=='understanding':understand_ids.append(name)
                rows.append(dict(request=q,sequence=j))
            ids=[r['request']['id'] for r in rows];priorities=rng.sample(ids,rng.randrange(n+1))
            cap=rng.randrange(15);best=None;expected=[]
            for mask in range(1<<n):
                selected=[m for j,m in enumerate(rows) if mask&(1<<j)]
                names=[m['request']['id'] for m in selected]
                if any(m['request']['kind'] in ('review','understanding_transfer')
                       and m['request']['source'] in ids and m['request']['source'] not in names for m in selected):continue
                needs_k=any(m['request']['kind'] in ('review','knowledge') for m in selected)
                needs_e=any(m['request']['kind']=='understanding' or
                            (m['request']['kind']=='understanding_transfer' and m['request']['source'] in ids)
                            for m in selected)
                cost=len(names)+k*needs_k+e*needs_e
                if cost>cap:continue
                rank=(tuple(p in names for p in priorities),len(names),-cost,
                      tuple(-m['sequence'] for m in selected))
                if best is None or rank>best:best,expected=rank,names
            actual=_plan(0,cap,k,e,0,rows,set(),set(ids),priorities)['selected']
            with self.subTest(i=i):
                self.assertEqual(actual['missions'] if actual else [],expected)
                if expected:self.assertEqual(actual['maximum_actions'],-best[2])


if __name__=='__main__':unittest.main()
