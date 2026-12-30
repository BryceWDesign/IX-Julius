"""Behavioral, evidence isolation, control, and checkpoint tests for spontaneous research."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from asc_fixture import fixture
from julius.core import ContractError, canonical
from julius.asc import new_state,step,summary
from julius.asc_models import evaluate,fit,output,num_bank,polynomial
from julius.asc_world import World
from julius.asc_store import ResearchStore


def finish(host,**kwargs):
    state=new_state(host,**kwargs)
    while step(state,host):
        pass
    return state


class AutonomousResearch(unittest.TestCase):
    def test_grammar_and_polynomial(self):
        self.assertIn(('add',('k',1),('mul',('k',2),('v',0))),num_bank(1))
        rows=tuple(((x,),x**3+x) for x in range(-3,3))
        p=polynomial(rows)
        self.assertIsNotNone(p)
        self.assertEqual(evaluate('numeric',p,[9]),738)
        self.assertIsNone(polynomial(tuple(((x,),x**5) for x in range(6))))
        self.assertEqual(evaluate('grid',[['rot',1],['swap',1,2]],[[1,0,2],[3,2,0]]),
                         ((3,2),(1,0),(0,1)))

    def test_partition_and_types(self):
        doc=fixture(1)
        w=World(doc)
        source=doc['sources']['scalar-offset']
        for part in ('known','audit','holdout'):
            with self.assertRaises(ContractError):
                w.observe('scalar-offset',None,source[part][0][0])
        bad=copy.deepcopy(doc)
        bad['sources']['scalar-offset']['pool'][0]=bad['sources']['scalar-offset']['holdout'][0]
        with self.assertRaises(ContractError): World(bad)
        bad=copy.deepcopy(doc);bad['sources']['scalar-offset']['known'][0][0]=[True]
        with self.assertRaises(ContractError):World(bad)
        with self.assertRaises(ContractError):
            w.public('self-forged',{'kind':'numeric','depth':1})

    def test_spontaneous_topics_and_provenance(self):
        w=World(fixture(10));s=finish(w,per_source=4,internal_limit=4)
        result=summary(s)
        self.assertEqual(result['status'],'resting')
        self.assertEqual(result['self_generated_subjects'],4)
        self.assertGreater(result['self_generated_compositions'],0)
        self.assertGreater(result['self_generated_property_inquiries'],0)
        self.assertGreater(result['validated_simulation_hypotheses'],0)
        self.assertGreater(result['validated_world_hypotheses'],0)
        self.assertGreater(result['topic_switches'],0)
        self.assertGreater(result['polynomial_discoveries'],0)
        probes=[e for e in s['trace'] if e['action']=='probe']
        self.assertEqual(len({(e['source'],canonical(e['input'])) for e in probes}),len(probes))
        for name,r in s['sources'].items():
            self.assertTrue(r['closed'])
            self.assertLessEqual(r['queries'],4)
            if r['origin']:
                self.assertNotIn(name,w.identities)
                first=next(e['step'] for e in s['trace'] if e['source']==name)
                self.assertTrue(all(s['sources'][parent]['discovery']['at_step']<first
                                    for parent in r['origin']['parents']))
            if r['discovery']:
                self.assertTrue(w.audit(name,r,r['discovery']['program'])['accepted'])
        self.assertEqual(result['external_probes']+result['internal_probes']+
                         result['retired_unresolved'],result['steps'])

    def test_control_modes(self):
        for mode in ('random','scheduled'):
            s=finish(World(fixture(3)),mode=mode,per_source=2,internal_limit=3)
            self.assertEqual(summary(s)['self_generated_subjects'],0)
            self.assertTrue(all(r['queries']<=2 for r in s['sources'].values()))

    def test_holdout_invariance_and_hidden_shift(self):
        a=World(fixture(18));b=World(fixture(18,adverse=True))
        sa=finish(a,per_source=4,internal_limit=3,seed=8)
        sb=finish(b,per_source=4,internal_limit=3,seed=8)
        self.assertEqual(canonical(sa['trace']),canonical(sb['trace']))
        self.assertEqual(canonical(sa['sources']),canonical(sb['sources']))
        self.assertEqual(a.score(sa)['scalar-offset']['correct'],8)
        self.assertEqual(b.score(sb)['scalar-offset']['wrong'],8)

    def test_audit_gate_not_training(self):
        original={'sources':{'s':fixture(4)['sources']['scalar-offset']}}
        changed=copy.deepcopy(original)
        for row in changed['sources']['s']['audit']:
            row[1]+=19
        a,b=World(original),World(changed)
        sa=finish(a,per_source=3,internal_limit=1)
        sb=finish(b,per_source=3,internal_limit=1)
        first=[e for e in sa['trace'] if e['source']=='s']
        second=[e for e in sb['trace'] if e['source']=='s']
        for x,y in zip(first,second,strict=True):
            self.assertEqual({k:v for k,v in x.items() if k not in ('review','new_topic')},
                             {k:v for k,v in y.items() if k not in ('review','new_topic')})
        self.assertTrue(first[-1]['review']['accepted'])
        self.assertFalse(second[-1]['review']['accepted'])
        self.assertEqual(summary(sb)['self_generated_subjects'],0)

    def test_retirement_does_not_spend_labels(self):
        doc={'sources':{'s':fixture(20261229)['sources']['grid-unmodeled']}}
        w=World(doc);s=new_state(w,per_source=3)
        self.assertFalse(fit(s['sources']['s']))
        with patch.object(w,'observe',side_effect=AssertionError('redundant label')):
            self.assertTrue(step(s,w))
        self.assertEqual(s['status'],'resting')
        self.assertEqual(summary(s)['external_probes'],0)
        self.assertEqual(summary(s)['retired_unresolved'],1)

    def test_resume_replay_and_integrity(self):
        w=World(fixture(10))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with ResearchStore(p/'a.db') as store:
                store.run(w,steps=9,per_source=3,internal_limit=3)
            with ResearchStore(p/'a.db') as store:
                store.run(w,steps=100)
                resumed=store.load()
                with self.assertRaises(ContractError):
                    store.run(World(fixture(11)),steps=1)
                with self.assertRaises(ContractError):
                    store.run(w,steps=1,seed=22)
            with ResearchStore(p/'b.db') as store:
                store.run(w,steps=109,per_source=3,internal_limit=3)
                self.assertEqual(canonical(resumed),canonical(store.load()))
                store.db.execute("UPDATE asc_state SET anchor='wrong'")
                with self.assertRaises(ContractError):store.load()

    def test_append_after_rest_and_no_retroactive_changes(self):
        d=fixture(90)
        original={'sources':{'n':d['sources']['scalar-offset']}}
        extended=copy.deepcopy(original)
        extended['sources']['g']=d['sources']['grid-reflection']
        with tempfile.TemporaryDirectory() as t:
            with ResearchStore(Path(t)/'research.db') as store:
                store.run(World(original),steps=12,per_source=2,internal_limit=0)
                before=store.load()
                self.assertEqual(before['status'],'resting')
                with self.assertRaises(ContractError):
                    store.run(World(extended),steps=1)
                bad=copy.deepcopy(extended)
                bad['sources']['n']['holdout'][0][1]+=1
                with self.assertRaises(ContractError):
                    store.run(World(bad),steps=1,append=True)
                store.run(World(extended),steps=12,append=True)
                after=store.load()
                self.assertEqual(after['sources']['n'],before['sources']['n'])
                self.assertEqual(len(after['extensions']),1)
                self.assertEqual(after['status'],'resting')
                self.assertEqual(after['sources']['g']['queries'],2)

    def test_transaction_interrupt(self):
        w=World({'sources':{'s':fixture(70)['sources']['scalar-offset']}})
        with tempfile.TemporaryDirectory() as d:
            with ResearchStore(Path(d)/'research.db') as store:
                store.run(w,steps=0)
                before=store.load()
                with patch.object(w,'observe',side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):store.run(w,steps=1)
                self.assertEqual(before,store.load())

    def test_budget_contract(self):
        w=World(fixture(2))
        for args in ({'per_source':0},{'internal_limit':17},{'seed':True}):
            with self.assertRaises(ContractError):new_state(w,**args)

    def test_confident_program_can_be_wrong_under_hidden_shift(self):
        # This failure is intentional, not corrected by peeking at held-out labels.
        w=World(fixture(81,adverse=True));s=finish(w,per_source=3,internal_limit=0)
        self.assertTrue(s['sources']['scalar-offset']['discovery']['audit']['accepted'])
        self.assertEqual(w.score(s)['scalar-offset']['wrong'],8)


if __name__=='__main__':unittest.main()
