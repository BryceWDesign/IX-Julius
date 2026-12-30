"""Emit reproducible dialogue records. Run from the repository root with -B."""
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from julius.conversation import Conversations


def audit(path, seed):
    rng = Random(seed)
    name = f'Unit{seed}'
    chain = [f'type{i}' for i in rng.sample(range(1000), 3 + seed % 4)]
    chat = Conversations(path).call({'op':'new'})
    checks = {}

    def send(message):
        nonlocal chat
        chat = Conversations(path).call(dict(op='send', id=chat['id'],
                                             revision=len(chat['turns']), text=message))
        return chat['turns'][-1]['text']

    start, end = chain[0], chain[-1]
    question = f'Is {name} {end}?'
    rules = [f'Every {a} is {b}' for a,b in zip(chain, chain[1:])]
    rng.shuffle(rules)
    for rule in rules:
        send(rule)
    checks['missing'] = 'don’t know' in send(question)
    send(f'{name} is {start}')
    expected = f'{name} is {end}.'
    checks['chain'] = send(f'Is it {end}?') == expected
    proof = send('Why?').lower()
    checks['proof'] = all(rule.lower() in proof for rule in rules) and name.lower() in proof
    checks['hypothesis'] = end not in send(f'What if it is not {start}?')
    checks['unchanged'] = send(question) == expected
    send(f'{name} is not {start}')
    checks['disputed'] = 'disputed' in send(question)
    send(f'Correct {name} is {start}')
    checks['correction'] = send(question) == expected
    paraphrases = [f'Can you tell me whether {name} is {end}?',
                   f'Would you classify {name} as {end}?',
                   f'Does {name} belong to {end}?']
    variants = [send(q) == expected for q in paraphrases]
    send(f'Forget {name}')
    checks['forget'] = 'don’t know' in send(question)
    return dict(seed=seed, checks=checks, paraphrases=variants, turns=chat['turns'])


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        results = [audit(Path(tmp)/'audit.db', seed) for seed in range(46000,46032)]
    for result in results:
        print(json.dumps(result, sort_keys=True))
    if not all(all(r['checks'].values()) for r in results):
        raise SystemExit('Controlled dialogue regression')
