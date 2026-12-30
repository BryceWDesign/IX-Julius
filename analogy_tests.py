from copy import deepcopy
import json
from pathlib import Path
from random import Random
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from julius.analogy import Library, MAPS, align, consensus, learn, reconcile, solve, views
from julius.core import ContractError
from julius.curiosity import DOMAIN
from julius.modes import create
from analogy_audit import case, render


class Relations(unittest.TestCase):
    def setUp(self):
        self.req, self.truth = case(43001, 'local', 'numbers', 'grids')

    def test_adapters_exhaustive(self):
        rng = Random(48)
        for x in DOMAIN:
            for d, names in [('numbers', ['value', 'magnitude']),
                             ('grids', ['rows-area', 'rows-colors', 'columns-area', 'columns-colors'])]:
                for style, name in enumerate(names):
                    self.assertEqual(views(d, render(d, x, style, rng))[name], x)

    def test_maps_bijective(self):
        actions = {tuple(align(x, m) for x in DOMAIN) for m in MAPS}
        self.assertEqual(len(actions), 24)
        self.assertTrue(all(set(a) == set(DOMAIN) for a in actions))

    def test_generalization_without_structural_duplicates(self):
        out = solve(self.req)
        self.assertEqual(out['reason'], 'accepted')
        self.assertEqual(out['answers'], self.truth)
        self.assertEqual(out['provenance'].count('transfer'), 10)
        mapping, = out['alignments']
        receiver = self.req['receiver']
        donor = {views('numbers', x)[mapping['donor']] for x, _ in self.req['donor']['rows']}
        inputs = [x for x, _ in receiver['support']+receiver['check']]+receiver['inputs']
        action = tuple(mapping[k] for k in ('start', 'step', 'flip'))
        encoded = {align(views('grids', x)[mapping['receiver']], action) for x in inputs}
        self.assertEqual(len(donor | encoded), 64)

    def test_unseen_inputs_cannot_change_alignment(self):
        before = solve(self.req)
        self.req['receiver']['inputs'] = self.req['receiver']['inputs'][2:5]
        after = solve(self.req)
        for k in ['alignments', 'check_predictions', 'reason']:
            self.assertEqual(before[k], after[k])
        self.assertEqual(before['answers'][2:5], after['answers'])

    def test_wrong_check_cannot_select_another_mapping(self):
        before = solve(self.req)
        check = self.req['receiver']['check']
        x, y = check[0]
        check[0] = (x, 1-y)
        after = solve(self.req)
        self.assertEqual(after['reason'], 'contradiction')
        self.assertEqual(after['alignments'], before['alignments'])
        self.assertEqual(after['transferred'], [None]*22)
        self.assertEqual(after['answers'], after['local'])

    def test_contrast(self):
        r = self.req['receiver']
        r['check'] = [(x, 1) for x, _ in r['check']]
        self.assertEqual(solve(self.req)['reason'], 'insufficient_contrast')

    def test_new_raw_input_with_same_structure(self):
        r = self.req['receiver']
        x, y = r['support'][0]
        changed = tuple(tuple(10-v if v else 0 for v in row) for row in x)
        r['check'][0] = (changed, y)
        self.assertEqual(solve(self.req)['reason'], 'repeated_structure')

    def test_adversarial_exception(self):
        same, labels = case(43001, 'late_exception', 'numbers', 'grids')
        self.assertEqual(same, self.req)
        self.assertEqual(labels, [1-y for y in self.truth])
        self.assertEqual(solve(same)['answers'], self.truth)

    def test_ambiguity_and_conflict(self):
        self.assertEqual(consensus([[0, None, 1], [1, 1, 1]], 3), [None, None, 1])
        self.assertEqual(reconcile(0, 1), (None, 'conflict'))
        self.assertEqual(reconcile(None, 0), (0, 'transfer'))
        self.assertEqual(reconcile(1, None), (1, 'local'))

    def test_bounds_and_label_leakage(self):
        for field, value in [('domain', 'numbers'), ('answers', self.truth), ('inputs', []),
                             ('inputs', [self.req['receiver']['check'][0][0]]),
                             ('inputs', [[[1, 1]]]), ('inputs', [[[True]*7]])]:
            copy = deepcopy(self.req)
            copy['receiver'][field] = value
            with self.assertRaises(ContractError):
                solve(copy)
        for rows in [[], [(x, 0) for x in DOMAIN[:12]], [(x, True) for x in DOMAIN[:12]]]:
            with self.assertRaises(ContractError):
                learn('bits', rows)


class Donors(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'donor.db'
        create(self.path, 2)
        self.db = Library(self.path)
        self.spec, _ = case(43001, 'local', 'numbers', 'grids')

    def store(self):
        state = self.db.switch('consolidation', self.db.status()['anchor'])
        return self.db.store('A', **self.spec['donor'], expected=state['anchor'])

    def test_persistence_and_rollback(self):
        before = self.db.status()['anchor']
        with self.assertRaises(ContractError):
            self.db.store('A', **self.spec['donor'], expected=before)
        receipt = self.store()
        with self.assertRaises(ContractError):
            self.store()
        with self.assertRaises(ContractError):
            self.db.store('B', **self.spec['donor'], expected=before)
        with self.assertRaises(ContractError):
            self.db.apply('A', 'bad', self.spec['receiver'])
        self.assertEqual(Library(self.path).apply('A', receipt['anchor'], self.spec['receiver']),
                         solve(self.spec))
        self.assertEqual(self.db.status()['spent']['consolidation'], 1)

    def test_tamper(self):
        receipt = self.store()
        db = sqlite3.connect(self.path)
        with db:
            db.execute("UPDATE analogies SET body='{}'")
        db.close()
        with self.assertRaises(ContractError):
            self.db.apply('A', receipt['anchor'], self.spec['receiver'])

    def test_live_cli(self):
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'julius',
                                                        'analogy', *args]))
        self.db.switch('consolidation', self.db.status()['anchor'])
        receipt = cli('store', self.path, 'A', 'example-donor.json')
        result = cli('apply', self.path, 'A', receipt['anchor'], 'example-receiver.json')
        self.assertEqual(result, cli('demo'))
        self.assertEqual(result, solve(self.spec))
