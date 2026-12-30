"""Fit a concept from labeled rows and predict a separate list of unlabeled cases."""
import argparse
import json
from pathlib import Path

from julius.concepts import Model
from julius.core import require


def evaluate(request):
    require(type(request) is dict and {'rows','queries'}<=set(request)<={'rows','queries','source'},
            'expected rows, queries and an optional source')
    queries=request['queries']
    require(type(queries) is list and len(queries)<=64,'at most 64 queries')
    model=Model(request['rows'])
    donor=Model(request['source']) if 'source' in request else None
    return dict(report=model.report(), predictions=[model.predict(q,donor) for q in queries])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    args=parser.parse_args()
    try:
        request=json.loads(args.file.read_bytes())
        print(json.dumps(evaluate(request),sort_keys=True,indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
