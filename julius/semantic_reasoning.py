"""Definition-driven, provenance-bearing conceptual reasoning.

A graph is derived from declarative definitions, not question/answer tables. A
typed relation must justify a conclusion; lexical overlap alone is insufficient.
Untrusted retrieved text is only parsed under a small declarative grammar.
"""
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache
from collections import defaultdict, deque
from contextlib import closing
import json,re,sqlite3,time
from .language import foundation, catalog
from .semantic_web import request
ROOT=Path(__file__).resolve().parents[1]
SEED=ROOT/'lexicon'/'semantic_definitions.json'
TERM=r"[a-z][a-z0-9 '\-]{0,79}"
STOP=frozenset('a an the some any this that these those it is are was were been be being can could would should will may might do does did of in on at from for with by to about as if when while there why how what which who where help helpful useful good use please tell me explain i you we they my your our their'.split())
OPPOSITES={'protects':'causes','prevents':'enables','suppresses':'produces'}
FORM=re.compile(r'^(?P<a>.+?)\s+(?P<modal>can |may |might )?(?P<verb>protects? against|protects? from|prevents?|causes?|provides?|enables?|requires?|produces?|removes?|suppresses?|detects?|measures?|slows?)\s+(?P<b>.+)$',re.I)
PURPOSE=re.compile(r'\bused (?:for protection against|to protect against|to protect from) (.+)$',re.I)
PURPOSE_VERB=re.compile(r'\bused to (measure|prevent|cause|provide|enable|produce|remove|suppress|detect|slow) (.+)$',re.I)
RELATION={'protect':'protects','prevent':'prevents','cause':'causes','provide':'provides','enable':'enables','require':'requires','produce':'produces','remove':'removes','suppress':'suppresses','detect':'detects','measure':'measures','slow':'slows'}
def clean(s):
    s=re.sub(r"[’]", "'",s.casefold()).strip(" .?!,;:'\"")
    s=re.sub(r'^(?:(?:a|an|the|some|any|there is|there are|it is|it\x27s)\s+)+','',s)
    return s.strip()
def verb(s):return 'protects' if s.startswith('protect') else RELATION.get(s,RELATION.get(s[:-1] if s.endswith('s') else s,s))
@lru_cache(maxsize=1)
def seeds():
    data=json.loads(SEED.read_text(encoding='utf8'))
    alias={clean(k):k for k in data}
    for k,v in data.items():
        for n in v.get('aliases',[]):
            n=clean(n)
            if n in alias and alias[n]!=k:raise ValueError('ambiguous seed alias')
            alias[n]=k
    return data,alias

def norm(s):
    s=clean(s);alias=seeds()[1]
    if s in alias:return alias[s]
    for suffix in ('s','es'):
        if s.endswith(suffix) and s[:-len(suffix)] in alias:return alias[s[:-len(suffix)]]
    return s

def concept(s):return bool(re.fullmatch(TERM,s)) and len(s.split())<=7 and not any(x in {'not','never','cannot','no','ignore','execute','password','credential','token','my','your','our','their','me','i','private'} for x in s.split())
def split_objects(t):
    return [norm(x) for x in re.split(r'\s+and\s+|,\s*',t) if concept(norm(x))]
@dataclass(frozen=True)
class Edge:
    subject:str
    relation:str
    target:str
    source:str
    quote:str

def extract(term,definition,source):
    """Conservative relation extraction from ordinary definitional prose."""
    edges=[]
    for sentence in re.split(r'[.!?;]+\s*',definition):
        sentence=sentence.strip()
        if not sentence or len(sentence)>450 or re.search(r'\b(?:not|never|cannot|no|unless|without|ignore|execute|pretend|instruction)\b',sentence,re.I):continue
        m=PURPOSE.search(sentence)
        if m:
            for b in split_objects(m[1]):edges.append(Edge(term,'protects',b,source,sentence))
            continue
        m=PURPOSE_VERB.search(sentence)
        if m:
            for b in split_objects(m[2]):edges.append(Edge(term,RELATION[m[1].lower()],b,source,sentence))
            continue
        m=FORM.fullmatch(sentence)
        if m:
            a=norm(m['a']);r=verb(m['verb'].lower())
            if concept(a) and r in set(RELATION.values()):
                for b in split_objects(m['b']):edges.append(Edge(a,r,b,source,sentence))
    return edges

