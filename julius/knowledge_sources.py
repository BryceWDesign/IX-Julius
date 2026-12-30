"""Explicitly authorized, hash-pinned local text; never execute source content."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import re
import unicodedata

from .core import require, fingerprint

MAX_FILES = 64
MAX_BYTES = 512_000
MAX_PASSAGES = 2048
MAX_PASSAGE = 600
IDENTIFIER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}')
WORD = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*", re.UNICODE)


def normalize(s):
    require(type(s) is str, 'text field type')
    require(not any(unicodedata.category(c).startswith('C') for c in s), 'control character')
    return ' '.join(unicodedata.normalize('NFKC', s).casefold().split())


def terms(text):
    return set(WORD.findall(text.casefold())) - {
        'the','a','an','is','are','of','in','to','and','or','as','not','has','it',
        'that','for','with','on','by','this','be','from','every','means','defined',
        'scope','subject','object','relation','polarity','attribute','true','false'}


@dataclass(frozen=True)
class Passage:
    source: str
    group: str
    digest: str
    line: int
    start: int
    end: int
    text: str
    format: str

    @property
    def key(self):
        return f'{self.source}:{self.line}:{self.start}'

    @property
    def tokens(self):
        return terms(self.text)

    def provenance(self):
        return dict(source=self.source, group=self.group, digest=self.digest, line=self.line,
                    start=self.start, end=self.end, text=self.text, passage=self.key)


class Corpus:
    def __init__(self, manifest):
        p = Path(manifest).resolve(strict=True)
        require(p.is_file() and p.stat().st_size <= 128_000, 'manifest size')
        obj = json.loads(p.read_text(encoding='utf-8'))
        require(type(obj) is dict and set(obj)=={'schema','sources'} and obj['schema']==1,
                'manifest schema')
        entries = obj['sources']
        require(type(entries) is list and 0 < len(entries) <= MAX_FILES, 'source count')
        self.manifest = p
        self.paths = set()
        self.sources = {}
        self.passages = {}
        total = 0
        for row in entries:
            require(type(row) is dict and set(row)=={'id','group','path','sha256'}, 'source fields')
            for k in ('id','group'):
                require(type(row[k]) is str and IDENTIFIER.fullmatch(row[k]), 'source/group identifier')
            require(row['id'] not in self.sources, 'duplicate source id')
            require(type(row['sha256']) is str and re.fullmatch('[a-f0-9]{64}', row['sha256']),
                    'source digest')
            require(type(row['path']) is str and '\\' not in row['path'] and ':' not in row['path'],
                    'use relative POSIX source paths')
            rel = Path(row['path'])
            require(not rel.is_absolute() and rel.parts and all(x not in ('..','.') for x in rel.parts),
                    'path escape')
            f = p.parent
            for part in rel.parts:
                f = f / part
                require(not f.is_symlink(), 'symlink source path')
            require(f.resolve(strict=True).is_relative_to(p.parent) and f.is_file(), 'source outside corpus')
            require(f.suffix.lower() in ('.txt','.md','.jsonl'), 'unsupported source format')
            self.paths.add(f.resolve())
            with f.open('rb') as handle:
                data = handle.read(MAX_BYTES + 1)
            total += len(data)
            require(total <= MAX_BYTES, 'corpus byte limit')
            require(hashlib.sha256(data).hexdigest() == row['sha256'], 'source bytes changed')
            self.sources[row['id']] = dict(row)
            fmt = 'jsonl' if f.suffix.lower()=='.jsonl' else 'text'
            # Sentence boundaries in prose are conservative and retain exact source spans.
            # Skip Markdown structure and fenced examples rather than learning them as facts.
            fenced = False
            for line_no, line in enumerate(data.decode('utf-8-sig').splitlines(),1):
                value = line.strip()
                if not value:
                    continue
                if f.suffix.lower()=='.md':
                    if value.startswith(('```','~~~')):
                        fenced=not fenced
                        continue
                    if fenced or re.match(r'^(?:[#>|*\-]|\d+\.\s)',value):
                        continue
                start = len(line)-len(line.lstrip())
                spans = [(0,len(value))]
                if fmt=='text':
                    cuts = [m.start() for m in re.finditer(r'(?<=[.!?])\s+(?=[A-Z])',value)]
                    boundaries=[0,*cuts,len(value)]
                    spans=list(zip(boundaries,boundaries[1:]))
                for a,b in spans:
                    segment=value[a:b]
                    trimmed=segment.strip()
                    if not trimmed:
                        continue
                    offset=start+a+len(segment)-len(segment.lstrip())
                    require(len(trimmed) <= MAX_PASSAGE or fmt == 'text', 'JSONL passage too long')
                    passage = Passage(row['id'],row['group'],row['sha256'],line_no,offset,
                                      offset+len(trimmed),trimmed,fmt)
                    self.passages[passage.key] = passage
                    require(len(self.passages) <= MAX_PASSAGES, 'corpus passage limit')
        self.identity = fingerprint(self.sources)
        self.index = {key: p.tokens for key,p in self.passages.items()}
