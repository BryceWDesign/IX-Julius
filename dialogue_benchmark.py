"""Paired synthetic conversations. Oracles see held-out targets; Julius sees only messages."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from random import Random
import re
import tempfile
from time import perf_counter

from julius.conversation import Conversations
from dialogue_tests import make_sources,send
from expansion_fixture import generate


def criterion(kind,**kw):return dict(kind=kind,**kw)


def suite(seed):
    r=Random(seed)
    cases=[]
    def add(name,messages,checks):cases.append(dict(family=name,seed=seed,messages=messages,checks=checks))
    for i in range(12):
        a,b,c=r.randint(20,60),r.randint(2,12),r.randint(1,13)
        unit=r.choice(['apples','pencils','coins','pears','bolts'])
        second='marbles' if unit!='marbles' else 'buttons'
        n='Relon'+str(r.randrange(1000,9999));obj='vessel'+str(r.randrange(1000,9999));other='crate'+str(r.randrange(1000,9999));place='room'+str(r.randrange(1000,9999));place2='room'+str(r.randrange(10000,99999))
        setup=r.choice([f'I have {a} {unit}',f'I started with {a} {unit}'])
        drop=r.choice([f'I sold {b}',f'I gave away {b}',f'I used {b}'])
        gain=r.choice([f'I received {c} more',f'I bought {c}',f'I found {c}'])
        add('inventory',[setup,drop,gain,'How many do I have left?'],
            {3:criterion('quantity',value=a-b+c,unit=unit)})
        add('inventory-correction',[setup,drop,f'Correct the last change to {c}',f'How many {unit} do I have?','Undo last change',f'How many {unit} do I have?'],
            {3:criterion('quantity',value=a-c,unit=unit),5:criterion('quantity',value=a-b,unit=unit)})
        add('inventory-ambiguity',[setup,f'I have {b+5} {second}',f'I gave away {b}',r.choice(['second',second,f'I mean the {second}']),f'How many {unit} do I have?'],
            {2:criterion('clarify',tokens=[unit[:-1],second[:-1]]),3:criterion('quantity',value=5,unit=second),4:criterion('quantity',value=a,unit=unit)})
        add('reference-ambiguity',[f'{n} owns a {obj} and a {other}','Who owns it?',r.choice(['first',obj,f'I mean the {obj}'])],
            {1:criterion('clarify',tokens=[obj,other]),2:criterion('tokens',tokens=[n,'owns',obj])})
        add('location-ellipsis',[f'The {obj} is {r.choice(["in","inside","stored in"])} {place}',f'The {other} is located in {place2}',f'Where is the {obj}?',f'What about the {other}?'],
            {2:criterion('tokens',tokens=[obj,place]),3:criterion('tokens',tokens=[other,place2])})
        add('relation-correction',[f'The {obj} is in {place}',f'The {obj} is in {place2}','Where is it?',f'Actually, the {obj} is in {place2}','Where is it?'],
            {2:criterion('dispute',tokens=[place,place2]),4:criterion('tokens',tokens=[obj,place2],absent=[place])})
        add('learned-phrase',[setup,f'Teach phrase: tally now = how many {unit} do I have?',drop,'tally now'],
            {3:criterion('quantity',value=a-b,unit=unit)})
        add('unknown-referent',[f'Where is the {obj}?'],
            {0:criterion('withheld')})
        # Existing simple logic and arithmetic controls; both pipelines should solve.
        add('legacy-arithmetic',[f'What is {a} plus {b}?'],{0:criterion('numeric-answer',value=a+b)})
        add('legacy-taxonomy',[f'{n} is a robot','Every robot is a machine',f'Is {n} a machine?'],
            {2:criterion('tokens',tokens=[n,'is a machine'])})
    add('acquired-knowledge',['Is Zorfin a creature?','Where is it?','What color is it?','The color of Zorfin is blue','What color is it?'],
        {0:criterion('tokens',tokens=['zorfin','creature'],status='inferred'),1:criterion('tokens',tokens=['zorfin','meridia']),2:criterion('tokens',tokens=['red']),4:criterion('tokens',tokens=['red','blue'],status='mixed_sources')})
    # These human-readable questions are not covered by the implemented grammar.
    # Honest failure is scored as a failure rather than dropped from the denominator.
    add('open-language-limit',['I left a mug beside the teapot, then moved the latter into the hallway. Where is the teapot now?'],
        {0:criterion('tokens',tokens=['teapot','hallway'])})
    add('open-language-limit',['I loaned Ren a book that I bought for May. Who currently possesses the book?'],
        {0:criterion('tokens',tokens=['ren','book'])})
    add('open-language-limit',['If I gave half of my twelve marbles to Lia and she returned a third of those, how many do I have now?'],
        {0:criterion('numeric-answer',value=8)})
    return cases


def outcome(turn,q):
    t=turn['text'].casefold();k=turn['kind'];status=turn.get('status')
    if q['kind']=='withheld':
        return 'correct' if k in ('Unknown','Clarification','Uncertain') or status in ('unknown','withheld') else 'wrong'
    if q['kind']=='clarify':
        return 'correct' if k=='Clarification' and all(x.casefold() in t for x in q['tokens']) else 'withheld' if k in ('Unknown','Clarification','Uncertain') else 'wrong'
    if q['kind']=='dispute':
        return 'correct' if (status=='disputed' or k=='Conflict') and all(x.casefold() in t for x in q['tokens']) else 'withheld' if k in ('Unknown','Clarification','Uncertain') else 'wrong'
    if k in ('Unknown','Clarification','Uncertain','Guide','Interpretation') or status in ('unknown','withheld','ambiguous'):
        return 'withheld'
    if q['kind']=='quantity':
        ok=bool(re.search(r'\b'+str(q['value'])+r'\s+'+re.escape(q['unit'][:-1])+r's?\b',t))
    elif q['kind']=='prediction':
        m=re.search(r'i predict (-?\d+)\.',t)
        ok=bool(m and int(m[1])==q['value'])
    elif q['kind']=='numeric-answer':
        # Numeric answer must be in a response actually classified as arithmetic/quantity.
        ok=k in ('Arithmetic','Quantity') and bool(re.search(r'(?<!\d)'+str(q['value'])+r'(?!\d)',t))
    else:
        ok=all(x.casefold() in t for x in q['tokens']) and all(x.casefold() not in t for x in q.get('absent',[]))
        if 'status' in q:ok=ok and status==q['status']
    return 'correct' if ok else 'wrong'


def evaluate(cases,store,arm):
    results=[]
    for case in cases:
        chat=store.call({'op':'new'});turns=[]
        begin=perf_counter()
        for i,m in enumerate(case['messages']):
            turn=send(store,chat,m)
            record=dict(turn=turn)
            if i in case['checks']:
                q=case['checks'][i];record.update(oracle=q,outcome=outcome(turn,q))
            turns.append(record)
        results.append(dict(arm=arm,family=case['family'],seed=case['seed'],turns=turns,
                            seconds=perf_counter()-begin))
        store.call(dict(op='delete',id=chat['id'],revision=len(chat['turns'])))
    return results


def pattern_cases():
    cases=[]
    for seed in (73115,73116,73117,73118):
        doc=generate(seed)
        for name in ('held-square-third','held-square-increment','held-native','held-unsupported'):
            row=next(t for t in doc['holdout'] if t['id']==name)
            msgs=['Learn a numeric pattern called sample']
            for i,(x,y) in enumerate(row['train']):
                nums=' and '.join(map(str,x))
                msgs.append(f'For {nums} it gives {y}' if i%2 else f'When the inputs are {nums}, the output is {y}')
            checks={}
            for x,y in row['test'][:4]:
                checks[len(msgs)]=criterion('withheld') if name=='held-unsupported' else criterion('prediction',value=y)
                msgs.append('What does it give for '+' and '.join(map(str,x))+'?')
            cases.append(dict(family=name,seed=seed,messages=msgs,checks=checks))
    return cases


def summarize(rows):
    totals=defaultdict(Counter);family=defaultdict(Counter)
    for r in rows:
        for t in r['turns']:
            if 'outcome' in t:
                totals[r['arm']][t['outcome']]+=1
                family[(r['arm'],r['family'])][t['outcome']]+=1
    return dict(totals={k:dict(v) for k,v in totals.items()},
                families={a+'/'+f:dict(v) for (a,f),v in family.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--seed',type=int,default=86319)
    a=p.parse_args();cases=suite(a.seed);patterns=pattern_cases()
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);k,e=make_sources(root/'sources')
        rows=[]
        for arm,classic,cap in [('level3-classic',True,e),('level4-full',False,e)]:
            store=Conversations(root/(arm+'.db'),k,cap,classic)
            rows.extend(evaluate(cases+patterns,store,arm))
        store=Conversations(root/'level4-native-only.db',k)
        rows.extend(evaluate(patterns,store,'level4-native-only'))
    summary=summarize(rows)
    a.out.write_text(json.dumps(dict(seed=a.seed,summary=summary,transcripts=rows),indent=2),encoding='utf8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
