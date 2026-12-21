"""Persistent local projection batches."""
import argparse,json
from pathlib import Path
from julius.runtime import Runtime,create
from julius.live import parents
from run20 import process


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    cmds=parser.add_subparsers(dest='command',required=True)
    cmds.add_parser('init')
    for name in ('submit','show','retry','withdraw'):
        p=cmds.add_parser(name)
        p.add_argument('job')
        if name=='submit':
            p.add_argument('request',type=Path)
            p.add_argument('--revision',required=True)
            p.add_argument('--scope',required=True)
            p.add_argument('--origin',required=True)
            p.add_argument('--limit',type=int,default=2)
        if name in ('retry','withdraw'):p.add_argument('anchor')
        if name=='show':p.add_argument('--anchor')
        if name=='withdraw':p.add_argument('reason')
        if name in ('submit','retry'):p.add_argument('archives',nargs=2)
    a=parser.parse_args()
    store=Runtime(a.database)
    def infer(r):
        with parents(a.archives) as roots:return process(r,roots)
    if a.command=='init':
        create(a.database)
        result={'created':True}
    elif a.command=='submit':
        result=store.submit(a.job,json.loads(a.request.read_bytes()),infer,scope=a.scope,
                            revision=a.revision,origin=a.origin,limit=a.limit)
    elif a.command=='retry':result=store.retry(a.job,a.anchor,infer)
    elif a.command=='withdraw':result=store.withdraw(a.job,a.anchor,a.reason)
    else:result=store.show(a.job,a.anchor)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':main()
