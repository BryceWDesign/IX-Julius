import unittest,copy
from pathlib import Path
from itertools import product
from julius.challenge import challenge,alternatives,points
from julius.core import ContractError
from worlds6 import generate,LAYOUTS,SEEDS
from score6 import independent_regions,load,validate,gate,tally
from study6 import plan

class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.rows=load(Path(__file__).with_name('results6.json.gz'))
        self.r=self.rows[0]
        self.d,_,self.truth=generate(self.r['seed'],self.r['layout'])
        self.known=self.d['train']+self.d['audit']
        self.forecast={x:self.truth(x,'stable') for x in product(range(2),repeat=6)}

    def invoke(self):
        return challenge(self.known,self.d['pool'],self.d['target'],self.forecast)

    def test_complete_enumeration(self):
        a=alternatives()
        self.assertEqual({frozenset(points(m)) for m,w in a},independent_regions())
        self.assertEqual(len(a),792)

    def test_expected_partition(self):
        for s in SEEDS:
            for l in LAYOUTS:
                d,_,f=generate(s,l)
                self.assertEqual(sum(f(x,'regional')!=f(x,'stable') for x in d['pool']),2)
                self.assertTrue(all(f(x,'isolated')==f(x,'stable') for x in d['pool']))
                self.assertTrue(all(f(x,'harmless')==f(x,'stable') for x in d['target']))

    def test_reject_injected_fields(self):
        for k in ['seed','layout','world','labels','expected','family']:
            with self.assertRaises(ContractError):plan(dict(self.d,**{k:'x'}),self.r['zero'],self.r['vincent'])

    def test_overlap_denied(self):
        self.d['pool'][0]=self.d['target'][0]
        with self.assertRaises(ContractError):self.invoke()

    def test_missing_forecast(self):
        self.forecast.pop(self.d['target'][0])
        with self.assertRaises(ContractError):self.invoke()

    def test_observed_contradiction(self):
        self.forecast[self.known[0][0]]^=1
        with self.assertRaises(ContractError):self.invoke()

    def test_invalid_bit(self):
        self.forecast[self.d['pool'][0]]=True
        with self.assertRaises(ContractError):self.invoke()

    def test_unreachable(self):
        x=(0,)*6
        y=(1,)*6
        known=[(t,v) for t,v in self.forecast.items() if t not in (x,y)]
        ans=challenge(known,[x],[y],self.forecast)
        self.assertIsNone(ans['choice'])
        self.assertEqual(ans['status'],'no_distinguishing_probe_in_grammar')

    def test_witnesses(self):
        r=self.invoke()
        self.assertTrue(r['witnesses'])
        for w in r['witnesses']:
            region=set(points(w['mask']))
            self.assertFalse(region & {x for x,v in self.known})
            self.assertIn(r['choice'],region)
            self.assertTrue(region & set(self.d['target']))
            self.assertNotEqual(self.forecast[r['choice']],w['probe_value'])

    def test_altered_probe_rejected(self):
        c=copy.deepcopy(self.r)
        c['cases']['stable']['routes']['julius']='bogus'
        with self.assertRaises((KeyError,ContractError)):validate(c,independent_regions())

    def test_monitor_mismatch(self):
        c=copy.deepcopy(self.r)
        next(iter(c['probes'].values()))['blocked']^=True
        with self.assertRaises(ContractError):validate(c,independent_regions())

    def test_criterion_rejects_tie(self):
        a=tally(self.rows)
        a['shuffled']=a['julius']
        self.assertFalse(gate(a)['shuffled'])
