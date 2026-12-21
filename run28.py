"""Ask, inspect or answer a generated question. Use run23.py for operating modes."""
import argparse,json
from pathlib import Path
from julius.adaptive_nos import AdaptiveMemory as Memory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database')
    parser.add_argument('--capacity',type=int,default=32)
    parser.add_argument('--bytes',type=int,default=4096)
    actions=parser.add_subparsers(dest='action',required=True)
    for k in ('start','show','answer'):
        action=actions.add_parser(k)
        action.add_argument('key')
        if k=='start':action.add_argument('request',type=Path)
        if k=='answer':
            action.add_argument('anchor')
            action.add_argument('source')
            action.add_argument('value',type=int,choices=(0,1))
    archive=actions.add_parser('archive')
    archive.add_argument('name')
    archive.add_argument('keys', nargs='+')
    batch=actions.add_parser('batch')
    batch.add_argument('keys', nargs='+')
    a=parser.parse_args()
    db=Memory(a.database,a.capacity,a.bytes)
    if a.action=='batch':
        v=dict(views=[db.inspect(k) for k in a.keys], cache=db.stats())
    elif a.action=='archive':v=db.archive(a.name,a.keys,db.status()['anchor'])
    elif a.action=='show':v=db.inspect(a.key)
    elif a.action=='start':v=db.start(a.key,json.loads(a.request.read_bytes()),db.status()['anchor'])
    else:v=db.answer(a.key,a.anchor,a.source,a.value,db.status()['anchor'])
    print(json.dumps(v,indent=2))


if __name__=='__main__':main()
