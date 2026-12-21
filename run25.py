"""Ask, inspect or answer a generated question. Use run23.py for operating modes."""
import argparse,json
from pathlib import Path
from julius.experiment import Simulations


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database')
    actions=parser.add_subparsers(dest='action',required=True)
    for k in ('start','show','answer'):
        action=actions.add_parser(k)
        action.add_argument('key')
        if k=='start':action.add_argument('request',type=Path)
        if k=='answer':
            action.add_argument('anchor')
            action.add_argument('source')
            action.add_argument('value',type=int,choices=(0,1))
    a=parser.parse_args()
    db=Simulations(a.database)
    if a.action=='show':v=db.inspect(a.key)
    elif a.action=='start':v=db.start(a.key,json.loads(a.request.read_bytes()),db.status()['anchor'])
    else:v=db.answer(a.key,a.anchor,a.source,a.value,db.status()['anchor'])
    print(json.dumps(v,indent=2))


if __name__=='__main__':main()
