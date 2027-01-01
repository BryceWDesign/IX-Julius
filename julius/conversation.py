"""Local, controlled-English conversation with explainable working memory."""
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import uuid

from .core import canonical, require, fingerprint
from .language import language, catalog
from .concept_chat import respond as concept_answer
from .english import interpret
from .curiosity import DOMAIN
from .detective import Case
from .flexibility import adapt, INDEX
from .exploration import decide
from .analogy import solve
from .collision import replay

ROOT = Path(__file__).resolve().parents[1]
TERM = r"[a-z0-9][a-z0-9' -]{0,54}"
HELP = """I can reason from short English statements. Try one line at a time.

English help

Learn from labeled examples
Concept help


Word meanings
Define bank
Interpret: We sat on the bank by the water.
Language help

Teach me
Nova is a robot.
Every robot is a machine.
Is Nova a machine?
Why?
What if Nova is not a robot?

Investigate
Investigate the pump
Run an analogy
Test a reversal
Run both engines

Learn a pattern
Teach 101010 = 1
Ask me a question
Predict 000111

Plan with Vincent
Plan: I want delivered
Plan: I have document
Plan: I can email if I have document to get delivered in 4 minutes; available
Plan: solve my draft

Use “show memory”, “correct Nova is a robot”, “forget Nova” or “forget rule robot”. Each chat has separate local memory. Public web research is available when enabled in the semantic interface; offline or classic mode uses local or cached knowledge only. I cannot reliably understand arbitrary prose."""


def fixture(name):
    return json.loads((ROOT / ('example-'+name+'.json')).read_bytes())


def initial():
    return dict(facts=[], rules=[], articles={}, subject=None, rows=[], last=None, why='', mode='')


def term(s):
    return re.sub(r'^(?:a|an|the) ', '', s.strip())


def label(s):
    return 'Your '+s[3:] if s.startswith('my ') else s.capitalize()


def predicate(state, p, y):
    return (' ' if y else ' not ')+state['articles'].get(p,'')+p


def closure(state, subject, assumption=None):
    """Derive shortest positive chains. Negative claims are explicit, never inferred from absence."""
    known = {}
    for name, prop, yes in state['facts']:
        if name == subject and (not assumption or prop != assumption[0]):
            known[prop,yes] = [f'You told me that {label(subject)} is{predicate(state,prop,yes)}.']
    if assumption:
        p,y = assumption
        known[p,y] = [f'Assume {label(subject)} is{predicate(state,p,y)}.']
    premises = {k: set() for k in known}
    while True:
        changed = False
        for a,b,yes in state['rules']:
            if (a,True) in known and (not assumption or b != assumption[0]):
                proof = known[a,True]+[f'Your rule says every {a} is{predicate(state,b,yes)}.']
                if (b,yes) not in known or len(proof)<len(known[b,yes]):
                    premises[b,yes] = premises[a,True] | {a}
                    known[b,yes] = proof
                    changed = True
        if not changed:
            return known, premises


def describe(state, subject, prop=None, assumption=None):
    known, premises = closure(state, subject, assumption)
    proofs = []
    parts = []
    for p in ([prop] if prop else sorted({p for p,_ in known})):
        pos, neg = known.get((p,True)), known.get((p,False))
        proofs.extend((pos or [])+(neg or []))
        if pos and neg:
            parts.append(f'Conflicting evidence about whether {subject} is{predicate(state,p,True)}.')
        elif any((q,False) in known for q in premises.get((p,bool(pos)), set())):
            disputed = sorted(q for q in premises[p,bool(pos)] if (q,False) in known)
            for q in disputed:
                proofs.extend(known[q,False])
            parts.append(f'I can’t confirm {p} because a premise is disputed: '+', '.join(disputed)+'.')
        elif pos or neg:
            if subject == 'my name':
                parts.append(f'Your name is{predicate(state,p.title(),bool(pos))}.')
            else:
                parts.append(f'{label(subject)} is{predicate(state,p,bool(pos))}.')
        else:
            parts.append(f'I don’t know whether {subject} is {p}.')
    state['why'] = ' '.join(dict.fromkeys(proofs)) or 'No matching fact or rule chain in this chat.'
    state['last'] = prop
    state['subject'] = subject
    return ('Under that assumption, ' if assumption else '') + (' '.join(parts) or 'I have no facts about that subject.')


def planner(state, message):
    """Use the bundled Vincent planner in an isolated interpreter with no shell."""
    allowed = ('new problem','show draft','discard draft','solve my draft','use this model',
               'what is the goal','how much would i save','compare the costs','conversation help')
    if not (message.lower().rstrip('.?!') in allowed or
            message.lower().startswith(('i want ','i have ','i can '))):
        return 'Use “Plan: conversation help” for the planning grammar.'
    code = """import sys,json
sys.path.insert(0,sys.argv[1])
from vincent.dialogue import converse
s,m,c=json.loads(sys.stdin.buffer.read())
a,m=converse(s,m,c)
print(json.dumps([a,m,c]))
"""
    try:
        out = subprocess.run([sys.executable,'-I','-B','-c',code,str(ROOT/'vendor'/'IX-Vincent-main')],
                             input=canonical([message,state.get('model'),state.get('context',{})]),
                             capture_output=True,timeout=12,check=True)
        answer, model, context = json.loads(out.stdout)
    except (subprocess.SubprocessError, ValueError):
        return 'I couldn’t validate that plan. Try “Plan: conversation help”.'
    state.update(model=model,context=context)
    return answer


