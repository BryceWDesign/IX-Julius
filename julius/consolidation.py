"""Versioned local observations with receipt-checked replay on every reuse."""
import json
from .core import canonical, fingerprint, token, require
from .curiosity import select
from .modes import charge, change, save, REST
from .questions import Questions
from .simulation import plan
from .rehearsal import merge, transfer


def replay(d):
    """Earlier inquiries record questions but not their remaining shared allowance."""
    require(d['method'] in ('simulate', 'split', 'intrinsic', 'directed')
            and d['decision']['question'] is None and not d['tolerate'], 'closed exact original required')
    rows = list(d['known'])
    goals, blocked = d['targets'], d['forbidden']
    for x, y in d['replies']:
        left = d['limit']-len(rows)+len(d['known'])
        require(left > 0, 'budget')
        if d['method'] == 'simulate':
            valid = any(plan(rows, goals, blocked, h)['question'] == tuple(x)
                        for h in range(min(2, left), 0, -1))
        else:
            valid = select(rows, goals, blocked, d['method'])['question'] == tuple(x)
        require(valid, 'unreplayable observation')
        rows.append([x, y])
    end = select(rows, goals, blocked, 'none')
    require(all(end[k] == d['decision'][k] for k in ('models', 'answers')), 'forecast drift')
    return rows


class Memory(Questions):
    def _build(self, tx, keys):
        episodes, refs = [], []
        version = None
        for key in sorted(keys):
            pair = Questions._load(self, tx, key)
            require(pair is not None, 'missing history')
            d, a = pair
            require(version in (None, d['source']), 'mixed sources')
            version = d['source']
            episodes.append(replay(d))
            refs.append([key, a])
        return dict(source=version, refs=refs, rows=merge(episodes))

    def archive(self, name, keys, expected):
        require(token(name) and token(expected) and type(keys) is list and 1 <= len(keys) <= 32
                and all(map(token, keys)) and len(set(keys)) == len(keys), 'archive request')
        with self.transaction(True, expected) as (tx, s, _):
            require(s['mode'] == 'consolidation', 'enter consolidation')
            db, instance = tx
            db.execute('CREATE TABLE IF NOT EXISTS memories (name TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
            require(not db.execute('SELECT 1 FROM memories WHERE name=?', (name,)).fetchone(), 'duplicate')
            data = self._build(tx, keys)
            a = fingerprint([instance, 'memory26', name, data])
            db.execute('INSERT INTO memories VALUES (?,?,?)', (name, canonical(data), a))
            charge(s)
            change(s, REST)
            save(tx, s)
            return dict(anchor=a, source=data['source'], observations=len(data['rows']), episodes=len(keys))

    def _read(self, tx, name, anchor):
        db, instance = tx
        require(token(name) and token(anchor), 'memory receipt')
        require(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='memories'").fetchone(),
                'no memories')
        pair = db.execute('SELECT body,anchor FROM memories WHERE name=?', (name,)).fetchone()
        require(pair and pair[1] == anchor, 'stale memory')
        data = json.loads(pair[0])
        require(canonical(data) == pair[0] and fingerprint([instance, 'memory26', name, data]) == anchor,
                'memory drift')
        require(self._build(tx, [k for k, _ in data['refs']]) == data, 'replay drift')
        return data

    def _load(self, tx, key):
        pair = super()._load(tx, key)
        if pair:
            d, _ = pair
            require(d['method'] == 'transfer', 'use original interface')
            if d['imported']:
                self._read(tx, *d['memory'])
        return pair

    @staticmethod
    def _view(pair):
        view = Questions._view(pair)
        return dict(view, transfer=pair[0]['status'], imported=pair[0]['imported'], memory=pair[0]['memory'])

    def start(self, key, spec, expected):
        require(token(expected) and type(spec) is dict and
                {'source', 'known', 'targets', 'memory', 'anchor'} <= spec.keys() <=
                {'source', 'known', 'targets', 'memory', 'anchor', 'limit', 'forbidden'}, 'request')
        limit = spec.get('limit', 2)
        blocked = spec.get('forbidden', [])
        require(type(limit) is int and 1 <= limit <= 16 and all(type(v) is list for v in
                (blocked, spec['known'], spec['targets'])), 'settings')
        with self.transaction(True, expected) as (tx, s, _):
            require(s['mode'] == 'exploratory' and self._load(tx, key) is None, 'mode or duplicate')
            ref = [spec['memory'], spec['anchor']]
            data = self._read(tx, *ref)
            rows, status = transfer(data['rows'], data['source'], spec['known'], spec['source'],
                                    spec['targets'], blocked)
            d = dict(method='transfer', known=rows, source=spec['source'], targets=spec['targets'],
                     forbidden=blocked, replies=[], limit=limit, link=None, tolerate=0,
                     memory=ref, status=status, imported=len(rows)-len(spec['known']))
            return self._advance(tx, s, key, d)

    def _advance(self, tx, s, key, d):
        db, instance = tx
        horizon = min(2, d['limit']-len(d['replies']), s['limits']['exploratory']-s['spent']['exploratory'])
        d['decision'] = plan(d['known']+d['replies'], d['targets'], d['forbidden'], horizon)
        if d['decision']['question'] is None:
            change(s, REST)
        else:
            charge(s)
        a = fingerprint([instance, 'questions-v1', key, d])
        db.execute('INSERT OR REPLACE INTO questions VALUES (?,?,?)', (key, canonical(d), a))
        save(tx, s)
        return self._view((d, a))
