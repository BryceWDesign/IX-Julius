"""Fit one task, consolidate a sequence, or reuse a completed Julius exploration."""
import argparse
import json
from pathlib import Path
from julius.flexibility import Learner, episode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('demo')
    sub.add_parser('fit').add_argument('rows', type=Path)
    for name in ('learn', 'import', 'show'):
        cmd = sub.add_parser(name)
        cmd.add_argument('database')
        cmd.add_argument('stream')
        if name == 'learn':
            cmd.add_argument('task')
            cmd.add_argument('rows', type=Path)
        if name == 'import':
            cmd.add_argument('key')
            cmd.add_argument('source')
    args = parser.parse_args()
    if args.action == 'demo':
        from flexibility_audit import demo
        output = demo()
    elif args.action == 'fit':
        output = episode(json.loads(args.rows.read_bytes()))
    else:
        learner = Learner(args.database)
        control = learner.status()['anchor']
        if args.action == 'show':
            output = learner.inspect(args.stream)
        elif args.action == 'import':
            ref = [args.key, args.source]
            from julius.core import fingerprint
            output = learner.learn(args.stream, fingerprint(ref), control, exploration=ref)
        else:
            output = learner.learn(args.stream, args.task, control, rows=json.loads(args.rows.read_bytes()))
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
