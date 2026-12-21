import json,unittest
from pathlib import Path
from unittest.mock import patch
from run20 import process
from score20 import direct
from fresh20 import batch
from study20 import cases
from julius.core import fingerprint,canonical
from compare import read

ROOT=Path(__file__).resolve().parent


class Milestone(unittest.TestCase):
    def setUp(self):
        self.r=json.loads((ROOT/'example-bits.json').read_bytes())
        self.roots={'zero':'.','vincent':'.'}

    def test_examples(self):
        inputs=[r for _,r,_ in batch()]
        for name in ('bits','numbers','grids'):
            self.assertIn(json.loads((ROOT/f'example-{name}.json').read_bytes()),inputs)

    def test_inventory(self):
        self.assertEqual(len(list(cases())),138)
        self.assertEqual(len(list(batch())),72)

    def test_no_answers(self):
        with self.assertRaises(ValueError):process(dict(self.r,labels=[]),self.roots)

    def test_repeated_input(self):
        self.r['targets'][0]=self.r['pool'][0][0]
        with self.assertRaises(ValueError):process(self.r,self.roots)

    def test_binary_subset(self):
        train=[(0,0),(1,0),(0,1)]
        self.assertEqual(direct('bits',[(a,b,0,0,0,0) for a,b in train],[0,1,1],[(1,1,0,0,0,0)]),[None])

    def test_heldout(self):
        def fake(arm,parent,packet):
            self.assertEqual(set(packet),{'training','domain','inputs'})
            return dict(binding=fingerprint([arm,packet]),cpu=0,values=[None]*24,work={'calls':1})
        with patch('julius.live.invoke',fake):
            a=process(self.r,self.roots)
            self.assertTrue(all(d['julius'] is None for d in a['decisions']))
            for i,p in enumerate(self.r['pool']):
                if i not in a['probes']:p[1]^=1
            self.assertEqual(a,process(self.r,self.roots))
            self.r['audit'][0][1]^=1
            self.assertFalse(process(self.r,self.roots)['direct_pass'])

    def test_invalid_receipt(self):
        with patch('julius.live.invoke',return_value=dict(binding='bad',cpu=0,values=[0]*24,work={'calls':1})):
            with self.assertRaises(ValueError):process(self.r,self.roots)

    def test_combined_rule(self):
        for row in read(ROOT/'fresh20.gz').values():
            for d in row['decisions']:
                a,b=d['julius'],d['direct']
                if d['status']=='conflict' or (a!=None and b!=None and a!=b):
                    self.assertIsNone(d['combined'])
                else:self.assertEqual(d['combined'],b if a is None else a)
