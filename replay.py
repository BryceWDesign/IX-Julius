"""Host adapter for the Study 03 checkpoint. No target truth goes into the kernel."""
from pathlib import Path
from collections import Counter,defaultdict
from zipfile import ZipFile
from julius.core import Episode, Limits, canonical, require, fingerprint
import hashlib,json,sys,gzip

ROOT=Path(__file__).resolve().parent
PREVIOUS='b15c66938403872205575d6ce6da7ab14186ea2374cc6efb281a406fecfc5b1b'

def extract(path):
    require(hashlib.sha256(path.read_bytes()).hexdigest()==PREVIOUS,'wrong checkpoint')
    with ZipFile(path) as z:
        prefix=next(p[:-len('parents.json')] for p in z.namelist() if p.endswith('/parents.json'))
        def read(name):return z.read(prefix+name)
        parents=json.loads(read('parents.json'))
        versions={d['root']:d['revision'] for d in parents}
        engines={'zero':versions['IX-Zero-main'],'vincent':versions['IX-Vincent-main']}
        for i,(raw,cost) in enumerate(zip(read('final/rows.jsonl').splitlines(),
                                          read('final/cpu.jsonl').splitlines(),strict=True)):
            r,c=json.loads(raw),json.loads(cost)
            require(all(r[k]==c[k] for k in ['domain','family','seed']),'cost row')
            arms=dict(engines)
            if 'tree' in r['raw']:arms['tree']=engines['zero']
            tracks={}
            for name,t in r['tracks'].items():
                indices=r['audit']+t['probes']
                tracks[name]=dict(probes=t['probes'],evidence=[[j,r['labels'][j]] for j in indices],
                                  expected={a:t['answers'][a] for a in [*arms,'union','agreement']})
            yield dict(context=f's03-{i:03d}',domain=r['domain'],root='project-generator',
                       training=list(zip(r['train'],r['training'],strict=True)),inputs=r['inputs'],
                       audit=r['audit'],pool=r['pool'],targets=r['target'],engines=arms,
                       offers=r['raw'],work=r['work'],cpu=c['cpu'],tracks=tracks)

def execute(r,name,reverse=False):
    track=r['tracks'][name]
    limits={'bits':Limits(3,46,2,24),'numbers':Limits(2,16,2,24),'grids':Limits(2,8,2,8)}
    e=Episode(**{k:r[k] for k in ['context','domain','root','training','inputs',
                                  'audit','pool','targets','engines']},limits=limits[r['domain']])
    require(set(e.request())=={'domain','training','inputs'},'request boundary')
    for arm in sorted(r['engines'],reverse=reverse):
        e.submit(arm,e.ticket(arm),r['offers'][arm],r['work'][arm],r['cpu'][arm])
    seal=e.freeze(track['probes'])
    result=e.seal(seal,dict(track['evidence']))
    expected=track['expected']
    for arm,status in result['audit'].items():
        vals=[r['offers'][arm][j] if status['passed'] else None for j in r['targets']]
        require(canonical(vals)==canonical(expected[arm]),'arm drift')
    for i,d in enumerate(result['decisions']):
        require(canonical(d['value'])==canonical(expected['union'][i]),'union drift')
        strict=d['value'] if d['status']=='agreement' else None
        require(canonical(strict)==canonical(expected['agreement'][i]),'agreement drift')
    return result

def fixtures():
    return json.loads(gzip.decompress((ROOT/'fixtures.json.gz').read_bytes()))

def replay(rows):
    require(len(rows)==len(set(r['context'] for r in rows))==218,'inventory')
    summary=defaultdict(lambda:defaultdict(Counter))
    traces=[]
    for r in rows:
        require(set(r['tracks'])=={'projection','distance','random'},'tracks')
        for name in sorted(r['tracks']):
            out=execute(r,name)
            require(canonical(execute(r,name,True))==canonical(out),'arrival order')
            counts=summary[r['domain']][name]
            counts['episodes']+=1
            counts.update(d['status'] for d in out['decisions'])
            for arm,a in out['audit'].items():
                counts[arm+'.'+('contradicted' if a['wrong'] else 'missing' if a['missing'] else 'passed')]+=1
            traces.append(dict(track=name,**out))
    return dict(episodes=len(traces),decisions=sum(len(t['decisions']) for t in traces),
                summary=summary,trace_digest=fingerprint(traces)),traces

def write_gz(name,obj):
    (ROOT/name).write_bytes(gzip.compress(canonical(obj),mtime=0))

if __name__=='__main__':
    if len(sys.argv)==2:
        items=list(extract(Path(sys.argv[1])))
        write_gz('fixtures.json.gz',items)
    summary,traces=replay(fixtures())
    write_gz('traces.json.gz',traces)
    (ROOT/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(summary['episodes'],summary['decisions'],summary['trace_digest'])
