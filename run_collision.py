"""Monitor predictions with ordered feedback or evaluate a supplied causal model."""
import argparse
import json
from pathlib import Path

from julius.collision import Watch, intervene, replay
from julius.core import require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('demo')
    show = commands.add_parser('show')
    show.add_argument('database')
    show.add_argument('key')
    for name in ('replay','causal','start','observe'):
        sub = commands.add_parser(name)
        if name in ('start','observe'):
            sub.add_argument('database')
            sub.add_argument('key')
        if name == 'observe':
            sub.add_argument('receipt')
            sub.add_argument('label', type=int, choices=(0, 1))
        else:
            sub.add_argument('file', type=Path)
    args = parser.parse_args()
    if args.action == 'demo':
        from collision_audit import demo
        result = demo()
    elif args.action == 'show':
        result = Watch(args.database).inspect(args.key)
    elif args.action == 'causal':
        result = intervene(json.loads(args.file.read_bytes()))
    elif args.action == 'replay':
        data = json.loads(args.file.read_bytes())
        require(type(data) is dict and set(data) == {'request','feedback'}, 'replay')
        result = replay(**data)
    else:
        db = Watch(args.database)
        fields = (dict(request=json.loads(args.file.read_bytes())) if args.action == 'start'
                  else dict(receipt=args.receipt, label=args.label))
        result = db.step(args.key, db.status()['anchor'], **fields)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
