"""Small, explicit arithmetic and duration frames. Never execute user expressions."""
from fractions import Fraction
import re

SMALL = dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(),range(21)))
NUMBER = r'(?:[0-9]{1,9}|'+'|'.join(SMALL)+r')'
OPERATORS = {'plus':'+','minus':'-','times':'*','multiplied by':'*','divided by':'/'}
OUT = {'gave','gave away','sold','lost','spent','ate','removed','used','donated','dropped','sent','took away'}
IN = {'got','bought','added','received','found','gained','collected','picked up','earned'}
EVENT = '|'.join(sorted(OUT|IN,key=lambda t:(-len(t),t)))
TIME = re.compile(r'\b([0-9]{1,2}):([0-9]{2})\s*(am|pm)?\b')
DURATION = re.compile(r'\b('+NUMBER+r') (minutes?|hours?|mins?|hrs?)\b')


def count(s):
    return SMALL[s] if s in SMALL else int(s)


def expression(t):
    q = re.split(r'[.!?] +',t)[-1]
    q = re.sub(r"^(?:please )?(?:what is |what's |calculate |compute |how much is |solve )?",'',q)
    special=re.fullmatch(r'(subtract|add) ('+NUMBER+r') (from|to) ('+NUMBER+')',q)
    if special:
        if (special[1],special[3]) not in [('subtract','from'),('add','to')]:
            return None
        q=special[4]+('+' if special[1]=='add' else '-')+special[2]
    for word,symbol in OPERATORS.items():
        q=re.sub(r'\b'+word+r'\b',symbol,q)
    if not re.fullmatch(NUMBER+r'(?: *[+*/-] *'+NUMBER+r'){1,12}',q):
        return None
    parts=re.split(r' *([+*/-]) *',q)
    terms=[Fraction(count(parts[0]))]
    for op,raw in zip(parts[1::2],parts[2::2]):
        value=count(raw)
        if op in ('+','-'):
            terms.append(Fraction(value if op=='+' else -value))
        elif op=='*':
            terms[-1]*=value
        elif value:
            terms[-1]/=value
        else:
            return 'Arithmetic','Division by zero is undefined.','The divisor is zero.'
    value=sum(terms)
    return 'Arithmetic',str(value),' '.join(parts)+' = '+str(value)+'. Multiplication and division come first.'


def inventory(t):
    split=re.split(r'(?:[.?,] +|^)(?:how many|how much|what number of) ',t)
    if len(split)!=2:
        return None
    story,goal=split
    if not re.search(r'\b(left|remain|remaining|now|still|have|has)\b',goal):
        return None
    parts=re.split(r'(?:[.,] | and | then )(?:and |then )*',story)
    m=re.fullmatch(r'([a-z]+) (?:have|had|has|packed|started with|bought|collected|own|owned) ('+NUMBER+r') ([a-z]+)',parts[0])
    if not m or len(parts)<2:
        return None
    actor,amount,item=m.groups()
    if goal.split()[0] not in (item,'are','do','does','is','remain','left','of','have','has','money'):
        return 'Clarification','Are you asking about '+item+' or another quantity?', 'The question and starting unit differ.'
    owner=re.search(r'\b(?:do|does) ([a-z]+) (?:still )?have\b',goal)
    if owner and owner[1]!=actor:
        return 'Clarification','Whose inventory should I use?', 'The owner changed.'
    total=count(amount)
    trace=[str(total)]
    for part in parts[1:]:
        part=part.removeprefix(actor+' ')
        event=re.fullmatch('('+EVENT+') ('+NUMBER+r')(?: more)?(?: ([a-z]+))?(?: to [a-z]+)?',part)
        if not event or event[3] not in (None,item,'more','away','them'):
            return 'Clarification',f'How does “{part}” change the number of {item}?','I could not reconcile every event with the starting inventory.'
        sign=-1 if event[1] in OUT else 1
        n=count(event[2])
        total+=sign*n
        if total<0:
            return 'Clarification','Were there any other supplies?', 'The stated inventory fell below zero.'
        trace.append(('- ' if sign<0 else '+ ')+str(n))
    return 'Quantity',f'{total} {item}.',' '.join(trace)+' = '+str(total)+'. I applied each change to the same inventory.'


