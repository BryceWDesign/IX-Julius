"""Bounded, single-writer evidence graph. Host assigns scope, version and source."""
import json
from .core import canonical, fingerprint, normalize, require, token, sequence


class Memory:
    LIMIT = 512

    def __init__(self, scope, version, domain='bits'):
        require(token(scope) and token(version) and domain in ('bits','numbers','grids'),'context')
        self._context = (scope, version, domain)
        self._head = fingerprint(['memory-v1', self._context])
        self._events = []
        self._nodes = {}
        self._parents = {}
        self._dead = {}
        self._conflicts = set()

    @property
    def head(self):
        return self._head

    def _append(self, event):
        require(len(self._events)<self.LIMIT,'memory full')
        self._head = fingerprint([self.head, event])
        self._events.append(event)

    def _invalidate(self, keys, reason):
        # Insertion order is topological because only live, prior nodes can be cited.
        for node, parents in self._parents.items():
            if node in self._dead:
                continue
            if node in keys:
                self._dead[node] = reason
            elif any(p in self._dead for p in parents):
                self._dead[node] = 'dependency'

    def record(self, kind, owner, x, y, parents=()):
        require(kind in ('observation','prediction') and token(owner),'kind/owner')
        domain = self._context[2]
        x = normalize(domain,x)
        y = normalize(domain,y,answer=True)
        require(sequence(parents) and len(parents)<=128 and all(token(p) for p in parents),'parents')
        deps = tuple(sorted(set(parents)))
        require(bool(deps)==(kind=='prediction'),'observations are roots')
        require(all(self.active(p) for p in deps),'inactive dependency')
        event = ('record',kind,owner,x,y,deps)
        key = fingerprint([self._context,event])
        if key in self._nodes:
            require(self.active(key),'retired node')
            return key
        require(x not in self._conflicts,'conflict requires a new version')
        peers = [(k,n) for k,n in self._nodes.items() if self.active(k) and n[3]==x]
        if kind=='prediction':
            require(all(n[1]!='observation' or n[4]==y for k,n in peers),'known contradiction')
        self._append(event)
        self._nodes[key] = event
        self._parents[key] = deps
        if kind=='observation':
            if any(n[1]=='observation' and n[4]!=y for k,n in peers):
                self._conflicts.add(x)
                self._invalidate({key}|{k for k,n in peers},'conflicting observations')
            else:
                self._invalidate({k for k,n in peers if n[4]!=y},'refuted')
        return key

    def withdraw(self, key, reason):
        require(self.active(key) and token(reason),'withdrawal')
        self._append(('withdraw',key,reason))
        self._invalidate({key},reason)

    def active(self, key):
        return key in self._nodes and key not in self._dead

    def reason(self, key):
        require(key in self._nodes,'unknown node')
        return self._dead.get(key)

    def roots(self, key):
        require(self.active(key),'inactive')
        pending, visited, roots = [key], set(), set()
        while pending:
            k = pending.pop()
            if k in visited:
                continue
            visited.add(k)
            if self._parents[k]:
                pending.extend(self._parents[k])
            else:
                roots.add(k)
        return frozenset(roots)

    def observation(self, key):
        require(self.active(key) and self._nodes[key][1]=='observation','unavailable evidence')
        return self._nodes[key][3:5]

    def recall(self, x, *, predictions=False):
        x = normalize(self._context[2],x)
        pairs = [(k,e) for k,e in self._nodes.items() if self.active(k) and e[3]==x]
        facts = [(k,e) for k,e in pairs if e[1]=='observation']
        chosen = facts or (pairs if predictions else [])
        if not chosen or len({e[4] for k,e in chosen})!=1:
            return None
        roots = set().union(*(self.roots(k) for k,e in chosen))
        return dict(kind=chosen[0][1][1],value=chosen[0][1][4],roots=sorted(roots),
                    sources=sorted({self._nodes[k][2] for k in roots}))

    def dump(self):
        return canonical([self._context,self._events])

    @classmethod
    def restore(cls, data, context, head):
        require(type(data) is bytes and len(data)<=16_000_000,'snapshot size')
        obj = cls(*context)
        saved, events = json.loads(data)
        require(saved==list(obj._context) and type(events) is list and len(events)<=cls.LIMIT,'scope')
        for e in events:
            require(type(e) is list and e and e[0] in ('record','withdraw'),'event')
            (obj.record if e[0]=='record' else obj.withdraw)(*e[1:])
        require(obj.dump()==data and obj.head==head,'history changed')
        return obj
