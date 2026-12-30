"""Bounded narratives. Track physical containment and what each participant witnessed."""
from copy import deepcopy
import re

NAME=r'[a-z][a-z-]{0,30}'
ARTICLE=r'(?:(?:a|an|the|my|your|his|her) )?'
MOVE=re.compile(r'('+NAME+r') (?:puts?|places?|placed|moves?|moved|carried|carries|carry|takes?|took|brings?|brought|hides?|hid|leaves?|left) '
                +ARTICLE+'('+NAME+r') (?:in|into|inside|on|onto|to|under) '+ARTICLE+'('+NAME+r')( and (?:leaves|left|goes away|went away))?')
AWAY=re.compile(r'(?:while|when) ('+NAME+r') (?:is|was) (?:away|out|absent),? (.+)')
WHERE=re.compile(r'where (?:is|are|did you put) '+ARTICLE+'('+NAME+r')(?: now)?')
LOOK=re.compile(r'where (?:will|would|does|did) ('+NAME+r') (?:first )?(?:look|search) for '+ARTICLE+
                '('+NAME+r')(?: first)?(?: when (?:he|she|they) returns?)?')
THINK=re.compile(r'where (?:does|would|did) ('+NAME+r') (?:think|believe) '+ARTICLE+
                 '('+NAME+r') (?:is|was)(?: now)?')


# Only transmit explicit, corroborated location reports to named observers.
REPORT=re.compile('('+NAME+r') (?:called ('+NAME+r') and told (?:her|him|them)|told ('+NAME+r')) (?:that )?'
                  +r'(?:(?:she|he|they|i) (?:moved|put|placed|carried) )?'+ARTICLE+'('+NAME+r') '
                  +r'(?:(?:is|was) )?(?:to|in|inside|on|into|at) '+ARTICLE+'('+NAME+r')')


def path(graph, item):
    steps=[item]
    while steps[-1] in graph:
        target=graph[steps[-1]]
        if target in steps:
            return None
        steps.append(target)
    return steps


def narrative(s,t):
    parts=re.split(r'[.!?] +',t)
    world=deepcopy(s.get('scene',dict(at={},away=[],views={},focus='',actor='')))
    def resolve(noun,person=False):
        if person and noun in ('she','he','they'):
            return world['actor']
        if not person and noun=='it':
            return world['focus']
        return noun
    def uncertain(question):
        return 'Clarification',question,'I did not change the scene.'
    def witness(person):
        if person not in world['views']:
            world['views'][person]=dict(world['at'])
    result=None
    for i,part in enumerate(parts):
        if i==len(parts)-1:
            loc=WHERE.fullmatch(part)
            query=LOOK.fullmatch(part) or THINK.fullmatch(part)
            if query or loc:
                item=resolve(query[2] if query else loc[1])
                person=resolve(query[1],True) if query else None
                graph=world['views'].get(person,{}) if query else world['at']
                trace=path(graph,item)
                if not item or not trace or len(trace)<2:
                    return uncertain('Where did '+(person or 'you')+' last see the '+(item or 'object')+'?')
                why=' → '.join(trace)
                if query:
                    answer=person.capitalize()+' would likely look at the '+trace[1]+'.'
                    why+=' is the last path I recorded for '+person+'. I count witnessed moves and explicit, corroborated reports.'
                else:
                    answer='The '+item+' is at the '+trace[-1]+'.'
                    if len(trace)>2:
                        answer+=' It traveled with the '+trace[1]+'.'
                    why+=' follows the reported moves.'
                result='Perspective' if query else 'Location',answer,why
                break
        report=REPORT.fullmatch(part)
        if report:
            source,called,told,item,place=report.groups()
            person=called or told
            item=resolve(item)
            if (world['at'].get(item)!=place or
                    world['views'].get(source,{}).get(item)!=place or person not in world['views']):
                return uncertain('Can you confirm the location, speaker and listener in this scene?')
            view=world['views'][person]
            view[item]=place
            if not path(view,item):
                return uncertain('Which earlier location should the listener discard?')
            result=('Scene',person.capitalize()+' heard that the '+item+' is at the '+place+'.',
                    'The report agrees with the recorded move and the speaker’s view. I assume the listener accepts it.')
            continue
        absence=AWAY.fullmatch(part)
        if absence:
            a=resolve(absence[1],True)
            if not a:
                return uncertain('Who was away?')
            witness(a)
            if a not in world['away']:
                world['away'].append(a)
            part=absence[2]
        transition=re.fullmatch('('+NAME+r') (leaves|left|returns|returned|goes away|went away)',part)
        if transition and transition[1]!='who' and world['at']:
            who=resolve(transition[1],True)
            witness(who)
            if transition[2].startswith('return'):
                if who in world['away']:
                    world['away'].remove(who)
            elif who not in world['away']:
                world['away'].append(who)
            result='Scene','Updated attendance for '+who+'.','Returning does not by itself reveal earlier moves.'
            continue
        move=MOVE.fullmatch(part)
        if not move or move[1] in ('if','what','why','who','where','when','which'):
            return None
        person=resolve(move[1],True)
        item=resolve(move[2])
        place=move[3]
        if not item or not person:
            return uncertain('Which person and object are moving?')
        if person in world['away']:
            return uncertain('Did '+person+' return before moving the '+item+'?')
        witness(person)
        world['at'][item]=place
        if not path(world['at'],item):
            return uncertain('That would create a containment loop. Which location should change?')
        for name,view in world['views'].items():
            if name not in world['away']:
                view[item]=place
        if move[4]:
            world['away'].append(person)
        world.update(actor=person,focus=item)
        result='Scene','I recorded the '+item+' at the '+place+'.','I assume present participants witnessed the move.'
    if len(world['at'])>48 or len(world['views'])>12:
        return uncertain('The scene is full. Type “Clear scene” to start another.')
    if result:
        s['scene']=world
    return result


