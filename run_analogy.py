"""Learn and transfer a relation between bits, seven readings and grid line statistics."""
import argparse
import json
from pathlib import Path
from julius.analogy import Library, solve
from julius.core import require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('demo')
    actions.add_parser('solve').add_argument('file', type=Path)
    for name in ('store', 'apply'):
        cmd = actions.add_parser(name)
        cmd.add_argument('database')
        cmd.add_argument('key')
        if name == 'apply':
            cmd.add_argument('anchor')
        cmd.add_argument('file', type=Path)
    args = parser.parse_args()
    if args.action == 'demo':
        root = Path(__file__).resolve().parent
        result = solve({name: json.loads((root/f'example-{name}.json').read_bytes())
                        for name in ('donor', 'receiver')})
    else:
        data = json.loads(args.file.read_bytes())
        if args.action == 'solve':
            result = solve(data)
        else:
            db = Library(args.database)
            if args.action == 'store':
                require(type(data) is dict and set(data) == {'domain', 'rows'}, 'donor')
                result = db.store(args.key, data['domain'], data['rows'], db.status()['anchor'])
            else:
                result = db.apply(args.key, args.anchor, data)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
