"""Bounded second-touch admission for local, receipt-checked replay."""
from collections import OrderedDict
from threading import RLock
from .consolidation import Memory, replay, merge
from .core import require
from .curiosity import DOMAIN
from .nos import AcceleratedMemory
from .questions import Questions

_INDEX = {x: i for i, x in enumerate(DOMAIN)}


def pack(rows):
    return bytes((_INDEX[tuple(x)] << 1) | y for x, y in rows)


def unpack(payload):
    return [(DOMAIN[b >> 1], b & 1) for b in payload]


class AdaptiveMemory(Memory):
    # Share the exact partition planner without allocating a second cache.
    _advance = AcceleratedMemory._advance

    def __init__(self, path, capacity=32, byte_limit=4096):
        super().__init__(path)
        require(type(capacity) is int and 0 <= capacity <= 128, 'capacity')
        require(type(byte_limit) is int and 0 <= byte_limit <= 65536, 'byte limit')
        self._limit = byte_limit
        self._slots = capacity
        self._lock = RLock()
        self.clear()

    def clear(self):
        with self._lock:
            self._seen = OrderedDict()
            self._hot = OrderedDict()
            self._used = 0
            self._counts = dict(hits=0, misses=0, admissions=0, evictions=0, bypasses=0)

    def stats(self):
        with self._lock:
            return dict(self._counts, tracked=len(self._seen), entries=len(self._hot),
                        encoded_bytes=self._used, byte_limit=self._limit, capacity=self._slots)

    def _forget(self):
        self._seen.popitem(last=False)
        self._used -= 32

    def _rows(self, anchor, episode):
        # The caller has already revalidated the full body, key, store and job.
        key = bytes.fromhex(anchor)
        with self._lock:
            if key in self._hot:
                self._hot.move_to_end(key)
                self._counts['hits'] += 1
                return unpack(self._hot[key])
            rows = replay(episode)
            self._counts['misses'] += 1
            size = 32 + len(rows)
            if not self._slots or size > self._limit:
                self._counts['bypasses'] += 1
                return rows
            if key not in self._seen:
                # A scan can displace tracking keys but never evict a hot entry.
                while self._seen and (len(self._seen) >= 2*self._slots or self._used+32 > self._limit):
                    self._forget()
                if self._used+32 <= self._limit:
                    self._seen[key] = None
                    self._used += 32
                self._counts['bypasses'] += 1
                return rows
            del self._seen[key]
            reserve = 32 if size+32 <= self._limit else 0
            self._used -= 32
            while self._seen and self._used+size+reserve > self._limit:
                self._forget()
            while len(self._hot) >= self._slots or self._used+size+reserve > self._limit:
                _, payload = self._hot.popitem(last=False)
                self._used -= 32+len(payload)
                self._counts['evictions'] += 1
            self._hot[key] = pack(rows)
            self._used += size
            self._counts['admissions'] += 1
            return rows

    def _build(self, tx, keys):
        episodes, refs = [], []
        version = None
        for key in sorted(keys):
            pair = Questions._load(self, tx, key)
            require(pair is not None, 'missing history')
            d, anchor = pair
            require(version in (None, d['source']), 'mixed sources')
            version = d['source']
            episodes.append(self._rows(anchor, d))
            refs.append([key, anchor])
        return dict(source=version, refs=refs, rows=merge(episodes))
