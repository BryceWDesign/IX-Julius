"""Scoped, bounded Digital NOS memo for exact deterministic symbolic synthesis.

Only fit/search output is reused. Observations, audit labels, gates and predictions
are never cached as substitutes for their execution. Keys bind the entire request.
"""
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from threading import RLock

from .core import canonical, require

CURRENT=ContextVar('julius_unified_compute',default=None)
COUNTERS=('calls','hits','misses','admissions','evictions','bypasses',
          'logical_candidates','executed_candidates','logical_fit_rows','executed_fit_rows')


class ComputeMemo:
    def __init__(self,entries=64,byte_limit=2_000_000,enabled=True):
        require(type(entries) is int and 0<=entries<=128 and type(byte_limit) is int
                and 0<=byte_limit<=8_000_000 and type(enabled) is bool,'memo limits')
        self.limit=entries;self.byte_limit=byte_limit;self.enabled=enabled
        self._entries=OrderedDict();self._bytes=0;self._count=dict.fromkeys(COUNTERS,0)
        self._lock=RLock()

    @contextmanager
    def scope(self):
        token=CURRENT.set(self)
        try:yield self
        finally:CURRENT.reset(token)

    def stats(self):
        with self._lock:
            return dict(self._count,entries=len(self._entries),encoded_bytes=self._bytes,
                        capacity=self.limit,byte_limit=self.byte_limit,enabled=self.enabled)

    def search(self,fn,kind,schema,rows,library,mode,budget):
        # The canonical bytes are the key (not a truncated digest); order is kept,
        # because short-circuit work and candidate selection must also be identical.
        key=canonical(['symbolic-fit-v1',kind,type(schema).__name__,schema,rows,library,mode,budget])
        with self._lock:
            self._count['calls']+=1
            if self.enabled and key in self._entries:
                self._entries.move_to_end(key)
                result=deepcopy(self._entries[key][0]);self._count['hits']+=1
            else:
                result=fn(kind,schema,rows,library,mode,budget)
                self._count['misses']+=1
                self._count['executed_candidates']+=result['tested']
                self._count['executed_fit_rows']+=result['fit_rows']
                size=len(key)+len(canonical(result))
                # Only substantial fits are admitted. Retain exact typed results,
                # use serialized-byte accounting rather than claiming Python RSS.
                if (self.enabled and self.limit and size<=self.byte_limit and
                        result['fit_rows']>=128):
                    while self._entries and (len(self._entries)>=self.limit or
                                                self._bytes+size>self.byte_limit):
                        _,(_,old)=self._entries.popitem(last=False)
                        self._bytes-=old;self._count['evictions']+=1
                    self._entries[key]=(deepcopy(result),size)
                    self._bytes+=size;self._count['admissions']+=1
                else:self._count['bypasses']+=1
            self._count['logical_candidates']+=result['tested']
            self._count['logical_fit_rows']+=result['fit_rows']
            return result