def investigation(s, text):
    case = Case(fixture('case'))
    if text in ('investigate the pump','investigate pump','start investigation','restart investigation'):
        s['case'] = []
    replies = s['case']
    out = case.explain(replies)
    node = out['question']
    if text in ('repair','what should i do','how can i fix it','repair the pump'):
        plan = case.robust(replies, {'flow':1}, ['heater'], ['power','backup','jam'])
        s['why'] = f"I tested root settings across {plan['worlds']} possible configurations. The heater must stay unchanged."
        options = [' and '.join(('clear the jam' if k=='jam' and not v else
                    f"turn {k} {'on' if v else 'off'}") for k,v in action.items()) or 'leave it unchanged'
                   for action in plan['minimal']]
        return ('To restore flow in this simulation, '+ ' or '.join(options)+'.'
                if options else 'I found no safe option within two changes in this model.')
    if node and text in ('yes','no','1','0','on','off',f'{node} is on',f'{node} is off'):
        y = int(text in ('yes','1','on',f'{node} is on'))
        replies.append([node,y])
        out = case.explain(replies)
    count = len(out['alternatives'])
    node = out['question']
    s['why'] = ('The panel reports the motor and alarm are off. The meter reports no flow. '
                'The logger reports no backup power. I allow one unreliable source. '
                f"Measurements so far: {replies or 'none'}.")
    if node:
        a,b = out['branches']
        s['why'] += f' Measuring {node} leaves {a} possibilities if off and {b} if on.'
        return f'Pump simulation · {count} explanations remain. Is the {node} on? Reply yes or no, or ask why.'
    s['mode'] = ''
    facts = ', '.join(k+' '+{0:'off',1:'on',None:'unknown'}[v] for k,v in out['answers'].items())
    return (f"Pump simulation · {out['status']}. {facts}. Conflicting sources: "
            f"{', '.join(out['incompatible_sources']) or 'none established'}. "
            f"With one extra possible error, these facts remain uncertain: {', '.join(k for k,v in out['cautious'].items() if v is None) or 'none'}. Ask “Why?” or “Repair the pump”." )


def category_question(text):
    """Parse explicit subjects without treating an embedded assertion as a fact."""
    forms = (
        (r"(?:(?:can|could|would) you (?:please )?(?:tell me|confirm|check)|do you know|tell me) (?:if|whether) ", " is "),
        (r"is it (?:true|correct) that ", " is "),
        (r"(?:would|could|can) you (?:classify|describe|categorize|identify) ", " as "),
        (r"does ", r" (?:belong to|count as|qualify as) "),
    )
    for prefix, middle in forms:
        match = re.fullmatch(prefix+'('+TERM+')'+middle+'('+TERM+')', text)
        if match:
            return match.groups()
    return None


