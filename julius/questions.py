"""Durable exploration over Study 23 stores. Only the host can supply observed labels."""
import json
from .core import require,token,canonical,fingerprint
from .modes import Modes,Runtime,REST,change,charge,save,job_id
from .curiosity import select


class Questions(Modes):
    def _load(self,tx,key):
        db,instance=tx
        require(token(key),'inquiry name')
        db.execute('CREATE TABLE IF NOT EXISTS questions (id TEXT PRIMARY KEY,body BLOB,anchor TEXT)')
        row=db.execute('SELECT body,anchor FROM questions WHERE id=?',(key,)).fetchone()
        if row is None:return None
        raw,anchor=row
        data=json.loads(raw)
        require(raw==canonical(data) and anchor==fingerprint([instance,'questions-v1',key,data]),'inquiry drift')
        if data['link']:
            k,a=data['link']
            require(Runtime._view(Runtime._get(tx,k,a))['phase']=='complete','source retired')
        return data,anchor

    @staticmethod
    def _view(pair):
        require(pair is not None,'unknown inquiry')
        d,a=pair
        return json.loads(canonical(dict(anchor=a,source=d['source'],method=d['method'],
                    used=len(d['replies'])+int(d['decision']['question'] is not None),
                    limit=d['limit'],targets=d['targets'],decision=d['decision'])))

    def _advance(self,tx,s,key,d):
        db,instance=tx
        rows=d['known']+d['replies']
        d['decision']=select(rows,d['targets'],d['forbidden'],d['method'],tolerate=d['tolerate'])
        answer=d['decision']
        if answer['question'] is not None:
            if len(d['replies'])>=d['limit'] or s['spent']['exploratory']>=s['limits']['exploratory']:
                answer=select(rows,d['targets'],d['forbidden'],'none',tolerate=d['tolerate'])
                answer['reason']='budget'
                d['decision']=answer
            else:charge(s)
        if answer['question'] is None:change(s,REST)
        a=fingerprint([instance,'questions-v1',key,d])
        db.execute('INSERT OR REPLACE INTO questions VALUES (?,?,?)',(key,canonical(d),a))
        save(tx,s)
        return self._view((d,a))

    def start(self,key,spec,expected):
        require(token(expected) and type(spec) is dict,'request')
        require(set(spec)<={'source','known','targets','forbidden','job','method','limit','tolerate'},'fields')
        require(token(spec.get('source')),'source version')
        method=spec.get('method','intrinsic')
        limit=spec.get('limit',4)
        require(method in ('intrinsic','directed','split') and type(limit) is int and 1<=limit<=16,'settings')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']=='exploratory','enter exploratory mode')
            require(self._load(tx,key) is None,'inquiry already exists')
            link=None
            if 'job' in spec:
                require('known' not in spec and 'targets' not in spec,'fixed source')
                k=job_id(spec['job'],False)
                pair=Runtime._get(tx,k)
                require(Runtime._view(pair)['phase']=='complete','source unavailable')
                row,a=pair
                r=row['config']['request']
                require(r['domain']=='bits','binary job only')
                known=r['train']+r['audit']+[r['pool'][i] for i in row['packet']['result']['probes']]
                targets=r['targets']
                link=[k,a]
            else:
                known=spec.get('known',[])
                targets=spec.get('targets',[])
            require(isinstance(known,list) and isinstance(targets,list),'lists')
            require(method!='directed' or targets,'directed mode needs targets')
            data=dict(source=spec['source'],known=known,targets=targets,link=link,replies=[],
                      forbidden=spec.get('forbidden',[]),method=method,limit=limit,tolerate=spec.get('tolerate',0))
            return self._advance(tx,s,key,data)

    def inspect(self,key):
        with self.transaction(True) as (tx,s,_):return self._view(self._load(tx,key))

    def answer(self,key,anchor,source,value,expected):
        require(token(expected) and type(value) is int and value in (0,1),'binary answer')
        with self.transaction(True,expected) as (tx,s,_):
            require(s['mode']=='exploratory','enter exploratory mode')
            pair=self._load(tx,key)
            require(pair is not None,'unknown inquiry')
            d,a=pair
            require(a==anchor and source==d['source'],'stale answer')
            x=d['decision']['question']
            require(x is not None,'closed')
            d['replies'].append([x,value])
            return self._advance(tx,s,key,d)
