"""Isolated native read-only retrieval worker; accepts a narrow JSON request."""
import sys,json,hashlib,re
from pathlib import Path
from urllib.parse import quote,urlencode
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'/'IX-Zero-main'))
from ix_zero.web_research import PublicHTTPS,Research,parse,validate_url

WIKI='https://en.wikipedia.org/w/api.php'

def digest(page):
    return hashlib.sha256(page.body).hexdigest()

def keywords(text):
    # A shallow relevance gate, not a semantic proof. Permit ordinary
    # inflections without promoting unrelated article introductions.
    stop={'a','an','the','is','are','was','were','to','from','of','in','on','at','and','or','for','with','by','as'}
    words=set(re.findall(r'[a-z0-9]+',text.casefold()))-stop
    for w in tuple(words):
        for suffix in ('ing','ed','s','es'):
            if len(w)-len(suffix)>=3 and w.endswith(suffix):words.add(w[:-len(suffix)])
    return words

def wiki_records(t,subject,prop,kind,trace):
    """Use the documented search and plaintext extracts API; retain article provenance.

    Search hit titles/snippets are discovery metadata, not supporting evidence.
    Only actual article extracts are returned. The complete response is hashed.
    """
    query=' '.join(x for x in (subject,prop) if x)
    search_url=WIKI+'?'+urlencode({'action':'query','list':'search','srsearch':query,
                                 'srlimit':3,'format':'json','formatversion':2})
    try:
        page=t.get(search_url);data=json.loads(page.body)
        if 'error' in data:raise ValueError('MediaWiki API error: '+str(data['error'].get('code','unknown')))
        hits=data.get('query',{}).get('search',[])
        ids=list(dict.fromkeys(h['pageid'] for h in hits[:3] if h.get('ns')==0 and type(h.get('pageid')) is int and h['pageid']>0))
        trace.append({'action':'search','provider':'mediawiki','query':query,'url':page.url,'hits':len(ids),'sha256':digest(page)})
        if not ids:return []
        url=WIKI+'?'+urlencode({'action':'query','prop':'extracts','pageids':'|'.join(map(str,ids)),
                               'exintro':1,'explaintext':1,'exchars':1000,'exlimit':3,
                               'format':'json','formatversion':2})
        page=t.get(url);data=json.loads(page.body)
        if 'error' in data:raise ValueError('MediaWiki API error: '+str(data['error'].get('code','unknown')))
        pages={p.get('pageid'):p for p in data.get('query',{}).get('pages',[]) if isinstance(p,dict)}
        records=[]
        for pid in ids:
            p=pages.get(pid,{})
            title=p.get('title');extract=p.get('extract')
            if not isinstance(title,str) or not isinstance(extract,str) or not extract.strip():continue
            # A search hit about another subject cannot define this word.
            if kind=='definition' and title.casefold().strip()!=subject.casefold().strip():continue
            sentences=[' '.join(s.split()) for s in re.split(r'\n+|(?<=[.!?])\s+',extract)]
            # Do not cut a sentence into a purported fact. Extracts may end mid-sentence.
            sentences=[s for s in sentences if 5<=len(s)<=600 and s.endswith(('.','!','?'))]
            if kind=='definition':sentences=sentences[:1]
            else:
                # Prefer sentences with the question's subject and relationship vocabulary;
                # relevance is not proof. Keep original prose and search ordering.
                subjects,properties=keywords(subject),keywords(prop)
                title_words=keywords(title)
                sentences=[s for s in sentences if subjects & (keywords(s)|title_words) and (not properties or properties & keywords(s))]
                words=subjects|properties
                sentences=sorted(sentences,key=lambda s:-len(words & keywords(s)))[:3]
            for text in sentences:
                records.append({'term':subject,'definition':text,'url':'https://en.wikipedia.org/?curid='+str(pid),
                                'sha256':digest(page),'kind':'encyclopedia_definition' if kind=='definition' else 'encyclopedia_excerpt',
                                'provider':'mediawiki','title':title,'retrieval_url':page.url})
        trace.append({'action':'extracts','provider':'mediawiki','url':page.url,'records':len(records),'sha256':digest(page)})
        return records[:9]
    except Exception as exc:
        trace.append({'action':'research','provider':'mediawiki','error':type(exc).__name__+': '+str(exc)[:180]})
        return []

