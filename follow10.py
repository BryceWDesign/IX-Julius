"""Fresh paired polarity sensitivity. No changed primary results."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,json,gzip
from julius.core import canonical,require
from julius.live import parents
from julius.inquiry import plan,candidates,execute
from julius.polarity import uncertain
from study10 import case,LAYOUTS
from score10 import worlds,optima

JOBS2=[(s,l) for s in range(102000,102008) for l in LAYOUTS]


def follow(records):
    require([(r['seed'],r['layout']) for r in records]==JOBS2,'follow inventory')
    from worlds7 import generate
    scores=defaultdict(lambda:defaultdict(Counter))
    traces=[]
    for rec in records:
        s,l=rec['seed'],rec['layout']
        d,_,truth=generate(s,l)
        require(canonical(case(s,l,rec))==canonical(rec),'follow case')
        for family in ('threshold','radius'):
            plain=candidates(d['pool'],d['target'],rec['base'],family)
            expanded=uncertain(plain)
            trees={'trust':(plain,plan(plain,'active')),'uncertain':(expanded,plan(expanded,'active')),
                   'fixed':(expanded,plan(expanded,'pair'))}
            for k,best in zip(('uncertain','fixed'),optima(expanded)):
                tree=trees[k][1]
                require((tree['cost'],tree['calls'])==best,'polarity optimum')
            for j,values in enumerate(worlds(d,truth,family)):
                for mode in ('honest','inverted','switch'):
                    trace={}
                    for k,(rows,tree) in trees.items():
                        asked=[]
                        def ask(i):
                            flip=mode=='inverted' or (mode=='switch' and bool(asked))
                            asked.append(i)
                            return values[i]^int(flip)
                        out=execute(rows,tree,ask)
                        trace[k]=out
                        c=Counter(probes=len(asked),correct=0,wrong=0,held=0,cases=1)
                        for v,y in zip(out['answer'],values[12:],strict=True):
                            c['held' if v is None else 'correct' if v==y else 'wrong']+=1
                        c['loss']=6*c['wrong']+c['held']+.25*c['probes']
                        scores[mode][k].update(c)
                    traces.append([rec['scope'],family,j,mode,trace])
    return dict(scores=scores,traces=traces)


if __name__=='__main__':
    reverse='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as paths:
        sys.path[:0]=[str(paths[k]) for k in ('zero','vincent')]
        data=[case(s,l) for s,l in (JOBS2[::-1] if reverse else JOBS2)]
    if reverse:data.reverse()
    result=follow(data)
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical([data,result]),mtime=0))
    print(json.dumps(result['scores'],sort_keys=True,indent=2))