def minutes(n,unit):
    return count(n)*(60 if unit.startswith('h') else 1)


def clock(t):
    t=re.sub(r'\b(?:an hour|a minute)\b',lambda m:'1 '+m[0].split()[1],t)
    clocks=list(TIME.finditer(t))
    lengths=list(DURATION.finditer(t))
    if not clocks or not lengths or not re.search(r'\b(what time|when|how late)\b',t):
        return None
    if re.search(r'\d[./]\d|\b(?:twenty|thirty|forty|fifty)[ -](?:one|two|three|four|five|six|seven|eight|nine)\b',t):
        return 'Clarification','Please use whole numbers in digits for durations.','The time expression is ambiguous.'
    if (re.search(r'\b(?:before|earlier|ago)\b',t) and re.search(r'\b(?:after|later)\b',t)):
        return 'Clarification','Which way should I offset the time?','Both directions were mentioned.'
    if len(clocks)!=1 or re.search(r'\b(or|except|overlap|simultaneously|timezone|seconds?|days?|weeks?|minus|half|every)\b',t):
        return 'Clarification','Which start time and duration should I use?','Multiple timelines may apply.'
    h,m,half=clocks[0].groups()
    h,m=int(h),int(m)
    if m>=60 or (half and not 1<=h<=12) or (not half and h>=24):
        return 'Clarification','Please check the clock time.','Invalid hour or minute.'
    start=((h%12+12*(half=='pm')) if half else h)*60+m
    length=sum(minutes(*v.groups()) for v in lengths)
    reverse=bool(re.search(r'\b(before|earlier|ago)\b',t))
    departure=re.search(r'\b(?:what time|when) (?:should|must|do|did|shall|can|would) (?:i|we|you|[a-z]+) (?:need to |have to )?(?:leave|depart|set out|start|head out|set off)\b',t)
    deadline=re.search(r'\b(?:by|until|deadline|due|arrive at|ends at|finish at|starts at|begins at)\b',t)
    if departure and deadline:
        reverse=True
    elif departure and not reverse:
        return 'Clarification','Is the time you gave a deadline or a starting time?','I need the direction of travel in time.'
    days,finish=divmod(start+(-length if reverse else length),1440)
    hr,minute=divmod(finish,60)
    answer=f'{hr%12 or 12}:{minute:02} {"pm" if hr>=12 else "am"}' if half else f'{hr:02}:{minute:02}'
    if days:
        answer+=f' ({days:+d} day offset)'
    return 'Time',answer,clocks[0].group().strip()+(' minus ' if reverse else ' plus ')+f'{length} minutes. I treated all durations as consecutive.'


def routes(t):
    if not re.search(r'\b(fastest|quickest|shortest|faster|quicker|least time)\b',t):
        return None
    groups=[]
    for sentence in re.split(r'[.?!;] +| or | versus ',t):
        if not DURATION.search(sentence):
            continue
        steps=[]
        for step in re.split(r'(?:,? (?:and |then |and then |followed by ))',sentence):
            if steps and re.search(r' ('+NUMBER+r') more$',step):
                step=step[:-4]+unit
            m=re.fullmatch(r'([a-z][a-z -]{0,65}?) (?:takes?|requires?|needs?|lasts?|costs?) ('+NUMBER+r') (minutes?|hours?|mins?|hrs?)(?: more)?',step)
            if not m:
                return None
            unit=m[3]
            steps.append((m[1],minutes(m[2],unit)))
        groups.append(steps)
    if len(groups)<2:
        return None
    costs=[sum(n for _,n in g) for g in groups]
    paths=[' then '.join(x for x,_ in g) for g in groups]
    best=min(costs)
    winners=[p for p,c in zip(paths,costs) if c==best]
    why='Assuming each option achieves the goal and its steps are consecutive. '
    why+=' | '.join(p+' = '+' + '.join(str(v) for _,v in g)+' min' for p,g in zip(paths,groups))
    return 'Duration comparison',' or '.join(winners).capitalize()+f' takes {best} minutes.',why


def solve(t):
    return expression(t) or clock(t) or routes(t) or inventory(t)
