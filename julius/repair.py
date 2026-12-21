"""One bounded repair transaction. Only an active, verified version may answer."""
from .core import canonical, fingerprint, require, normalize, token
from .memory import Memory
import json


def correct(known,reported,values):
    require(all(type(v) is int and v in (0,1) for v in (known,reported,*values)),'reading')
    return [v^known^reported for v in values]


def joint(native):
    require(len(native['zero'])==len(native['vincent'])==20,'forecast length')
    return [z if native['audit'] and z==v else None for z,v in
            zip(native['zero'],native['vincent'],strict=True)]


def fits(values,check,offset):
    require(offset in (0,4,8) and len(check)==4,'audit scope')
    require(all(type(v) is int and v in (0,1) for v in check),'audit labels')
    return all(type(x) is int and x==y for x,y in zip(values[offset:offset+4],check,strict=True))


class Repair:
    """Single writer. Version changes are explicit even if training rows are identical."""
    def __init__(self,scope,points,incumbent):
        require(token(scope),'scope')
        self.points=tuple(normalize('bits',x) for x in points)
        require(len(self.points)==20 and len(set(self.points))==20,'partition')
        self.scope=scope
        self.head=fingerprint([scope,self.points])
        self.events=[]
        self._models={}
        self._active=None
        self._retired=set()
        self._add('original',incumbent)
        self._publish('original','checkpoint',[])

    def _add(self,name,entry):
        require(name not in self._models and set(entry)=={'scope','native','data','tools'},'version')
        require(entry['scope']==self.scope and len(entry['data'])==44,'foreign calibration')
        require(entry['tools'] and len(entry['tools'])==2,'tools')
        e=json.loads(canonical(entry))
        values=joint(e['native'])
        require(all(x is None or type(x) is int and x in (0,1) for x in values),'bits')
        mem=Memory(self.scope,name)
        keys=[mem.record('observation','calibration',x,y) for x,y in e['data']]
        require(len(set(keys))==44 and len({tuple(x) for x,y in e['data']}|set(self.points))==64,'overlap')
        claims=[]
        for x,y in zip(self.points,values,strict=True):
            if y is None:continue
            pair=[mem.record('prediction',a,x,y,keys) for a in ('zero','vincent')]
            merged=mem.record('prediction','julius',x,y,pair)
            claims.extend(pair+[merged])
        self._models[name]=(mem,keys,claims,values,fingerprint(e))

    def _retire(self,name):
        require(name not in self._retired,'already retired')
        mem,keys,claims,_,_=self._models[name]
        for k in keys:mem.withdraw(k,'retired calibration')
        require(all(not mem.active(k) for k in claims+keys),'stale dependency')
        self._retired.add(name)
        return [name,len(claims),mem.head]

    def _publish(self,name,action,evidence,retired=None):
        require(name is None or name in self._models and name not in self._retired,'inactive version')
        receipt=None if name is None else [self._models[name][4],self._models[name][0].head]
        event=[self.head,name,action,receipt,list(evidence),retired]
        self.head=fingerprint(event)
        self.events.append(event)
        self._active=name

    def read(self,expected):
        require(expected==self.head,'stale receipt')
        if self._active is None:return [None]*8
        require(self._active not in self._retired,'retired')
        mem=self._models[self._active][0]
        return [view['value'] if (view:=mem.recall(x,predictions=True)) else None for x in self.points[12:]]

    def stage(self,candidate,check):
        require(len(self.events)==1,'phase')
        old=fits(self._models['original'][3],check,0)
        self._add('trial',candidate)
        new=fits(self._models['trial'][3],check,0)
        if old:self._publish('original','retain',check,self._retire('trial'))
        elif new:self._publish('trial','provisional',check)
        else:self._publish(None,'isolate',check,self._retire('trial'))

    def review(self,check):
        require(len(self.events)==2,'phase')
        old=fits(self._models['original'][3],check,4)
        if self._active=='trial' and fits(self._models['trial'][3],check,4):
            self._publish('trial','confirm',check)
        elif self._active=='trial':
            self._publish('original' if old else None,'rollback' if old else 'isolate',
                          check,self._retire('trial'))
        elif old:self._publish('original','recheck',check)
        else:self._publish(None,'isolate',check)

    def recover(self,fresh,check):
        require(len(self.events)==3,'phase')
        fits(self._models['original'][3],check,8)
        self._add('fresh',fresh)
        valid=fits(self._models['fresh'][3],check,8)
        retired=[self._retire(n) for n in self._models if n!='fresh' and n not in self._retired]
        if not valid:retired.append(self._retire('fresh'))
        self._publish('fresh' if valid else None,'recover' if valid else 'isolate',check,retired)
