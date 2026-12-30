"""Gated autonomous expansion of a bounded, reusable symbolic capability library."""
from collections import Counter
from copy import deepcopy
from .core import require, fingerprint, canonical
from .asc_models import freeze
from .asc_world import normalize
from .expansion_programs import (solve,predict,candidate,capability,useful,validate_library,
                                apply,size,MAX_LIBRARY,DEFAULT_BUDGET,MAX_CANDIDATES)

MAX_ROUNDS=12
MAX_TASKS=12
MAX_ROWS=64


def clean_task(raw):
    require(type(raw) is dict and set(raw)=={'id','kind','train','test'},'task fields')
    name=raw['id'];kind=raw['kind']
    require(type(name) is str and 1<=len(name)<=64 and name.isascii() and
            all(c.isalnum() or c in '-_' for c in name),'task id')
    require(kind in ('numeric','grid'),'task kind')
    seen=set();parts={};arity=None;colors=set()
    for part in ('train','test'):
        rows=raw[part]
        require(type(rows) is list and 4<=len(rows)<=MAX_ROWS,'task partition size')
        parts[part]=[]
        for row in rows:
            require(type(row) is list and len(row)==2,'observation fields')
            x,y=normalize(kind,row[0]),normalize(kind,row[1],True)
            key=canonical(x);require(key not in seen,'overlapping task inputs');seen.add(key)
            if kind=='numeric':
                arity=arity or len(x)
                require(arity==len(x),'mixed numeric arity')
            elif part=='train':
                colors.update(c for g in (x,y) for line in g for c in line)
            parts[part].append([x,y])
    return dict(id=name,kind=kind,schema=[arity] if kind=='numeric' else sorted(colors),**parts)


class Curriculum:
    """Host-side task partitions; only public training rows enter synthesis."""
    def __init__(self,document):
        require(type(document) is dict and set(document)=={'schema','rounds','holdout'} and
                document['schema']==1,'curriculum schema')
        require(type(document['rounds']) is list and 1<=len(document['rounds'])<=MAX_ROUNDS,'round limit')
        self._rounds=[];self._holdout=[];self.ids=set();self.content=set()
        self.round_ids=set()
        def tasks(items):
            require(type(items) is list and 1<=len(items)<=MAX_TASKS,'task group limit')
            out=[]
            for raw in items:
                t=clean_task(raw)
                h=fingerprint([t['kind'],sorted(t['train']+t['test'],key=canonical)])
                require(t['id'] not in self.ids and h not in self.content,'duplicate task or partition reuse')
                self.ids.add(t['id']);self.content.add(h);out.append(t)
            return out
        for r in document['rounds']:
            require(type(r) is dict and set(r)=={'id','discover','gate'},'round fields')
            require(type(r['id']) is str and 1<=len(r['id'])<=64 and r['id'] not in self.round_ids,'round id')
            self.round_ids.add(r['id'])
            self._rounds.append(dict(id=r['id'],discover=tasks(r['discover']),gate=tasks(r['gate'])))
        self._holdout=tasks(document['holdout'])
        self.identity=fingerprint(document)
        self.round_hashes=[fingerprint(r) for r in self._rounds]
        self.holdout_hash=fingerprint(self._holdout)

    def public(self,task):
        return {k:deepcopy(task[k]) for k in ('id','kind','schema','train')}

    def discovery(self,index):
        return [self.public(t) for t in self._rounds[index]['discover']]

    def verify_discovery(self,index,name,p):
        matches=[t for t in self._rounds[index]['discover'] if t['id']==name]
        require(len(matches)==1,'unknown discovery task')
        t=matches[0]
        if p is None:return dict(accepted=False,correct=0,checked=0,total=len(t['test']))
        require(all(apply(t['kind'],p,x)==freeze(y) for x,y in t['train']),'inconsistent candidate')
        correct=sum(apply(t['kind'],p,x)==freeze(y) for x,y in t['test'])
        contrast=len({canonical(y) for _,y in t['test']})>1
        return dict(accepted=correct==len(t['test']) and contrast,correct=correct,
                    checked=len(t['test']),total=len(t['test']),contrast=contrast)

    def score(self,tasks,library,mode,budget,raw=False):
        records=[]
        for t in tasks:
            public=self.public(t)
            s=solve(public['kind'],public['schema'],public['train'],library,mode,budget)
            values=[]
            for x,y in t['test']:
                # Targets supplied to predictor only as unlabeled inputs.
                answer=predict(public['kind'],s['models'],x)
                label='withheld' if answer is None else 'correct' if answer==freeze(y) else 'wrong'
                values.append(dict(status=label,input=x,predicted=answer,expected=y) if raw else label)
            status=[a['status'] for a in values] if raw else values
            counts=Counter(status)
            records.append(dict(task=t['id'],kind=t['kind'],stage=s['stage'],
                        tested=s['tested'],fit_rows=s['fit_rows'],visited=s['visited'],
                        exhaustive_search=s['exhausted'],models=len(s['models']),
                        correct=counts['correct'],wrong=counts['wrong'],withheld=counts['withheld'],
                        fully_solved=counts['correct']==len(values),targets=values))
        return records

    def compare(self,index,previous,proposed,budget,kind):
        # Fresh gates are used once by the promotion policy; earlier gates
        # are used only to guard retention, never to search for a better proposal.
        fresh=[t for t in self._rounds[index]['gate'] if t['kind']==kind]
        old=[t for r in self._rounds[:index] for t in r['gate'] if t['kind']==kind]
        results={}
        for label,tasks in (('fresh',fresh),('regression',old)):
            before=self.score(tasks,previous,'adaptive',budget)
            after=self.score(tasks,proposed,'adaptive',budget)
            losses=new_errors=gains=0
            for b,a in zip(before,after,strict=True):
                for x,y in zip(b['targets'],a['targets'],strict=True):
                    losses+=x=='correct' and y!='correct'
                    new_errors+=x!='wrong' and y=='wrong'
                    gains+=x!='correct' and y=='correct'
            extra_solved=sum(a['fully_solved'] and not b['fully_solved'] for b,a in zip(before,after,strict=True))
            results[label]=dict(before=before,after=after,losses=losses,new_errors=new_errors,
                               gains=gains,newly_solved=extra_solved)
        return results

    def evaluate(self,library,budget):
        return {mode:self.score(self._holdout,library,mode,budget,raw=True)
                for mode in ('native','generic','adaptive')}


