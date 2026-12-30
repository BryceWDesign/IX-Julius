"""Atomic, checksum-anchored expansion checkpoint, explicit local curriculum."""
import sqlite3
import json
from pathlib import Path
from time import monotonic
from .core import require, canonical, fingerprint
from .expansion import fresh_state,step,status,MAX_ROUNDS
from .expansion_programs import validate_library,DEFAULT_BUDGET

MAX_STATE=12_000_000


def decode(row):
    require(row is not None,'expansion checkpoint not initialized')
    body,anchor=row
    require(type(body) is bytes and len(body)<=MAX_STATE,'checkpoint bytes')
    s=json.loads(body)
    require(canonical(s)==body and fingerprint(s)==anchor and s['schema']==1 and
            type(s['round']) is int and len(s['trace'])==s['round']<=len(s['round_hashes'])<=MAX_ROUNDS,
            'checkpoint integrity')
    library=validate_library(s['library'])
    require(type(s['budget']) is int and 1<=s['budget']<=30000,'checkpoint budget')
    # Validate retained-library lineage against the recorded promotion receipts.
    reconstructed=[]
    for i,receipt in enumerate(s['trace'],1):
        require(receipt['round']==i and receipt['prior']==fingerprint(reconstructed),'trace prior identity')
        proposed={c['id']:c for c in validate_library(receipt['proposals'])}
        audited={d['proposal'] for d in receipt['discoveries'] if d['audit']['accepted']}
        for review in receipt['reviews']:
            require(review['id'] in proposed and review['id'] in audited,'unproven proposal')
            require(review['kind']==proposed[review['id']]['kind'],'review kind')
            g=review['gate']
            expected=(g['fresh']['newly_solved']>0 and g['fresh']['gains']>0 and
                      not any(v['losses'] or v['new_errors'] for v in g.values()))
            require(review['accepted']==expected,'promotion gate inconsistency')
            if expected:reconstructed.append(proposed[review['id']])
        require(receipt['next']==fingerprint(reconstructed),'trace next identity')
    require(fingerprint(reconstructed)==fingerprint(library),'library not derived from promotion history')
    return s


def read_state(path):
    p=Path(path).resolve(strict=True)
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=20)
    try:return decode(db.execute('SELECT body,anchor FROM expansion WHERE id=1').fetchone())
    finally:db.close()


class ExpansionStore:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        existed=self.path.exists()
        self.db=sqlite3.connect(self.path,timeout=20)
        try:
            tables=self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            require(not existed or tables==[('expansion',)],'not an expansion checkpoint')
            self.db.execute('CREATE TABLE IF NOT EXISTS expansion (id INTEGER PRIMARY KEY CHECK(id=1),body BLOB,anchor TEXT)')
            self.db.commit()
        except BaseException:self.db.close();raise
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def load(self):
        row=self.db.execute('SELECT body,anchor FROM expansion WHERE id=1').fetchone()
        return decode(row) if row else None
    def save(self,s):
        blob=canonical(s);require(len(blob)<=MAX_STATE,'state size')
        self.db.execute('INSERT OR REPLACE INTO expansion VALUES(1,?,?)',(blob,fingerprint(s)))
    def run(self,host,*,rounds=1,seconds=120,budget=None,append=False):
        require(type(rounds) is int and 1<=rounds<=MAX_ROUNDS and type(seconds) is int and
                1<=seconds<=3600,'invocation bounds')
        deadline=monotonic()+seconds
        count=0
        while count<rounds and monotonic()<deadline:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                s=self.load()
                if s is None:
                    require(not append,'cannot append to empty state')
                    s=fresh_state(host,DEFAULT_BUDGET if budget is None else budget)
                else:
                    require(budget is None or budget==s['budget'],'budget changed')
                    if s['dataset']!=host.identity:
                        require(append and host.holdout_hash==s['holdout_hash'] and
                                len(host.round_hashes)>len(s['round_hashes']) and
                                host.round_hashes[:len(s['round_hashes'])]==s['round_hashes'],
                                'not authorized append-only curriculum extension')
                        s['dataset']=host.identity;s['round_hashes']=host.round_hashes
                if not step(s,host):
                    self.save(s);break
                self.save(s);count+=1
        return dict(status(self.load()),invocation_rounds=count)
