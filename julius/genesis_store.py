"""Transactional, explicit, resumable local cognition. One process per run."""
import json
from pathlib import Path
import sqlite3
from time import monotonic
from .core import canonical, fingerprint, require
from .genesis import MAX_STEPS, new_state, step, summary
from .genesis_models import FAMILIES
from math import fsum, isfinite


class Store:
    def __init__(self, path):
        self.path = Path(path)
        existed = self.path.exists()
        self.db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            if existed:
                tables = self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                require(tables == [('genesis_state',)], 'not a GENESIS checkpoint')
            else:
                self.db.execute('CREATE TABLE genesis_state (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, anchor TEXT NOT NULL)')
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def load(self):
        row = self.db.execute('SELECT body,anchor FROM genesis_state WHERE id=1').fetchone()
        if row is None:
            return None
        body, anchor = row
        require(type(body) is bytes and len(body) <= 4_000_000, 'checkpoint size')
        state = json.loads(body)
        require(canonical(state)==body and fingerprint(state)==anchor, 'checkpoint integrity')
        require(state['schema']==1 and 0<=state['step']<=MAX_STEPS
                and len(state['trace'])==state['step'], 'checkpoint schema')
        return state

    def save(self, state):
        self.db.execute('INSERT OR REPLACE INTO genesis_state VALUES (1,?,?)',
                        (canonical(state), fingerprint(state)))

    def run(self, host, *, steps, seconds=60, mode=None, per_source=None, seed=None, inherit=None):
        require(type(steps) is int and 0<=steps<=MAX_STEPS and type(seconds) is int
                and 1<=seconds<=3600, 'run budget')
        deadline = monotonic()+seconds
        # Initialize and bind the policy once. Later invocations cannot silently change it.
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state = self.load()
            if state is None:
                state = new_state(host, mode or 'genesis', 12 if per_source is None else per_source,
                                  1 if seed is None else seed)
                if inherit is not None:
                    require(state['mode']=='genesis' and inherit['mode']=='genesis'
                            and inherit['dataset']!=host.identity, 'inherit requires a different GENESIS dataset')
                    prior = inherit['prior']
                    require(set(prior)==set(FAMILIES) and
                            all(type(v) in (int,float) and isfinite(v) and 0<v<=1 for v in prior.values())
                            and abs(fsum(prior.values())-1)<1e-8, 'invalid inherited prior')
                    state['prior'] = dict(prior)
                    state['inherited'] = {'dataset': inherit['dataset'], 'anchor': fingerprint(inherit)}
                self.save(state)
            else:
                require(inherit is None, 'inherit only initializes a fresh checkpoint')
            require(state['dataset']==host.identity
                    and (mode is None or mode==state['mode'])
                    and (per_source is None or per_source==state['per_source'])
                    and (seed is None or seed==state['seed']), 'checkpoint source or policy changed')
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        completed = 0
        while completed<steps and monotonic()<deadline:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                state = self.load()
                require(state['dataset']==host.identity, 'checkpoint scope')
                if state['step']>=MAX_STEPS or state['status']=='resting':
                    self.db.execute('COMMIT')
                    break
                changed = step(state, host)
                self.save(state)
                self.db.execute('COMMIT')
            except BaseException:
                self.db.execute('ROLLBACK')
                raise
            if not changed:
                break
            completed += 1
        state = self.load()
        return dict(summary(state), steps_this_run=completed,
                    stop_reason='resting' if state['status']=='resting' else
                    'time_budget' if monotonic()>=deadline else 'step_budget')
