import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from julius.core import ContractError, canonical
from julius.curiosity import DOMAIN, gain
from julius.exploration import Exploration, decide, extended, fit, score, validate, observe
from julius.modes import create
from exploration_audit import trial, worlds


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'research.db'
        create(self.path, 24)
        self.db = Exploration(self.path)
        self.sources, self.truth, self.test = worlds(42000, 'mixed')

    def begin(self, limit=24):
        self.db.switch('exploratory', self.db.status()['anchor'])
        return self.db.start('research', self.sources, limit, self.db.status()['anchor'])

    def test_unique_rules(self):
        state, cols = extended()
        masks = {sum(((cols[x] >> i) & 1) << j for j, x in enumerate(DOMAIN))
                 for i in range(state.bit_count())}
        self.assertEqual(len(masks), 5472)

    def test_gain_matches_original(self):
        state, cols = fit(self.sources['A']['known'], False)
        unknown = [x for x in DOMAIN if 0 < state & cols[x] < state]
        self.assertTrue(unknown)
        for x in unknown:
            self.assertEqual(score(state, cols, x, unknown), gain(state, x, DOMAIN))

    def test_no_target_requests_and_reopen(self):
        first = self.begin()
        called = []
        def reply(k, x):
            self.assertIn(x, self.sources[k]['allowed'])
            self.assertNotIn(x, self.test[k])
            self.assertNotIn((k, x), called)
            called.append((k, x))
            return self.truth[k][x]
        self.assertEqual(first, Exploration(self.path).inspect('research'))
        last = Exploration(self.path).run('research', reply)
        self.assertEqual(canonical(last['trace']), canonical(trial(42000, 'mixed', 'checked')['trace']))
        self.assertEqual(len(called), self.db.status()['spent']['exploratory'])
        self.assertEqual(self.db.status()['mode'], 'resting')
        self.assertEqual(last, self.db.run('research', reply))
        for k, report in last['reports'].items():
            for x, y in zip(DOMAIN, report['answers'], strict=True):
                if y is not None:
                    self.assertEqual(y, self.truth[k][x])

    def test_wrong_source_stale_and_invalid(self):
        d = self.begin()
        source = d['question']['source']
        for key, value in [('wrong', 1), (source, True), (source, 2)]:
            with self.assertRaises(ContractError):
                self.db.answer('research', d['anchor'], key, value, self.db.status()['anchor'])
            self.assertEqual(d, self.db.inspect('research'))
        self.db.answer('research', d['anchor'], source, 1, self.db.status()['anchor'])
        with self.assertRaises(ContractError):
            self.db.answer('research', d['anchor'], source, 1, self.db.status()['anchor'])

    def test_budget_and_no_grant(self):
        self.assertEqual(self.begin(0)['reason'], 'budget')
        self.assertEqual(self.db.status()['spent']['exploratory'], 0)
        path = self.path.with_name('tiny.db')
        create(path, 1)
        self.db = Exploration(path)
        self.begin()
        last = self.db.run('research', lambda k, x: self.truth[k][x])
        self.assertEqual(len(last['trace']), 1)
        self.assertEqual(last['reason'], 'budget')
        self.assertTrue(all(y is None for r in last['reports'].values() for y in r['answers']))

    def test_reject_invalid_requests(self):
        for bad in [dict(known=[], allowed=[DOMAIN[0]]*2),
                    dict(known=[[DOMAIN[0], 0]], allowed=[DOMAIN[0]]),
                    dict(known=[], allowed=[], targets=[]), dict(known=[], allowed=[[True]*6])]:
            with self.assertRaises(ContractError):
                validate({'X': bad}, 1)
        for limit in [True, 65, -1]:
            with self.assertRaises(ContractError):
                validate(self.sources, limit)

    def test_failed_check_abstains(self):
        self.sources = {'K': dict(known=[[x, 0] for x in DOMAIN[:30]+DOMAIN[34:]], allowed=DOMAIN[30:34])}
        first = self.begin()
        self.assertEqual(first['question']['kind'], 'check')
        last = self.db.run('research', lambda k, x: 1)
        self.assertEqual(last['reports']['K']['status'], 'inconsistent')
        self.assertEqual(last['reports']['K']['answers'], [None]*64)
        self.assertEqual(len(last['trace']), 1)

    def test_no_permission(self):
        self.sources = {'K': dict(known=[], allowed=[])}
        self.assertIsNone(self.begin()['question'])
        self.assertEqual(self.db.status()['spent']['exploratory'], 0)

    def test_tampering(self):
        self.begin()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE explorations SET anchor='changed'")
        db.close()
        with self.assertRaises(ContractError):
            self.db.inspect('research')

    def test_input_order_and_response_dependence(self):
        changed = 0
        for seed in range(42000, 42020):
            sources = worlds(seed, 'mixed')[0]
            a = validate(sources, 12)
            b = validate(dict(reversed(list(sources.items()))), 12)
            for spec in b.values():
                spec['allowed'].reverse()
            self.assertEqual(decide(a), decide(b))
            q, _ = decide(a)
            observe(a, q, 0)
            observe(b, q, 1)
            left, right = decide(a)[0], decide(b)[0]
            changed += (left['source'], left['input']) != (right['source'], right['input'])
        self.assertGreater(changed, 0)

    def test_replay_after_callback_error(self):
        d = self.begin()
        def unavailable(k, x):
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            self.db.run('research', unavailable)
        self.assertEqual(self.db.inspect('research'), d)
        self.assertEqual(self.db.status()['spent']['exploratory'], 1)

    def test_cli(self):
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'julius', 'explore', 'demo']))
        self.assertTrue(any(t['native_refuted'] for t in result['trace']))
        self.assertEqual(sum(t['question']['kind'] == 'check' for t in result['trace']), 6)
        self.assertEqual(result['reason'], 'no_more_probes')
