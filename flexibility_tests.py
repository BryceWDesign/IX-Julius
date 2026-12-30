import json
from math import fsum
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from julius.core import ContractError
from julius.curiosity import DOMAIN
from julius.exploration import Exploration
from julius.flexibility import BASE, GATE, INDEX, NAMES, Learner, adapt, episode, infer, model
from julius.modes import create
from flexibility_audit import stream


class Representations(unittest.TestCase):
    def test_cell_evidence(self):
        a = (1, 0, 0, 0, 1, 0)
        b = (0, 0, 1, 1, 0, 0)
        probability, p = model('group-012', [(a, 1), (b, 1)])
        self.assertEqual(probability, .5)
        self.assertEqual(p[INDEX[DOMAIN[0]]], .5)
        self.assertEqual(model('group-012', [(a, 0), (b, 1)]), (0., None))
        self.assertEqual(model('group-014', [(a, 0), (b, 1)])[0], 0.25)

    def test_sequential_evidence(self):
        rows, _ = next(stream(42420, 'change'))
        prior = adapt(rows[:6])['next_prior']
        joint = 1.
        for i, (x, y) in enumerate(rows):
            p = adapt(rows[:i], prior)['probabilities'][INDEX[x]]
            joint *= p if y else 1-p
        expected = (.45*infer(rows, prior)['evidence'] + .45*infer(rows)['evidence']
                    + .10*2**-len(rows))
        self.assertAlmostEqual(joint, expected, places=12)

    def test_normalization_and_order(self):
        for rows, _ in stream(42420, 'change'):
            a = adapt(rows)
            self.assertEqual(a, adapt(rows[::-1]))
            self.assertAlmostEqual(fsum(a['weights'].values()) + a['mixture']['noise'], 1.)
            for name in ('next_prior', 'next_gate'):
                self.assertAlmostEqual(fsum(a[name].values()), 1.)
                self.assertGreater(min(a[name].values()), 0.)
            self.assertTrue(all(a['answers'][INDEX[x]] == y for x, y in rows))

    def test_prefix_independent_of_future_labels(self):
        rows, _ = next(stream(42420, 'repeat'))
        altered = rows[:5] + [(x, 1-y) for x, y in rows[5:]]
        first, other = (episode(r)['trace'] for r in (rows, altered))
        self.assertEqual(first[:5], other[:5])
        self.assertEqual(first[5]['probability'], other[5]['probability'])

    def test_abandon_and_recover(self):
        prior, gate = BASE, GATE
        for i, (rows, _) in enumerate(stream(42420, 'change')):
            run = episode(rows, prior, gate)
            prior, gate = run['next_prior'], run['next_gate']
            if i == 6:
                old = run['trace'][0]['before']
                self.assertEqual(old, 'group-025')
                self.assertNotIn(old, run['result']['viable'])
                self.assertEqual(run['result']['strategy'], 'group-013')
                self.assertTrue(any(t['refuted'] for t in run['trace']))

    def test_conflict_and_restart(self):
        rows, test = next(stream(42420, 'noise'))
        rejected = adapt(rows+test[:40])
        self.assertEqual(rejected['reason'], 'no_consistent_strategy')
        self.assertTrue(all(rejected['answers'][INDEX[x]] is None for x, _ in test[40:]))
        self.assertTrue(adapt([], rejected['next_prior'], rejected['next_gate'])['viable'])

    def test_invalid_inputs(self):
        for rows in ([], [(DOMAIN[0], True)], [(DOMAIN[0], 1)]*2, [([0]*7, 1)]):
            with self.assertRaises(ContractError):
                episode(rows)
        for invalid in ({}, dict(BASE, local=float('nan')), dict(BASE, count=1)):
            with self.assertRaises(ContractError):
                infer([], invalid)
        with self.assertRaises(ContractError):
            adapt([], gate=dict(GATE, memory=0.))

    def test_no_cross_episode_labels(self):
        prior = adapt([(x, 1) for x in DOMAIN])['next_prior']
        self.assertEqual(adapt([], prior)['probabilities'], [.5]*64)
        self.assertEqual(set(prior), set(NAMES))


class Memory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'flex.db'
        create(self.path, 2)
        self.db = Learner(self.path)
        self.rows, _ = next(stream(42420, 'change'))

    def enter(self):
        return self.db.switch('consolidation', self.db.status()['anchor'])['anchor']

    def test_reopen_and_budget(self):
        a = self.db.learn('lab', 'one', self.enter(), rows=self.rows)
        b = Learner(self.path).learn('lab', 'two', a['control'], rows=self.rows)
        self.assertEqual(a['next_prior'], b['prior'])
        self.assertEqual(self.db.status()['mode'], 'resting')
        self.assertEqual(self.db.inspect('other')['prior'], BASE)
        with self.assertRaises(ContractError):
            self.db.learn('lab', 'three', b['control'], rows=self.rows)

    def test_transaction_and_stale(self):
        old = self.enter()
        a = self.db.learn('lab', 'one', old, rows=self.rows)
        for task, anchor, rows in [('two', old, self.rows), ('one', a['control'], self.rows),
                                   ('two', a['control'], [])]:
            with self.assertRaises(ContractError):
                self.db.learn('lab', task, anchor, rows=rows)
        self.assertEqual(self.db.status()['spent']['consolidation'], 1)
        self.assertEqual(self.db.inspect('lab')['tasks'], ['one'])

    def test_import_completed_only(self):
        db = Exploration(self.path)
        control = db.switch('exploratory', db.status()['anchor'])
        db.start('run', {'S': dict(known=[], allowed=DOMAIN[:5])}, 2, control['anchor'])
        db.switch('resting', db.status()['anchor'])
        with self.assertRaises(ContractError):
            self.db.learn('lab', 'one', self.enter(), exploration=['run', 'S'])
        db.switch('resting', db.status()['anchor'])
        db.switch('exploratory', db.status()['anchor'])
        final = db.run('run', lambda k, x: x[-1])
        a = self.db.learn('lab', 'one', self.enter(), exploration=['run', 'S'])
        self.assertEqual(a['result'], adapt(final['sources']['S']['known']))
        with self.assertRaises(ContractError):
            self.db.learn('lab', 'two', a['control'], exploration=['run', 'S'])

    def test_tampering(self):
        self.db.learn('lab', 'one', self.enter(), rows=self.rows)
        db = sqlite3.connect(self.path)
        with db:
            db.execute("UPDATE strategies SET anchor='invalid'")
        db.close()
        with self.assertRaises(ContractError):
            self.db.inspect('lab')

    def test_cli(self):
        def call(*args):
            return json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'julius', 'flex', *args]))
        self.enter()
        path = self.path.with_suffix('.json')
        path.write_text(json.dumps(self.rows))
        result = call('learn', self.path, 'series', 'a', path)
        self.assertEqual(call('show', self.path, 'series')['prior'], result['next_prior'])
        self.assertEqual(call('fit', path)['result'], result['result'])
        self.assertEqual(len(call('demo')['history']), 12)
