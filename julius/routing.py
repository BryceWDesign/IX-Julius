"""Bounded evaluation and optional transfer of signed coordinate relationships."""
from .selection import STRATEGIES, MARGIN, choose, partitions, predict, combine, signed
from .continual import candidates, refine, consensus

DOMAINS = ('bits','numbers')


def export(domain,rows):
    if domain not in DOMAINS:
        raise ValueError('unsupported donor')
    rules = (r for r in candidates() if r[0]=='linear')
    return dict(format='directions-1',domain=domain,
                weights=[list(w) for _,w,_,_ in refine(rules,rows)])


def directions(hint,domain):
    if hint is None:
        return ()
    if (set(hint)!={'format','domain','weights'} or hint['format']!='directions-1'
            or hint['domain'] not in DOMAINS or domain not in DOMAINS or hint['domain']==domain):
        raise ValueError('expected a direction bank from the other domain')
    arrays=hint['weights']
    if not isinstance(arrays,list) or len(arrays)>728:
        raise ValueError('invalid direction bank')
    found=set()
    for w in arrays:
        if (not isinstance(w,list) or len(w)!=6 or
                any(type(v) is not int or abs(v)>1 for v in w) or not any(w)):
            raise ValueError('invalid direction')
        found.add(tuple(w))
    if len(found)!=len(arrays):
        raise ValueError('duplicate direction')
    return tuple(sorted(found))


def transferred(weights,train,inputs):
    rules=list(refine((('linear',w,None,None) for w in weights),train))
    return [signed(consensus(rules,x)) for x in inputs]


def update(rec,values,valid):
    for score,(_,label) in zip(values,valid,strict=True):
        k='held' if abs(score)<MARGIN else 'correct' if int(score>0)==label else 'wrong'
        rec[k]+=1


def quality(rec):
    return (rec['correct']-5*rec['wrong'],-rec['wrong']) if rec['correct']>=3 else (0,0)


def route(rows,size=999,weights=()):
    if (type(size) is not int or not 2<=size<=4096 or not 10<=len(rows)<=80
            or len({tuple(x) for x,y in rows})!=len(rows)):
        raise ValueError('invalid size or training set')
    folds=list(partitions(rows))
    keys=STRATEGIES+(('transfer',) if weights else ())
    counts={k:dict(correct=0,wrong=0,held=0) for k in keys}
    cheap=STRATEGIES[:4]
    cache=[{} for _ in folds]
    report=dict(neural_folds=0,skipped=[],transfer_compatible=None)
    # Exact early stop: an earlier perfect score wins all possible ties.
    for method in cheap:
        for index,(fit,valid) in enumerate(folds):
            out=predict(fit,[x for x,y in valid],size,method)[method]
            cache[index][method]=out
            update(counts[method],out,valid)
        if counts[method]['correct']==len(rows):
            report['skipped']=list(keys[keys.index(method)+1:])
            return method,{k:v for k,v in counts.items() if k not in report['skipped']},report
    # A transferred direction must remain feasible on all receiving rows.
    if weights:
        feasible=any(refine((('linear',w,None,None) for w in weights),rows))
        report['transfer_compatible']=feasible
        if feasible:
            for fit,valid in folds:
                update(counts['transfer'],transferred(weights,fit,[x for x,y in valid]),valid)
        else:
            del counts['transfer']
    incumbent=choose(counts)
    bound=quality(counts[incumbent]) if incumbent!='abstain' else (0,0)
    if 'transfer' in counts:
        bound=max(bound,quality(counts['transfer']))
    remaining=len(rows)
    for index,(fit,valid) in enumerate(folds):
        # Use the best possible remaining score. Strict inequality protects ties.
        if all((counts[k]['correct']-5*counts[k]['wrong']+remaining,
                -counts[k]['wrong']) < bound for k in ('neural','agreement')):
            report['skipped']=['neural','agreement']
            break
        out=predict(fit,[x for x,y in valid],size,'neural')['neural']
        report['neural_folds']+=1
        update(counts['neural'],out,valid)
        cols=[cache[index][k] for k in cheap]+[out]
        update(counts['agreement'],[combine(col) for col in zip(*cols,strict=True)],valid)
        remaining-=len(valid)
    chosen=incumbent if report['skipped'] else choose(counts)
    if 'transfer' in counts and quality(counts['transfer'])>(
            quality(counts[chosen]) if chosen!='abstain' else (0,0)):
        chosen='transfer'
    return chosen,{k:v for k,v in counts.items() if k not in report['skipped']},report
