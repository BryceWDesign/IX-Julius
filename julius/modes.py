"""Bounded operating modes for a local, trusted Study 23 store."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json,sqlite3,uuid
from .runtime import Runtime,prepare
from .core import canonical,fingerprint,require,token,normalize
from .compat import build,receipt
from .policy import gaps

FORMAT='julius-modes-23-v1'
REST='resting'
ACTIVE=('interactive','exploratory','experimental','consolidation','accelerated')
MODES=(REST,)+ACTIVE
INFERENCE=('interactive','experimental','accelerated')


def create(path,allowance=32):
    require(type(allowance) is int and 1<=allowance<=100000,'allowance')
    path=Path(path)
    with path.open('xb'):pass
    db=sqlite3.connect(path,isolation_level=None)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        instance=uuid.uuid4().hex
        db.execute('CREATE TABLE metadata (schema_id TEXT,instance TEXT)')
        db.execute('INSERT INTO metadata VALUES (?,?)',(FORMAT,instance))
        db.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY,body BLOB NOT NULL,anchor TEXT NOT NULL)')
        db.execute('CREATE TABLE control (id INTEGER PRIMARY KEY,body BLOB,anchor TEXT)')
        state=dict(mode=REST,epoch=0,spent=dict.fromkeys(ACTIVE,0),limits=dict.fromkeys(ACTIVE,allowance),
                   summary=None,last_question=None)
        save((db,instance),state)
        db.commit()
    finally:db.close()


def save(tx,state):
    db,instance=tx
    anchor=fingerprint([instance,'control',state])
    db.execute('INSERT OR REPLACE INTO control VALUES (1,?,?)',(canonical(state),anchor))
    return dict(state,anchor=anchor)


def change(state,mode):
    state['mode']=mode
    state['epoch']+=1


def charge(state,count=1):
    mode=state['mode']
    require(mode in ACTIVE and count>0,'inactive')
    require(state['spent'][mode]+count<=state['limits'][mode],'mode budget')
    state['spent'][mode]+=count


def finish(state):
    mode=state['mode']
    if mode!=REST and state['spent'][mode]==state['limits'][mode]:change(state,REST)


def job_id(key,trial):
    require(token(key) and len(key)<=145,'job id')
    return ('trial/' if trial else 'main/')+key


def view(pair):
    result=Runtime._view(pair)
    result['mode']=pair[0]['mode']
    result['workspace']='trial' if pair[0]['mode']=='experimental' else 'main'
    if result['workspace']=='trial' and result['outputs'] is not None:
        policy=result['outputs']
        result['differences']=sum(x!=y for x,y in zip(policy['julius'],policy['combined'],strict=True))
    return result


class Modes:
    def __init__(self,path):
        self.path=Path(path).resolve()

    @contextmanager
    def transaction(self,write=False,expected=None):
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=30,isolation_level=None)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            meta=db.execute('SELECT schema_id,instance FROM metadata').fetchall()
            require(len(meta)==1 and meta[0][0]==FORMAT,'use a Study 23 store')
            instance=meta[0][1]
            body,anchor=db.execute('SELECT body,anchor FROM control WHERE id=1').fetchone()
            state=json.loads(body)
            require(canonical(state)==body and fingerprint([instance,'control',state])==anchor,'control drift')
            require(expected is None or expected==anchor,'stale control')
            yield (db,instance),state,anchor
            db.commit()
        finally:db.close()

    def status(self):
        with self.transaction() as (_,s,a):return dict(s,anchor=a)

    def switch(self,mode,expected):
        require(mode in MODES and token(expected),'mode or receipt')
        with self.transaction(True,expected) as (tx,s,_):
            if mode!=s['mode']:
                require(REST in (mode,s['mode']),'return to rest first')
                require(mode==REST or s['spent'][mode]<s['limits'][mode],'exhausted')
                change(s,mode)
            return save(tx,s)

    def grant(self,mode,n,expected):
        require(token(expected) and mode in ACTIVE and type(n) is int and 1<=n<=100000,'grant')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']==REST,'grant only at rest')
            s['limits'][mode]+=n
            return save(tx,s)

    def show(self,key,trial=False,expected=None):
        with self.transaction() as (tx,_,_):
            return view(Runtime._get(tx,job_id(key,trial),expected))

    def withdraw(self,key,expected,reason,trial=False):
        require(token(expected) and token(reason),'withdrawal')
        with self.transaction(True) as (tx,s,_):
            k=job_id(key,trial)
            row,_=Runtime._get(tx,k,expected)
            require(row['phase']!='withdrawn','already withdrawn')
            row.pop('packet',None)
            row.pop('receipt',None)
            row.update(phase='withdrawn',reason=reason,generation=row['generation']+1)
            if not trial:s['summary']=None
            elif s.get('last_review',{}).get('job')==key:s.pop('last_review')
            save(tx,s)
            return view(Runtime._put(tx,k,row))

    def explore(self,domain,known,candidates,expected):
        require(token(expected) and 0<len(known)<=64 and 0<len(candidates)<=64,'exploration batch')
        xs=[normalize(domain,x) for x in known]
        pool=[normalize(domain,x) for x in candidates]
        require(len(set(xs+pool))==len(xs+pool),'duplicate point')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']=='exploratory','wrong mode')
            charge(s)
            ranks=[gaps(domain,x,xs) for x in pool]
            i=ranks.index(max(ranks))
            question=dict(domain=domain,input=pool[i],gaps=ranks[i],index=i) if any(ranks[i]) else None
            s['last_question']=question
            if question is None:change(s,REST)
            finish(s)
            save(tx,s)
            return question

    def consolidate(self,expected):
        require(token(expected),'receipt')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']=='consolidation','wrong mode')
            charge(s)
            entries=[]
            for k, in tx[0].execute("SELECT id FROM jobs WHERE id LIKE 'main/%' ORDER BY id"):
                v=view(Runtime._get(tx,k))
                if v['phase']=='complete':
                    entries.append([k,v['anchor'],sum(y is not None for y in v['outputs']['julius'])])
            s['summary']=dict(complete=len(entries),answers=sum(x[2] for x in entries),
                              index=fingerprint(entries),entries=entries)
            finish(s)
            save(tx,s)
            return s['summary']

    def judge(self,key,anchor,truth,expected):
        """Score a completed trial against external labels without altering the graph."""
        require(token(anchor) and token(expected),'receipts')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']=='experimental','trial mode required')
            row=Runtime._get(tx,job_id(key,True),anchor)
            v=view(row)
            require(v['phase']=='complete','trial incomplete')
            domain=row[0]['config']['request']['domain']
            require(type(truth) is list and len(truth)==len(v['outputs']['julius']),'score length')
            labels=[normalize(domain,y,answer=True) for y in truth]
            charge(s)
            scores={}
            for policy,values in v['outputs'].items():
                wrong=sum(x is not None and normalize(domain,x,answer=True)!=y
                          for x,y in zip(values,labels,strict=True))
                held=values.count(None)
                scores[policy]=dict(correct=len(labels)-wrong-held,wrong=wrong,held=held,loss=6*wrong+held)
            verdict=dict(job=key,trial_anchor=anchor,labels_digest=fingerprint(labels),scores=scores)
            s['last_review']=verdict
            finish(s)
            save(tx,s)
            return verdict

    def submit(self,requests,infer,expected,*,scope,revision,origin,limit=2):
        require(1<=len(requests)<=2,'batch size')
        items=[(k,prepare(r,scope,revision,origin,limit),None) for k,r in requests.items()]
        return self._execute(items,infer,expected)

    def retry(self,key,anchor,infer,expected):
        require(token(anchor),'job receipt')
        return self._execute([(key,None,anchor)],infer,expected)

    def _reserve(self,items,expected):
        require(token(expected),'control receipt')
        pending=[]
        views={}
        with self.transaction(True,expected) as (tx,s,_):
            mode=s['mode']
            require(mode in INFERENCE and (len(items)==1 or mode=='accelerated'),'dispatch disabled')
            epoch=s['epoch']
            for key,cfg,prior in items:
                k=job_id(key,mode=='experimental')
                old=Runtime._get(tx,k,prior)
                if prior is None:
                    if old:
                        require(canonical(old[0]['config'])==canonical(cfg),'request conflict')
                        views[key]=view(old)
                        continue
                    attempt=gen=1
                else:
                    row,_=old
                    cfg=row['config']
                    require(row['phase']=='pending' and row['attempt']<cfg['limit'],'retry unavailable')
                    attempt,gen=row['attempt']+1,row['generation']+1
                charge(s)
                row=dict(config=cfg,phase='pending',generation=gen,attempt=attempt,
                         reservation=uuid.uuid4().hex,mode=mode,epoch=epoch)
                _,a=Runtime._put(tx,k,row)
                pending.append((key,k,a))
            save(tx,s)
        return epoch,pending,views

    def _execute(self,items,infer,expected):
        epoch,pending,views=self._reserve(items,expected)
        if not pending:return views
        return self._dispatch(epoch,pending,views,infer)

    def _dispatch(self,epoch,pending,views,infer):
        # Keep the write lock until all workers return. Rest cannot commit over running work.
        with self.transaction(True) as (tx,s,_):
            require(s['mode'] in INFERENCE and s['epoch']==epoch,'expired mode')
            jobs=[]
            for key,k,a in pending:
                row,_=Runtime._get(tx,k,a)
                require(row['phase']=='pending' and row['epoch']==epoch and row['mode']==s['mode'],'stale job')
                jobs.append((key,k,row))
            inputs=[json.loads(canonical(row['config']['request'])) for _,_,row in jobs]
            if len(inputs)>1:
                with ThreadPoolExecutor(2) as workers:results=list(workers.map(infer,inputs))
            else:results=[infer(inputs[0])]
            for (key,k,row),result in zip(jobs,results,strict=True):
                cfg=row['config']
                row['generation']+=1
                packet=build(cfg['request'],result,*cfg['context'],row['generation'])
                row.update(phase='complete',packet=json.loads(packet),receipt=receipt(packet))
                views[key]=view(Runtime._put(tx,k,row))
                if s['mode']!='experimental':s['summary']=None
            finish(s)
            save(tx,s)
            return views
