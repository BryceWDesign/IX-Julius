"""Reconstruct missing facts and request discriminating measurements."""
import argparse
import json
from pathlib import Path
from julius.detective import Case, Investigation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('demo')
    for verb in ('inspect','plan','start','show','answer'):
        cmd = actions.add_parser(verb)
        if verb in ('start','show','answer'):
            cmd.add_argument('database')
            cmd.add_argument('key')
        if verb in ('inspect','plan','start'):
            cmd.add_argument('case',type=Path)
        if verb == 'plan':
            cmd.add_argument('goal',type=Path)
        if verb == 'answer':
            cmd.add_argument('receipt')
            cmd.add_argument('node')
            cmd.add_argument('value',type=int,choices=(0,1))
    args = parser.parse_args()
    if args.action == 'demo':
        spec = json.loads(Path(__file__).with_name('example-case.json').read_bytes())
        case = Case(spec)
        measurements = dict(motor=1, flow=0, backup=0, heater=1, alarm=1)
        trace = []
        result = case.explain([])
        while result['question']:
            k = result['question']
            trace.append(dict(node=k, alternatives=len(result['alternatives']),
                              branches=result['branches'], reply=measurements[k]))
            result = case.explain(result['replies']+[[k,measurements[k]]])
        plan = case.robust(result['replies'],goal={'flow':1},protected=['heater'],
                           controls=['power','backup','jam'])
        output = dict(trace=trace, conclusion=result, simulated_plan=plan)
    elif args.action in ('inspect','plan'):
        case = Case(json.loads(args.case.read_bytes()))
        output = (case.explain([]) if args.action=='inspect' else
                  case.robust(**json.loads(args.goal.read_bytes())))
    else:
        db = Investigation(args.database)
        if args.action == 'show':
            output = db.inspect(args.key)
        elif args.action == 'start':
            output = db.step(args.key, db.status()['anchor'], spec=json.loads(args.case.read_bytes()))
        else:
            output = db.step(args.key, db.status()['anchor'], receipt=args.receipt,
                             node=args.node, value=args.value)
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