def respond(s, raw):
    require(type(raw) is str and 0 < len(raw.strip()) <= 600, 'message length')
    clean = ' '.join(raw.replace('’',"'").split())
    t = clean.lower().rstrip(' .?!')
    def ambiguous(phrase):
        return bool(set(phrase.split()) & {'or','and','if','is','maybe','possibly','probably','perhaps','unless'})
    def remember_article(raw):
        if raw.startswith(('a ', 'an ', 'the ')):
            s['articles'][term(raw)] = raw.split()[0]+' '
    def reply(kind, answer, why=None):
        if why is None and kind in ('Unknown','Clarification','Conflict'):
            s['why'] = answer
        elif why is not None:
            s['why'] = why
        return dict(kind=kind, text=answer)
    concept = concept_answer(s,clean)
    if concept:
        return concept
    parsed = interpret(s,clean)
    if parsed:
        return reply(*parsed)
    lexical = language(s,clean)
    if lexical:
        if lexical[0]=='Dictionary':
            s['why']='Local lookup. en-1 is the fixed dictionary. Numbered lessons are personal additions.'
            s.pop('utterance',None)
        return reply(*lexical)
    if t in ('why','why is that','how do you know','explain','explain that','show your reasoning'):
        return reply('Evidence',s['why'] or 'Ask me about a fact, pattern or investigation first.')
    if t in ('help','what can you do','how do i use this','examples'):
        return reply('Guide',HELP)
    if t in ('hi','hello','hey','hello julius','hi julius','who are you'):
        return reply('Julius','I’m Julius. I can work through rules you teach me, investigate the pump case or learn six-bit patterns. Type “help” for examples.')
    if t in ('cancel','stop'):
        s['mode']=''
        s.pop('pending',None)
        return reply('Dialogue','Stopped the pending question. Your observations remain in this chat.','')
    if t in ('thank you','thanks','thanks julius'):
        return reply('Dialogue','You’re welcome.')
    if t in ('what were we talking about','where were we'):
        if s['mode']=='case':
            return reply('Investigation',investigation(s,'resume'))
        if s['mode']=='bits':
            return reply('Exploration',f"Waiting for the output of {s['pending']}. Reply 0 or 1.")
        if s['subject']:
            return reply('Recall',describe(s,s['subject']))
        return reply('Dialogue','I have no active subject. Try “show memory”.')
    if clean.endswith('?') and re.match(r'^(teach|correct|forget|remember|actually)\b',t):
        return reply('Clarification','Please use a statement to change memory.')
    if t.startswith('plan:'):
        return reply('Vincent',planner(s,clean[5:].strip()),'Vincent uses only the resources, costs and actions in your declared plan. Ask “Plan: show draft” before activating it.')
    if t in ('investigate pump','investigate the pump','start investigation','restart investigation'):
        s['mode']='case'
        s.pop('pending',None)
        return reply('Investigation',investigation(s,t))
    if ('case' in s and t in ('repair','repair the pump','what should i do','how can i fix it')):
        return reply('Intervention',investigation(s,t))
    if s['mode']=='case' and (t in ('yes','no','1','0','on','off') or re.fullmatch(r'\w+ is (on|off)',t)):
        return reply('Investigation',investigation(s,t))
    if t in ('run an analogy','run analogy','compare numbers and grids'):
        a = solve(dict(donor=fixture('donor'),receiver=fixture('receiver')))
        m = a['alignments'][0]
        return reply('Analogy',f"Number-to-grid example · {a['reason']}. Local reasoning answered {len(a['local'])-a['local'].count(None)} of {len(a['local'])}. Transfer filled {a['provenance'].count('transfer')} gaps.",
                     f"I mapped {m['donor']} to {m['receiver']} with step {m['step']} and inversion {m['flip']}. Five separate checks passed. This assumes a stable rule.")
    if t in ('run both engines','compare engines'):
        from .bundled import infer
        output = infer(fixture('bits'))
        estimates = [str(d['julius']) if d['julius'] is not None else '?' for d in output['decisions']]
        checks = ', '.join(k+(' passed' if v else ' failed') for k,v in output['audit_pass'].items())
        return reply('Live engines','Binary example · Julius predictions in target order: '+
                     ' '.join(estimates)+'. A question mark means withheld.',
                     'I ran the bundled Zero and Vincent engines and the local tree baseline. '
                     'Example-specific checks: '+checks+'. These checks assess proposals on this batch.')
    if t in ('test a reversal','test reversal','run recovery'):
        from analogy_audit import case
        request, truth = case(43001,'late_exception','numbers','grids')
        trace = replay(request,truth)['trace']
        return reply('Recovery',f"Reversal simulation · {sum(r['answer']==r['observed'] for r in trace)} correct, {sum(r['answer'] is None for r in trace)} withheld, {sum(r['answer'] is not None and r['answer']!=r['observed'] for r in trace)} wrong.",
                     'I received a label after each decision. '+', '.join(f"{r['event']} at step {r['index']+1}" for r in trace if r['event']!='observe')+'.')
    if t in ('ask me a question','learn a pattern','ask another','next question'):
        seen = [tuple(x) for x,y in s['rows']]
        q,_ = decide({'device':dict(known=[(tuple(x),y) for x,y in s['rows']],
                                   allowed=[x for x in DOMAIN if x not in seen])})
        if not q:
            return reply('Exploration','I have no further useful probe in this model.','The current examples exhaust or contradict the available rules.')
        s.update(mode='bits', pending=''.join(map(str,q['input'])))
        return reply('Exploration',q['prompt']+' Reply 0 or 1.',f"Rule votes for 0 and 1 are {q['votes']}. This is a {q['kind']} question.")
    if s['mode']=='bits' and t in ('0','1'):
        t = 'teach '+s['pending']+' = '+t
    m = re.fullmatch(r'(teach|correct) ([01]{6})\s*(?:=|is|->)\s*([01])',t)
    if m:
        x,y = list(map(int,m[2])),int(m[3])
        old = next((r for r in s['rows'] if r[0]==x),None)
        if old and old[1]!=y and m[1]!='correct':
            return reply('Conflict',f'I already have {m[2]} = {old[1]}. Use “correct {m[2]} = {y}” to change it.')
        if old:
            s['rows'].remove(old)
        s['rows'].append([x,y])
        s.update(mode='')
        s.pop('pending',None)
        return reply('Learning',f"Recorded {m[2]} = {y}. I have {len(s['rows'])} examples. Ask another or predict a pattern.",'You supplied this observation directly.')
    m = re.fullmatch(r'(?:predict|what is) ([01]{6})',t)
    if m and not s['rows']:
        return reply('Clarification','I need an observation first. Try “Teach 101010 = 1”.')
    if m and s['rows']:
        fit = adapt(s['rows'])
        j = INDEX[tuple(map(int,m[1]))]
        a = fit['answers'][j]
        return reply('Adaptive fit',('I’m uncertain about '+m[1] if a is None else f'{m[1]} = {a}')+'.',
                     f"Using {len(s['rows'])} observations, the model assigns {fit['probabilities'][j]:.3f} to 1. The output thresholds are 0.10 and 0.90. This is not a calibrated probability.")
    if t in ('show memory','what do you remember','what do you know'):
        lines = [f'{a} is {"" if y else "not "}{b}' for a,b,y in s['facts']]
        lines += [f'Every {a} is {"" if y else "not "}{b}' for a,b,y in s['rules']]
        lines += [''.join(map(str,x))+' = '+str(y) for x,y in s['rows']]
        return reply('Memory','\n'.join(lines) or 'No saved facts, rules or bit examples in this chat.')
    if t.startswith('forget ') and clean.endswith('?'):
        return reply('Clarification','To remove a fact, type “forget” followed by the subject as a statement.')
    m = re.fullmatch(r'forget (rule )?('+TERM+')',t)
    if m:
        key = 'rules' if m[1] else 'facts'
        old = len(s[key])
        s[key] = [r for r in s[key] if r[0]!=term(m[2])]
        return reply('Memory',f"Removed {old-len(s[key])} entries from working memory. Messages remain until you delete this chat.",'')
    m = re.fullmatch(r'(?:every|each) ('+TERM+r') is (not )?('+TERM+')',t)
    if m and not clean.endswith('?'):
        if ambiguous(m[1]) or ambiguous(m[3]):
            return reply('Clarification','Please give me one definite property per rule.')
        remember_article(m[3])
        a,b = term(m[1]),term(m[3])
        rule = [a,b,not m[2]]
        if rule not in s['rules']:
            require(len(s['rules'])<64,'rule capacity')
            s['rules'].append(rule)
        return reply('Rule',f'I’ll apply this rule in this chat. Every {a} is{predicate(s,b,rule[2])}.','You supplied this rule.')
    def subject(name):
        name = term(name)
        return s['subject'] if name in ('it','he','she','that') else name
    pair = category_question(t)
    if pair:
        name, prop = subject(pair[0]),term(pair[1])
        if not name or ambiguous(pair[0]) or ambiguous(prop) or prop.startswith('not '):
            return reply('Clarification','Please name one subject and ask about one positive property.')
        return reply('Inference',describe(s,name,prop))
    if t in ('what is my name',"what's my name",'who am i','do you remember my name'):
        t='what is my name'
    m = re.fullmatch(r"(?:what is|what's|who is|tell me about|what do you know about) ("+TERM+r')',t)
    if m:
        name = subject(m[1])
        if name:
            if name in catalog(s.get('lessons',[])) and not any(a==name for a,_,_ in s['facts']):
                return respond(s,'Define '+name)
            return reply('Recall',describe(s,name))
    if t.startswith('why is '):
        result = respond(s,t[4:]+'?')
        return reply('Evidence',result['text']+' '+s['why']) if result['kind']=='Inference' else result
    if t.startswith('is ') and ' not ' in t:
        return reply('Clarification','Please ask in positive form, such as “Is Nova a robot?” I’ll report negative evidence too.')
    if t.startswith('is '):
        query = term(t[3:])
        for name in sorted({a for a,_,_ in s['facts']},key=lambda a:(-len(a),a)):
            if query.startswith(name+' '):
                return reply('Inference',describe(s,name,term(query[len(name)+1:])))
    m = re.fullmatch(r'is (\w+) (?:a |an )?('+TERM+')',t)
    if m:
        name = subject(m[1])
        if name:
            return reply('Inference',describe(s,name,term(m[2])))
    if (re.search(r'(?:^|[.?!] )(?:how many|how much|when|what time|where) ',t)
            and clean.endswith('?')):
        return reply('Clarification','I could not connect the details to the question. Try one problem at a time or type English help.')
    # Interpret ordinary remarks without overwriting explicitly taught facts.
    if not t.startswith(('what if ', 'remember ', 'correct ', 'actually ', 'actually, ')):
        predicate_word = t.rpartition(' is ')[2]
        if (' is ' not in t or clean.endswith('?') or
                any(v.tag=='slang' for v in catalog(s.get('lessons',[])).get(predicate_word,()))):
            reading = language(s,clean,fallback=True)
            if reading:
                return reply(*reading)
    if clean.endswith('?') and not t.startswith('what if '):
        return reply('Clarification','Please ask a direct question such as “Is Nova a robot?”')
    m = re.fullmatch(r'(what if |correct |remember that |remember |actually,? )?('+TERM+r') is (not )?('+TERM+')',t)
    if m and (not clean.endswith('?') or m[1]=='what if '):
        name,p,y = subject(m[2]),term(m[4]),not m[3]
        if name and not name.startswith(('why ','what ','how ','when ','where ','which ','who ','if ')):
            if ambiguous(m[2]) or ambiguous(p) or name.startswith(('i think ', 'i believe ', 'can ', 'could ', 'do ', 'does ')):
                return reply('Clarification','Please give me one definite property per statement.')
            if m[1]=='what if ':
                return reply('Hypothesis',describe(s,name,assumption=(p,y)))
            remember_article(m[4])
            if name == 'my name' and m[1] not in ('correct ','actually ','actually, ') and any(
                    a==name and b!=p for a,b,_ in s['facts']):
                return reply('Conflict','I already have a different name. Use “Correct my name is …” to change it.')
            if m[1] in ('correct ','actually ','actually, '):
                s['facts'] = [r for r in s['facts'] if r[0]!=name or (name!='my name' and r[1]!=p)]
            f = [name,p,y]
            if f not in s['facts']:
                require(len(s['facts'])<128,'fact capacity')
                s['facts'].append(f)
            return reply('Memory','Recorded. '+describe(s,name,p))
    if t.startswith(('what is ','who is ','how is ','when is ','why is ')):
        return reply('Unknown','I don’t have evidence for that in this conversation.')
    if t in ('yes','no','0','1') or re.match(r'^(?:is )?(it|she|he) ',t):
        return reply('Clarification','Which subject or pending question do you mean? Please name it explicitly.')
    return reply('Unknown','I can’t interpret that reliably. Try “Nova is a robot”, “Investigate the pump” or “help”.')


