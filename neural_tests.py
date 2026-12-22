import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from bench_neural import case
from julius.neural import Network
from run_neural import run

ROOT = Path(__file__).resolve().parent


class Hybrid(unittest.TestCase):
    def setUp(self):
        self.t, self.v, self.x, _ = case(0, 'majority')
        self.r = json.loads((ROOT/'example-bits.json').read_bytes())

    def test_sparse_population(self):
        n = Network()
        self.assertEqual((len(n.units), len(n.groups), n.cost()), (999, 27, 8991))
        for u in n.units:
            self.assertEqual(len(set(u.peers)), 8)
            self.assertNotIn(u.index, u.peers)
        self.assertEqual(len(Network(4096).units), 4096)
        for k in (1, 4097, True):
            with self.assertRaises(ValueError):
                Network(k)

    def test_plasticity_and_reuse(self):
        n, reference = Network(32), Network(32)
        before = str(n.units[0].curves)
        n.fit(self.t)
        reference.fit(self.t, reuse=False)
        self.assertNotEqual(before, str(n.units[0].curves))
        self.assertGreater(sum(u.events for u in n.units), 0)
        self.assertEqual(n.batch(self.x), reference.batch(self.x))
        self.assertEqual(n.batch(self.x*2)[1], len(self.x))
        self.assertEqual(n.steps, 72)

    def test_growth_and_prune(self):
        n = Network(8)
        n.fit(self.t)
        log = n.optimize(self.t, self.v)
        self.assertTrue(log[-1]['accepted'])
        self.assertEqual(len(n.units), 45)
        n._prune()
        n.fit(self.v)
        for i,u in enumerate(n.units):
            self.assertEqual(i, u.index)
            self.assertTrue(all(j != i and 0 <= j < len(n.units) for j in u.peers))
        with self.assertRaises(ValueError):
            n.optimize(self.t, self.t)

    def test_invalid_and_protected(self):
        for x in ([True]*6, [1]*7, [-1]*6):
            with self.assertRaises(ValueError):
                Network(8).step(x)
        self.r['targets'][0] = self.r['train'][0][0]
        with self.assertRaises(ValueError):
            run(self.r, 8)

    def test_live_cli(self):
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable,'-B','-m','julius',
                              *args], cwd=ROOT))
        actual = cli('neural', 'example-bits.json', '--adapt')
        self.assertEqual(actual['initial'], 999)
        self.assertEqual(actual['baseline'], cli('live','example-bits.json'))
        self.assertGreater(actual['spikes'], 0)
        self.assertEqual(len(actual['changes']), 3)

    def test_replay_and_scope(self):
        with patch('run_neural.infer', return_value=dict(probes=[0,1], decisions=[
                dict(status='conflict', combined=None, direct=None, julius=None)]*8)):
            more = self.r['train'][24:]
            self.r['train'] = self.r['train'][:24]
            a, state = run(self.r, 32, True)
            state = json.loads(json.dumps(state))
            b, _ = run(self.r, 32, prior=state)
            self.assertEqual(a['decisions'], b['decisions'])
            self.assertTrue(all(d['experimental'] is None for d in b['decisions']))
            with self.assertRaises(ValueError):
                run(self.r, 32, prior=state, source='changed')
            self.r['train'].extend(more)
            c, _ = run(self.r, 32, prior=state)
            self.assertEqual(c['new_rows'], 16)
            self.assertGreater(c['updates'], a['updates'])
            self.r['train'][0][1] ^= 1
            with self.assertRaises(ValueError):
                run(self.r, 32, prior=state)
            state['data']['stages'].clear()
            with self.assertRaises(ValueError):
                run(self.r, 32, prior=state)

    def test_audit_and_abstention(self):
        baseline = dict(probes=[0], decisions=[
            dict(status='none',combined=None,direct=None,julius=None)]*8)
        scores = [y for _,y in self.r['audit']+self.r['pool']] + [.9,.51]*4
        with patch('run_neural.infer',return_value=baseline), patch.object(
                Network,'batch',return_value=(scores,0)):
            a, _ = run(self.r,8)
            self.assertEqual([d['experimental'] for d in a['decisions']], [1,None]*4)
            scores[4] ^= 1
            b, _ = run(self.r,8)
            self.assertFalse(b['audit_pass'])
            self.assertTrue(all(d['experimental'] is None for d in b['decisions']))


