"""Replay a preselected cross-family sample through the real unified scheduler."""
import argparse,json,shutil,sys,time
from pathlib import Path
from run import dump,sha,score_outputs

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--checkpoint',type=Path,required=True)
    p.add_argument('--experiment',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=a.root.resolve();sys.path.insert(0,str(root))
    from julius.unified_store import UnifiedStore
    from julius.unified import Hosts
    from julius.knowledge_sources import Corpus
    from run_expansion import load
    from run_asc import load_world
    exp=a.experiment.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((exp/'protocol.json').read_text());pub=exp/'public-inputs.json';keyfile=exp/'grader-keys.json'
    assert sha(pub)==protocol['public_sha256'] and sha(keyfile)==protocol['key_sha256'] and sha(a.checkpoint)==protocol['checkpoint_sha256']
    jobs=json.loads(pub.read_text());selection={}
    for j in sorted(jobs,key=lambda r:r['id']):
        if j['id'].startswith('novel/') and j['kind']!='dialogue':selection.setdefault('/'.join(j['id'].split('/')[:3]),j)
    chosen=list(selection.values())+sorted((j for j in jobs if j['id'].startswith('arc1/')),key=lambda j:j['id'])[:8]
    # selection depends on public IDs/families only, never solver performance.
    dump(out/'protocol.json',dict(public_sha256=sha(pub),key_sha256=sha(keyfile),checkpoint_sha256=sha(a.checkpoint),selection=[j['id'] for j in chosen]))
    db=out/'mission.db';shutil.copyfile(a.checkpoint,db)
    h=Hosts(Corpus(root/'knowledge_demo/manifest.json'),load(root/'example-expansion.json'),load_world(root/'example-asc.json'))
    t=time.monotonic();mapping={};errors={}
    with UnifiedStore(db) as store:
        for i,j in enumerate(chosen):
            mid=f'case{i}'
            try:store.submit([dict(id=mid,kind='understanding',domain=j['kind'],train=j['train'],targets=j['targets'])]);mapping[mid]=j
            except ValueError as e:errors[j['id']]=str(e)
        first=store.run(h,steps=64,seconds=300,stop_on_missions=True);dump(out/'first-status.json',first)
        transfers={}
        for mid,j in mapping.items():
            if j.get('transfer'):
                tid=mid+'-transfer';store.submit([dict(id=tid,kind='understanding_transfer',source=mid,targets=j['transfer'])]);transfers[tid]=mid
        second=store.run(h,steps=64,seconds=300,stop_on_missions=True);dump(out/'transfer-status.json',second)
        state=store.load()
    dump(out/'raw-missions.json',state['missions']);dump(out/'errors.json',errors)
    keys=json.loads(keyfile.read_text());results=[]
    for mid,j in mapping.items():
        m=state['missions'][mid];r=m['result'] or {'status':'timeout'}
        v=[o['answer'] for o in r.get('predictions',[])] if 'predictions' in r else None
        item=dict(id=j['id'],predictions=v,scores=score_outputs({'predictions':v} if v is not None else r,keys[j['id']]['expected']),receipt=m['receipt'])
        if mid+'-transfer' in state['missions']:
            mm=state['missions'][mid+'-transfer'];z=mm['result'] or {'status':'timeout'}
            vv=[o['answer'] for o in z.get('predictions',[])] if 'predictions' in z else None
            item['transfer']=vv;item['transfer_scores']=score_outputs({'transfer':vv} if vv is not None else z,keys[j['id']]['transfer'],'transfer')
            item['transfer_receipt']=mm['receipt'];item['source_receipt_verified']=mm.get('source_anchor')==m['receipt']
        results.append(item)
    dump(out/'scored-results.json',results)
    print(json.dumps(dict(selected=len(chosen),admitted=len(mapping),errors=errors,completed=sum(r['receipt'] is not None for r in results),transfer_completed=sum(r.get('transfer_receipt') is not None for r in results),elapsed_seconds=round(time.monotonic()-t,3))))
if __name__=='__main__':main()
