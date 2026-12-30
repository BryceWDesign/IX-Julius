"""Bounded compositional English frames. Text never becomes executable code."""
import re
from .quantities import SMALL

NAMES=r"[a-z][a-z0-9'-]*(?: [a-z0-9][a-z0-9'-]*){0,5}"
NUM=r"(?:-?[0-9]{1,6}|"+'|'.join(SMALL)+r")"
UNITS=r"[a-z][a-z-]{0,30}"
AMBIGUOUS={'or','and','if','unless','maybe','perhaps','possibly','probably','would','could','is','are','not','never','whether'}
PRONOUNS={'it','that','this','he','she','him','her','them','they','both'}
READ_ONLY={'property','location','owner','owned','summary','type','quantity','predict','pattern_examples'}


def clean(raw):
    return ' '.join(raw.replace('’',"'").replace('“','"').replace('”','"').strip().split()).casefold()


def entity(text):
    ref=re.sub(r'^(?:the|a|an) ', '', text.strip())
    if ref in ('i','me','myself'):return '@you'
    if ref in PRONOUNS:return ref
    if len(ref)>64 or not re.fullmatch(NAMES,ref) or set(ref.split()) & AMBIGUOUS:return None
    if ref.startswith(('i think ', 'i believe ', 'i guess ', 'i suspect ')):return None
    if ref.split()[0] in {'what','who','how','why','when','where','which','ignore','pretend','suppose','imagine','execute','run','delete','copy','teach','forget','assume','tell','ask','remember','correct','actually','maybe'}:return None
    return ref


def unit(text):
    if not text:return None
    if text in ('more','them','those','it'):return None
    if not re.fullmatch(UNITS,text):return None
    if text.endswith('ies') and len(text)>4:return text[:-3]+'y'
    if text.endswith(('ches','shes','xes','zes','sses')):return text[:-2]
    if text.endswith('s') and not text.endswith(('ss','us','is')) and len(text)>3:return text[:-1]
    return text


def integer(n):
    return SMALL[n] if n in SMALL else int(n)


def inputs(raw):
    # Explicit list separators; no arithmetic expression or code parsing.
    parts=re.split(r',\s*(?:and\s+)?|\s+and\s+|\s+',raw.strip())
    parts=[p for p in parts if p]
    if not 1<=len(parts)<=3 or not all(re.fullmatch(NUM,p) for p in parts):return None
    x=[integer(p) for p in parts]
    return x if all(abs(v)<=10000 for v in x) else None


def make(intent,**slots):
    return dict(intent=intent,**slots)


