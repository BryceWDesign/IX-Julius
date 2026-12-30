"""Atomic, bounded knowledge checkpoints; read-only query and explicit authorization."""
import json
from pathlib import Path
import sqlite3
import time

from .core import canonical, fingerprint, require
from .knowledge import initial, step, summary
from .knowledge_sources import MAX_PASSAGES

MAX_STATE = 16_000_000


def decode(row):
    require(row is not None, 'knowledge checkpoint not initialized')
    body, digest = row
    require(len(body) <= MAX_STATE, 'checkpoint size')
    state = json.loads(body)
    require(state.get('schema')==1 and fingerprint(state)==digest, 'invalid checkpoint checksum/schema')
    require(canonical(state)==body and type(state.get('seen')) is list and
            len(state['seen'])<=MAX_PASSAGES and len(set(state['seen']))==len(state['seen']),
            'invalid checkpoint structure')
    return state


def read_state(path):
    p=Path(path).resolve(strict=True)
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=20)
    try:
        return decode(db.execute('SELECT body,digest FROM knowledge WHERE id=1').fetchone())
    finally:
        db.close()


class KnowledgeStore:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        existed=self.path.exists()
        self.db=sqlite3.connect(self.path,timeout=20)
        try:
            tables=self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            require(not existed or tables==[('knowledge',)],'not a knowledge checkpoint')
            self.db.execute('CREATE TABLE IF NOT EXISTS knowledge (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB, digest TEXT)')
            self.db.commit()
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.db.close()

    def load(self):
        row=self.db.execute('SELECT body,digest FROM knowledge WHERE id=1').fetchone()
        return decode(row) if row else None

    def save(self,state):
        blob=canonical(state)
        require(len(blob)<=MAX_STATE,'checkpoint size')
        self.db.execute('INSERT OR REPLACE INTO knowledge VALUES(1,?,?)',(blob,fingerprint(state)))

    def run(self,corpus,*,steps=32,seconds=60,mode=None,seed=None,focus=None,append=False):
        require(type(steps) is int and 1<=steps<=MAX_PASSAGES,'step budget')
        require(type(seconds) is int and 1<=seconds<=600,'time budget')
        require(self.path not in corpus.paths | {corpus.manifest},'checkpoint overlaps source')
        start=time.monotonic()
        completed=0
        # Each acquisition is a separate transaction; resume sees only committed steps.
        while completed<steps and time.monotonic()-start<seconds:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                state=self.load()
                if state is None:
                    require(not append,'cannot append to unknown checkpoint')
                    state=initial(corpus,mode or 'active',0 if seed is None else seed,focus or ())
                else:
                    require(mode is None or mode==state['mode'],'selection mode changed')
                    require(seed is None or seed==state['seed'],'seed changed')
                    if focus is not None:
                        from .knowledge import field
                        require(state['focus']==[field(x,100) for x in focus],'focus changed')
                    require(all(corpus.sources.get(k)==v for k,v in state['sources'].items()),
                            'original authorized sources changed or removed')
                    if corpus.sources!=state['sources']:
                        require(append,'new sources require explicit --append')
                        state['sources']=corpus.sources
                        state['trace'].append(dict(event='authorize-append',sources=sorted(corpus.sources)))
                        state['revision']+=1
                if not step(state,corpus):
                    self.save(state)
                    break
                self.save(state)
                completed+=1
        state=self.load()
        seen=set(state['seen'])
        remaining=sum(k not in seen and p.source not in state['revoked']
                      for k,p in corpus.passages.items())
        return dict(summary(state), invocation_steps=completed, remaining=remaining,
                    runtime='resting' if not remaining else 'paused')

    def revoke(self,source,reason):
        require(type(reason) is str and 0<len(reason.strip())<=300,'revocation reason')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state=self.load()
            require(state is not None and source in state['sources'],'unknown source')
            require(source not in state['revoked'],'source already revoked')
            state['revoked'][source]=reason
            state['trace'].append(dict(event='revoke',source=source,reason=reason))
            state['revision']+=1
            self.save(state)
        return summary(state)
