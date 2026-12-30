"""Isolated native read-only retrieval worker; accepts a narrow JSON request."""
import sys,json,hashlib,re
from pathlib import Path
from urllib.parse import quote
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'/'IX-Zero-main'))
from ix_zero.web_research import PublicHTTPS,Research,parse,validate_url

def lookup(req, transport=None):
    if set(req)!={'kind','subject','property'} or req['kind'] not in ('definition','relation','page'):
        raise ValueError('request')
    subject,prop=req['subject'],req['property']
    t=transport or PublicHTTPS()
    if req['kind']=='page':
        validate_url(subject)
        p=t.get(subject)
        passage=' '.join(''.join(parse(p).text).split())[:1800]
        return {'status':'retrieved' if passage else 'insufficient_evidence','records':[{'term':'public page','definition':passage,'url':p.url,'sha256':hashlib.sha256(p.body).hexdigest(),'kind':'page'}] if passage else []}
    for s in [subject]+([prop] if prop else []):
        if not isinstance(s,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '\-]{0,79}",s):raise ValueError('invalid term')
    records=[];errors=[]
    if req['kind']=='definition':
        try:
            p=t.get('https://api.dictionaryapi.dev/api/v2/entries/en/'+quote(subject,safe=''))
            data=json.loads(p.body)
            for item in data[:4]:
                for group in item.get('meanings',[])[:8]:
                    for part in group.get('definitions',[])[:3]:
                        d=part.get('definition')
                        if isinstance(d,str) and 5<=len(d)<=400:
                            records.append({'term':subject,'definition':d,'url':p.url,'sha256':hashlib.sha256(p.body).hexdigest(),'kind':'dictionary','part_of_speech':group.get('partOfSpeech','')})
            if records:return {'status':'retrieved','records':records[:12]}
        except Exception as e:errors.append(type(e).__name__+': '+str(e)[:180])
    # General public search inherited from the original Zero module.
    r=Research(t).investigate(subject,prop or 'definition',max_sources=3)
    for s in r['sources']:
        for e in s['excerpts'][:2]:
            records.append({'term':subject,'definition':e,'url':s['url'],'sha256':s['sha256'],'kind':'search_excerpt'})
    return {'status':'retrieved' if records else r['status'],'records':records,'trace':r['trace'],'errors':errors}
if __name__=='__main__':
    try:print(json.dumps(lookup(json.load(sys.stdin)),ensure_ascii=False))
    except Exception as exc:print(json.dumps({'status':'unavailable','records':[],'error':type(exc).__name__+': '+str(exc)[:200]}))
