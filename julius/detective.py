"""Abductive investigation over a supplied finite causal model."""
from itertools import combinations, product
import json

from .collision import intervene
from .core import canonical, fingerprint, normalize, require, sequence, token
from .modes import Modes, REST, change, charge, save


def names(items, maximum):
    require(sequence(items) and len(items) <= maximum and all(token(v) for v in items)
            and len(set(items)) == len(items), 'names')
    return tuple(items)


class Case:
    """Each bit in a mask denotes a possible assignment to all hidden roots."""

    def __init__(self, spec):
        require(type(spec) is dict and set(spec) ==
                {'roots','equations','reports','targets','allowed','faults','budget'}, 'case fields')
        self.roots = names(spec['roots'], 8)
        self.targets = names(spec['targets'], 8)
        self.allowed = sorted(names(spec['allowed'], 16))
        require(self.roots and self.targets and not set(self.targets).intersection(self.allowed),
                'protected target')
        self.faults = spec['faults']
        self.budget = spec['budget']
        require(type(self.faults) is int and 0 <= self.faults <= 3 and
                type(self.budget) is int and 0 <= self.budget <= 16, 'bounds')
        self.worlds = {}
        for bits in product((0, 1), repeat=len(self.roots)):
            model = dict(roots=dict(zip(self.roots, bits)), equations=spec['equations'],
                         allowed=[], protected=[], goal={self.roots[0]:0})
            # The same structural evaluator as the intervention planner.
            self.worlds[bits] = intervene(model)['baseline']
        self.all = (1 << len(self.worlds))-1
        self.ones = {k:sum(1 << i for i, w in enumerate(self.worlds.values()) if w[k])
                     for k in next(iter(self.worlds.values()))}
        require(set(self.targets).union(self.allowed) <= self.ones.keys(), 'unknown node')
        require(sequence(spec['reports']) and len(spec['reports']) <= 48, 'reports')
        self.sources = {}
        for row in spec['reports']:
            require(type(row) is dict and set(row) == {'source','node','value'}
                    and token(row['source']) and token(row['node']) and row['node'] in self.ones,
                    'report')
            source = row['source']
            match = self.match(row['node'], row['value'])
            self.sources[source] = self.sources.get(source, self.all) & match

    def match(self, node, value):
        return self.ones[node] if normalize('bits', value, answer=True) else self.all ^ self.ones[node]

    def possible(self, sources, verified, limit):
        # Dynamic program for at most k incompatible source groups.
        masks = [verified]*(limit+1)
        for source in sources:
            match = self.sources[source]
            for n in range(limit, -1, -1):
                masks[n] = (masks[n] & match) | (masks[n-1] if n else 0)
        return masks[-1]

    def answer(self, mask, node):
        yes = mask & self.ones[node]
        return None if not mask or yes not in (0, mask) else int(bool(yes))

    def loss(self, mask):
        # Prefer guaranteed answers, then fewer pairs of worlds disagreeing on a target.
        n = mask.bit_count()
        counts = [(mask & self.ones[k]).bit_count() for k in self.targets]
        return (n*sum(0 < c < n for c in counts), sum(c*(n-c) for c in counts))

    def plan(self, mask, pool, depth):
        best = (*self.loss(mask), 0, '')
        for k in pool:
            yes = mask & self.ones[k]
            if not yes or yes == mask:
                continue
            parts = (mask ^ yes, yes)
            if depth == 2:
                children = [self.plan(m, pool, 1) for m in parts]
            else:
                children = [(*self.loss(m), 0) for m in parts]
            totals = [sum(p[i] for p in children) for i in range(3)]
            best = min(best, (totals[0], totals[1], totals[2]+mask.bit_count(), k))
        return best

    def explain(self, replies, remaining=None):
        require(sequence(replies) and len(replies) <= self.budget, 'reply bound')
        verified = self.all
        pool = list(self.allowed)
        for r in replies:
            require(sequence(r) and len(r)==2 and r[0] in pool, 'unauthorized or repeated question')
            pool.remove(r[0])
            verified &= self.match(*r)
        left = self.budget-len(replies)
        if remaining is not None:
            require(type(remaining) is int and remaining >= 0, 'allowance')
            left = min(left, remaining)
        sources = sorted(self.sources)
        mask = self.possible(sources, verified, self.faults)
        answers = {k:self.answer(mask,k) for k in self.targets}
        # One extra faulty source OR one untrusted measurement, never both.
        wider = self.possible(sources, verified, self.faults+1)
        for omitted in range(len(replies)):
            relaxed = self.all
            for index, (k,y) in enumerate(replies):
                if index != omitted:
                    relaxed &= self.match(k,y)
            wider |= self.possible(sources, relaxed, self.faults)
        cautious = {k:self.answer(wider,k) if mask else None for k in self.targets}
        core = []
        if not mask:
            core = sources.copy()
            for s in sources:
                smaller = [k for k in core if k != s]
                if not self.possible(smaller, verified, self.faults):
                    core = smaller
        possible = []
        for i, bits in enumerate(self.worlds):
            if mask >> i & 1:
                bad = [k for k in sources if not (self.sources[k] >> i & 1)]
                possible.append(dict(roots=dict(zip(self.roots,bits)), conflicting=bad))
        possible.sort(key=lambda h:len(h['conflicting']))
        must_conflict = [s for s in sources if mask and not mask & self.sources[s]]
        question = None
        if not mask:
            status = 'inconsistent' if verified else 'impossible_measurements'
        elif None not in answers.values():
            status = 'resolved'
        elif not left:
            status = 'budget'
        else:
            question = self.plan(mask, pool, min(2,left))[-1] or None
            status = 'ask' if question else 'indistinguishable'
        partition = None
        if question:
            partition = [(mask & self.match(question,y)).bit_count() for y in (0,1)]
        return dict(status=status, answers=answers, cautious=cautious, alternatives=possible, question=question,
                    branches=partition, incompatible_sources=must_conflict, conflict_core=core,
                    replies=list(replies))

    def robust(self, replies, goal, protected, controls):
        """Find smallest common root settings that work in every remaining world."""
        candidates = self.explain(replies)['alternatives']
        protected = names(protected, 32)
        controls = names(controls, 8)
        require(type(goal) is dict and goal and set(goal) <= self.ones.keys() and
                set(controls) <= set(self.roots) and set(protected) <= self.ones.keys() and
                not set(goal).intersection(controls+protected), 'action scope')
        for value in goal.values():
            normalize('bits', value, answer=True)
        require(candidates, 'no consistent worlds')
        solutions = []
        for size in range(3):
            for subset in combinations(sorted(controls),size):
                for values in product((0,1), repeat=size):
                    action = dict(zip(subset, values))
                    for h in candidates:
                        old = tuple(h['roots'][k] for k in self.roots)
                        new = tuple(action.get(k,h['roots'][k]) for k in self.roots)
                        after = self.worlds[new]
                        if (any(after[k] != v for k,v in goal.items()) or
                                any(after[k] != self.worlds[old][k] for k in protected)):
                            break
                    else:
                        solutions.append(action)
            if solutions:
                break
        return dict(worlds=len(candidates), minimal=solutions)


