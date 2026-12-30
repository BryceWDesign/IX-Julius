"""Synthetic independent local sources and unlabeled mission requests for evaluation."""
from pathlib import Path
from random import Random
from julius.asc_world import World
from julius.expansion import Curriculum
from julius.unified import Hosts
from expansion_fixture import generate
from knowledge_tests import corpus,typed


def make_fixture(root,seed=73115,profile='mixed'):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    rng=Random(seed)
    name='object'+str(seed);group='class'+str(seed)
    a=[f'{name} is a {group}.',f'{group} is a creature.',
       f'The color of {name} is red.',f'{name} is located in depot.']
    b=[typed(name,'is_a',group,evidence='Independent classification notes.'),
       typed(group,'is_a','creature',evidence='Independent taxonomy record.'),
       typed(name,'attribute:color','blue',evidence='Independent blue observation.'),
       typed(name,'located_in','depot',evidence='Independent location measurement.')]
    # Distractors are real authorized passages, not benchmark target labels.
    a += [f'Specimen{i} is a sample.' for i in range(8)]
    c=corpus(root,[('a.txt','observer-a',a),('b.jsonl','observer-b',b)])
    offset=rng.randint(-3,3);slope=rng.choice([2,3])
    vals=list(range(-46,47));rng.shuffle(vals)
    def affine(x):return slope*x+offset
    def absolute(x):return abs(x)+2
    def subject(fn,values):
        pairs=[[[x],fn(x)] for x in values[:24]]
        return dict(kind='numeric',known=pairs[:6],pool=pairs[6:12],
                    audit=pairs[12:18],holdout=pairs[18:24])
    doc={'sources':{'calibration':subject(affine,vals),'absolute':subject(absolute,vals[24:])}}
    # Curriculum is fixed by a distinct seed and does not contain mission labels.
    h=Hosts(c,Curriculum(generate(61301)),World(doc))
    missions=[];oracle={}
    def add(request,answer):
        missions.append(request);oracle[request['id']]=answer
    rows=next(r for r in generate(seed)['holdout'] if r['id']=='held-square-third')
    unsupported=next(r for r in generate(seed+1000)['holdout'] if r['id']=='held-unsupported')
    grid=next(r for r in generate(seed+2000)['holdout'] if r['id']=='held-motif2-flip')
    num_jobs=2 if profile=='knowledge-heavy' else 7
    k_jobs=7 if profile=='knowledge-heavy' else 2 if profile=='synthesis-heavy' else 4
    for i in range(num_jobs):
        x,y=rows['test'][i]
        add(dict(id=f'numeric-{i}',kind='synthesis',domain='numeric',train=rows['train'],targets=[x]),dict(values=[y]))
    for i in range(2):
        x,y=grid['test'][i]
        add(dict(id=f'grid-{i}',kind='synthesis',domain='grid',train=grid['train'],targets=[x]),dict(values=[y]))
    for i in range(2):
        x,y=unsupported['test'][i]
        add(dict(id=f'unsupported-{i}',kind='synthesis',domain='numeric',train=unsupported['train'],targets=[x]),dict(values=[None]))
    q=[(f'Is {name} a creature?','inferred'),(f'What is the color of {name}?','disputed'),
       (f'Lookup {name}','disputed'),('Lookup neverrecorded','unknown'),
       (f'Is {name} a {group}?','corroborated'),(f'Is {group} a creature?','corroborated'),
       (f'What is the size of {name}?','unknown')]
    for i,(question,status) in enumerate(q[:k_jobs]):
        add(dict(id=f'knowledge-{i}',kind='knowledge',question=question),dict(status=status))
    target=doc['sources']['calibration']['holdout'][0]
    add(dict(id='research-calibration',kind='research',source='calibration',targets=[target[0]]),
        dict(values=[target[1]]))
    return h,missions,oracle
