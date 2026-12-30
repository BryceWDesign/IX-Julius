import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from genesis_fixture import fixture
from julius.core import ContractError
from julius.genesis import MODES, new_state, step, forecast, summary
from julius.genesis_models import DEFAULT, generated, predict
from julius.genesis_aegis import World
from julius.genesis_store import Store


class GenesisTests(unittest.TestCase):
    def setUp(self):
        self.doc = fixture(8, 3)
        self.world = World(self.doc)

    def test_synthesis(self):
        for name in ('affine','signed-threshold'):
            state, columns=generated(name)
            self.assertGreater(state.bit_count(),100)
            self.assertEqual(len(columns),64)
            self.assertTrue(all(col & ~state == 0 for col in columns))

    def test_partition_and_scope(self):
        bad=copy.deepcopy(self.doc)
        bad['sources']['lab-00']['pool'][0]=bad['sources']['lab-00']['holdout'][0]
        with self.assertRaises(ContractError):
            World(bad)
        for part in ('known','audit','holdout'):
            with self.assertRaises(ContractError):
                self.world.observe('lab-00',self.doc['sources']['lab-00'][part][0][0])

    def test_no_repeated_questions_and_bounded(self):
        for mode in MODES:
            s=new_state(self.world,mode,4)
            while step(s,self.world):
                pass
            self.assertEqual(s['step'],12)
            self.assertEqual(s['status'],'resting')
            probes={(e['source'],tuple(e['input'])) for e in s['trace']}
            self.assertEqual(len(probes),12)
            for n,r in s['sources'].items():
                self.assertEqual(r['queries'],4)
                self.assertEqual(len(r['rows']),10)
                allowed={tuple(x) for x,_ in self.doc['sources'][n]['pool']}
                self.assertTrue({tuple(e['input']) for e in s['trace'] if e['source']==n}<=allowed)
            self.assertEqual(summary(s)['reviews'],3 if mode in ('genesis','interconnected') else 0)

    def test_rejection_and_acceptance(self):
        for accepted in (False,True):
            s=new_state(self.world,'genesis',1)
            before=s['prior'].copy()
            with patch.object(self.world,'audit',return_value={'accepted':accepted}) as gate:
                step(s,self.world)
            gate.assert_called_once()
            if accepted:
                self.assertNotEqual(s['prior'],before)
            else:
                self.assertEqual(s['prior'],before)

    def test_integrity_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'a.db'; b=Path(tmp)/'b.db'
            with Store(a) as store:
                store.run(self.world,steps=5,per_source=4)
            with Store(a) as store:
                store.run(self.world,steps=7)
                resumed=store.load()
                with self.assertRaises(ContractError):
                    store.run(World(fixture(9,3)),steps=1)
                with self.assertRaises(ContractError):
                    store.run(self.world,steps=1,mode='random')
            with Store(b) as store:
                store.run(self.world,steps=12,per_source=4)
                self.assertEqual(resumed,store.load())
                store.db.execute("UPDATE genesis_state SET anchor='invalid'")
                with self.assertRaises(ContractError):
                    store.load()

    def test_explicit_inheritance(self):
        with tempfile.TemporaryDirectory() as tmp:
            with Store(Path(tmp)/'old.db') as store:
                store.run(self.world,steps=12,per_source=4)
                old=store.load()
            fresh=World(fixture(21,3))
            with Store(Path(tmp)/'new.db') as store:
                store.run(fresh,steps=0,inherit=old)
                new=store.load()
                self.assertEqual(new['prior'],old['prior'])
                self.assertEqual(new['step'],0)
                self.assertEqual(new['inherited']['dataset'],old['dataset'])
                with self.assertRaises(ContractError):
                    store.run(fresh,steps=0,inherit=old)
            with Store(Path(tmp)/'same.db') as store:
                with self.assertRaises(ContractError):
                    store.run(self.world,steps=0,inherit=old)

    def test_interrupt_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            with Store(Path(tmp)/'a.db') as store:
                store.run(self.world,steps=1)
                old=store.load()
                with patch.object(self.world,'observe',side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        store.run(self.world,steps=1)
                self.assertEqual(old,store.load())

    def test_holdout_invariance(self):
        changed=copy.deepcopy(self.doc)
        for s in changed['sources'].values():
            for row in s['holdout']:
                row[1] ^= 1
        a,b=new_state(self.world,per_source=4),new_state(World(changed),per_source=4)
        other=World(changed)
        for _ in range(12):
            step(a,self.world);step(b,other)
        self.assertEqual(a['prior'],b['prior'])
        self.assertEqual(a['trace'],b['trace'])
        self.assertNotEqual(self.world.evaluate(a,lambda rows:forecast(a,rows)),
                            other.evaluate(b,lambda rows:forecast(b,rows)))

    def test_aegis_evidence_rejection(self):
        s=new_state(self.world)
        r=s['sources']['lab-00']['rows']
        altered=copy.deepcopy(r); altered[0][1]^=1
        with self.assertRaises(ContractError):
            self.world.audit('lab-00',altered,DEFAULT,DEFAULT)
        result=self.world.audit('lab-00',r,DEFAULT,DEFAULT)
        self.assertFalse(result['accepted'])

    def test_prior_and_unknown(self):
        # Exact labels are evidence, not predictions; unknown rule mass never vanishes.
        rows=self.doc['sources']['lab-00']['known']
        result=predict(rows,DEFAULT)
        self.assertGreater(result['unknown'],0)
        self.assertTrue(all(0<=p<=1 for p in result['probabilities']))
        self.assertAlmostEqual(sum(result['weights'].values())+result['unknown'],1)


if __name__=='__main__':
    unittest.main()
