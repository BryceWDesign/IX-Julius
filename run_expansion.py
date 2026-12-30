"""Run bounded cognitive capability acquisition, independent gates and transfer evaluation."""
import argparse
from pathlib import Path
import json
from julius.core import require
from julius.expansion import Curriculum,status,summarize
from julius.expansion_store import ExpansionStore,read_state
from julius.expansion_programs import solve,predict,candidate

DEFAULT=Path(__file__).resolve().parent/'example-expansion.json'


def load(path):
    p=Path(path)
    require(p.is_file() and p.stat().st_size<=3_000_000,'curriculum file limit')
    return Curriculum(json.loads(p.read_text(encoding='utf8')))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run')
    run.add_argument('checkpoint',type=Path)
    run.add_argument('--curriculum',type=Path,default=DEFAULT)
    run.add_argument('--rounds',type=int,default=1)
    run.add_argument('--seconds',type=int,default=120)
    run.add_argument('--budget',type=int)
    run.add_argument('--append',action='store_true')
    for name in ('status','trace','library','evaluate','solve'):
        q=sub.add_parser(name);q.add_argument('checkpoint',type=Path)
        if name=='evaluate':q.add_argument('--curriculum',type=Path,default=DEFAULT)
        if name=='solve':
            q.add_argument('task',type=Path)
            q.add_argument('--mode',choices=('native','generic','adaptive'),default='adaptive')
    a=p.parse_args(argv)
    if a.command=='run':
        require(a.checkpoint.resolve()!=a.curriculum.resolve(),'checkpoint is not curriculum')
        host=load(a.curriculum)
        with ExpansionStore(a.checkpoint) as db:
            out=db.run(host,rounds=a.rounds,seconds=a.seconds,budget=a.budget,append=a.append)
    else:
        s=read_state(a.checkpoint)
        if a.command=='status':out=status(s)
        elif a.command=='trace':out=s['trace']
        elif a.command=='library':out=s['library']
        elif a.command=='evaluate':
            host=load(a.curriculum)
            require(s['dataset']==host.identity,'curriculum mismatch')
            scores=host.evaluate(s['library'],s['budget'])
            out={mode:dict(summary=summarize(rows),tasks=rows) for mode,rows in scores.items()}
        else:
            from julius.asc_world import normalize
            require(a.task.is_file() and a.task.stat().st_size<=256_000,'task file limit')
            task=json.loads(a.task.read_text(encoding='utf8'))
            require(type(task) is dict and set(task)=={'kind','train','targets'},'prediction task fields')
            kind=task['kind']
            require(kind in ('numeric','grid') and type(task['train']) is list and
                    4<=len(task['train'])<=64 and type(task['targets']) is list and
                    1<=len(task['targets'])<=64,'prediction task limits')
            rows=[];seen=set();colors=set();arity=None
            from julius.core import canonical
            for row in task['train']:
                require(type(row) is list and len(row)==2,'training row shape')
                x,y=normalize(kind,row[0]),normalize(kind,row[1],True)
                key=canonical(x);require(key not in seen,'duplicate training input');seen.add(key)
                if kind=='numeric':
                    arity=arity or len(x);require(len(x)==arity,'mixed arity')
                else:colors.update(v for g in (x,y) for r in g for v in r)
                rows.append([x,y])
            targets=[normalize(kind,x) for x in task['targets']]
            require(all(len(x)==arity for x in targets) if kind=='numeric' else True,'target arity')
            schema=[arity] if kind=='numeric' else sorted(colors)
            result=solve(kind,schema,rows,s['library'],a.mode,s['budget'])
            models=result.pop('models')
            out=dict(result,matching_models=len(models),candidate=candidate(kind,models),
                     predictions=[dict(input=x,answer=predict(kind,models,x)) for x in targets])
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':main()
