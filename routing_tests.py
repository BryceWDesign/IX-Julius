import unittest
from unittest.mock import patch
from julius.routing import route,directions,export,transferred
from julius.selection import select
from routing_audit import make
from run_route import run


class Routing(unittest.TestCase):
    def setUp(self):
        self.bits,self.donor,_=make(94400,'bits')
        self.nums,self.rows,_=make(94400,'numbers')
        self.hint=export('bits',self.donor)

    def test_bank(self):
        self.assertEqual(set(self.hint),{'format','domain','weights'})
        self.assertEqual(directions(self.hint,'numbers'),((0,1,1,0,-1,0),))
        for bad in ([[1]*5],[[True]*6],[[2]*6],[[0]*6],[[1]*6]*2):
            with self.assertRaises(ValueError):
                directions(dict(self.hint,weights=bad),'numbers')
        with self.assertRaises(ValueError):
            directions(self.hint,'bits')
        with self.assertRaises(ValueError):
            directions(dict(self.hint,labels=[]),'numbers')

    def test_cutoff_is_refit(self):
        bank=((1,0,0,0,0,0),)
        def x(n):
            return (n,0,0,0,0,0)
        q=[x(0),x(2),x(4)]
        self.assertEqual(transferred(bank,[(x(0),0),(x(4),1)],q),[-1.,0.,1.])
        self.assertEqual(transferred(bank,[(x(2),0),(x(4),1)],q),[-1.,-1.,1.])

    def test_no_hint_equivalence(self):
        saved=0
        for seed in (9000,9001,9002):
            for kind in ('aligned','shift','noise','nonlinear'):
                rows=make(seed,'numbers',kind,24)[1]
                prior,full=select(rows,16)
                winner,tally,work=route(rows,16)
                self.assertEqual(prior,winner)
                self.assertEqual(set(tally)|set(work['skipped']),set(full))
                for k in tally:
                    self.assertEqual(tally[k],full[k])
                saved+=3-work['neural_folds']
        self.assertGreater(saved,0)

    def test_invalid_prior_and_transfer(self):
        with self.assertRaises(ValueError):
            run(self.bits,'x',prior={},size=32)
        with self.assertRaises(ValueError):
            route(self.rows,1)
        w=directions(self.hint,'numbers')
        self.assertEqual(route(self.rows,32,w)[0],'transfer')
        inverted=[(x,1-y) for x,y in self.rows]
        self.assertFalse(route(inverted,32,w)[2]['transfer_compatible'])

    def test_audit_cannot_select(self):
        stub=dict(probes=[0,1],decisions=[dict(status='none',combined=None,
                   direct=None,julius=None)]*8)
        with patch('run_route.infer',return_value=stub):
            a,s,h=run(self.nums,'x',size=32,hint=self.hint)
            self.nums['audit'][0][1]^=1
            b,t,j=run(self.nums,'x',size=32,hint=self.hint)
            self.assertEqual((s,h),(t,j))
            for k in ('strategy','validation','work','scores'):
                self.assertEqual(a[k],b[k])
            self.assertFalse(a['audit_pass'] and b['audit_pass'])

    def test_live_domains(self):
        a,state,bank=run(self.bits,'donor',size=32)
        self.assertIsNone(state)
        self.assertEqual(bank,self.hint)
        b,stored,_=run(self.nums,'recipient',size=32,hint=bank)
        self.assertEqual(len(stored['data']['rows']),10)
        self.assertEqual(b['strategy'],'transfer')
        for result in (a,b):
            for d,v in zip(result['baseline']['decisions'],result['experimental'],strict=True):
                if d['status']=='conflict' or d['combined'] is not None:
                    self.assertEqual(d['combined'],v)


    def test_distribution_cli(self):
        import json
        from pathlib import Path
        import subprocess
        import sys
        import tempfile

        cli = [sys.executable, '-B', '-m', 'julius']
        root = Path(__file__).resolve().parent
        def invoke(*args):
            return subprocess.check_output([*cli, *args], cwd=root)
        self.assertEqual(invoke('--version').strip(), b'1.1.0')
        with tempfile.TemporaryDirectory() as folder:
            bank = Path(folder) / 'transfer weights.json'
            donor = ['route', 'example-route-bits.json', '--source', 'donor',
                     '--export', str(bank)]
            self.assertEqual(json.loads(invoke(*donor))['size'], 999)
            saved = bank.read_bytes()
            result = json.loads(invoke('route', 'example-route-numbers.json',
                                       '--source', 'recipient', '--hint', str(bank)))
            self.assertEqual((result['size'], result['strategy']), (999, 'transfer'))
            self.assertTrue(result['audit_pass'])
            retry = subprocess.run([*cli, *donor], cwd=root, capture_output=True)
            self.assertEqual(retry.returncode, 2)
            self.assertIn(b'output already exists', retry.stderr)
            self.assertEqual(saved, bank.read_bytes())