def lookup(req, transport=None):
    if set(req)!={'kind','subject','property'} or req['kind'] not in ('definition','relation','page'):
        raise ValueError('request')
    subject,prop=req['subject'],req['property'];t=transport or PublicHTTPS();kind=req['kind']
    if kind=='page':
        validate_url(subject)
        p=t.get(subject)
        passage=' '.join(''.join(parse(p).text).split())[:1800]
        return {'status':'retrieved' if passage else 'insufficient_evidence','records':[{'term':'public page','definition':passage,'url':p.url,'sha256':digest(p),'kind':'page'}] if passage else []}
    for s in [subject]+([prop] if prop else []):
        if not isinstance(s,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '\-]{0,79}",s):raise ValueError('invalid term')
    records=[];errors=[];trace=[]
    if kind=='definition':
        try:
            p=t.get('https://api.dictionaryapi.dev/api/v2/entries/en/'+quote(subject,safe=''))
            data=json.loads(p.body)
            groups=[]
            for item in data[:4]:
                for group in item.get('meanings',[])[:8]:
                    senses=[]
                    for part in group.get('definitions',[])[:8]:
                        d=part.get('definition')
                        if isinstance(d,str) and 5<=len(d)<=400:
                            senses.append({'term':subject,'definition':d,'url':p.url,'sha256':digest(p),'kind':'dictionary','part_of_speech':group.get('partOfSpeech',''),'provider':'dictionaryapi'})
                    if senses:groups.append(senses)
            # Round-robin meanings before truncation: later adjective/verb
            # groups must not be crowded out by long noun lists.
            records=[g[i] for i in range(8) for g in groups if i<len(g)][:32]
            trace.append({'action':'definition','provider':'dictionaryapi','url':p.url,'records':len(records)})
            if records:return {'status':'retrieved','records':records[:32],'trace':trace,'errors':errors}
        except Exception as e:
            errors.append(type(e).__name__+': '+str(e)[:180]);trace.append({'action':'definition','provider':'dictionaryapi','error':errors[-1]})
    # Use the structured public API before the legacy HTML search. No challenge
    # bypass, authentication, executable web content, or change to TLS checks.
    records=wiki_records(t,subject,prop or '',kind,trace)
    if records:return {'status':'retrieved','records':records,'trace':trace,'errors':errors}
    # Retain the pinned Zero backend as a separate fallback. Do not promote
    # arbitrary search passages to word definitions.
    if kind=='relation':
        try:
            r=Research(t).investigate(subject,prop or 'definition',max_sources=3)
            for s in r['sources']:
                for e in s['excerpts'][:2]:
                    records.append({'term':subject,'definition':e,'url':s['url'],'sha256':s['sha256'],'kind':'search_excerpt','provider':'zero-public-search'})
            trace.extend(dict(x,provider='zero-public-search') for x in r['trace'])
        except Exception as exc:
            trace.append({'action':'research','provider':'zero-public-search','error':type(exc).__name__+': '+str(exc)[:180]})
    status='retrieved' if records else ('insufficient_evidence' if any(x.get('hits') is not None or x.get('links') is not None for x in trace) else 'unavailable')
    return {'status':status,'records':records,'trace':trace,'errors':errors}
if __name__=='__main__':
    try:print(json.dumps(lookup(json.load(sys.stdin)),ensure_ascii=False))
    except Exception as exc:print(json.dumps({'status':'unavailable','records':[],'error':type(exc).__name__+': '+str(exc)[:200]}))
