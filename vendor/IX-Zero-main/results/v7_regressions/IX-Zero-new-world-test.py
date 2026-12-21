"""New authored world challenge. Run with grounded v5 IX-Zero on PYTHONPATH.
Evaluator owns world transitions and labels; Zero owns model fitting and planning.
"""
import copy, json, random, sys
from pathlib import Path
from ix_zero.research_workspace import ResearchWorkspace
from ix_zero.grounded_semantics import generate_probes
SEED=827631
rng=random.Random(SEED)
w=ResearchWorkspace()
# Opaque terms; evaluator meanings are never included in requests.
verbs=['tal','vrek','sorn']
shift=False

def observe(case, shifted=False):
    s, words=case; a,v,b=words; out=copy.deepcopy(s)
    if v in ('tal','tal2'):
        out[b]['mur']=s[a]['mur']-s[b]['mur'] if shifted else s[a]['mur']
    elif v=='vrek':
        out[a]['pel'],out[b]['pel']=s[b]['pel'],s[a]['pel']
    elif v=='sorn':
        if s[a]['pel']<s[b]['pel']:out[b]['mur']=s[a]['mur']
    else:raise ValueError(v)
    return out

def sample(v,phase,i,n=3):
    names=[f'{phase}{i}_{j}' for j in range(n)]
    s={k:{'mur':rng.randint(-25,25),'pel':rng.randint(-25,25)} for k in names}
    a,b=names[:2]
    if v=='sorn' and phase=='train':s[a]['pel']=max(s[a]['pel'],s[b]['pel']) # hidden case initially absent
    if v=='sorn' and phase!='train' and i%2==0:s[a]['pel']=s[b]['pel']-1
    return [s,[a,v,b]]

def fit(v,shifted=False):
    train=[[x,observe(x,shifted)] for x in [sample(v,'train',i) for i in range(8)]]
    pool=generate_probes(train,limit=192)
    audit=[sample(v,'audit',i,4) for i in range(16)]
    req={'command':'task','train':train,'pool':[[x,observe(x,shifted)] for x in pool],'audit':[[x,observe(x,shifted)] for x in audit],'query_budget':32}
    r=w.execute(req)
    return {'request':req,'response':r,'score':score(v,shifted,'test')}

def score(v,shifted,phase):
    rows=[]
    for i in range(48):
        x=sample(v,phase,i,5); y=w.execute({'command':'semantic_predict','s':x[0],'words':x[1]})['value'];rows.append({'input':x,'predicted':y,'expected':observe(x,shifted)})
    return {'correct':sum(r['predicted']==r['expected'] for r in rows),'wrong':sum(r['predicted'] is not None and r['predicted']!=r['expected'] for r in rows),'abstained':sum(r['predicted'] is None for r in rows),'rows':rows}

def plan(start,goal,shifted=False):
    req={'command':'task','start':start,'goal':goal,'max_depth':3,'state_budget':20000}; r=w.execute(req);s=start
    for a in r['result'].get('actions') or []:s=observe([s,a],shifted)
    return {'request':req,'response':r,'actual_final':s,'achieved':all(s[n][f]==v for n,fs in goal.items() for f,v in fs.items())}

out={'seed':SEED,'scope':'evaluator-authored finite structured world, not natural-language understanding or independent benchmark','initial_self_model':w.execute({'command':'self_model'})}
out['initial']={v:fit(v) for v in verbs}
start={'a':{'mur':11,'pel':3},'b':{'mur':7,'pel':9},'c':{'mur':2,'pel':4}}
goal={'a':{'mur':11,'pel':9},'b':{'mur':7,'pel':3},'c':{'mur':11,'pel':4}}
out['initial_plan']=plan(start,goal)
out['shift_before_detection']=score('tal',True,'shift')
x=[start,['a','tal','b']]
out['contradiction']=w.execute({'command':'semantic_challenge','s':x[0],'words':x[1],'observed':observe(x,True)})
out['shift_after_detection']=score('tal',True,'after')
# Existing API requires host to assign a fresh lexeme/scope after invalidation.
out['recovery']=fit('tal2',True)
out['recovered_plan']=plan(start,{'a':{'mur':11},'b':{'mur':4},'c':{'mur':2}},True)
out['final_self_model']=w.execute({'command':'self_model'})
out['open_ended_world_question']=w.execute({'command':'task','text':'What do you think of the world you inhabit, and what would you like to discover about it?'})
Path(sys.argv[1]).write_text(json.dumps(out,indent=2),encoding='utf-8')
for v,r in out['initial'].items():print(v,r['response']['result']['reason'],{k:x for k,x in r['score'].items() if k!='rows'})
for key in ('initial_plan','recovered_plan'):print(key,out[key]['achieved'],out[key]['response'])
for key in ('shift_before_detection','shift_after_detection'):print(key,{k:x for k,x in out[key].items() if k!='rows'})
print('contradiction',out['contradiction']);print('recovery',out['recovery']['response']['result']['reason'],{k:x for k,x in out['recovery']['score'].items() if k!='rows'});print('self',out['final_self_model']);print('open_ended',out['open_ended_world_question'])
