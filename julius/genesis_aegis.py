"""Independent host-side AEGIS: authorized observations, sealed audits, bounded inputs."""
from .core import fingerprint, normalize, require
from .genesis_models import INDEX, predict

MAX_SOURCES = 32
PARTITIONS = ('known', 'pool', 'audit', 'holdout')


class World:
    def __init__(self, document):
        require(type(document) is dict and set(document)=={'sources'}, 'dataset schema')
        raw = document['sources']
        require(type(raw) is dict and 1 <= len(raw) <= MAX_SOURCES, 'source limit')
        self._data = {}
        for name, spec in sorted(raw.items()):
            require(type(name) is str and 0 < len(name) <= 60 and name.isascii()
                    and all(c.isalnum() or c in '-_' for c in name), 'source name')
            require(type(spec) is dict and set(spec)==set(PARTITIONS), 'partition schema')
            clean, seen = {}, set()
            for part in PARTITIONS:
                rows = spec[part]
                require(type(rows) is list and 1 <= len(rows) <= 64, 'partition size')
                clean[part] = {}
                for row in rows:
                    require(type(row) is list and len(row)==2, 'row')
                    x = normalize('bits', row[0])
                    y = normalize('bits', row[1], answer=True)
                    require(x not in seen, 'partition overlap or duplicate')
                    seen.add(x)
                    clean[part][x] = y
            self._data[name] = clean
        self.identity = fingerprint(document)

    def initial(self):
        return {name: {'rows': [[list(x), y] for x,y in spec['known'].items()],
                       'allowed': [list(x) for x in sorted(spec['pool'])],
                       'queries': 0, 'closed': False}
                for name, spec in self._data.items()}

    def observe(self, source, x):
        """The learner cannot authorize observations or request audit/holdout labels."""
        x = tuple(x)
        require(source in self._data and x in self._data[source]['pool'], 'unapproved probe')
        return self._data[source]['pool'][x]

    def audit(self, source, rows, baseline, proposal):
        """One-use, independent scored comparison on disjoint, non-queryable rows."""
        rows = self._validated_rows(source, rows)
        truth = self._data[source]['audit']
        a, b = predict(rows, baseline), predict(rows, proposal)
        def loss(fit):
            return sum((fit['probabilities'][INDEX[x]]-y)**2 for x,y in truth.items())/len(truth)
        before, after = loss(a), loss(b)
        def wrong(fit, x, y):
            p = fit['probabilities'][INDEX[x]]
            return (p >= .9 and y==0) or (p <= .1 and y==1)
        regressions = sum(wrong(b,x,y) and not wrong(a,x,y) for x,y in truth.items())
        return {'accepted': after < before-1e-7 and not regressions, 'new_confident_errors': regressions,
                'baseline_brier': before,
                'proposal_brier': after, 'audit_count': len(truth)}

    def _validated_rows(self, source, rows):
        spec = self._data[source]
        allowed = {**spec['known'], **spec['pool']}
        clean = [(normalize('bits',x), normalize('bits',y,answer=True)) for x,y in rows]
        require(len({x for x,_ in clean})==len(clean)
                and all(x in allowed and allowed[x]==y for x,y in clean)
                and all((x,y) in clean for x,y in spec['known'].items()), 'evidence mismatch')
        return clean

    def evaluate(self, state, predictor, *, audit_as_training=False):
        """Read holdout only after run; never return individual labels to learner."""
        result = {}
        for source, record in state['sources'].items():
            rows = self._validated_rows(source, record['rows'])
            if audit_as_training:
                # Benchmark-only label-budget control, not available to learner.
                rows += list(self._data[source]['audit'].items())
            p = predictor(rows)['probabilities']
            truth = self._data[source]['holdout']
            values = [(p[INDEX[x]], y) for x,y in truth.items()]
            result[source] = {'targets': len(values),
                              'correct': sum((q >= .9 and y==1) or (q <= .1 and y==0) for q,y in values),
                              'wrong': sum((q >= .9 and y==0) or (q <= .1 and y==1) for q,y in values),
                              'withheld': sum(.1 < q < .9 for q,y in values),
                              'brier_sum': sum((q-y)**2 for q,y in values)}
        return result