class Interactions(unittest.TestCase):
    def test_mask_coverage_and_legacy(self):
        n = Network(999, interactions=True)
        self.assertEqual(set(u.mask for u in n.units), set(range(1,64)))
        self.assertTrue(all(u.mask is None for u in Network(32).units))
        x = (1,0,1,1,1,0)
        self.assertEqual(len(n.features(x)),999)
        self.assertEqual(n.steps,0)

    def test_readout(self):
        from julius.interactions import Readout, basis
        from itertools import product
        xs = list(product((0,1), repeat=6))
        rows = list(map(basis, xs))
        for labels in ([0]*64,[1]*64,[x[1]^x[3]^x[4] for x in xs]):
            model = Readout(rows, labels)
            self.assertTrue(model.consistent)
            self.assertEqual([int(model.score(r)>=.5) for r in rows], labels)
        self.assertFalse(Readout([[0],[0]], [0,1]).consistent)
        with self.assertRaises(ValueError):
            model.score([1])

    def test_checkpoint_modes(self):
        req = json.loads((ROOT/'example-bits.json').read_bytes())
        stub = dict(probes=[1,2],decisions=[dict(status='none',combined=None,
                                                direct=None,julius=None)]*8)
        with patch('run_neural.infer',return_value=stub):
            a, state = run(req,64,True,interactions=True)
            b, _ = run(req,64,prior=json.loads(json.dumps(state)),interactions=True)
            self.assertEqual(a['decisions'],b['decisions'])
            with self.assertRaises(ValueError):
                run(req,64,prior=state)
            # Audit replies can affect admission, never the frozen scores.
            req['audit'][0][1] ^= 1
            c, _ = run(req,64,prior=state,interactions=True)
            self.assertEqual([d['score'] for d in a['decisions']],
                             [d['score'] for d in c['decisions']])

    def test_recovered_abstentions(self):
        from fresh20 import batch
        _, req, truth = next(row for row in batch() if row[0]=='bits/nested/202005')
        result,_ = run(req,interactions=True)
        self.assertTrue(all(d['combined'] is None for d in result['baseline']['decisions']))
        self.assertEqual([d['experimental'] for d in result['decisions']],truth)


class SparseExecution(unittest.TestCase):
    def test_exact_scores(self):
        from julius.interactions import Readout
        from julius.specialization import sparse_batch
        from itertools import product
        t,v,_,_ = case(24,'switch')
        net = Network(82,interactions=True)
        net.fit(t)
        net.optimize(t,v)
        head = Readout([net.features(x) for x,y in t],[y for x,y in t])
        xs = list(product((0,1),repeat=6))*2
        ref = [head.score(net.features(x)) for x in xs]
        out, plan = sparse_batch(net,head,xs)
        self.assertEqual(out,ref)
        self.assertEqual(plan['batch_hits'],64)
        self.assertLess(plan['outputs'],len(net.units))
        self.assertEqual(sparse_batch(net,head,xs,compact=False)[0],ref)
        with self.assertRaises(ValueError):
            sparse_batch(Network(9),head,xs)

    def test_bias_only(self):
        from julius.interactions import Readout
        from julius.specialization import sparse_batch
        head = Readout([[0,0]]*8,[1]*8)
        scores,plan = sparse_batch(Network(2),head,[[0]*6])
        self.assertEqual(scores,[1.])
        self.assertEqual(plan['encoders'],0)

    def test_override_rollback(self):
        from julius.specialization import Specialists,sparse_batch
        from itertools import product
        rows = list(product((0,1), repeat=6))
        train = {x:x[3] for x in rows}
        net = Network(128, interactions=True)
        before = net.features(rows[0])
        head = Specialists(net,train)
        self.assertTrue(head.consistent)
        compact,plan = sparse_batch(net,head,rows,overrides=head.units)
        full,_ = sparse_batch(net,head,rows,compact=False,overrides=head.units)
        self.assertEqual(full,compact)
        self.assertEqual([int(p>=.5) for p in compact],list(train.values()))
        self.assertEqual(before,net.features(rows[0]))
        self.assertFalse(Specialists(net,{x:x[1]^x[2] for x in rows}).consistent)

    def test_numeric_scope(self):
        from specialization_audit import cases
        _,req,_ = list(cases())[4]
        a,state = run(req,64,specialize=True)
        self.assertEqual(state['data']['format'],4)
        self.assertEqual(a['checks'],6)
        with self.assertRaises(ValueError):
            run(req,64)
        with self.assertRaises(ValueError):
            run(req,64,prior=state,source='new',specialize=True)
        req['train'][0][0][0]=7
        with self.assertRaises(ValueError):
            run(req,64,specialize=True)

    def test_mode_replay(self):
        req = json.loads((ROOT/'example-bits.json').read_bytes())
        stub = dict(probes=[1,2],decisions=[dict(status='none',combined=None,
                                                direct=None,julius=None)]*8)
        with patch('run_neural.infer',return_value=stub):
            a,state = run(req,64,True,specialize=True)
            b,_ = run(req,64,prior=json.loads(json.dumps(state)),specialize=True)
            self.assertEqual(a['decisions'],b['decisions'])
            with self.assertRaises(ValueError):
                run(req,64,prior=state,interactions=True)
