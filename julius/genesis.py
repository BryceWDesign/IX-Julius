"""GENESIS: unified curiosity, model adaptation and bounded cognitive continuity."""
from math import log2
from random import Random
from .core import fingerprint, require
from .flexibility import BASE, adapt
from .genesis_models import DEFAULT, INDEX, predict, adapt_prior

MODES = ('genesis', 'interconnected', 'independent', 'baseline', 'random', 'scheduled')
MAX_STEPS = 1024


def new_state(world, mode='genesis', per_source=12, seed=1):
    require(mode in MODES and type(per_source) is int and 1<=per_source<=32, 'run policy')
    require(type(seed) is int and 0<=seed<2**32, 'seed')
    return {'schema': 1, 'dataset': world.identity, 'mode': mode, 'seed': seed,
            'per_source': per_source, 'step': 0, 'prior': dict(BASE if mode=='baseline' else DEFAULT),
            'sources': world.initial(), 'trace': [], 'status': 'ready'}


def entropy(p):
    return -p*log2(p)-(1-p)*log2(1-p) if 0<p<1 else 0.


def effective_prior(state):
    return dict(DEFAULT) if state['mode'] in ('independent','random','scheduled') else state['prior']


def forecast(state, rows):
    if state['mode']=='baseline':
        result = adapt(rows)
        return dict(result, leader=result['strategy'])
    return predict(rows, effective_prior(state))


def choose(state):
    """No fixed questions. Select the next input from live prediction uncertainty."""
    options = []
    for name, record in sorted(state['sources'].items()):
        if record['closed']:
            continue
        fit = forecast(state, record['rows'])
        for x in record['allowed']:
            p = fit['probabilities'][INDEX[tuple(x)]]
            gap = entropy(p)
            distance = min(sum(a!=b for a,b in zip(x, old)) for old,_ in record['rows'])/6
            # Preserve novelty/falsification even when a model is confident.
            priority = (.85*gap+.15*distance)/(1+.12*record['queries'])
            options.append((priority, name, x, p))
    if not options:
        return None
    mode = state['mode']
    if mode == 'random':
        return Random(state['seed']+state['step']).choice(options)
    if mode in ('scheduled','interconnected','independent','baseline'):
        # Round-robin investigation; active query inside each source except schedule.
        count = min(state['sources'][item[1]]['queries'] for item in options)
        options = [item for item in options if state['sources'][item[1]]['queries']==count]
        name = min(item[1] for item in options)
        options = [item for item in options if item[1]==name]
        if mode=='scheduled':
            return min(options, key=lambda item:item[2])
    return min(options, key=lambda item:(-item[0], item[1], item[2]))


def step(state, host):
    require(state['dataset']==host.identity and state['step']<MAX_STEPS, 'scope/budget')
    question = choose(state)
    if question is None:
        state['status'] = 'resting'
        return False
    priority, name, x, p = question
    r = state['sources'][name]
    prior = effective_prior(state)
    before = forecast(state, r['rows'])
    y = host.observe(name, x)
    r['rows'].append([x, y])
    r['allowed'].remove(x)
    r['queries'] += 1
    after = forecast(state, r['rows'])
    event = {'step': state['step']+1, 'source': name, 'input': x, 'observed': y,
             'question': 'What is the outcome for '+name+' at '+''.join(map(str,x))+'?',
             'prediction_before': p, 'brier': (p-y)**2, 'priority': priority,
             'leader_before': before['leader'], 'leader_after': after['leader'],
             'refuted': sorted(set(before['viable'])-set(after['viable'])),
             'mode': 'investigative' if entropy(p)>.5 else 'deliberative'}
    if r['queries'] >= state['per_source'] or not r['allowed']:
        r['closed'] = True
        if state['mode'] in ('genesis','interconnected'):
            proposal = adapt_prior(prior, after)
            review = host.audit(name, r['rows'], prior, proposal)
            event['review'] = review
            if review['accepted']:
                state['prior'] = proposal
    state['step'] += 1
    state['trace'].append(event)
    state['status'] = 'resting' if all(r['closed'] for r in state['sources'].values()) else 'paused'
    return True


def summary(state):
    return {'status': state['status'], 'mode': state['mode'], 'steps': state['step'],
            'closed_sources': sum(r['closed'] for r in state['sources'].values()),
            'questions': len(state['trace']), 'refutations': sum(len(e['refuted']) for e in state['trace']),
            'topic_switches': sum(a['source']!=b['source'] for a,b in zip(state['trace'],state['trace'][1:])),
            'promotions': sum(e.get('review',{}).get('accepted',False) for e in state['trace']),
            'reviews': sum('review' in e for e in state['trace']),
            'prequential_brier': sum(e['brier'] for e in state['trace'])/max(1,state['step']),
            'prior': state['prior'], 'inherited': state.get('inherited'), 'anchor': fingerprint(state)}
