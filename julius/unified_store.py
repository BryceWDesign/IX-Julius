"""Single SQLite checkpoint for the cooperative runtime; atomic bounded actions."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
from time import monotonic

from .core import canonical,fingerprint,require
from . import unified
from .unified_compute import ComputeMemo,COUNTERS

MAX_STATE=40_000_000


def decode(row):
    require(row is not None,'unified checkpoint not initialized')
    body,anchor=row
    require(type(body) is bytes and len(body)<=MAX_STATE,'unified checkpoint bytes')
    s=json.loads(body)
    require(canonical(s)==body and fingerprint(s)==anchor and s['schema']==1 and
            s['policy'] in unified.POLICIES and type(s['actions']) is int and
            len(s['trace'])==s['actions']<=unified.MAX_ACTIONS,'unified checkpoint integrity')
    from .knowledge_store import decode as check_knowledge
    from .expansion_store import decode as check_expansion
    for part,check in (('knowledge',check_knowledge),('expansion',check_expansion)):
        check((canonical(s[part]),fingerprint(s[part])))
    require(s['identity']['knowledge']==fingerprint(s['knowledge']['sources']) and
            s['identity']['expansion']==s['expansion']['dataset'] and
            len(s['knowledge']['seen'])<=s['knowledge_total'],'component identities')
    r=s['research']
    if r is not None:
        require(unified.expansion_done(s) and r['schema']==1 and
                r['dataset']==s['identity']['research'] and len(r['trace'])==r['step']<=s['research_limit']
                and r['capability_anchor']==fingerprint(r['capabilities'])==fingerprint(s['expansion']['library']),
                'research transfer integrity')
        require(all(fingerprint(v['capabilities'])==r['capability_anchor'] for v in r['sources'].values()),
                'research subject capability binding')
    require(type(s['missions']) is dict and len(s['missions'])<=unified.MAX_MISSIONS and
            sorted(m['sequence'] for m in s['missions'].values())==list(range(len(s['missions']))),
            'mission inventory')
    require(set(s['base_anchors'])=={'knowledge','expansion','research'} and
            set(s['imports'])<=set(s['base_anchors']) and
            all(s['base_anchors'][k]==v for k,v in s['imports'].items()),'initial/import anchors')
    last=dict(s['base_anchors']);completed={};totals=dict.fromkeys(COUNTERS,0)
    for i,event in enumerate(s['trace'],1):
        lane=event['lane'];require(event['action']==i and lane in unified.LANES,'scheduler trace order')
        if lane=='mission':
            d=event['detail'];require(d['id'] not in completed,'duplicate completion')
            completed[d['id']]=(i,d,event['after'])
        else:
            require(event['before']==last[lane],'component anchor discontinuity')
            last[lane]=event['after']
        require(set(event['compute'])==set(COUNTERS),'compute counters')
        for k,v in event['compute'].items():
            require(type(v) is int and v>=0,'compute delta')
            totals[k]+=v
    require(totals==s['compute'],'compute ledger mismatch')
    from .cognitive_workspace import verify_control
    verify_control(s)
    for lane,digest in last.items():require(fingerprint(s[lane])==digest,'component anchor drift')
    for name,m in s['missions'].items():
        require(name==m['request']['id'] and m['status'] in ('pending','complete'),'mission identity/status')
        if m['status']=='pending':
            require(name not in completed and m['result'] is None and m['receipt'] is None,'pending result')
        else:
            require(name in completed,'missing mission receipt')
            i,d,after=completed[name]
            require(m['completed_at']==i and m['source_anchor']==d['source_anchor'] and
                    m['receipt']==d['receipt']==fingerprint([m['request'],m['source_anchor'],m['result'],i]) and
                    d['result_status']==m['result']['status'] and after==fingerprint(m),'mission receipt mismatch')
    require(set(completed)<=set(s['missions']),'unregistered mission completion')
    from .association import verify as verify_association
    verify_association(s)
    from .scenario import verify_mission as verify_scenario_mission
    for m in s['missions'].values():verify_scenario_mission(m)
    from .metacognition import verify as verify_review
    verify_review(s)
    from .targeted_inquiry import verify as verify_inquiry
    verify_inquiry(s)
    from .hypothesis import verify as verify_hypotheses
    verify_hypotheses(s)
    from .evidence_challenge import verify as verify_challenge
    verify_challenge(s)
    from .adaptive_inquiry import verify as verify_investigation
    verify_investigation(s)
    from .population_mission import verify as verify_population
    verify_population(s)
    from .lifelong import verify as verify_lifelong
    verify_lifelong(s)
    from .regulation import verify as verify_regulation
    verify_regulation(s)
    return s


@dataclass(frozen=True)
class SnapshotPart:
    kind: str
    state: dict
    checkpoint_anchor: str


def read_state(path):
    p=Path(path).resolve(strict=True)
    uri=p.as_uri()+'?mode=ro'
    db=sqlite3.connect(uri,uri=True,timeout=20)
    try:return decode(db.execute('SELECT body,anchor FROM unified_state WHERE id=1').fetchone())
    finally:db.close()


def read_research_seed(path):
    """Read an existing ASC checkpoint without opening it for writes."""
    p=Path(path).resolve(strict=True)
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=20)
    try:
        row=db.execute('SELECT body,anchor FROM asc_state WHERE id=1').fetchone()
        require(row is not None,'research checkpoint not initialized')
        body,anchor=row
        require(type(body) is bytes and len(body)<=8_000_000,'research checkpoint bytes')
        state=json.loads(body)
        require(canonical(state)==body and fingerprint(state)==anchor and state['schema']==1 and
                len(state['trace'])==state['step']<=1024,'research checkpoint integrity')
        return state
    finally:db.close()


def parts(state):
    """One atomic read produces both parts with the same overall anchor."""
    anchor=fingerprint(state)
    return SnapshotPart('knowledge',state['knowledge'],anchor),SnapshotPart('expansion',state['expansion'],anchor)


class UnifiedStore:
    def __init__(self,path,cache=True):
        self.path=Path(path).resolve();self.path.parent.mkdir(parents=True,exist_ok=True)
        existed=self.path.exists()
        self.db=sqlite3.connect(self.path,timeout=20,isolation_level=None)
        try:
            tables=self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            require(not existed or tables==[('unified_state',)],'not a unified checkpoint')
            self.db.execute('CREATE TABLE IF NOT EXISTS unified_state (id INTEGER PRIMARY KEY CHECK(id=1),body BLOB NOT NULL,anchor TEXT NOT NULL)')
        except BaseException:self.db.close();raise
        self.memo=ComputeMemo(enabled=cache)

    def __enter__(self):return self
    def __exit__(self,*_):self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK');raise

    def load(self):
        row=self.db.execute('SELECT body,anchor FROM unified_state WHERE id=1').fetchone()
        return decode(row) if row else None

    def save(self,state):
        body=canonical(state)
        require(len(body)<=MAX_STATE,'unified checkpoint size limit')
        self.db.execute('INSERT OR REPLACE INTO unified_state VALUES(1,?,?)',(body,fingerprint(state)))

    def initialize(self,host,**options):
        require(self.path not in host.corpus.paths | {host.corpus.manifest},'checkpoint overlaps corpus')
        with self.transaction():
            require(self.load() is None,'unified checkpoint already initialized')
            state=unified.initial(host,**options)
            self.save(state)
        return unified.summary(state)

    def submit(self,missions):
        with self.transaction():
            s=self.load();require(s is not None,'initialize unified checkpoint first')
            unified.submit(s,missions);self.save(s)
        return unified.summary(s)

    def queue_reviews(self,limit=4):
        """Explicitly authorized admission only; no cognitive action dispatched."""
        from .metacognition import recommendations
        with self.transaction():
            s=self.load();require(s is not None,'initialize unified checkpoint first')
            requests=recommendations(s,limit)
            if requests:
                unified.submit(s,requests)
                self.save(s)
        return dict(queued=requests,checkpoint_anchor=fingerprint(s),actions=s['actions'])

    def queue_hypotheses(self,limit=2):
        """Explicit admission of internally proposed questions; no dispatch."""
        from .hypothesis import portfolio
        with self.transaction():
            s=self.load();require(s is not None,'initialize unified checkpoint first')
            plan=portfolio(s,limit)
            requests=[p['request'] for p in plan['selected']]
            if requests:
                unified.submit(s,requests);self.save(s)
        return dict(queued=requests,portfolio=plan,checkpoint_anchor=fingerprint(s),actions=s['actions'])

    def inquire(self,host,*,steps=16,seconds=120):
        """Explicit foreground authorization for bounded self-selected inquiries."""
        from .targeted_inquiry import MAX_RUN_STEPS,forecast,project,history,audit
        require(type(steps) is int and 0<=steps<=MAX_RUN_STEPS and type(seconds) is int
                and 1<=seconds<=3600,'inquiry run budget')
        require(self.path not in host.corpus.paths | {host.corpus.manifest},'checkpoint overlaps corpus')
        deadline=monotonic()+seconds;done=0
        s=self.load()
        require(s is not None and s['identity']==host.identity(),'unified corpus/curriculum/world identity mismatch')
        if any('inquiry' in t for t in s['trace']):audit(s,host)
        if any('challenge' in t for t in s['trace']):
            from .evidence_challenge import audit as audit_challenge
            audit_challenge(s,host)
        if any('investigation' in t for t in s['trace']):
            from .adaptive_inquiry import audit as audit_investigation
            audit_investigation(s,host)
        stop=None
        while done<steps and monotonic()<deadline:
            with self.transaction():
                s=self.load()
                require(s is not None and s['identity']==host.identity(),'unified host scope changed')
                if s['actions']>=unified.MAX_ACTIONS:
                    stop='lifetime_budget';break
                if monotonic()>=deadline:break
                if not unified.step(s,host,self.memo,inquiry=True):
                    stop=forecast(s,host)['reason'];break
                self.save(s)
            done+=1
        s=self.load();next_plan=project(s,host)
        reason=stop or ('time_budget' if monotonic()>=deadline else
                        next_plan['reason'] if next_plan['reason']!='dispatch' else 'action_budget')
        return dict(unified.summary(s),actions_this_run=done,stop_reason=reason,
                    inquiry=history(s),next_inquiry=next_plan)

    def challenge(self,host,name,*,steps=4,seconds=120):
        """Explicit, bounded hypothesis-guided evidence acquisition."""
        from .evidence_challenge import MAX_RUN_STEPS,forecast,project,history,audit,parent
        require(type(steps) is int and 0<=steps<=MAX_RUN_STEPS and type(seconds) is int and
                1<=seconds<=3600,'challenge run budget')
        require(self.path not in host.corpus.paths | {host.corpus.manifest},'checkpoint overlaps corpus')
        deadline=monotonic()+seconds;done=0;s=self.load()
        require(s is not None and s['identity']==host.identity(),'unified corpus/curriculum/world identity mismatch')
        parent(s,name)
        if any('inquiry' in t for t in s['trace']):
            from .targeted_inquiry import audit as audit_inquiry
            audit_inquiry(s,host)
        if any('challenge' in t for t in s['trace']):audit(s,host)
        if any('investigation' in t for t in s['trace']):
            from .adaptive_inquiry import audit as audit_investigation
            audit_investigation(s,host)
        stop=None
        while done<steps and monotonic()<deadline:
            with self.transaction():
                s=self.load();require(s is not None and s['identity']==host.identity(),'unified host scope changed')
                if s['actions']>=unified.MAX_ACTIONS:stop='lifetime_budget';break
                if monotonic()>=deadline:break
                if not unified.step(s,host,self.memo,challenge=name):
                    stop=forecast(s,host,name)['reason'];break
                self.save(s)
            done+=1
        s=self.load();next_plan=project(s,host,name)
        reason=stop or ('time_budget' if monotonic()>=deadline else next_plan['reason'] if next_plan['reason']!='dispatch' else 'action_budget')
        return dict(unified.summary(s),actions_this_run=done,stop_reason=reason,challenge=history(s),next_challenge=next_plan)

    def investigate(self,host,name,*,steps=4,seconds=120):
        """Explicit bounded adaptive investigation of a completed hypothesis."""
        from .adaptive_inquiry import MAX_RUN_STEPS,forecast,project,history,audit
        from .evidence_challenge import parent
        require(type(steps) is int and 0<=steps<=MAX_RUN_STEPS and type(seconds) is int and
                1<=seconds<=3600,'investigation run budget')
        require(self.path not in host.corpus.paths | {host.corpus.manifest},'checkpoint overlaps corpus')
        deadline=monotonic()+seconds;done=0;s=self.load()
        require(s is not None and s['identity']==host.identity(),'unified corpus/curriculum/world identity mismatch')
        parent(s,name)
        if any('inquiry' in t for t in s['trace']):
            from .targeted_inquiry import audit as audit_inquiry
            audit_inquiry(s,host)
        if any('challenge' in t for t in s['trace']):
            from .evidence_challenge import audit as audit_challenge
            audit_challenge(s,host)
        if any('investigation' in t for t in s['trace']):audit(s,host)
        stop=None
        while done<steps and monotonic()<deadline:
            with self.transaction():
                s=self.load();require(s is not None and s['identity']==host.identity(),'unified host scope changed')
                if s['actions']>=unified.MAX_ACTIONS:stop='lifetime_budget';break
                if monotonic()>=deadline:break
                if not unified.step(s,host,self.memo,investigation=name):
                    stop=forecast(s,host,name)['reason'];break
                self.save(s)
            done+=1
        s=self.load();next_plan=project(s,host,name)
        reason=stop or ('time_budget' if monotonic()>=deadline else next_plan['reason'] if next_plan['reason']!='dispatch' else 'action_budget')
        return dict(unified.summary(s),actions_this_run=done,stop_reason=reason,investigation=history(s),next_investigation=next_plan)

    def run(self,host,*,steps=32,seconds=120,stop_on_missions=False,regulated=False,planned=False,priorities=()):
        require(type(steps) is int and 0<=steps<=unified.MAX_ACTIONS and type(seconds) is int
                and 1<=seconds<=3600 and type(stop_on_missions) is bool
                and type(regulated) is bool and type(planned) is bool
                and type(priorities) in (list,tuple) and not (regulated and planned)
                and (planned or not priorities),'run budget')
        require(self.path not in host.corpus.paths | {host.corpus.manifest},'checkpoint overlaps corpus')
        deadline=monotonic()+seconds;done=0
        regulation_stop=None
        s=self.load()
        require(s is not None and s['identity']==host.identity(),'unified corpus/curriculum/world identity mismatch')
        if any('inquiry' in t for t in s['trace']):
            from .targeted_inquiry import audit
            audit(s,host)
        if any('challenge' in t for t in s['trace']):
            from .evidence_challenge import audit as audit_challenge
            audit_challenge(s,host)
        if any('investigation' in t for t in s['trace']):
            from .adaptive_inquiry import audit as audit_investigation
            audit_investigation(s,host)
        if planned:
            from .executive import validate_priorities
            priorities=validate_priorities(priorities,s['missions'])
        while done<steps and monotonic()<deadline:
            with self.transaction():
                s=self.load()
                require(s is not None and s['identity']==host.identity(),'unified host scope changed')
                if (s['actions']>=unified.MAX_ACTIONS or not unified.eligible(s) or
                        (stop_on_missions and not unified.pending(s))):break
                if planned:
                    if monotonic()>=deadline:break
                    if not unified.step(s,host,self.memo,planning_budget=steps-done,priorities=priorities):
                        from .executive import forecast
                        regulation_stop=forecast(s,steps-done,priorities)['reason']
                        break
                elif regulated:
                    # A fresh deadline check after locking/loading prevents
                    # starting a new dispatch after the foreground time limit.
                    if monotonic()>=deadline:break
                    if not unified.step(s,host,self.memo,regulation_budget=steps-done):
                        from .regulation import forecast
                        regulation_stop=forecast(s,steps-done)['reason']
                        break
                else:
                    require(unified.step(s,host,self.memo),'scheduler progress mismatch')
                self.save(s)
            done+=1
        s=self.load()
        reason=('lifetime_budget' if s['actions']>=unified.MAX_ACTIONS else
                'missions_complete' if (stop_on_missions or regulated or planned) and not unified.pending(s) else
                regulation_stop if regulation_stop is not None else
                'resting' if not unified.eligible(s) else
                'time_budget' if monotonic()>=deadline else 'action_budget')
        result=dict(unified.summary(s),actions_this_run=done,stop_reason=reason,memo=self.memo.stats())
        if regulated:
            from .regulation import project
            result['regulation']=project(s,steps-done)
        if planned:
            from .executive import project
            result['planning']=project(s,steps-done,priorities)
        return result