def ordering(t):
    clauses=re.split(r'[.,] +| and ',t)
    goal=re.fullmatch(r'(?:who|which [a-z]+) (?:is |was |came |finished |comes )?(?:the )?(won(?: the race)?|first|last|tallest|shortest|oldest|youngest|fastest|slowest|largest|smallest|earliest|latest)',clauses[-1])
    if not goal or len(clauses)<2:
        return None
    comparison={'race':('beat','defeated','finished ahead of','finished before','finished behind','lost to'),
                'height':('taller than','shorter than'),'age':('older than','younger than'),
                'speed':('faster than','slower than'),'size':('larger than','bigger than','smaller than'),
                'time':('before','earlier than','after','later than')}
    groups={v:k for k,words in comparison.items() for v in words}
    reverse={'finished behind','lost to','shorter than','younger than','slower than','smaller than','after','later than'}
    intent=goal[1].split()[0]
    axis={'won':'race','tallest':'height','shortest':'height','oldest':'age','youngest':'age',
          'fastest':'speed','slowest':'speed','largest':'size','smallest':'size',
          'earliest':'time','latest':'time'}.get(intent)
    graph={}
    explanations=[]
    for clause in clauses[:-1]:
        m=re.fullmatch('('+NAME+r') (?:(?:is|was|came) )?(.+?) ('+NAME+')',clause)
        if not m or m[2] not in groups:
            return None
        if axis and axis!=groups[m[2]]:
            return 'Clarification','Which single comparison should I use?','These relations use different measures.'
        axis=groups[m[2]]
        a,b=(m[3],m[1]) if m[2] in reverse else (m[1],m[3])
        if intent in ('last','shortest','youngest','slowest','smallest','latest'):
            a,b=b,a
        graph.setdefault(a,set()).add(b)
        graph.setdefault(b,set())
        explanations.append(clause)
    # Compute reachability before selecting a unique extreme.
    for k in graph:
        for a in graph:
            if k in graph[a]:
                graph[a].update(graph[k])
    if any(k in reach for k,reach in graph.items()):
        return 'Conflict','Those comparisons form a cycle.',' | '.join(explanations)
    winners=[k for k,reach in graph.items() if len(reach)==len(graph)-1]
    if not winners:
        return 'Clarification','The comparisons do not establish a unique answer.',' | '.join(explanations)
    return 'Ordering',winners[0].capitalize()+'.','Among the named participants: '+' | '.join(explanations)
