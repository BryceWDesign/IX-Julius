"""Conversation adapter for reusable named concepts. No domain-specific rules."""
import re
from .concepts import Model, valid, check, intervention, MAX_ROWS
from .core import ContractError, require

HELP = """Send each line separately. Use names without spaces.
Observe glow: power=on shell=red -> lit
Observe glow: power=on shell=blue -> lit
Observe glow: power=off shell=red -> dark
Observe glow: power=off shell=blue -> dark
Inspect glow
Predict glow: power=on shell=green
Imagine glow: power=on shell=green | power=off
Contrast glow: power
Why?

Also try Concepts, Probe NAME, Undo example NAME, Classify NAME: subject, Predict NAME from SOURCE: fields, Chain NAME via field=SOURCE: fields, Trial NAME: before -> result | after -> result. See CONCEPTS.md for limits."""


def fields(text):
    data = {}
    for part in text.split():
        k,sep,v = part.partition('=')
        require(sep and k not in data,'use distinct field=value pairs')
        data[k] = v
    check(data)
    return data


def example(text):
    x,sep,y = text.partition('->')
    require(sep and valid(y.strip()),'end an observation with -> outcome')
    return [fields(x),y.strip()]


def show(data):
    return ' '.join(k+'='+v for k,v in sorted(data.items()))


def describe(result):
    answer = result['answer']
    if answer is None:
        return 'Undetermined ('+result['reason']+').'
    return answer+' ('+result['reason']+').'


def explain(result):
    if result['conflicts']:
        return 'Conflicting observation numbers: '+str(result['conflicts'][:10])
    if 'row' in result:
        return 'Recorded observation '+str(result['row'])+'.'
    evidence = result['evidence']
    if not evidence:
        return result['reason']+'. I need consistent examples with repeated support and different outcomes.'
    lines = [str(len(evidence))+' candidate rules. Showing up to eight.']
    for e in evidence[:8]:
        lines.append(f"{e['source']} · {e['rule']} → {e['label'] or '?'} · rows {e['rows'][:8]}")
    return '\n'.join(lines)


def attributes(state,model,subject):
    from .conversation import closure
    known,requires = closure(state,subject)
    data = {}
    for k in model.schema:
        require(set(model.values[k]) <= {'yes','no'},'Classify needs yes/no training fields')
        for y in (True,False):
            if (k,y) in known and (k,not y) not in known and not any(
                    (p,False) in known for p in requires[k,y]):
                data[k]='yes' if y else 'no'
    require(data,'no undisputed matching properties')
    return data