class Conversations:
    """One local database, independent transcripts, optimistic turn checks."""
    def __init__(self, path, knowledge=None, capabilities=None, classic=False, unified=None, *, semantic=True, internet=False, semantic_fetch=None):
        self.path = Path(path)
        self.knowledge = Path(knowledge).resolve() if knowledge is not None else None
        self.capabilities = Path(capabilities).resolve() if capabilities is not None else None
        self.classic = classic
        self.semantic = None
        self.universal = None
        if semantic and not classic:
            from .semantic_reasoning import Reasoner
            cache = self.path.with_name(self.path.name+'.semantic.sqlite3')
            self.semantic = Reasoner(web=internet, cache=cache, **({'fetch':semantic_fetch} if semantic_fetch is not None else {}))
            from .universal_semantics import Universal
            self.universal = Universal(self.semantic)
        self.unified = Path(unified).resolve() if unified is not None else None
        require(self.unified is None or (self.knowledge is None and self.capabilities is None and not classic),
                "unified checkpoint is exclusive of separate source checkpoints and classic control")
        from .unified_compute import ComputeMemo
        self.memo = ComputeMemo() if self.unified is not None else None
        paths = [self.path.resolve()] + [p for p in (self.knowledge,self.capabilities,self.unified) if p is not None]
        require(len(paths)==len(set(paths)), "conversation, knowledge and capability databases must differ")
        existing = self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = self.connect()
        try:
            if existing:
                require(db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()==[('chats',)],
                        "not a conversation database")
            db.execute('CREATE TABLE IF NOT EXISTS chats (id TEXT PRIMARY KEY, body BLOB, updated INTEGER)')
            db.commit()
        finally:
            db.close()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.execute('PRAGMA secure_delete=ON')
        return db

    @staticmethod
    def copy_vocabulary(db,key,state,title):
        # A snapshot only into a blank vocabulary preserves lesson and undo indices.
        if state.get('lessons'):
            return dict(kind='Guide',text='Copy into a chat with an empty vocabulary log.')
        matches = []
        for (raw,) in db.execute('SELECT body FROM chats WHERE id<>?', (key,)):
            other = json.loads(raw)
            if other['title'].casefold()==title.casefold():
                matches.append(other['state'].get('lessons',[]))
        if len(matches)!=1 or not matches[0]:
            return dict(kind='Guide',text='Name one unique existing conversation with a vocabulary log.')
        state['lessons']=matches[0]
        for event in state['lessons']:
            event.setdefault('origin',title)
        state.pop('utterance',None)
        state['why']=''
        return dict(kind='Vocabulary',text='Copied the vocabulary history into this chat. The copy survives deletion of the source.')

    def acquired(self,state,question,only_known=False,source=None):
        from .knowledge_store import read_state
        from .knowledge import query
        try:
            from .unified_store import SnapshotPart
            source=self.knowledge if source is None else source
            if isinstance(source,SnapshotPart):
                require(source.kind=='knowledge','snapshot part type')
                answer=query(source.state,question)
            else:
                answer=query(read_state(source),question)
        except (OSError,sqlite3.Error,ValueError,KeyError,TypeError):
            answer=dict(status='unknown',text='Acquired knowledge checkpoint is unavailable.',entries=[])
        if only_known and answer['status']=='unknown':
            return None
        citations=[]
        for entry in answer['entries']:
            for e in entry['evidence']:
                citations.append(f"{e['source']} line {e['line']} [{e['group']}]")
        state['why']=(answer['status'] + ': ' +
                      ('; '.join(dict.fromkeys(citations))[:5000] or 'no supporting evidence') +
                      '. Source agreement is not proof of truth.')
        return dict(kind='Acquired knowledge',text=answer['text'])

    def legacy_reply(self,state,msg,source=None):
        source=self.knowledge if source is None else source
        result = respond(state,msg)
        # The protected and personal dictionary always has priority.
        if source is not None and result['kind']=='Dictionary':
            m = re.fullmatch(r'(?:define|look up|meaning of) (.+)|what does (.+) mean',
                             msg.strip().casefold().rstrip(' .?!'))
            if m:
                word=(m[1] or m[2]).strip(' "“”')
                if word not in catalog(state.get('lessons',[])):
                    learned = self.acquired(state,'define '+word,only_known=True,source=source)
                    if learned is not None:
                        result=learned
        return result

    def native_reply(self,state,msg,turn,knowledge,capabilities):
        if knowledge is not None and msg.strip().lower().startswith('knowledge:'):
            return self.acquired(state,msg.strip()[10:].strip(),source=knowledge)
        if not self.classic:
            from .understanding_dialogue import respond as understand
            result=understand(state,msg)
            if result is not None:return result
        from .dialogue import converse
        return converse(state,msg,turn,lambda s,m:self.legacy_reply(s,m,source=knowledge),
                        knowledge,capabilities,self.classic)

    def ordinary_reply(self,state,msg,turn,knowledge,capabilities):
        if self.universal is None:
            return self.native_reply(state,msg,turn,knowledge,capabilities)
        # Every natural-language turn is analyzed before selecting a provider.
        # Multi-question batches are bounded and each answer retains its trace.
        if msg.count('?')>1 and not msg.strip().casefold().startswith(('understand:','web read:','web research:','scenario:','scenario add:','scenario question:')):
            parts=[p.strip()+'?' for p in msg.split('?')[:-1] if p.strip()]
            tail=msg.split('?')[-1].strip()
            if tail:parts.append(tail)
            if len(parts)<=3:
                results=[self.semantic_reply(state,p,turn,knowledge,capabilities) for p in parts]
                return dict(kind='Semantic composition',status='supported' if all(r.get('status') in ('supported','recorded','inferred','retrieved') for r in results) else 'mixed',
                            text='\n'.join(r['text'] for r in results),evidence=[e for r in results for e in r.get('evidence',[])][:30],parts=results)
        return self.semantic_reply(state,msg,turn,knowledge,capabilities)

    def semantic_reply(self,state,msg,turn,knowledge,capabilities):
        from copy import deepcopy
        from .universal_semantics import analyze,has,tokens
        u=self.universal;frame=u.analyze(msg,state)
        from .scenario import handle as scenario_control
        scoped=scenario_control(state,msg)
        if scoped is not None:
            frame['intent']='control';frame['scenario_control']=True
            state['why']='; '.join(scoped.get('evidence',[]))[:6000] or scoped['text'][:6000]
            return dict(scoped,semantic_analysis=frame)
        explicit=msg.strip().casefold().startswith(('semantic:', 'web research:', 'web read:'))
        # Explicit controls stay deterministic; they are analyzed but never
        # become accidental public queries or silently mutate another engine.
        if frame['intent']=='control':
            return dict(self.native_reply(state,msg,turn,knowledge,capabilities),semantic_analysis=frame)
        local=u.local(msg,state,frame)
        # Reuse a preceding scenario only on a genuine follow-up; keep it local.
        # No persistent claim is manufactured from a hypothetical.
        old=state.get('semantic_context','')
        if local is None and frame['intent']=='question' and old and len(old)+len(msg)<=590 and not explicit:
            overlap=set(tokens(old))&set(frame['concepts'])
            if (overlap or has(r'\b(?:it|they|this|that|those|them|the other)\b',msg.casefold()) or (len(tokens(msg))<=7 and frame['request'].startswith('which ') and ('direction' in frame['operations'] or 'comparison' in frame['operations']))) and 'definition' not in frame['operations']:
                joined=old.rstrip(' .!?')+'. '+msg
                combined=analyze(joined,state)
                candidate=u.local(joined,state,combined)
                if candidate and candidate.get('proof') and candidate['proof'].get('rule')!='scenario-possible-worlds-v1':
                    local=candidate;frame=combined;frame['context_reused']=True
        if explicit:
            result=local or u.research(msg,state,frame)
            if result is not None:
                state['why']='; '.join(result.get('evidence',[]))[:6000] or result['text']
                return dict(result,semantic_analysis=frame)
        # Evaluate specialized native engines on a tentative state. Proven
        # physical/functional conclusions outrank an unrelated lexical gloss,
        # but established conversation facts and exact native computations win
        # over a broad dictionary definition.
        tentative=deepcopy(state)
        prior=self.native_reply(tentative,msg,turn,knowledge,capabilities)
        if local and local.get('kind')=='Semantic definition' and u.native_complete(prior,frame):
            local=None
        result=u.finish(msg,state,frame,local,prior)
        if result is None or result is prior:
            state.clear();state.update(tentative)
            result=prior
        else:
            state['why']='; '.join(result.get('evidence',[]))[:6000] or result['text']
        if frame['intent']=='statement' and len(msg)<=500:
            state['semantic_context']=msg
        return dict(result,semantic_analysis=frame)

    def unified_reply(self,state,msg,turn):
        from .unified_store import read_state,parts
        from .unified import summary
        try:
            snapshot=read_state(self.unified)
            knowledge,capabilities=parts(snapshot)
        except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,RecursionError):
            return dict(kind='Unavailable',status='unknown',
                        text='The configured unified checkpoint could not be validated. No imported evidence was used.')
        anchor=knowledge.checkpoint_anchor
        t=msg.strip().casefold().rstrip(' .?!')
        if t=='unified status':
            info=summary(snapshot)
            research=info['research']
            result=dict(kind='Unified runtime',status='recorded',
                        text=f"Committed actions: {info['actions']}. Knowledge passages: {info['knowledge']['passages_examined']}. "
                             f"Retained learned capabilities: {info['expansion']['retained_capabilities']}. "
                             f"Research steps: {research['steps'] if research else 0}. "
                             f"Pending missions: {sum(m['status']=='pending' for m in snapshot['missions'].values())}. "
                             "This is a read-only snapshot; run the foreground unified command to advance it.")
        elif t=='cognitive workspace':
            from .cognitive_workspace import project, describe
            workspace=project(snapshot)
            result=dict(kind='Cognitive workspace',status='recorded',text=describe(workspace),
                        workspace_anchor=workspace['workspace_anchor'],
                        evidence=['Workspace projection: '+workspace['workspace_anchor']])
        elif t=='executive plan':
            from .executive import project, describe
            plan=project(snapshot)
            result=dict(kind='Executive plan',status='recorded',text=describe(plan),
                        planning=plan,evidence=['Executive portfolio: '+plan['plan_anchor']])
        elif t=='inquiry status':
            from .targeted_inquiry import history,describe
            view=history(snapshot)
            result=dict(kind='Inquiry status',status='recorded',text=describe(view),
                        inquiry_actions=view['actions'],evidence=['Inquiry history anchor: '+fingerprint(view)])
        elif t=='challenge status':
            from .evidence_challenge import history,describe
            view=history(snapshot)
            result=dict(kind='Challenge status',status='recorded',text=describe(view),
                        challenge_actions=view['actions'],evidence=['Challenge history anchor: '+fingerprint(view)])
        elif t=='investigation status':
            from .adaptive_inquiry import history,describe
            view=history(snapshot)
            result=dict(kind='Investigation status',status='recorded',text=describe(view),
                        investigation_actions=view['actions'],evidence=['Investigation history anchor: '+fingerprint(view)])
        elif t=='lifelong status':
            from .lifelong import history
            view=history(snapshot)
            result=dict(kind='Lifelong status',status='recorded',
                        text=f"Persistent neural bank: {view['population'] or 0} units, "
                             f"{view['adapted_units']} adapted units, {len(view['skills'])} retained skills. "
                             "Read-only committed state; explicit foreground missions authorize learning.",
                        lifelong=view,evidence=['Lifelong memory anchor: '+view['memory_anchor']])
        elif t=='population status':
            from .population_mission import history
            view=history(snapshot)
            result=dict(kind='Population status',status='recorded',
                        text=f"Population missions: {view['completed']} completed, {view['pending']} pending. "
                             "Groups and active encoder counts are recorded per task; "
                             "this is a read-only view, not ongoing neural activity.",
                        population=view,evidence=['Population history anchor: '+fingerprint(view)])
        elif t=='hypothesis status':
            from .hypothesis import history,describe
            view=history(snapshot)
            result=dict(kind='Hypothesis status',status='recorded',text=describe(view),
                        hypotheses=view,evidence=['Hypothesis history anchor: '+fingerprint(view)])
        elif t=='metacognitive status':
            from .metacognition import project, describe
            reflection=project(snapshot)
            result=dict(kind='Metacognitive status',status='recorded',text=describe(reflection),
                        reflection_anchor=reflection['reflection_anchor'],
                        evidence=['Reflection projection: '+reflection['reflection_anchor']])
        elif t.startswith('review:'):
            from .metacognition import project
            name=msg.strip()[7:].strip().rstrip(' .?!')
            row=next((r for r in project(snapshot)['rows'] if r['id']==name),None)
            if row is None:
                result=dict(kind='Metacognitive status',status='unknown',text='No completed semantic mission with that ID.')
            else:
                effective=row['effective']
                prefix=('Reviewed assessment: ' if row['review_status']=='complete' else 'Original assessment (no completed review): ')
                if not row['effective_snapshot_current']:prefix+='Older evidence snapshot. '
                result=dict(kind='Metacognitive status',status=row['effective_assessment_status'],
                            text=prefix+effective['text'],
                            evidence=['Effective receipt: '+row['effective_receipt'],
                                      'Original receipt: '+row['original_receipt']])
        elif t=='regulation status':
            from .regulation import project, describe
            regulation=project(snapshot)
            result=dict(kind='Regulation status',status='recorded',text=describe(regulation),
                        regulation=regulation,evidence=['Regulation forecast: '+regulation['forecast_anchor']])
        elif t=='association memory':
            from .association import view
            memory=view(snapshot)
            result=dict(kind='Association memory',status='recorded',
                        text=f"Active associative links: {memory['active_links']}/{memory['capacity']}. "
                             "Read-only view; committed retrieval missions reinforce links.",
                        association_anchor=memory['anchor'],association_memory=memory,
                        evidence=['Association memory anchor: '+memory['anchor']])
        elif t.startswith('associate:'):
            from .association import request,peek,describe
            try:
                fields=msg.strip()[10:].strip().rstrip(' .?!').split('|')
                require(len(fields) in (2,3),'association syntax')
                query=request(fields[0],fields[1],fields[2] if len(fields)==3 else 'general')
                found=peek(snapshot,query)
                result=dict(kind='Association',status=found['status'],text=describe(found),
                            association=found,evidence=['Corroborated claim: '+p['claim_id']
                                                       for p in found.get('path',[])])
            except (ValueError,TypeError):
                result=dict(kind='Association',status='unknown',
                            text='Use Associate: cue | target | optional scope. Both concepts must be distinct.')
        elif t.startswith('research:'):
            name=msg.strip()[9:].strip().rstrip(' .?!')
            r=snapshot['research'];record=r['sources'].get(name) if r else None
            if not record or not record['discovery']:
                result=dict(kind='Research',status='unknown',text='No audit-approved discovery for that research subject.')
            else:
                d=record['discovery']
                result=dict(kind='Research',status='recorded',text=f"Subject {name}: {d['program']}. "
                            f"Audit: {d['audit']}. This is a "
                            +('model-relative simulation hypothesis.' if record['origin'] else 'bounded, externally audited experimental hypothesis.'),
                            evidence=[f"Audited research discovery at ASC step {d['at_step']}"])
        elif t.startswith('mission:'):
            name=msg.strip()[8:].strip().rstrip(' .?!')
            mission=snapshot['missions'].get(name)
            if mission is None:
                result=dict(kind='Mission',status='unknown',text='No such submitted mission.')
            elif mission['status']=='pending':
                result=dict(kind='Mission',status='unknown',text='Mission is pending; advance the foreground runtime first.')
            else:
                text=canonical(mission['result']).decode()
                result=dict(kind='Mission',status=mission['result']['status'],
                            text=text[:3000]+(' … (complete structured result available through unified results)' if len(text)>3000 else ''),
                            evidence=['Mission receipt: '+mission['receipt'],'Source anchor: '+mission['source_anchor']])
        else:
            with self.memo.scope():
                result=self.ordinary_reply(state,msg,turn,knowledge,capabilities)
        # One snapshot for the two imported components, never imply it was used
        # to prove an ordinary greeting or locally supplied fact.
        result['unified_snapshot']=anchor
        if result['kind'] in ('Unified runtime','Research','Mission','Acquired knowledge','Cognitive workspace','Association','Association memory','Regulation status','Executive plan','Metacognitive status','Inquiry status','Hypothesis status','Challenge status') or any(
                'Acquired source' in e or 'Pinned read-only capability' in e for e in result.get('evidence',[])):
            result.setdefault('evidence',[]).append('Coherent unified checkpoint snapshot: '+anchor)
        if result['kind'] in ('Unified runtime','Research','Mission','Cognitive workspace','Association','Association memory','Regulation status','Executive plan','Metacognitive status','Inquiry status','Hypothesis status','Challenge status'):
            state['why']=' '.join(result.get('evidence',[]))[:6000] or result['text'][:6000]
        return result

    def call(self, req):
        require(type(req) is dict and type(req.get('op')) is str, 'request')
        op = req['op']
        db = self.connect()
        try:
            db.execute('BEGIN IMMEDIATE')
            if op == 'list':
                return [dict(id=k,title=json.loads(body)['title']) for k,body in
                        db.execute('SELECT id,body FROM chats ORDER BY updated DESC')]
            key = req.get('id')
            if op == 'new':
                require(db.execute('SELECT COUNT(*) FROM chats').fetchone()[0] < 100, 'chat capacity')
                key = uuid.uuid4().hex
                chat = dict(id=key,title='New conversation',turns=[],state=initial())
            else:
                require(token_id(key),'chat id')
                row = db.execute('SELECT body FROM chats WHERE id=?',(key,)).fetchone()
                require(row,'missing chat')
                chat = json.loads(row[0])
                if op != 'get':
                    require(type(req.get('revision')) is int and req['revision']==len(chat['turns']),'stale chat')
            if op == 'delete':
                db.execute('DELETE FROM chats WHERE id=?',(key,))
                db.commit()
                return {}
            if op == 'send':
                require(len(chat['turns'])<500,'turn capacity')
                msg = req.get('text')
                require(type(msg) is str and 0 < len(msg.strip()) <= 600, 'message length')
                copy = re.fullmatch('copy vocabulary from (.+)',msg.strip(),re.I)
                if copy and not msg.strip().endswith('?'):
                    result = self.copy_vocabulary(db,key,chat['state'],copy[1])
                elif self.unified is not None:
                    result=self.unified_reply(chat['state'],msg,len(chat['turns'])+1)
                else:
                    result=self.ordinary_reply(chat['state'],msg,len(chat['turns'])+1,self.knowledge,self.capabilities)
                if not chat['turns']:
                    chat['title']=' '.join(msg.split())[:46]
                chat['turns'].append(dict(message=msg,**result))
            require(op in ('send','get','new'),'operation')
            if op != 'get':
                blob = canonical(chat)
                require(len(blob)<=4000000,'chat size')
                db.execute('INSERT OR REPLACE INTO chats VALUES (?,?,(SELECT COALESCE(MAX(updated),0)+1 FROM chats))',
                           (key,blob))
                db.commit()
            return {k:chat[k] for k in ('id','title','turns')}
        finally:
            db.close()


def token_id(key):
    return type(key) is str and bool(re.fullmatch('[a-f0-9]{32}',key))
