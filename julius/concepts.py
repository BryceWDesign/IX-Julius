"""Small, auditable version spaces over categorical observations and integer order."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations, islice, permutations, product
import re

from .core import require

TOKEN = re.compile(r'[a-z][a-z0-9_-]{0,31}')
INTEGER = re.compile(r'(?:0|-?[1-9][0-9]{0,8})')
MAX_ROWS = 96


def valid(value):
    return type(value) is str and bool(TOKEN.fullmatch(value) or INTEGER.fullmatch(value))


def check(fields, schema=None, partial=False):
    require(type(fields) is dict and 1 <= len(fields) <= 6, 'supply one to six fields')
    require(all(type(k) is str and TOKEN.fullmatch(k) and valid(v)
                for k,v in fields.items()), 'use short names and categorical or integer values')
    if schema is not None:
        require(set(fields) <= set(schema) and (partial or len(fields)==len(schema)),
                'fields must match '+', '.join(schema))


def signature(axes, fields):
    values = []
    for axis in axes:
        if any(k not in fields for k in axis):
            return None
        if len(axis)==1:
            values.append(fields[axis[0]])
        else:
            a,b = (fields[k] for k in axis)
            if not (INTEGER.fullmatch(a) and INTEGER.fullmatch(b)):
                return None
            values.append('<' if int(a)<int(b) else '>' if int(a)>int(b) else '=')
    return tuple(values)


@dataclass
class Rule:
    axes: tuple
    cells: dict
    source: str = 'local'

    def vote(self, fields):
        return self.cells.get(signature(self.axes,fields))

    def name(self):
        return ' & '.join(' vs '.join(axis) for axis in self.axes)

    def evidence(self, fields):
        cell = self.vote(fields)
        return dict(rule=self.name(), source=self.source, label=cell[0] if cell else None,
                    rows=cell[1] if cell else [])


class Model:
    """Every fit is rebuilt from the currently active evidence, including after undo."""
    def __init__(self, rows):
        require(type(rows) is list and 0<len(rows)<=MAX_ROWS,'need 1 to 96 observations')
        self.rows = []
        self.conflicts = []
        self.seen = {}
        self.rules = []
        self.schema = None
        for i, row in enumerate(rows,1):
            require(type(row) in (list,tuple) and len(row)==2,'expected [fields, outcome]')
            fields,label = row
            check(fields,self.schema)
            require(valid(label),'invalid outcome')
            if self.schema is None:
                self.schema = tuple(sorted(fields))
            key = tuple(fields[k] for k in self.schema)
            if key in self.seen:
                old, index = self.seen[key]
                if old!=label:
                    self.conflicts.append([index,i])
                continue
            self.seen[key] = label,i
            self.rows.append((fields.copy(),label,i))
        self.values = {k: sorted({x[k] for x,_,_ in self.rows}) for k in self.schema}
        self.labels = {y for _,y,_ in self.rows}
        if not self.conflicts and len(self.labels)>1:
            self.rules = self.fit()

    def fit(self):
        axes = [(k,) for k,v in self.values.items() if 1<len(v)<=len(self.rows)//2]
        numbers = [k for k,v in self.values.items() if all(INTEGER.fullmatch(x) for x in v)]
        axes.extend(combinations(numbers,2))
        # Precompute each partition. No outcome or object IDs are input features.
        columns = {a:[signature((a,),x)[0] for x,_,_ in self.rows] for a in axes}
        axes = [a for a in axes if len(set(columns[a]))>1]
        for width in range(1,4):
            found = []
            for keys in combinations(axes,width):
                cells = {}
                for (_,y,i),key in zip(self.rows,zip(*(columns[k] for k in keys))):
                    label,ids = cells.setdefault(key,(y,[]))
                    if label!=y:
                        break
                    ids.append(i)
                else:
                    if all(len(ids)>=2 for _,ids in cells.values()):
                        found.append(Rule(keys,cells))
            if found:
                return found
        return []

    def align(self, donor):
        """Search injective field mappings. Require the entire target history to agree."""
        if self.conflicts or donor.conflicts or len(self.rows)<4 or len(self.labels)<2:
            return []
        if donor.labels!=self.labels:
            return []
        unique = {}
        # Budget applies before acceptance. Never decide from a truncated search.
        tried = 0
        for rule in donor.rules:
            used = sorted({k for axis in rule.axes for k in axis})
            for target in permutations(self.schema,len(used)):
                tried += 1
                require(tried<=8192,'mapping budget exceeded')
                mapping = dict(zip(used,target))
                axes = tuple(tuple(mapping[k] for k in axis) for axis in rule.axes)
                candidate = Rule(axes,rule.cells,'source '+rule.name())
                if all((entry:=candidate.vote(x)) and entry[0]==y for x,y,_ in self.rows):
                    fingerprint = (axes,tuple(sorted((k,v[0]) for k,v in rule.cells.items())))
                    unique.setdefault(fingerprint,candidate)
        return list(unique.values())

    def predict(self, fields, donor=None):
        check(fields,self.schema,partial=True)
        out = dict(answer=None,reason='insufficient evidence',evidence=[],conflicts=self.conflicts)
        if self.conflicts:
            return dict(out,reason='contradictory observations')
        key = tuple(fields.get(k) for k in self.schema)
        if key in self.seen:
            y,i = self.seen[key]
            return dict(out,answer=y,reason='observed',row=i)
        mapped = self.align(donor) if donor else []
        if donor and not mapped:
            return dict(out,reason='no validated transfer')
        rules = self.rules + mapped
        if not rules:
            return out
        evidence = [r.evidence(fields) for r in rules]
        out.update(evidence=evidence,rule_count=len(rules),mapped=len(mapped))
        votes = {e['label'] for e in evidence}
        if None in votes:
            return dict(out,reason='missing field or unseen combination')
        if len(votes)!=1:
            return dict(out,reason='competing predictions')
        return dict(out,answer=votes.pop(),reason='transfer agreement' if mapped else 'rule agreement')

    def probe(self):
        """Prefer an unseen discriminating case, then unobserved rule cells."""
        if self.conflicts:
            return None
        if not self.rules:
            # One-field changes create matched contrasts before a model exists.
            frontier = Counter()
            for row in self.seen:
                for i,k in enumerate(self.schema):
                    for v in self.values[k]:
                        key = row[:i]+(v,)+row[i+1:]
                        if key not in self.seen:
                            frontier[key] += 1
            if not frontier:
                return None
            point = min(frontier,key=lambda x:(-frontier[x],x))
            return dict(fields=dict(zip(self.schema,point)),matched_neighbors=frontier[point])
        best = None
        # Cap total evaluations even if many different partitions tie.
        budget = min(4096, 100000//len(self.rules))
        for point in islice(product(*self.values.values()),budget):
            if point in self.seen:
                continue
            fields = dict(zip(self.schema,point))
            votes = Counter()
            for rule in self.rules:
                cell = rule.vote(fields)
                votes[cell[0] if cell else None] += 1
            missing = votes.pop(None,0)
            pairs = sum(a*b for a,b in combinations(votes.values(),2))
            score = pairs,missing
            if score>(0,0) and (best is None or score>best[0]):
                best = score,dict(fields=fields,votes=dict(votes),unknown=missing)
        return best[1] if best else None

    def report(self):
        return dict(unique=len(self.rows),conflicts=self.conflicts,
                    rules=[rule.name() for rule in self.rules],question=self.probe())

    def contrast(self, field):
        """Matched differences are descriptive. They do not prove causality."""
        require(field in self.schema,'unknown field')
        require(not self.conflicts,'resolve contradictory observations first')
        blocks = defaultdict(list)
        for x,y,i in self.rows:
            blocks[tuple(x[k] for k in self.schema if k!=field)].append((x[field],y,i))
        pairs = [dict(before=a,after=b,changed=a[1]!=b[1])
                 for block in blocks.values() for a,b in combinations(sorted(block),2)]
        return dict(field=field,pairs=pairs,changed=sum(p['changed'] for p in pairs))


def intervention(experiments,field):
    """Summarize user-declared paired interventions separately from passive rows."""
    effects = Counter()
    backgrounds = {}
    for before,after in experiments:
        x,y = before
        z,w = after
        check(x)
        check(z,x)
        require(valid(y) and valid(w) and [k for k in x if x[k]!=z[k]]==[field],
                'change exactly the named field')
        key = tuple(sorted(x.items())),tuple(sorted(z.items()))
        if key in backgrounds:
            require(backgrounds[key]==(y,w),'contradictory paired outcomes')
            continue
        backgrounds[key] = (y,w)
        effects[(x[field],z[field],y,w)] += 1
    return [dict(start=a,end=b,old=y,new=w,count=n)
            for (a,b,y,w),n in sorted(effects.items())]