def answer(state, message):
    t = message.casefold().strip().rstrip(' .?!')
    if t=='concept help':
        return HELP, 'These are examples of the supported input format.'
    books = state.get('concepts',{})
    if t=='concepts':
        return ('\n'.join(f"{k} ({len(book['rows'])} observations)" for k,book in sorted(books.items()))
                or 'No concepts yet. Try “Concept help”.'), 'Concept evidence is specific to this chat.'
    m = re.fullmatch(r'(observe|inspect|undo example|predict|probe|classify|imagine|contrast|trial|chain) '
                     r'([a-z][a-z0-9_-]{0,31})(?: from ([a-z][a-z0-9_-]{0,31}))?'
                     r'(?: via ([a-z][a-z0-9_-]{0,31})=([a-z][a-z0-9_-]{0,31}))?(?:: *(.*))?',t)
    if not m:
        if t.startswith(('observe ', 'imagine ', 'chain ', 'undo example ', 'trial ', 'contrast ',
                         'inspect ', 'classify ', 'probe ')) or (t.startswith('predict ') and ':' in t):
            raise ContractError('check the concept name and syntax')
        return None
    op,name,source,link,via,body = m.groups()
    require(not source or op=='predict','only Predict accepts a source')
    require(bool(link)==(op=='chain'),'Chain needs via field=source')
    require((body is None)==(op in ('inspect','probe','undo example')), 'check fields and colon')
    if op in ('observe','trial','undo example'):
        require(not message.endswith('?'),'use a statement to change examples')
    book = books.get(name,{'rows':[], 'actions':[]})
    rows = book['rows']

    def load(key):
        require(key in books and books[key]['rows'],'no examples for '+key)
        return Model(books[key]['rows'])

    if op in ('observe','trial'):
        require(name in books or len(books)<16,'concept limit')
        additions = [example(z) for z in body.split('|')]
        require(len(additions)==(1 if op=='observe' else 2),'check the number of examples')
        require(len(rows)+len(additions)<=MAX_ROWS,'observation limit')
        changed = None
        if op=='trial':
            a,b = [r[0] for r in additions]
            check(b,a)
            diff = [k for k in a if a[k]!=b[k]]
            require(len(diff)==1,'a declared trial must change exactly one field')
            changed = diff[0]
        model = Model(rows+additions)
        book['actions'].append(changed)
        rows.extend(additions)
        state.setdefault('concepts',{})[name]=book
        if model.conflicts:
            return 'Contradiction. Predictions suspended. Use Undo example '+name+'.',str(model.conflicts[:8])
        return (f"{name} has {len(model.rows)} distinct inputs and {len(model.rules)} supported rules.",
                'Identical repeats count once. Inspect '+name+' for details.')
    model = load(name)
    if op=='undo example':
        del rows[-2 if book['actions'].pop() else -1:]
        if not rows:
            del books[name]
        return 'Removed the latest entry. Earlier messages remain.', 'A paired trial is reversed as one entry.'
    if op in ('inspect','probe'):
        out = model.report()
        if out['conflicts']:
            return 'Resolve conflicts before inference.',str(out['conflicts'][:8])
        q = out['question']
        prompt = ('What is the outcome for '+show(q['fields'])+'?' if q else
                  'No distinguishing question found within the search limit.')
        rules = out['rules']
        text = f"{out['unique']} distinct inputs. {len(rules)} candidate rules."
        if rules:
            text += '\n'+'\n'.join(rules[:8])
        return (prompt if op=='probe' else text+'\n'+prompt,
                str(q) if q else 'Each fitted cell needs two distinct inputs. Only the shortest supported rules vote.')
    if op=='contrast':
        field = body.strip()
        result = model.contrast(field)
        trials = []
        i = 0
        for changed in book['actions']:
            if field==changed:
                trials.append(rows[i:i+2])
            i += 2 if changed else 1
        effects = intervention(trials,field)
        note = f"{result['changed']} of {len(result['pairs'])} matched pairs differ in outcome."
        note += '\nDeclared intervention results: '+(str(effects[:6]) if effects else 'none')
        return note+'\nCausality depends on the controls you supplied.',str(result['pairs'][:6])
    if op=='imagine':
        base,separator,changes=body.partition('|')
        require(separator,'separate the original and changes with |')
        x,delta=fields(base),fields(changes)
        check(x,model.schema)
        require(set(delta)<=set(x) and x!=x|delta,'change a known field')
        a,b = model.predict(x),model.predict(x|delta)
        return ('Before: '+describe(a)+' After: '+describe(b)+' A model comparison only.',
                explain(a)+'\n'+explain(b))
    if op=='chain':
        upstream = load(via)
        x = fields(body)
        require(name!=via and link in model.schema and link not in x,'invalid link or supplied intermediate')
        require(set(x)==(set(model.schema)-{link}) | set(upstream.schema),'supply all original fields')
        first = upstream.predict({k:x[k] for k in upstream.schema})
        if first['answer'] is None:
            return 'Intermediate result withheld. '+describe(first),explain(first)
        second = model.predict({k:first['answer'] if k==link else x[k] for k in model.schema})
        return link+'='+first['answer']+'. '+describe(second),explain(first)+'\n'+explain(second)
    require(name!=source,'use two different concepts')
    x = attributes(state,model,body) if op=='classify' else fields(body)
    result = model.predict(x,load(source) if source else None)
    return describe(result),show(x)+'\n'+explain(result)


def respond(state, message):
    try:
        result = answer(state,message)
    except ContractError as error:
        result = ('Cannot proceed: '+str(error)+'. Try “Concept help”.','The requested operation was rejected.')
    if result:
        text,state['why'] = result
        return dict(kind='Concept',text=text)
