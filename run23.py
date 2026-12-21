"""Command interface for one Study 23 store."""
import argparse,json
from contextlib import ExitStack
from pathlib import Path
from threading import Lock
from julius.modes import Modes,create,MODES,ACTIVE
from julius.live import parents
from julius.core import require
from run20 import process


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path)
    commands=p.add_subparsers(dest='command',required=True)
    commands.add_parser('init').add_argument('--budget',type=int,default=32)
    commands.add_parser('status')
    commands.add_parser('mode').add_argument('mode',choices=MODES)
    grant=commands.add_parser('grant')
    grant.add_argument('mode',choices=ACTIVE)
    grant.add_argument('units',type=int)
    commands.add_parser('explore').add_argument('request',type=Path)
    commands.add_parser('consolidate')
    judge=commands.add_parser('judge')
    judge.add_argument('job')
    judge.add_argument('anchor')
    judge.add_argument('answers',type=Path)
    for name in ('submit','retry','show','withdraw'):
        sub=commands.add_parser(name)
        sub.add_argument('job')
        if name=='submit':
            sub.add_argument('request',type=Path)
            sub.add_argument('--pair',nargs=2,metavar=('ID','FILE'))
            for field in ('scope','revision','origin'):sub.add_argument('--'+field,required=True)
            sub.add_argument('--limit',type=int,default=2)
        if name in ('retry','withdraw'):sub.add_argument('anchor')
        if name in ('submit','retry'):
            sub.add_argument('archives',nargs=2)
            sub.add_argument('--in-mode',choices=('interactive','experimental','accelerated'),required=True)
        if name in ('show','withdraw'):sub.add_argument('--trial',action='store_true')
        if name=='show':sub.add_argument('--anchor')
        if name=='withdraw':sub.add_argument('reason')
    a=p.parse_args()
    cmd=a.command
    if cmd=='init':create(a.database,a.budget)
    modes=Modes(a.database)
    state=modes.status()
    expected=state['anchor']
    if cmd in ('status','init'):result=state
    elif cmd=='mode':result=modes.switch(a.mode,expected)
    elif cmd=='grant':result=modes.grant(a.mode,a.units,expected)
    elif cmd=='show':result=modes.show(a.job,a.trial,a.anchor)
    elif cmd=='withdraw':result=modes.withdraw(a.job,a.anchor,a.reason,a.trial)
    elif cmd=='judge':result=modes.judge(a.job,a.anchor,json.loads(a.answers.read_bytes()),expected)
    elif cmd=='explore':
        r=json.loads(a.request.read_bytes())
        result=modes.explore(r['domain'],[x for x,y in r['train']+r['audit']],
                             [x for x,y in r['pool']],expected)
    elif cmd=='consolidate':result=modes.consolidate(expected)
    else:
        require(a.in_mode==state['mode'],'requested mode is not active')
        with ExitStack() as stack:
            roots=[]
            lock=Lock()
            def infer(request):
                with lock:
                    if not roots:roots.append(stack.enter_context(parents(a.archives)))
                return process(request,roots[0])
            if cmd=='retry':result=modes.retry(a.job,a.anchor,infer,expected)
            else:
                items={a.job:json.loads(a.request.read_bytes())}
                if a.pair:
                    key,path=a.pair
                    require(key!=a.job,'duplicate job id')
                    items[key]=json.loads(Path(path).read_bytes())
                result=modes.submit(items,infer,expected,scope=a.scope,revision=a.revision,
                                    origin=a.origin,limit=a.limit)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':main()
