"""Empirical and adversarial checks for gated data-only cognitive expansion."""
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy
from julius.core import ContractError,fingerprint
from julius.expansion import Curriculum,fresh_state,step,status,summarize
from julius.expansion_programs import (validate,capability,validate_library,solve,predict,
                                      MAX_NODES,MAX_LIBRARY)
from julius.expansion_store import ExpansionStore,read_state
from julius.asc_store import ResearchStore
from julius.asc_world import World
from julius.asc_models import fit,output
from expansion_fixture import generate


class ExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document=generate(61301)
        cls.host=Curriculum(cls.document)
        cls.state=fresh_state(cls.host)
        step(cls.state,cls.host)
        cls.first=deepcopy(cls.state)
        while step(cls.state,cls.host):pass
        cls.held=cls.host.evaluate(cls.state['library'],cls.state['budget'])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_hierarchical_transfer(self):
        self.assertEqual(len(self.state['library']),4)
        self.assertEqual(status(self.state)['promoted_rounds'],2)
        self.assertEqual(status(self.state)['rejected_capabilities'],1)
        for kind in ('numeric','grid'):
            a,b=[e for e in self.state['library'] if e['kind']==kind]
            if kind=='grid': self.assertGreater(len(b['program']),len(a['program']))
            else:
                from julius.expansion_programs import size
                self.assertGreater(size(b['program']),size(a['program']))
        self.assertTrue(all(d['search_stage']=='adaptive' for d in self.state['trace'][1]['discoveries']))

    def test_every_promotion_has_marginal_gate_gain(self):
        for receipt in self.state['trace']:
            for r in receipt['reviews']:
                if r['accepted']:
                    self.assertGreater(r['gate']['fresh']['newly_solved'],0)
                    self.assertGreater(r['gate']['fresh']['gains'],0)
                    self.assertTrue(all(g['losses']==g['new_errors']==0 for g in r['gate'].values()))

    def test_reject_regression_preserve_library(self):
        last=self.state['trace'][-1]
        self.assertFalse(last['accepted'])
        self.assertEqual(last['prior'],last['next'])
        self.assertEqual(last['reviews'][0]['gate']['regression']['losses'],10)

    def test_unseen_transfer_and_equal_limits(self):
        a=summarize(self.held['adaptive']);g=summarize(self.held['generic']);n=summarize(self.held['native'])
        self.assertEqual((a['correct'],a['wrong'],a['withheld']),(84,0,10))
        self.assertGreater(a['correct'],g['correct'])
        self.assertGreater(g['correct'],n['correct'])
        for rows in self.held.values():
            self.assertTrue(all(r['tested']<=self.state['budget'] for r in rows))

    def test_no_guess_on_unsupported_task(self):
        row=next(r for r in self.held['adaptive'] if r['task']=='held-unsupported')
        self.assertEqual((row['correct'],row['wrong'],row['withheld']),(0,0,10))

    def test_hidden_holdout_does_not_drive_learning(self):
        changed=deepcopy(self.document)
        for r in changed['holdout'][0]['test']:r[1]+=1
        host=Curriculum(changed)
        s=fresh_state(host);step(s,host)
        self.assertEqual(s['library'],self.first['library'])
        self.assertEqual(s['trace'],self.first['trace'])
        rows=host.evaluate(self.state['library'],self.state['budget'])['adaptive']
        row=next(r for r in rows if r['task']=='held-distance-scale')
        self.assertEqual(row['wrong'],10) # intentional nonstationary ground-truth shift

    def test_new_wrong_predictions_block_promotion(self):
        changed=deepcopy(self.document)
        for t in changed['rounds'][0]['gate']:
            if t['kind']=='numeric':
                for r in t['test']:r[1]+=1
        host=Curriculum(changed)
        state=fresh_state(host);step(state,host)
        self.assertEqual([e['kind'] for e in state['library']],['grid'])
        review=next(r for r in state['trace'][0]['reviews'] if r['kind']=='numeric')
        self.assertFalse(review['accepted'])
        self.assertGreater(review['gate']['fresh']['new_errors'],0)

    def test_partition_overlap_rejected(self):
        d=deepcopy(self.document);t=d['rounds'][0]['discover'][0]
        t['test'][0]=t['train'][0]
        with self.assertRaises(ContractError):Curriculum(d)

    def test_repartitioned_duplicate_task_rejected(self):
        d=deepcopy(self.document)
        t=deepcopy(d['rounds'][0]['discover'][0]);t['id']='different-id'
        t['test'][0],t['train'][0]=t['train'][0],t['test'][0]
        d['rounds'][0]['gate'].append(t)
        with self.assertRaises(ContractError):Curriculum(d)

    def test_mixed_arity_rejected(self):
        d=deepcopy(self.document);d['rounds'][0]['discover'][0]['train'][0][0]=[1]
        with self.assertRaises(ContractError):Curriculum(d)

    def test_unknown_instruction_rejected(self):
        with self.assertRaises(ValueError):validate('numeric',('exec',('v',0)),1)
        with self.assertRaises(ValueError):validate('grid',(('fetch',),),0)
        with self.assertRaises(ContractError):validate('numeric',('k',999),1)

    def test_resource_bound(self):
        p=('v',0)
        for _ in range(MAX_NODES):p=('neg',p)
        with self.assertRaises(ContractError):validate('numeric',p,1)
        with self.assertRaises(ContractError):validate('grid',(('rot',1),)*9,0)
        with self.assertRaises(ContractError):validate_library([self.state['library'][0]]*(MAX_LIBRARY+1))

    def test_capability_identity(self):
        bad=deepcopy(self.state['library'])
        bad[0]['id']='fake'
        with self.assertRaises(ContractError):validate_library(bad)

    def test_no_duplicate_semantic_alias(self):
        a=capability('numeric',2,('abs',('sub',('v',0),('v',1))))
        b=capability('numeric',2,('abs',('sub',('v',1),('v',0))))
        self.assertEqual(a['signature'],b['signature'])
        with self.assertRaises(ContractError):validate_library([a,b])

    def test_checkpoint_resume_and_budget_pin(self):
        db=self.root/'capabilities.db'
        with ExpansionStore(db) as s:
            s.run(self.host,rounds=1)
        first=read_state(db)
        self.assertEqual(fingerprint(first),fingerprint(self.first))
        with ExpansionStore(db) as s:
            with self.assertRaises(ContractError):s.run(self.host,rounds=1,budget=100)
            s.run(self.host,rounds=2)
        self.assertEqual(fingerprint(read_state(db)),fingerprint(self.state))

    def test_append_explicit_and_immutable(self):
        partial=deepcopy(self.document);partial['rounds']=partial['rounds'][:1]
        db=self.root/'append.db'
        with ExpansionStore(db) as s:
            s.run(Curriculum(partial))
            before=fingerprint(s.load())
            with self.assertRaises(ContractError):s.run(self.host,rounds=2)
            self.assertEqual(fingerprint(s.load()),before)
            s.run(self.host,rounds=2,append=True)
        self.assertEqual(fingerprint(read_state(db)),fingerprint(self.state))

    def test_wrong_database_preserved(self):
        p=self.root/'not-expansion.db'
        with closing(sqlite3.connect(p)) as db, db:db.execute('CREATE TABLE unrelated (v TEXT)')
        data=p.read_bytes()
        with self.assertRaises(ContractError):ExpansionStore(p)
        self.assertEqual(p.read_bytes(),data)

    def test_checksum_and_lineage(self):
        p=self.root/'tamper.db'
        with ExpansionStore(p) as db:
            db.save(self.state);db.db.commit()
        with closing(sqlite3.connect(p)) as db, db:db.execute("UPDATE expansion SET anchor='bad'")
        with self.assertRaises(ContractError):read_state(p)
        invalid=deepcopy(self.state);invalid['library'].pop()
        from julius.core import canonical
        with closing(sqlite3.connect(p)) as db, db:
            db.execute('UPDATE expansion SET body=?,anchor=?',(canonical(invalid),fingerprint(invalid)))
        with self.assertRaises(ContractError):read_state(p)

    def test_native_base_priority_unchanged(self):
        rows=[[[i,j],i+j] for i,j in ((1,2),(3,7),(-6,1),(0,9),(-7,-3),(8,-2))]
        native=solve('numeric',[2],rows,(),'native')
        expanded=solve('numeric',[2],rows,self.state['library'],'adaptive')
        self.assertEqual(native['models'],expanded['models'])
        self.assertEqual(native['tested'],expanded['tested'])

    def test_asc_consumes_learned_capability(self):
        t=next(t for t in generate(79251)['holdout'] if t['id']=='held-square-third')
        record={'kind':'numeric','schema':[3],'rows':t['train']}
        self.assertFalse(fit(record))
        record['capabilities']=self.state['library']
        models=fit(record)
        self.assertTrue(models)
        self.assertEqual([output(record,models,x)['answer'] for x,y in t['test']],[y for x,y in t['test']])

    def test_asc_checkpoint_library_pin(self):
        t=next(t for t in generate(79251)['holdout'] if t['id']=='held-square-third')
        host=World({'sources':{'transfer':{'kind':'numeric','known':t['train'][:8],
                          'pool':t['train'][8:],'audit':t['test'][:5],'holdout':t['test'][5:]}}})
        with ResearchStore(self.root/'asc.db') as s:
            s.run(host,steps=0,internal_limit=0,capabilities=self.state['library'])
            before=fingerprint(s.load())
            with self.assertRaises(ContractError):
                s.run(host,steps=0,capabilities=[])
            self.assertEqual(fingerprint(s.load()),before)
            self.assertEqual(s.load()['capability_anchor'],fingerprint(self.state['library']))

    def test_budget_stops(self):
        t=self.host.discovery(0)[0]
        r=solve(t['kind'],t['schema'],t['train'],self.state['library'],'adaptive',budget=7)
        self.assertLessEqual(r['tested'],7)


if __name__=='__main__':unittest.main()
