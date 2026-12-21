"""Local single-writer checkpoints. All visible results pass the Study 21 replay."""
import json,sqlite3,uuid
from contextlib import contextmanager
from pathlib import Path
from .core import canonical,fingerprint,require,token,normalize
from .compat import binding,build,resume,receipt

FORMAT='julius-runtime-22-v1'


def create(path):
    path=Path(path)
    with path.open('xb'):
        pass
    db=sqlite3.connect(path,isolation_level=None)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE metadata (schema_id TEXT, instance TEXT)')
        db.execute('INSERT INTO metadata VALUES (?,?)',(FORMAT,uuid.uuid4().hex))
        db.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, body BLOB NOT NULL, anchor TEXT NOT NULL)')
        db.commit()
    finally:
        db.close()


def prepare(request,scope,revision,origin,limit):
    require(type(limit) is int and 1<=limit<=16,'attempt limit')
    r=json.loads(canonical(request))
    require(len(canonical(r))<=1000000,'request size')
    meta,facts=binding(r,scope,revision,origin)
    for x,y in facts:
        normalize(r['domain'],y,answer=True)
    for i,p in enumerate(r['pool']):
        if i not in meta['probes']:p[1]=None
    return dict(request=r,context=[scope,revision,origin],limit=limit,binding=fingerprint(meta))


class Runtime:
    def __init__(self,path):
        self.path=Path(path).resolve()

    def _point(self,name):
        """Test instrumentation for process termination at transaction boundaries."""

    @contextmanager
    def _transaction(self,action):
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=10,isolation_level=None)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE' if action else 'BEGIN')
            meta=db.execute('SELECT schema_id,instance FROM metadata').fetchall()
            require(len(meta)==1 and meta[0][0]==FORMAT,'unknown store')
            yield db,meta[0][1]
            if action:self._point(action+'-before')
            db.commit()
            if action:self._point(action+'-after')
        finally:
            db.close()

    @staticmethod
    def _get(tx,key,expected=None):
        db,instance=tx
        require(token(key),'job id')
        row=db.execute('SELECT body,anchor FROM jobs WHERE id=?',(key,)).fetchone()
        if row is None:
            require(expected is None,'missing checkpoint')
            return None
        raw,anchor=row
        state=json.loads(raw)
        require(canonical(state)==raw and fingerprint([instance,key,state])==anchor,'checkpoint integrity')
        require(expected is None or expected==anchor,'stale receipt')
        cfg=state['config']
        require(prepare(cfg['request'],*cfg['context'],cfg['limit'])==cfg,'incompatible runtime')
        require(state['phase'] in ('pending','complete','withdrawn') and
                1<=state['attempt']<=cfg['limit'],'state')
        return state,anchor

    @staticmethod
    def _put(tx,key,state):
        db,instance=tx
        anchor=fingerprint([instance,key,state])
        db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?)',(key,canonical(state),anchor))
        return state,anchor

    @staticmethod
    def _view(pair):
        require(pair is not None,'unknown job')
        s,a=pair
        cfg=s['config']
        outputs=None
        if s['phase']=='complete':
            packet=canonical(s['packet'])
            outputs,_=resume(packet,s['receipt'],cfg['request'],*cfg['context'],s['generation'])
        else:
            require('packet' not in s and 'receipt' not in s,'inactive packet')
        return dict(phase=s['phase'],generation=s['generation'],attempt=s['attempt'],
                    limit=cfg['limit'],anchor=a,outputs=outputs)

    def show(self,key,expected=None):
        with self._transaction(None) as tx:
            return self._view(self._get(tx,key,expected))

    def _reserve(self,key,cfg,expected):
        with self._transaction('reserve') as tx:
            current=self._get(tx,key,expected)
            if expected is None:
                require(cfg is not None,'missing receipt')
                if current:
                    require(canonical(current[0]['config'])==canonical(cfg),'request id conflict')
                    return self._view(current),None
                attempt=generation=1
            else:
                s,_=current
                require(s['phase']=='pending','only pending jobs can retry')
                cfg=s['config']
                require(s['attempt']<cfg['limit'],'budget exhausted')
                attempt=s['attempt']+1
                generation=s['generation']+1
            state=dict(config=cfg,phase='pending',generation=generation,attempt=attempt,
                       reservation=uuid.uuid4().hex)
            return self._view(self._put(tx,key,state)),cfg['request']

    def _publish(self,key,anchor,result):
        require(token(anchor),'receipt required')
        with self._transaction('publish') as tx:
            s,_=self._get(tx,key,anchor)
            require(s['phase']=='pending','inactive reservation')
            cfg=s['config']
            s['generation']+=1
            packet=build(cfg['request'],result,*cfg['context'],s['generation'])
            s.update(phase='complete',packet=json.loads(packet),receipt=receipt(packet))
            return self._view(self._put(tx,key,s))

    def _execute(self,key,cfg,expected,infer):
        view,request=self._reserve(key,cfg,expected)
        if request is None:return view
        result=infer(request)
        return self._publish(key,view['anchor'],result)

    def submit(self,key,request,infer,*,scope,revision,origin,limit=2):
        return self._execute(key,prepare(request,scope,revision,origin,limit),None,infer)

    def retry(self,key,expected,infer):
        require(token(expected),'receipt required')
        return self._execute(key,None,expected,infer)

    def withdraw(self,key,expected,reason):
        require(token(reason) and token(expected),'reason and receipt required')
        with self._transaction('withdraw') as tx:
            s,_=self._get(tx,key,expected)
            require(s['phase']!='withdrawn','already withdrawn')
            s.pop('packet',None)
            s.pop('receipt',None)
            s.update(phase='withdrawn',generation=s['generation']+1,reason=reason)
            return self._view(self._put(tx,key,s))