class Investigation(Modes):
    """Reserve one exploratory unit per issued question, before accepting evidence."""
    def _load(self, tx, key):
        db, instance = tx
        require(token(key), 'case id')
        db.execute('CREATE TABLE IF NOT EXISTS investigations (id TEXT PRIMARY KEY, body BLOB, anchor TEXT)')
        row = db.execute('SELECT body,anchor FROM investigations WHERE id=?', (key,)).fetchone()
        if row is None:
            return None
        body, anchor = row
        data = json.loads(body)
        require(canonical(data)==body and fingerprint([instance,'detective-v1',key,data])==anchor,
                'case drift')
        return data, anchor

    def inspect(self, key):
        with self.transaction(True) as (tx, _, _):
            pair = self._load(tx,key)
            require(pair, 'unknown case')
            return dict(pair[0]['report'],receipt=pair[1])

    def step(self, key, expected, *, spec=None, receipt=None, node=None, value=None):
        require(token(expected), 'control')
        with self.transaction(True,expected) as (tx,state,_):
            require(state['mode']=='exploratory', 'enter exploratory mode')
            pair = self._load(tx,key)
            if pair is None:
                require(spec is not None and receipt is node is value is None, 'unknown case')
                replies = []
            else:
                data, anchor = pair
                require(spec is None and receipt==anchor and token(node)
                        and node==data['report']['question'], 'stale or unsolicited reply')
                spec = data['spec']
                replies = data['report']['replies']+[[node,value]]
            left = state['limits']['exploratory']-state['spent']['exploratory']
            report = Case(spec).explain(replies, left)
            if report['question']:
                charge(state)
            else:
                change(state,REST)
            data = dict(spec=spec, report=report)
            db, instance = tx
            anchor = fingerprint([instance,'detective-v1',key,data])
            db.execute('INSERT OR REPLACE INTO investigations VALUES (?,?,?)',
                       (key,canonical(data),anchor))
            save(tx,state)
            return dict(report,receipt=anchor)