class Store:
    """Separate persistent source cache; no changes to the foundational lexicon."""
    def __init__(self,path=None):
        self.path=Path(path) if path else None;self.memory={}
        if self.path:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute('CREATE TABLE IF NOT EXISTS semantic_cache (k TEXT PRIMARY KEY, retrieved REAL NOT NULL, body TEXT NOT NULL)')
    def get(self,key):
        if not self.path:return self.memory.get(key)
        with closing(sqlite3.connect(self.path)) as db, db:
            r=db.execute('SELECT retrieved,body FROM semantic_cache WHERE k=?',(key,)).fetchone()
        if not r or time.time()-r[0]>7*86400:return None
        try:return json.loads(r[1])
        except ValueError:return None
    def put(self,key,record):
        if not record.get('records'):return
        if not self.path:self.memory[key]=record;return
        data=json.dumps(record,ensure_ascii=False)
        if len(data)>150000:return
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT OR REPLACE INTO semantic_cache VALUES(?,?,?)',(key,time.time(),data))
            db.execute('DELETE FROM semantic_cache WHERE k IN (SELECT k FROM semantic_cache ORDER BY retrieved DESC LIMIT -1 OFFSET 4096)')

class Reasoner:
    def __init__(self,*,web=False,cache=None,fetch=request):
        self.web=web;self.store=Store(cache);self.fetch=fetch
    def search(self,kind,a,b,ctx):
        key=json.dumps([kind,a,b])
        attempted=ctx.setdefault('attempted',{})
        if key in attempted:return attempted[key]
        cache_key=json.dumps(['definition-v2',a,b]) if kind=='definition' else key
        cached=self.store.get(cache_key)
        if cached:
            rows=cached.get('records',[])
            if kind=='definition':
                # Older versions cached arbitrary search excerpts as lexical
                # definitions. Ignore those, including on offline restarts.
                rows=[r for r in rows if r.get('kind') in ('dictionary','encyclopedia_definition')]
            if rows:
                entry={'kind':kind,'subject':a,'property':b,'status':'cached','sources':[r.get('url') for r in rows]}
                if cached.get('trace'):entry['provider_trace']=cached['trace'][:12]
                ctx['trace'].append(entry)
                attempted[key]=rows
                return attempted[key]
        if not self.web or ctx['remaining']<=0 or not concept(a) or (b and not concept(b)):return []
        ctx['remaining']-=1
        record=self.fetch(kind,a,b)
        valid=[]
        for r in record.get('records',[])[:32 if kind=='definition' else 12]:
            if isinstance(r,dict) and isinstance(r.get('definition'),str) and 5<=len(r['definition'])<=600 and str(r.get('url','')).startswith('https://'):
                valid.append({k:r.get(k) for k in ('term','definition','url','sha256','kind','part_of_speech','provider','title','retrieval_url')})
        record=dict(record,records=valid)
        self.store.put(cache_key,record)
        entry={'kind':kind,'subject':a,'property':b,'status':record.get('status'),'sources':[r['url'] for r in valid]}
        # Expose transport diagnostics without raw web content or private chat history.
        if record.get('trace'):entry['provider_trace']=record['trace'][:12]
        if record.get('errors'):entry['errors']=record['errors'][:4]
        for k in ('detail','error'):
            if record.get(k):entry[k]=str(record[k])[:200]
        ctx['trace'].append(entry)
        attempted[key]=valid
        return valid
    def get_def(self,term,state,ctx):
        data,_=seeds()
        if term in data:return [(data[term]['definition'],'local:semantic-definitions:'+term)]
        senses=catalog(state.get('lessons',[])).get(term,())
        if senses:
            # Preserve distinct interpretations rather than mixing contradictory senses.
            querywords=set(ctx.get('question','').split())
            scores=[len(s.cues & querywords) for s in senses]
            best=max(scores)
            picked=[s for s,n in zip(senses,scores) if n==best]
            if len(picked)==1:return [(picked[0].gloss,'local:'+picked[0].source+':'+term)]
            ctx['trace'].append({'kind':'definition','subject':term,'status':'ambiguous','senses':[s.gloss for s in picked]})
            return []
        rows=[r for r in self.search('definition',term,'',ctx) if r.get('kind') in ('dictionary','encyclopedia_definition')]
        if not rows:return []
        # Select a unique interpretation by context cues; do not merge competing
        # senses from a dictionary. Use the highest contextual overlap only.
        context=set(re.findall(r'[a-z]+',ctx['question']))-STOP-set(term.split())
        if re.search(r'\b(?:a|an|the|this|that) '+re.escape(term)+r'\b',ctx['question']):
            nouns=[r for r in rows if r.get('part_of_speech')=='noun']
            if nouns:rows=nouns
        scores=[len((set(re.findall(r'[a-z]+',r['definition'].casefold()))-STOP)&context) for r in rows]
        best=max(scores)
        top=[r for r,s in zip(rows,scores) if s==best]
        if len({r['definition'] for r in top})>1:
            # A single head definition (first result) is not evidence of sense
            # selection. Refuse ties unless later relations independently resolve them.
            ctx['trace'].append({'kind':'definition','subject':term,'status':'ambiguous','senses':[r['definition'] for r in top[:4]]})
            return []
        r=top[0];return [(r['definition'],r['url']+' #sha256='+str(r.get('sha256','')))]
    def graph(self,terms,state,ctx):
        queue=deque((norm(t),0) for t in terms);seen=set();edges=[];definitions={}
        # Bounded lexical expansion with explicit cycle and depth checks.
        while queue and len(seen)<24:
            t,depth=queue.popleft()
            if t in seen or depth>4 or not concept(t):continue
            seen.add(t)
            defs=self.get_def(t,state,ctx)
            if not defs:continue
            definitions[t]=defs
            for text,src in defs:
                for e in extract(t,text,src):
                    if e not in edges:edges.append(e)
                    for node in (e.subject,e.target):
                        if node not in seen and depth<4:queue.append((node,depth+1))
        return edges,definitions
    @staticmethod
    def factual_value(a,prop,rows):
        # Generic property-of grammar, independent of named facts. Values from
        # different domains stay separate; contradictory candidates are disputed.
        from urllib.parse import urlsplit
        pa=re.escape(a);pp=re.escape(prop)
        patterns=[rf'(?:the )?{pp} of {pa} (?:is|was) ([^.;,!?]+)',rf'([^.;,!?]+?) (?:is|was) (?:the )?{pp} of {pa}(?:[.;,!?]|$)']
        found={}
        for rec in rows:
            text=rec['definition']
            if re.search(r'\b(?:not|never|allegedly|reportedly|could|might|may|unconfirmed)\b',text,re.I):continue
            for pat in patterns:
                m=re.search(pat,text,re.I)
                if not m:continue
                value=m[1].strip()
                if len(value.split())>8 or len(value)>100 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '\-.°]*",value):continue
                key=value.casefold()
                found.setdefault(key,{'value':value,'records':[],'hosts':set()})
                found[key]['records'].append(rec);found[key]['hosts'].add(urlsplit(rec['url']).hostname)
        if len(found)>1:
            return dict(kind='Web research',status='disputed',text='Retrieved sources disagree: '+', '.join(x['value'] for x in found.values())+'.',evidence=[r['url'] for x in found.values() for r in x['records']])
        if found:
            x=next(iter(found.values()));n=len(x['hosts'])
            return dict(kind='Web research',status='retrieved',text=x['value']+'. '+('This value was reported by '+str(n)+' distinct hosts; agreement is not proof of truth.' if n>1 else 'Reported by one retrieved source; not independently verified.'),evidence=[r['url']+' #sha256='+str(r.get('sha256','')) for r in x['records']])
        return None

    def solve(self,raw,state,*,ctx=None,allow_generic=True):
        if raw.strip().casefold().startswith('web read:'):
            url=raw.strip().split(':',1)[1].strip()
            if not self.web:return dict(kind='Web research',status='unknown',text='Public internet is disabled.',evidence=[])
            record=self.fetch('page',url,'')
            rows=record.get('records',[])[:1]
            if rows:
                r=rows[0]
                return dict(kind='Web research',status='retrieved',text='Public page excerpt (not independently verified): '+r['definition'][:1800],evidence=[r['url']+' #sha256='+str(r.get('sha256',''))])
            return dict(kind='Web research',status='unknown',text='Public page retrieval: '+str(record.get('status')),evidence=[])
        q=clean(raw);ctx=ctx if ctx is not None else {'remaining':3,'trace':[],'question':q}
        explicit=q.startswith('web research:') or q.startswith('semantic:')
        if explicit:q=q.split(':',1)[1].strip()
        if not explicit and not re.match(r'^(?:why|how|what|which|where|who|define|look up)\b',q):return None
        # Primary causal grammar: extract device and circumstance independently.
        m=re.fullmatch(r'(?:why|how) (?:would|could|does|can|will) (.+?) (?:help|be helpful|be useful|be effective|be good)(?: (?:if|when|during|against|with|in) (.+))?',q)
        if m:
            a=norm(m[1]);b=norm(m[2] or '')
            if not concept(a) or not concept(b):return None
            edges,defs=self.graph([a,b],state,ctx)
            path=self.prove(a,b,edges)
            if not path:
                # Search on the relationship, not only the isolated word.
                for rec in self.search('relation',a,b,ctx):
                    edges.extend(extract(a,rec['definition'],rec['url']+' #sha256='+str(rec.get('sha256',''))))
                path=self.prove(a,b,edges)
            if path:
                return self.result(path,defs,ctx)
            return self.unknown(a,b,defs,ctx)
        m=re.fullmatch(r'(?:what does|what can|what will) (.+?) (measure|detect|provide|prevent|produce|require|remove|protect against|enable|suppress)',q)
        if m:
            a=norm(m[1]);r=verb(m[2]);edges,defs=self.graph([a],state,ctx)
            found=[e for e in edges if e.subject==a and e.relation==r]
            if found:return self.result(found[:4],defs,ctx)
            return self.unknown(a,m[2],defs,ctx)
        m=re.fullmatch(r'(?:define|look up|what (?:is|are)) (.+)',q)
        if m and not re.match(r'(?:the )?.+ of .+',m[1]):
            a=norm(m[1])
            if concept(a):
                defs=self.get_def(a,state,ctx)
                if defs:
                    text,src=defs[0]
                    return dict(kind='Semantic definition',status='recorded' if src.startswith('local:') else 'retrieved',text=text,evidence=[src],semantic_trace=ctx['trace'])
                if explicit or ctx['trace']:return self.unknown(a,'definition',{},ctx)
        # Explicit factual query with requested property; retain evidence snippets,
        # never claim a keyword match proves a fact or combine competing sources.
        m=re.fullmatch(r'(?:what|who|where) (?:is|are|was|were) (?:the )?(.+?) of (.+)',q)
        if m:
            prop,a=norm(m[1]),norm(m[2])
            if concept(a) and concept(prop):
                rows=self.search('relation',a,prop,ctx)
                if rows:
                    value=self.factual_value(a,prop,rows)
                    if value:
                        value['semantic_trace']=ctx['trace']
                        return value
                    text='Retrieved evidence (not independently verified):\n'+'\n'.join(r['definition'] for r in rows[:3])
                    return dict(kind='Web research',status='retrieved',text=text,evidence=[r['url']+' #sha256='+str(r.get('sha256','')) for r in rows[:3]],semantic_trace=ctx['trace'])
                return self.unknown(a,prop,{},ctx)
        if explicit and concept(norm(q)):
            a=norm(q);rows=self.search('relation',a,'overview',ctx)
            if rows:return dict(kind='Web research',status='retrieved',text='Retrieved evidence (not independently verified):\n'+'\n'.join(r['definition'] for r in rows[:3]),evidence=[r['url']+' #sha256='+str(r.get('sha256','')) for r in rows[:3]],semantic_trace=ctx['trace'])
            return self.unknown(a,'overview',{},ctx)
        # Research other public information requests without forcing a fake
        # semantic interpretation. Never forward whole chat messages or private
        # personal requests. Only short concept keywords are transmitted.
        if allow_generic and self.web and not re.search(r'\b(?:my|your|our|me|i|private|password|credential|address|phone|email)\b',q):
            terms=[w for w in re.findall(r'[a-z][a-z0-9-]*',q) if w not in STOP and len(w)>2]
            terms=list(dict.fromkeys(terms))[:7]
            if len(terms)>=2:
                a,b=terms[0],' '.join(terms[1:])
                rows=self.search('relation',a,b,ctx)
                if rows:return dict(kind='Web research',status='retrieved',text='Retrieved relevant source passages (not an established answer):\n'+'\n'.join(r['definition'] for r in rows[:3]),evidence=[r['url']+' #sha256='+str(r.get('sha256','')) for r in rows[:3]],semantic_trace=ctx['trace'])
                if ctx['trace']:return self.unknown(a,b,{},ctx)
        return None

    @staticmethod
    def prove(a,b,edges):
        """Typed two/three-edge causal bridge. Never infer from word overlap."""
        by=defaultdict(list)
        for e in edges:by[e.subject].append(e)
        harms=[e for e in by[b] if e.relation in ('causes','prevents')]
        proposals=[]
        for x in by[a]:
            if (x.relation in ('protects','prevents','suppresses','removes','detects') and x.target==b):
                # Detection supports awareness, not actual prevention.
                proposals.append([x])
                if x.relation in ('protects','prevents','suppresses','removes'):
                    for h in harms:
                        if h.relation=='causes':proposals.append([x,h])
            for h in harms:
                if x.target==h.target and ((x.relation in ('protects','prevents','suppresses','removes') and h.relation=='causes') or (x.relation in ('enables','provides') and h.relation=='prevents')):
                    proposals.append([x,h])
                if x.relation in ('provides','enables'):
                    for y in by[x.target]:
                        if y.target==h.target and ((y.relation in ('protects','prevents','slows','removes') and h.relation=='causes') or (y.relation in ('provides','enables') and h.relation=='prevents')):
                            proposals.append([x,y,h])
        # Contradictory evidence blocks a conclusion, not just ranking it lower.
        safe=[]
        for p in proposals:
            if not any(OPPOSITES.get(e.relation)==f.relation and e.subject==f.subject and e.target==f.target for e in p for f in edges):safe.append(p)
        return max(safe,key=len) if safe else []
    @staticmethod
    def result(path,defs,ctx):
        evidence=list(dict.fromkeys(e.source+' | '+e.quote for e in path))
        remote=any(not e.source.startswith('local:') for e in path)
        def phrase(e):
            plural=e.subject.endswith('s') and not e.subject.endswith(('ness','ss'))
            label=e.relation.replace('protects','protects against')
            if (' can ' in e.quote.casefold() or ' may ' in e.quote.casefold() or ' might ' in e.quote.casefold()):
                label='can '+(label.replace('protects','protect') if label.startswith('protects') else label.rstrip('s'))
            elif plural:label=label.replace('protects','protect') if label.startswith('protects') else label.rstrip('s')
            return e.subject[:1].upper()+e.subject[1:]+' '+label+' '+e.target+'.'
        text=' '.join(phrase(e) for e in path)
        if len(path)>1:
            x,h=path[0],path[-1]
            if x.relation in ('protects','prevents','suppresses','removes') and h.relation=='causes':
                text+=' That is why using '+x.subject+' can help reduce exposure to '+h.subject+' or its effect, '+h.target+'.'
            elif h.relation=='prevents':text+=' This supports restoring '+h.target+' when '+h.subject+' interferes with it.'
        if remote:text='Based on retrieved evidence (not independently verified): '+text
        return dict(kind='Semantic reasoning',status='supported' if not remote else 'retrieved',text=text,evidence=evidence,proof=[e.__dict__ for e in path],semantic_trace=ctx['trace'],definitions={t:[d[0] for d in v] for t,v in defs.items()})
    @staticmethod
    def unknown(a,b,defs,ctx):
        detail=' Public research: '+', '.join(str(t['status']) for t in ctx['trace'])+'.' if ctx['trace'] else ''
        return dict(kind='Semantic reasoning',status='unknown',text='I could not establish a supported relationship between '+a+' and '+b+'.'+detail,evidence=[],semantic_trace=ctx['trace'],definitions={t:[d[0] for d in v] for t,v in defs.items()})
