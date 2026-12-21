"""Build a frozen lookup model only from Study 06 inputs and archived feedback."""
import json,sys,gzip,time,statistics
from pathlib import Path
from julius.router import ARMS,PRICES,LABEL,CPU_MS,geometry,probe
from julius.live import parents
from julius.core import require
from worlds6 import generate,WORLDS

ROOT=Path(__file__).resolve().parent

def fit(tariff=None):
    features=[]
    outcomes=[]
    timing={a:[] for a in ARMS}
    for f in ['results6.json.gz','holdout6.json.gz']:
        for row in json.loads(gzip.decompress((ROOT/f).read_bytes())):
            d,_,truth=generate(row['seed'],row['layout'])
            pool,target=d['pool'],d['target']
            features.append(geometry(pool,target))
            base=row['zero']['pre']['values']
            scores={}
            for arm in ARMS:
                if arm=='vincent' and tariff is not None:
                    x=tuple(row['plan']['picks']['vincent'])
                else:
                    start=time.process_time_ns()
                    x=probe(arm,d,base)
                    timing[arm].append((time.process_time_ns()-start)/1e6)
                if arm in ('julius','vincent'):
                    require(x==tuple(row['plan']['picks'][arm]),'prior choice drift')
                errors=held=0
                for world in WORLDS:
                    # Reconstruct counterfactual monitor response from S06 host truth.
                    if x is not None and truth(x,world)!=base[44+pool.index(x)]:
                        held+=8
                    else:
                        errors+=sum(y!=p for y,p in zip(row['cases'][world]['labels'],base[-8:],strict=True))
                scores[arm]=(errors,held)
            outcomes.append(scores)
    require(len(features)==144,'prior inventory')
    if tariff is None:
        tariff={a:round(statistics.median(v),6) for a,v in timing.items()}
    return dict(features=features,ranges=[max(1,max(col)-min(col)) for col in zip(*features)],
        cpu_ms=tariff,loss={name:{a:[(r[a][0]*p+r[a][1])/4+(a!='skip')*LABEL+
        tariff[a]*CPU_MS for r in outcomes] for a in ARMS} for name,p in PRICES.items()})

if __name__=='__main__':
    with parents(sys.argv[1:]) as paths:
        sys.path.insert(0,str(paths['vincent']))
        print(json.dumps(fit(),sort_keys=True))
