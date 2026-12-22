"""Live six-bit comparative evaluation with external scoring."""
from collections import Counter
import json
from fresh20 import batch
from run_neural import run


def compare():
    for name, request, truth in batch():
        if request['domain'] != 'bits':
            continue
        result, _ = run(request, adapt=True)
        record = Counter()
        for base, new, y in zip(result['baseline']['decisions'], result['decisions'],
                                truth, strict=True):
            for key, value in [('baseline', base['combined']), ('hybrid', new['experimental']),
                               ('raw', int(new['score'] >= .5))]:
                outcome = 'held' if value is None else 'correct' if value == y else 'wrong'
                record[key+'_'+outcome] += 1
        yield dict(name=name, counts=record, passed=result['audit_pass'])


if __name__ == '__main__':
    for row in compare():
        print(json.dumps(row), flush=True)
