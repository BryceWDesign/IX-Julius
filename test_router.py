import unittest
from unittest.mock import patch
from copy import deepcopy
from julius.core import ContractError,fingerprint
from julius.router import dispatch,select,geometry,ARMS
from worlds7 import generate
from score7 import MODEL,load,check,semantic

class Routing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row=load('live7.gz')[0]
        cls.d,_,_=generate(cls.row['seed'],cls.row['layout'])
        cls.values=cls.row['zero']['pre']['values']

    def choose(self,**options):
        return select(MODEL,self.d['pool'],self.d['target'],'primary',**options)

    def test_grants(self):
        for g in (True,-1,2,0.0):
            with self.assertRaises(ContractError):self.choose(grant=g)
        for allowed in [('vincent',),('skip','bogus')]:
            with self.assertRaises(ContractError):self.choose(allowed=allowed)
        self.assertEqual(self.choose(grant=0)['arm'],'skip')
        self.assertEqual(self.choose(allowed=['skip'])['arm'],'skip')

    def test_dispatch_once(self):
        with patch('julius.router.probe',return_value=self.d['pool'][0]) as probe:
            a=dispatch(MODEL,self.d,self.values,'primary')
            probe.assert_called_once_with(a['arm'],self.d,self.values)

    def test_unauthorized_probe(self):
        with patch('julius.router.probe',return_value=self.d['pool'][0]):
            with self.assertRaises(ContractError):dispatch(MODEL,self.d,self.values,'primary',grant=0)
        with patch('julius.router.probe',return_value=self.d['target'][0]):
            with self.assertRaises(ContractError):dispatch(MODEL,self.d,self.values,'primary')

    def test_metadata(self):
        with self.assertRaises(ContractError):dispatch(MODEL,dict(self.d,world='stable'),self.values,'primary')

    def test_only_geometry_decides(self):
        alt=deepcopy(self.d)
        for x in alt['train']+alt['audit']:x[1]^=1
        self.assertEqual(dispatch(MODEL,self.d,self.values,'primary'),
                         dispatch(MODEL,alt,[1-v for v in self.values],'primary'))

    def test_duplicate_pool(self):
        with self.assertRaises(ContractError):geometry(self.d['pool'][:1]*12,self.d['target'])

    def test_permutation(self):
        self.assertEqual(self.choose(),select(MODEL,self.d['pool'][::-1],self.d['target'][::-1],'primary'))

    def test_ties(self):
        m=deepcopy(MODEL)
        m['features']=[m['features'][0]]*144
        for a in ARMS:m['loss']['primary'][a]=[1]*144
        r=select(m,self.d['pool'],self.d['target'],'primary')
        self.assertEqual(r['neighbors'],list(range(144)))
        self.assertEqual(r['arm'],'skip')

    def test_tamper(self):
        for field in ('blocked','expected','y','monitor_ns'):
            r=deepcopy(self.row)
            o=next(iter(r['observations'].values()))
            o[field]=-1
            with self.assertRaises(ContractError):check(r)

    def test_resealed_route(self):
        r=deepcopy(self.row)
        r['plans']['primary']['neighbors']=[]
        r['seal']=fingerprint([self.d,r['zero'],r['plans']])
        with self.assertRaises(ContractError):check(r)

    def test_timing_scope(self):
        r=deepcopy(self.row)
        r['plans']['primary']['cpu_ns']+=1
        self.assertEqual(semantic([r]),semantic([self.row]))
        r['routes']['stable']['primary']=None
        self.assertNotEqual(semantic([r]),semantic([self.row]))
