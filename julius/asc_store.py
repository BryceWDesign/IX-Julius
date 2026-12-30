"""Transactional spontaneous research checkpoints; explicit bounded foreground operation."""
import json
from pathlib import Path
import sqlite3
from time import monotonic
from .core import canonical, fingerprint, require
from .asc import new_state, extend, step, summary, MAX_STEPS


class ResearchStore:
    def __init__(self,path):
        self.path=Path(path);existed=self.path.exists()
        self.db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        try:
            tables=self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if existed:
                require(tables==[('asc_state',)],'not a spontaneous research checkpoint')
            else:
                self.db.execute('CREATE TABLE asc_state (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, anchor TEXT NOT NULL)')
        except BaseException:
            self.db.close();raise

    def __enter__(self):return self
    def __exit__(self,*_):self.db.close()

    def load(self):
        row=self.db.execute('SELECT body,anchor FROM asc_state WHERE id=1').fetchone()
        if row is None:
            return None
        body,anchor=row
        require(type(body) is bytes and len(body)<=8_000_000,'checkpoint size')
        s=json.loads(body)
        require(canonical(s)==body and fingerprint(s)==anchor and s['schema']==1
                and len(s['trace'])==s['step']<=MAX_STEPS,'checkpoint integrity')
        return s

    def save(self,s):
        body=canonical(s)
        require(len(body)<=8_000_000,'checkpoint budget')
        self.db.execute('INSERT OR REPLACE INTO asc_state VALUES(1,?,?)',(body,fingerprint(s)))

    def run(self,host,*,steps,seconds=60,mode=None,per_source=None,internal_limit=None,seed=None,append=False,capabilities=None):
        require(type(steps) is int and 0<=steps<=MAX_STEPS and type(seconds) is int
                and 1<=seconds<=3600,'run budget')
        deadline=monotonic()+seconds
        self.db.execute('BEGIN IMMEDIATE')
        try:
            s=self.load()
            if s is None:
                require(not append,'cannot extend an empty checkpoint')
                s=new_state(host,mode or 'active',10 if per_source is None else per_source,
                            8 if internal_limit is None else internal_limit,1 if seed is None else seed,capabilities)
            else:
                require(all(v is None or s[k]==v for k,v in
                            (('mode',mode),('per_source',per_source),('internal_limit',internal_limit),('seed',seed))),
                        'checkpoint policy changed')
                if capabilities is not None:
                    from .expansion_programs import validate_library
                    require(s.get('capability_anchor')==fingerprint(validate_library(capabilities)),
                            'capability library changed; start a new research checkpoint')
                if append:
                    extend(s,host)
                else:
                    require(s['dataset']==host.identity,'corpus changed; use explicit append-only extension')
            self.save(s);self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK');raise
        finished=0
        while finished<steps and monotonic()<deadline:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                s=self.load()
                require(s['dataset']==host.identity,'checkpoint scope')
                if s['status']=='resting' or s['step']>=MAX_STEPS:
                    self.db.execute('COMMIT');break
                changed=step(s,host)
                self.save(s);self.db.execute('COMMIT')
            except BaseException:
                self.db.execute('ROLLBACK');raise
            if not changed:break
            finished+=1
        s=self.load()
        return dict(summary(s),steps_this_run=finished,stop_reason='resting' if s['status']=='resting' else
                    'lifetime_budget' if s['step']>=MAX_STEPS else 'time_budget' if monotonic()>=deadline else 'step_budget')
