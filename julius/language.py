"""Offline word senses, evidence ranking and reversible user annotations."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
import gzip
import re

from .core import require

ROOT = Path(__file__).resolve().parents[1]/'lexicon'
VERSION = 'en-1'
PINS = {
    'words.txt.gz': '2fdf93ca6d813642eea5f530f783af5ce90788a8bec54e8860d5fcf64f5d742e',
    'senses.txt': '80c8a7fdccd84c214d2012eb12b1d401f2681cdbbab763a06845d0ed11aa909b',
}
STOP = frozenset("a an this it that is on the to at in and or for my me of was be as by i we you he she they with from are so it's about what do does".split())
NEG = {'no', 'not', 'never', 'without', "isn't", "wasn't", "don't", "didn't"}
BREAK = {'.', ',', '!', '?', 'but', 'instead', 'however'}
GUIDE = """Try these messages one at a time.
Define bank
Interpret: We stopped at the bank.
Context: We brought a fishing rod.
Why?
Context: We need a loan.
Clear context
Teach meaning: spark = a short design meeting | studio agenda
Interpret: The studio scheduled a spark.
Choose spark 1
Learn from context on
Vocabulary
Undo vocabulary

Use Speaker: name to group feedback, or Speaker: default. Copy vocabulary from TITLE imports a snapshot from one uniquely titled chat. Feedback and definitions are saved locally. I only recognize a limited set of meanings."""


def tokens(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*|[.,!?]|[^\w\s]", text.casefold().replace('’', "'"))


def features(text):
    """Negation applies to the next content token, within a clause."""
    pos, neg = set(), set()
    negative = False
    for word in tokens(text):
        if word in BREAK:
            negative = False
        elif word in NEG:
            negative = True
        elif word not in STOP:
            (neg if negative else pos).add(word)
            negative = False
    return pos, neg


def read_data(name):
    blob = (ROOT/name).read_bytes()
    require(sha256(blob).hexdigest() == PINS[name], 'language data changed')
    return blob


@dataclass(frozen=True)
class Sense:
    tag: str
    gloss: str
    cues: frozenset
    source: str


@lru_cache(maxsize=1)
def foundation():
    result = {}
    for line in read_data('senses.txt').decode().splitlines():
        word, tag, gloss, raw = line.split('|')
        group = result.setdefault(word, [])
        require(all(s.tag != tag for s in group), 'duplicate meaning')
        group.append(Sense(tag, gloss, frozenset(raw.split()), VERSION))
    return MappingProxyType({k: tuple(v) for k, v in result.items()})


@lru_cache(maxsize=1)
def spellings():
    return frozenset(gzip.decompress(read_data('words.txt.gz')).decode().splitlines())


def spelling(word):
    if word in spellings():
        return 'Listed in the spelling index. I have no definition for this word.'
    if not word.isascii() or not word.isalpha() or len(word) > 25:
        return 'No local definition found.'
    edits = set()
    for i in range(len(word)+1):
        a, b = word[:i], word[i:]
        if b:
            edits.add(a+b[1:])
        if len(b)>1:
            edits.add(a+b[1]+b[0]+b[2:])
        for ch in 'abcdefghijklmnopqrstuvwxyz':
            edits.add(a+ch+b)
            if b:
                edits.add(a+ch+b[1:])
    matches = sorted(edits & spellings(), key=lambda w:(w not in foundation(), w))[:5]
    return 'No local definition found.' + (' Possible spellings: '+', '.join(matches) if matches else '')


def active(events):
    undone = {e['undo'] for e in events if 'undo' in e}
    return [(i,e) for i,e in enumerate(events,1) if i not in undone and 'undo' not in e]


def catalog(events):
    result = dict(foundation())
    for i,e in active(events):
        if 'gloss' in e:
            word = e['word']
            result[word] = result.get(word, ()) + (
                Sense('personal', e['gloss'], frozenset(e['cues']), 'lesson '+str(i)),)
    return result


def spans(text, book):
    seq = tokens(text)
    i = 0
    while i < len(seq):
        for size in range(min(6,len(seq)-i),0,-1):
            word = ' '.join(seq[i:i+size])
            if word in book:
                yield word
                i += size
                break
        else:
            i += 1


def rank(word, senses, text, state, events):
    """Score each candidate independently. Scores are evidence counts, not probabilities."""
    explicit, denied = features(text)
    explicit.difference_update(tokens(word))
    denied.difference_update(tokens(word))
    ctx, excluded = features(state.get('context',''))
    speaker = state.get('speaker','default')
    posfacts, negfacts = set(),set()
    # Reuse the conversation engine's proof chains, excluding disputed premises.
    from .conversation import closure
    names = {name for name,_,_ in state.get('facts',[]) if name==word or set(tokens(name)) <= explicit}
    for name in sorted(names):
        known, premises = closure(state,name)
        for prop,yes in known:
            if (prop,not yes) in known or any((q,False) in known for q in premises[prop,yes]):
                continue
            (posfacts if yes else negfacts).update(tokens(prop))
    # Only contrast evidence from the same term and speaker. Negative examples
    # are anchored to a different sense, never inferred from missing labels.
    samples = [e for _,e in active(events) if 'anchor' in e and
               e['speaker']==speaker and e['word']==word]
    results = []
    for index,sense in enumerate(senses,1):
        cues = sense.cues
        reasons = []
        def add(label, weight, hits):
            if hits:
                reasons.append((weight, label+' '+', '.join(sorted(hits))))
        add('sentence', 3, cues & explicit)
        add('negated', -3, cues & denied)
        add('context', 3, cues & ctx)
        add('excluded', -3, cues & excluded)
        add('fact', 2, cues & posfacts)
        add('contrary fact', -2, cues & negfacts)
        learned = set()
        votes = 0
        observations = {}
        for _,e in active(events):
            if (e.get('selected') == sense.gloss and e['word'] == word and e['speaker']==speaker):
                if 'anchor' in e:
                    for term in e['terms']:
                        observations.setdefault(term,set()).add(e['anchor'])
                else:
                    learned.update(e['terms'])
                    votes += 1
        rivals = [e for e in samples if e['selected']!=sense.gloss]
        counterexamples = {e['anchor'] for e in rivals}
        rival_terms = {term for e in rivals for term in e['terms']}
        induced = set()
        for term in (explicit|ctx).intersection(observations):
            if len(observations[term])<2 or len(counterexamples)<2 or term in rival_terms:
                continue
            # A pair of perfectly confounded cues cannot be ranked individually.
            together = [set(e['terms']) for e in samples if term in e['terms']]
            alternatives = set.intersection(*together)-{term}-rival_terms
            if not alternatives:
                induced.add(term)
        add('observed association', 2, induced & (explicit|ctx) - denied - excluded)
        add('confirmed cues', 3, learned & (explicit|ctx) - denied - excluded)
        if votes:
            reasons.append((1, 'prior choice by '+speaker))
        results.append(dict(index=index, tag=sense.tag, gloss=sense.gloss, source=sense.source,
                            score=sum(v for v,_ in reasons), reasons=reasons))
    best = sorted(results,key=lambda r:-r['score'])
    winner = best[0]
    if len(best)>1 and (winner['score']<2 or winner['score']-best[1]['score']<2):
        winner = None
    elif winner['score'] < 0:
        winner = None
    return dict(word=word, candidates=results, selected=winner['index'] if winner else None)


def analyze(state, text):
    events = state.get('lessons',[])
    book = catalog(events)
    words = list(dict.fromkeys(spans(text,book)))
    return [rank(w,book[w],text,state,events) for w in words[:6]]


def readings(groups, limit=4):
    # Keep the best complete combinations. Scores are additive, so discarding
    # weaker prefixes is exact for top-k. All individual options remain visible.
    paths = [(0, ())]
    for group in groups:
        paths = sorted(((score+r['score'], path+(r['index'],))
                        for score,path in paths for r in group['candidates']),
                       key=lambda item:(-item[0],item[1]))[:limit]
    return paths


def can_append(events):
    # Every active event must leave room for a later reversal.
    return len(events)+len(active(events)) < 256


def observe(state, text, groups):
    """Learn only via independent, unambiguous dictionary cues. No self-training."""
    if not state.get('observing') or state.get('context') or '?' in text:
        return 0
    pos, neg = features(text)
    if neg:
        return 0
    speaker = state.get('speaker','default')
    events = state.setdefault('lessons',[])
    count = 0
    for g in groups:
        word = g['word']
        options = foundation().get(word,())
        if len(options)<2 or not can_append(events):
            continue
        matches = [v for v in options if v.cues & pos]
        if len(matches)!=1:
            continue
        sense = matches[0]
        anchors = sense.cues & pos
        if len(anchors)!=1:
            continue
        terms = sorted(w for w in pos-anchors-set(tokens(word))
                       if len(w)>=3 and w.isalpha() and w not in foundation())
        if len(terms)>8:
            continue
        e = dict(word=word,selected=sense.gloss,speaker=speaker,terms=terms,
                 anchor=next(iter(anchors)))
        if not any(e==other for _,other in active(events)):
            events.append(e)
            count += 1
    return count


def explain(state, text, learn=True):
    groups = analyze(state,text)
    if not groups:
        state.pop('utterance',None)
        return 'Unknown', 'No recognized meanings here. Try “Teach meaning: term = definition | cues”.'
    state['utterance'] = text
    lines, details = [], []
    for group in groups:
        word, options, choice = group['word'],group['candidates'],group['selected']
        if choice is None:
            lines.append(f'For “{word}”, which meaning fits?')
        else:
            prefix = 'Only listed meaning' if len(options)==1 else 'Best supported'
            lines.append(f'{prefix} for “{word}” — {options[choice-1]["gloss"]}.')
        if len(options)>1 or not choice:
            lines.extend(f'{r["index"]}. {r["gloss"]}' for r in options)
            lines.append(f'Use “Choose {word} N” or “Context: …”.')
        for r in options:
            reason = ', '.join(f'{score:+d} {why}' for score,why in r['reasons']) or 'no matching cues'
            details.append(f'{word} {r["index"]} ({r["source"]}, {r["tag"]}) {r["score"]:+d} = {reason}')
    if len(groups)>1:
        details.append('Leading combinations (scores, not probabilities)')
        for total,path in readings(groups):
            parts = [g['word']+' '+str(i) for g,i in zip(groups,path)]
            details.append(f'{total:+d}  '+', '.join(parts))
    if learn:
        recorded = observe(state,text,groups)
        if recorded:
            lines.append(f'Context observations saved: {recorded}. Review with “Vocabulary”.')
    state['why'] = '\n'.join(details)
    return 'Interpretation','\n'.join(lines)


def language(s, message, fallback=False):
    t = message.casefold().rstrip(' .?!')
    events = s.get('lessons',[])
    if fallback:
        if any(spans(message,catalog(events))):
            return explain(s,message)
        return None
    if t in ('language help','dictionary help'):
        return 'Guide',GUIDE
    if t in ('learn from context on','learn from context off') and not message.endswith('?'):
        s['observing']=t.endswith(' on')
        return 'Vocabulary',('Context learning enabled for this chat. Cue words are saved in Vocabulary.'
                             if s['observing'] else 'Context learning paused. Previous observations remain.')
    if t == 'vocabulary':
        rows = []
        for i,e in enumerate(events,1):
            if 'undo' in e:
                entry = 'reversed '+str(e['undo'])
            elif 'anchor' in e:
                entry = 'observed '+e['word']+' with '+e['anchor']+' ('+e['speaker']+'): '+' '.join(e['terms'])
            elif 'gloss' in e:
                entry = e['word']+' = '+e['gloss']+' | '+' '.join(e['cues'])
            else:
                entry = e['word']+' → '+e['selected']+' ('+e['speaker']+') '+' '.join(e['terms'])
            rows.append(f'{i}. {entry} [{e.get("origin","this chat")}]')
        return 'Vocabulary','\n'.join(rows) or 'No personal vocabulary yet.'
    m = re.fullmatch(r'(?:define|look up|meaning of) (.+)|what does (.+) mean',t)
    if m:
        word = (m[1] or m[2]).strip(' "“”')
        senses = catalog(events).get(word)
        if not senses:
            return 'Dictionary',spelling(word)
        result = '\n'.join(f'{i}. {v.gloss} ({v.tag}, {v.source})' for i,v in enumerate(senses,1))
        return 'Dictionary',word+'\n'+result
    if t.startswith('interpret:'):
        return explain(s,message.partition(':')[2].strip())
    if t.startswith('speaker:'):
        name = t.partition(':')[2].strip()
        if not re.fullmatch(r'[a-z0-9 -]{1,32}',name):
            return 'Guide','Use a short speaker name.'
        s['speaker']=name
        s.pop('utterance',None)
        s.pop('context',None)
        s['why']=''
        return 'Vocabulary','Feedback profile: '+name+'. Current sentence and context cleared.'
    if t.startswith('context:') or t=='clear context':
        s['context']='' if t=='clear context' else message.partition(':')[2].strip()
        if s.get('utterance'):
            return explain(s,s['utterance'],learn=False)
        s['why']=''
        return 'Vocabulary','Context set.' if s['context'] else 'Context cleared.'
    if not (t.startswith(('teach meaning:', 'choose ')) or t=='undo vocabulary'):
        return None
    if message.endswith('?'):
        return 'Guide','Please use a statement to change vocabulary.'
    if len(events)>=256 or (t!='undo vocabulary' and not can_append(events)):
        return 'Guide','Vocabulary log full. Start another conversation.'
    if t == 'undo vocabulary':
        live = active(events)
        if not live:
            return 'Vocabulary','No personal changes to undo.'
        e = {'undo':live[-1][0]}
        answer = f'Reversed vocabulary change {e["undo"]}.'
    elif t.startswith('teach meaning:'):
        raw = message.partition(':')[2]
        key, sep, rest = raw.partition('=')
        word = key.strip().casefold()
        desc, _, cues = rest.partition('|')
        desc = desc.strip().rstrip('.')
        cue_set = features(cues)[0]
        if (not sep or not re.fullmatch(r"[a-z0-9'-]+(?: [a-z0-9'-]+){0,5}",word)
                or len(word)>60 or not 1<=len(desc)<=140 or len(cue_set)>16):
            return 'Guide','Use “Teach meaning: term = short definition | optional cues”.'
        current = catalog(events).get(word,())
        if len(current)>=8 or any(v.gloss.casefold()==desc.casefold() for v in current):
            return 'Guide','Duplicate meaning or eight senses already listed.'
        e = dict(word=word,gloss=desc,cues=sorted(cue_set))
        answer = f'Added a personal meaning for {word}. Foundation unchanged.'
    else:
        m = re.fullmatch(r'choose (.+) ([1-8])',t)
        groups = {g['word']:g for g in analyze(s,s.get('utterance',''))}
        if not m or m[1] not in groups or int(m[2])>len(groups[m[1]]['candidates']):
            return 'Guide','Choose a numbered meaning from the current interpretation.'
        word = m[1]
        choice = groups[word]['candidates'][int(m[2])-1]
        terms = features(s['utterance'])[0]-set(tokens(word))
        # Never promote punctuation or a known rival's cues to learned evidence.
        for other in catalog(events)[word]:
            if other.gloss!=choice['gloss']:
                terms.difference_update(other.cues)
        e = dict(word=word,selected=choice['gloss'],speaker=s.get('speaker','default'),
                 terms=sorted(terms)[:24])
        answer = f'Confirmed for {e["speaker"]}: {choice["gloss"]}.'
    s.setdefault('lessons',[]).append(e)
    s.pop('utterance',None)
    s['why']=''
    return 'Vocabulary',answer+' Use “Vocabulary” for history.'