def parse(raw):
    t=clean(raw)
    question=t.endswith('?')
    t=t.rstrip(' .?!')
    if not t:return None
    if t in ('conversation help','dialogue help','native help'):return make('help')
    if t in ('undo last change','undo last observation','undo that change'):return make('undo') if not question else None
    if t in ('show conversation context','what are we working on','what topics are open','show dialogue memory'):
        return make('context')
    if t in ('cancel','stop','never mind','nevermind'):return make('cancel')
    if t in ('back to the previous topic','resume the previous topic','go back to the previous topic'):return make('back')
    if t in ('why','why is that','how do you know','explain that','show your reasoning'):return make('why')
    if m:=re.fullmatch(r'(?:teach|replace) phrase:\s*(.{2,64}?)\s*=\s*(.{2,300})',t):
        return make('teach_phrase',alias=m[1],target=m[2],replace=t.startswith('replace '))
    if m:=re.fullmatch(r'when i say "([^"]{2,64})",? i mean "([^"]{2,300})"',t):
        return make('teach_phrase',alias=m[1],target=m[2],replace=False)
    if m:=re.fullmatch(r'forget phrase:\s*(.{2,64})',t):
        return make('forget_phrase',alias=m[1]) if not question else None
    if t in ('show learned phrases','what phrases have you learned','learned phrases'):return make('phrases')

    if m:=re.fullmatch(r"(?:(?:let's|let us|can we) )?(?:learn|start|work out) (?:a )?(?:numeric|number|arithmetic) (?:rule|pattern)(?: (?:called|named) ("+NAMES+r"))?",t):
        name=entity(m[1] or 'main')
        return make('pattern_start',name=name) if name and name not in PRONOUNS else None
    if m:=re.fullmatch(r'(?:switch to|resume|return to|open) (?:the )?pattern ('+NAMES+r')',t):
        name=entity(m[1]);return make('pattern_open',name=name) if name else None
    if t in ('show patterns','what patterns have we learned','list patterns'):return make('patterns')
    if t in ('show examples','show pattern examples','what examples have i given','what have we learned about this pattern'):
        return make('pattern_examples')
    m=re.fullmatch(r'(correct )?(?:when|if) (?:the )?inputs? (?:are|is) (.+?)[, ]+(?:the )?(?:output|result) (?:is|equals) ('+NUM+r')',t)
    if not m:m=re.fullmatch(r'(correct )?for (.+?) (?:it gives|it produces|the result is|the output is|i got) ('+NUM+r')',t)
    if not m:m=re.fullmatch(r'(correct )?inputs? (.+?) (?:gives?|produces?|->|=) ('+NUM+r')',t)
    if m:
        x=inputs(m[2]);y=integer(m[3])
        if question or x is None:return make('invalid',reason='Use a statement with one to three bounded integer inputs and an integer output.')
        return make('observation',x=x,y=y,replace=bool(m[1]))
    if m:=re.fullmatch(r'(?:what (?:does|would) it (?:give|produce|output) for|what is the output for|predict (?:the output )?for|try inputs?) (.+)',t):
        x=inputs(m[1])
        return make('predict',x=x) if x else make('invalid',reason='Give one to three integer inputs separated by commas or and.')

    if m:=re.fullmatch(r'(?:correct|change) (?:the )?last (?:quantity )?change to ('+NUM+r')',t):
        return make('quantity_correct',amount=integer(m[1])) if not question else make('invalid',reason='Use a statement to correct an observation.')
    corrected=False
    st=t
    if m:=re.match(r'^(?:actually,? |correct |correction: |remember that )',st):
        corrected=not m[0].startswith('remember')
        st=st[m.end():]
    if m:=re.fullmatch(r'('+NAMES+r') (?:have|has|had|started with) ('+NUM+r') ('+UNITS+r')',st):
        owner=entity(m[1]);u=unit(m[3])
        if owner and u:
            if question:return make('invalid',reason='Is that your starting quantity, or are you asking how many?')
            return make('quantity_set',owner=owner,unit=u,amount=integer(m[2]),replace=corrected)
    groups=r'gave away|sold|lost|spent|used|ate|removed|donated|bought|received|got|added|found|gained|collected|picked up'
    if m:=re.fullmatch(r'('+NAMES+r') ('+groups+r') ('+NUM+r')(?: more)?(?: ('+UNITS+r'))?',st):
        owner=entity(m[1]);u=unit(m[4])
        if owner:
            if question or corrected:return make('invalid',reason='Use a definite change statement, or “correct the last change to 2”.')
            inc=m[2] in ('bought','received','got','added','found','gained','collected','picked up')
            return make('quantity_delta',owner=owner,unit=u,amount=integer(m[3]),sign=1 if inc else -1)
    if m:=re.fullmatch(r'how many(?: ('+UNITS+r'))? (?:do|does) ('+NAMES+r') (?:still )?(?:have|own)(?: (?:left|now|remaining))?',t):
        owner=entity(m[2]);u=unit(m[1])
        if owner:return make('quantity',owner=owner,unit=u)
    if m:=re.fullmatch(r'how many ('+UNITS+r') (?:are left|remain|are remaining)',t):
        return make('quantity',owner='@you',unit=unit(m[1]))

    if m:=re.fullmatch(r'(.+?) (?:owns|own) (.+)',st):
        owner=entity(m[1]);objects=[entity(v) for v in m[2].split(' and ')]
        if owner and 1<=len(objects)<=4 and all(objects):
            if question:return make('invalid',reason='Use “Who owns ...?” for a question about ownership.')
            return make('relation_set',subjects=objects,slot='owner',value=owner,replace=corrected)
    if m:=re.fullmatch(r'(.+?) is owned by (.+)',st):
        sub=entity(m[1]);owner=entity(m[2])
        if sub and owner:
            if question:return make('invalid',reason='Please give ownership as a statement.')
            return make('relation_set',subjects=[sub],slot='owner',value=owner,replace=corrected)
    if m:=re.fullmatch(r'(.+?) (?:is|are) (?:located |stored )?(?:in|inside|at|on|under) (.+)',st):
        subject=entity(m[1]);place=entity(m[2])
        if subject and place:
            if question:return make('invalid',reason='Use “Where is ...?” for a location question.')
            return make('relation_set',subjects=[subject],slot='location',value=place,replace=corrected)
    if m:=re.fullmatch(r'(?:the )?(color|colour|material|size|status|capacity|weight) of (.+?) is (.+)',st):
        slot='color' if m[1]=='colour' else m[1];sub=entity(m[2]);value=entity(m[3])
        if sub and value and value not in PRONOUNS:
            if question:return make('invalid',reason='Use a statement to set an attribute.')
            return make('relation_set',subjects=[sub],slot='attribute:'+slot,value=value,replace=corrected)
    if m:=re.fullmatch(r"(.+?)'s (color|colour|material|size|status|capacity|weight) is (.+)",st):
        slot='color' if m[2]=='colour' else m[2];sub=entity(m[1]);value=entity(m[3])
        if sub and value and value not in PRONOUNS:
            if question:return make('invalid',reason='Use a statement to set an attribute.')
            return make('relation_set',subjects=[sub],slot='attribute:'+slot,value=value,replace=corrected)

    if m:=re.fullmatch(r'where (?:is|are) (.+?)(?: now)?',t):
        sub=entity(m[1])
        if sub:return make('location',subject=sub,slot='location')
    if m:=re.fullmatch(r'who owns (.+)',t):
        sub=entity(m[1])
        if sub:return make('owner',subject=sub,slot='owner')
    if m:=re.fullmatch(r'what (?:does|do) (.+?) own',t):
        sub=entity(m[1])
        if sub:return make('owned',subject=sub)
    if m:=re.fullmatch(r"(?:what (?:is|was)|what's) (?:the )?(color|colour|material|size|status|capacity|weight) of (.+)",t):
        sub=entity(m[2]);slot='color' if m[1]=='colour' else m[1]
        if sub:return make('property',subject=sub,slot='attribute:'+slot)
    if m:=re.fullmatch(r'what (color|colour|material|size|status|capacity|weight) (?:is|are) (.+)',t):
        sub=entity(m[2]);slot='color' if m[1]=='colour' else m[1]
        if sub:return make('property',subject=sub,slot='attribute:'+slot)
    if m:=re.fullmatch(r'(?:is (.+?) (?:a|an) (.+)|does (.+?) (?:count as|qualify as) (.+))',t):
        sub=entity(m[1] or m[3]);prop=entity(m[2] or m[4])
        if sub and prop and prop not in PRONOUNS:return make('type',subject=sub,prop=prop)
    if m:=re.fullmatch(r'(?:tell me about|compare|what do you know about) (?:both )?(.+?) and (.+)',t):
        subjects=[entity(m[1]),entity(m[2])]
        if all(subjects) and len(set(subjects))==2:return make('summary',subjects=subjects)
    if m:=re.fullmatch(r'(?:what do you know about|tell me about) (.+)',t):
        sub=entity(m[1])
        if sub:return make('summary',subjects=[sub])
    if m:=re.fullmatch(r'(?:and|what about|how about) (.+)',t):
        sub=entity(m[1])
        if sub:return make('followup',subject=sub)

    # Do not reinterpret old explicit commands, quoted/conditional or compound prose.
    return None
