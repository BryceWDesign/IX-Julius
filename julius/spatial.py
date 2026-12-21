import json,sys,time,hashlib
def check(r):
    if set(r)!={'domain','training','inputs'} or r['domain']!='grids' or len(r['training'])!=5 or len(r['inputs'])!=8:
        raise ValueError('envelope')
    def grid(g):
        if type(g)!=list or not 3<=len(g)<=6 or any(type(a)!=list or not 3<=len(a)<=6 or len(a)!=len(g[0]) or any(type(v)!=int or v not in range(4) for v in a) for a in g):
            raise ValueError('bad grid')
        return tuple(map(tuple,g))
    seen=set()
    for p in r['training']:
        if set(p)!={'input','output'}: raise ValueError('fields')
        seen.add(grid(p['input']))
        grid(p['output'])
    seen.update(map(grid,r['inputs']))
    if len(seen)!=13:raise ValueError('overlap')
if __name__=='__main__':
    sys.path.insert(0,sys.argv[2])
    r=json.load(sys.stdin)
    check(r)
    t,q=r['training'],r['inputs']
    if sys.argv[1]=='zero':
        from ix_zero.grid_relational import infer
        a=infer([(p['input'],p['output']) for p in t],q,budget=10000)
        values=a['predictions']
        work=dict(attempted=a['attempted'],exhausted=a['budget_exhausted'])
    else:
        from vincent.spatial import investigate_spatial
        a=investigate_spatial({'spatial':dict(train=t,queries=q)})
        values=[p['preferred'] for p in a['expanded']['predictions']]
        work=dict(attempted=a['attempted_programs'])
    binding=hashlib.sha256(json.dumps([sys.argv[1],r],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    print(json.dumps(dict(binding=binding,values=values,work=work,cpu=time.process_time())))
