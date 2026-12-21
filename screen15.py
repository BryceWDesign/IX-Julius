"""Post-hoc counterfactual on fixed follow-up fits. No audit retry."""
from collections import defaultdict,Counter
import json
from julius.screen import screen
from score13 import votes
from score15 import load
from worlds15 import suite


def score(records):
    totals=defaultdict(Counter)
    for row in records:
        units=suite(row['seed'])
        c=totals[row['regime']]
        for item in row['records']:
            task=units[item['target']][1]
            path=tuple(map(tuple,item['plans']['recent']['selected']))
            k=screen(task['train'],path)['choice']
            c[k]+=1
            chosen=votes(item['results'][k])['combined']
            labels=units[item['target']][2]
            for a,y in zip(chosen,labels,strict=True):
                c['held' if a is None else 'correct' if a==y else 'wrong']+=1
        c['loss']=6*c['wrong']+c['held']
    return totals


if __name__=='__main__':print(json.dumps(score(load('fresh15.gz')),sort_keys=True,indent=2))
