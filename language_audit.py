"""Repeatable local diagnostics. Run with python -B language_audit.py."""
import json
from julius.conversation import respond, initial
from julius.language import analyze

PROBES = [
    ('bank','We unloaded our canoe at the bank.','river'),
    ('bank','I took my paycheck to the bank.','finance'),
    ('bank','They donated to the blood bank.','reserve'),
    ('bank','The pilot had to bank quickly.','aviation'),
    ('bank','We approached the bank.',None),
    ('bank','A loan by the river bank.',None),
    ('fire','The new album is fire.','slang'),
    ('fire','The smell of smoke warned us of a fire.','combustion'),
    ('fire','The manager might fire someone.','employment'),
    ('sick','That kickflip was sick!','slang'),
    ('sick','She felt sick with a fever.','illness'),
    ('sick','That was sick.',None),
    ('just what i needed','The printer broke. Just what I needed.','irony'),
    ('just what i needed','Thanks, just what I needed.','sincere'),
    ('just what i needed','Just what I needed.',None),
    ('break a leg','Break a leg at your audition.','idiom'),
    ('break a leg','A fall could break a leg.','injury'),
    ('let him cook','Let him cook dinner tonight.','kitchen'),
    ('let him cook','Wait, let him cook.','slang'),
    ('mouse','Click the mouse to continue.','device'),
    ('mouse','A mouse took the cheese.','animal'),
    ('plant','Workers left the plant.','industry'),
    ('plant','She put the plant in soil.','biology'),
    ('charge','They charge a fee.','payment'),
    ('charge','We charge the battery overnight.','power'),
    ('current','The circuit carries current.','electric'),
    ('current','The current moved the boat.','water'),
    ('bank','I cashed a cheque at the bank.','finance'),
    ('bank','Trout swam past the bank.','river'),
    ('sick','His backflip was sick.','slang'),
    ('sick','I feel sick and my throat hurts.','illness'),
    ('mouse','A mouse nibbled my crackers.','animal'),
    ('mouse','The wireless mouse needs a replacement.','device'),
    ('fire','That mixtape is fire.','slang'),
    ('cold','He gave me a cold welcome.','attitude'),
    ('light','This suitcase feels light.','weight'),
    ('bank','I withdrew funds at the bank near the river.','finance'),
    ('bat','The bat swooped above the trees.','animal'),
    ('spring','The spring burst out of the mattress.','mechanics'),
]
LEARNING = [
    ('bank','skiff','boat','shore','river'),
    ('bank','ledger','deposit','cash','finance'),
    ('fire','mixtape','music','album','slang'),
    ('mouse','wireless','click','cursor','device'),
    ('cold','aloof','rude','distant','attitude'),
    ('sick','backflip','trick','awesome','slang'),
    ('light','suitcase','carry','feather','weight'),
    ('bat','roost','cave','wings','animal'),
]


def probe(state,word,text,expected,group):
    result = respond(state,'Interpret: '+text)
    row = next(r for r in analyze(state,text) if r['word']==word)
    answer = row['candidates'][row['selected']-1]['tag'] if row['selected'] else None
    print(json.dumps(dict(group=group,word=word,text=text,expected=expected,actual=answer,
                          response=result,detail=row,match=answer==expected),sort_keys=True))


if __name__=='__main__':
    for i,(word,text,goal) in enumerate(PROBES):
        probe(initial(),word,text,goal,'cue tests' if i<27 else 'less familiar wording')
    for word,new,a,b,goal in LEARNING:
        for enabled in (False,True):
            s=initial()
            if enabled:
                respond(s,'Learn from context on')
            for cue in (a,b):
                respond(s,f'Interpret: {word} {new} {cue}')
            probe(s,word,f'{new} near the {word}',None,'one-sided' if enabled else 'control')
            from julius.language import foundation
            other = next(sense for sense in foundation()[word] if sense.tag!=goal)
            for cue in sorted(other.cues)[:2]:
                respond(s,f'Interpret: {word} {cue}')
            probe(s,word,f'{new} near the {word}',goal if enabled else None,
                  'learning' if enabled else 'control after contrasts')
            if enabled:
                respond(s,'Undo vocabulary')
                probe(s,word,f'{new} near the {word}',None,'rollback')
