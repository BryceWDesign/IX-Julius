"""Opt-in rolling simulation over a durable exploratory inquiry."""
from .core import canonical, fingerprint, require
from .modes import REST, change, charge, save
from .questions import Questions
from .simulation import plan


class Simulations(Questions):
    def start(self, key, spec, expected):
        require(type(spec) is dict and spec.get('method', 'simulate') == 'simulate', 'simulation request')
        tolerance = spec.get('tolerate', 0)
        require(type(tolerance) is int and tolerance == 0, 'exact only')
        # Reuse the directed request validator, including linked job and target checks.
        return super().start(key, dict(spec, method='directed'), expected)

    def _load(self, tx, key):
        pair = super()._load(tx, key)
        require(pair is None or pair[0]['method'] == 'simulate', 'different inquiry type')
        return pair

    def _advance(self, tx, s, key, d):
        db, instance = tx
        d['method'] = 'simulate'
        remaining = min(d['limit'] - len(d['replies']),
                        s['limits']['exploratory'] - s['spent']['exploratory'])
        d['decision'] = plan(d['known'] + d['replies'], d['targets'], d['forbidden'],
                             depth=min(2, remaining))
        if d['decision']['question'] is None:
            change(s, REST)
        else:
            charge(s)
        anchor = fingerprint([instance, 'questions-v1', key, d])
        db.execute('INSERT OR REPLACE INTO questions VALUES (?,?,?)', (key, canonical(d), anchor))
        save(tx, s)
        return self._view((d, anchor))