def fresh_state(host,budget=DEFAULT_BUDGET):
    require(type(budget) is int and 1<=budget<=MAX_CANDIDATES,'search budget')
    return dict(schema=1,dataset=host.identity,round_hashes=host.round_hashes,
                holdout_hash=host.holdout_hash,budget=budget,round=0,library=[],trace=[])


def summarize(records):
    return dict(tasks=len(records),fully_solved=sum(r['fully_solved'] for r in records),
                correct=sum(r['correct'] for r in records),wrong=sum(r['wrong'] for r in records),
                withheld=sum(r['withheld'] for r in records),tested=sum(r['tested'] for r in records),
                fit_rows=sum(r['fit_rows'] for r in records))


def step(state,host):
    require(state['dataset']==host.identity,'curriculum identity changed')
    i=state['round']
    if i>=len(host.round_hashes):return False
    library=validate_library(state['library']);budget=state['budget']
    discovered=[];proposals=[]
    signatures={(e['kind'],e['arity'],e['signature']) for e in library}
    for task in host.discovery(i):
        kind=task['kind'];arity=task['schema'][0] if kind=='numeric' else 0
        result=solve(kind,task['schema'],task['train'],library,'adaptive',budget)
        p=candidate(kind,result['models'])
        audit=host.verify_discovery(i,task['id'],p)
        event=dict(task=task['id'],kind=kind,program=p,search_stage=result['stage'],
                   tested=result['tested'],fit_rows=result['fit_rows'],audit=audit,proposal=None)
        if audit['accepted'] and (kind=='grid' or p[0]!='poly') and useful(kind,p):
            c=capability(kind,arity,p)
            key=(c['kind'],c['arity'],c['signature'])
            if key not in signatures:
                signatures.add(key);proposals.append(c);event['proposal']=c['id']
            else:event['reason']='already represented on finite comparison probes'
        else:event['reason']='no audited nontrivial reusable program'
        discovered.append(event)
    # Choose at most one new abstraction per domain per round from audit-approved
    # discoveries, prioritizing the most expressive (largest bounded data program).
    selected=[]
    for kind in ('numeric','grid'):
        candidates=[c for c in proposals if c['kind']==kind]
        if candidates and len(library)+len(selected)<MAX_LIBRARY:
            selected.append(max(candidates,key=lambda c:(size(c['program']) if kind=='numeric' else
                                                        len(c['program']),c['id'])))
    receipt=dict(round=i+1,round_id=host._rounds[i]['id'],discoveries=discovered,
                 proposals=selected,prior=fingerprint(library),reviews=[],accepted=False)
    # One candidate per domain, evaluated only against that domain's fresh
    # gates. Promotion requires marginal benefit, not hitchhiking in a bundle.
    current=library[:]
    for c in selected:
        updated=current+[c]
        gate=host.compare(i,current,updated,budget,c['kind'])
        accept=(gate['fresh']['newly_solved']>0 and gate['fresh']['gains']>0 and
                not any(g['losses'] or g['new_errors'] for g in gate.values()))
        receipt['reviews'].append(dict(id=c['id'],kind=c['kind'],accepted=accept,gate=gate,
                                       decision='promotion' if accept else 'rejected by transfer/regression gate'))
        if accept:
            current=updated
            receipt['accepted']=True
    state['library']=current
    receipt['decision']=('promotion' if receipt['accepted'] else
                         'rejected by independent transfer/regression gate' if selected else
                         'no novel audited abstraction')
    receipt['next']=fingerprint(state['library'])
    state['round']+=1
    state['trace'].append(receipt)
    return True


def status(state):
    return dict(rounds_completed=state['round'],total_rounds=len(state['round_hashes']),
                runtime='resting' if state['round']==len(state['round_hashes']) else 'paused',
                proposals=sum(len(e['proposals']) for e in state['trace']),
                promoted_rounds=sum(e['accepted'] for e in state['trace']),
                rejected_rounds=sum(bool(e['proposals']) and not e['accepted'] for e in state['trace']),
                retained_capabilities=len(state['library']),
                rejected_capabilities=sum(not r['accepted'] for e in state['trace'] for r in e['reviews']),
                kinds=dict(Counter(e['kind'] for e in state['library'])),
                budget=state['budget'],anchor=fingerprint(state))
