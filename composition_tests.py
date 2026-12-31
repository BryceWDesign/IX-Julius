"""Frozen, developer-authored controlled-evidence cases (not an independent AGI benchmark)."""
import hashlib,json,unittest
from julius.semantic_reasoning import Reasoner
from julius.universal_semantics import Universal

def record(term,text,pos=None,index=0):
    return dict(term=term,definition=text,kind='dictionary' if pos else 'encyclopedia_excerpt',
                part_of_speech=pos or '',url=f'https://fixture.invalid/{term.replace(" ","-")}/{index}',
                sha256=hashlib.sha256(text.encode()).hexdigest())

class Corpus:
    def __init__(self,defs,passages):self.defs=defs;self.passages=passages;self.calls=[]
    def fetch(self,kind,a,b=''):
        self.calls.append((kind,a,b))
        rows=([record(a,text,pos,i) for i,(pos,text) in enumerate(self.defs.get(a,[]))]
              if kind=='definition' else [record(a,text,index=i) for i,text in enumerate(self.passages.get((a,b),[]))])
        return dict(status='retrieved' if rows else 'unavailable',records=rows)

# Fictional worlds only; values exist in evidence, never in solver source.
RANK=[
 ('peak','highest','in','the northern range','Orval','Orval is the highest peak in the northern range.'),
 ('river','longest','in','the province','Veskar','The longest river in the province is Veskar.'),
 ('tower','tallest','in','the district','Lumen','Lumen is the tallest tower in the district.'),
 ('village','nearest','to','the harbor','Tern','Tern is the nearest village to the harbor.'),
 ('lake','largest','in','the reserve','Merrow','Merrow is the largest lake in the reserve.'),
 ('station','farthest','from','the terminal','Neris','The farthest station from the terminal is Neris.'),
 ('bridge','oldest','in','the valley','Arven','Arven is the oldest bridge in the valley.'),
 ('canyon','deepest','in','the park','Solvar','Solvar is the deepest canyon in the park.'),
 ('island','smallest','in','the archipelago','Pelan','The smallest island in the archipelago is Pelan.'),
 ('runner','fastest','in','the league','Bex','Bex is the fastest runner in the league.'),
 ('beacon','closest','to','the dock','Eran','Eran is the closest beacon to the dock.'),
 ('moon','closest','to','the planet','Iol','Iol is the first moon from the planet. Iol is the most interior orbiting moon.'),
]
def ranking_case(row,extra=(),passages=None):
    cls,adj,prep,anchor,value,sentence=row
    q=f'Which {cls} is {adj} {prep} {anchor}?'
    relation=(cls,f'{adj} {prep} {anchor}')
    # Both noun and unrelated verb sense; context must prefer the noun.
    defs={cls:[('verb','To finish an unrelated activity.'),('noun',f'A {cls} in the relevant collection.')],
          adj:[('adjective',f'At the specified extreme among the {cls} group.'),('verb','To shut a gap.')]}
    return q, Corpus(defs,{relation:list(passages if passages is not None else [sentence,*extra])}),value

CAUSAL=[
 ('blotter','dry','wet','paper','sorbic','cloth','moisture','To remove moisture from a surface.','Able to take in moisture.'),
 ('pad','dry','wet','tiles','sorbic','fabric','liquid','To remove liquid from a surface.','Capable of taking in liquid.'),
 ('filter','clean','dusty','panels','retentive','mesh','dust','To remove dust from a surface.','Able to trap dust.'),
 ('screen','clean','dusty','plates','retentive','mesh','dust','To remove dust from a surface.','Having the ability to trap dust.'),
 ('collector','clear','contaminated','water','capturing','material','contaminants','To remove contaminants from a substance.','Capable of capturing contaminants.'),
 ('sleeve','dry','wet','glass','sorbic','cloth','water','To remove moisture from a surface.','Able to soak up water.'),
 ('wick','dry','wet','stone','sorbic','fiber','liquid','To remove liquid from a surface.','Able to absorb liquid.'),
 ('mat','clean','dusty','floors','retentive','fabric','dust','To remove dust from a surface.','Able to trap dust.'),
]
def causal_case(row, *, property_def=None, passage=None, verb_def=None, q=None):
    subject,verb,state,patient,prop,material,substance,effect,ability=row
    q=q or f'Why does a {subject} {verb} {state} {patient}?'
    gerund=verb[:-1]+'ing' if verb.endswith('e') else verb+'ing'
    source=passage or f'A {subject} is a piece of {prop} {material} used for {gerund} a surface.'
    defs={subject:[('noun',f'A piece of {prop} {material}.')],
          verb:[('noun','A political group.'),('verb',verb_def or effect)],
          patient:[('noun',f'A physical material or object.')],
          prop:[('adjective',property_def or ability)],
          state:[('adjective',f'Covered with {substance}.')],
          'absorb':[('verb','To take in liquid.')], 'trap':[('verb','To capture and retain material.')],
          'capture':[('verb','To take and hold material.')]}
    return q, Corpus(defs,{(subject,f'{verb} {state} {patient}'):[source]}),substance

def cases():
    for i,row in enumerate(RANK):
        q,t,v=ranking_case(row);yield f'rank-{i+1}',q,t,v,True
    for i,row in enumerate(CAUSAL):
        q,t,v=causal_case(row);yield f'mechanism-{i+1}',q,t,v,True
    for i,row in enumerate(RANK[:6]):
        cls,adj,prep,anchor,value,_=row
        q,t,_=ranking_case(row,extra=[f'Zentar is the {adj} {cls} {prep} {anchor}.'])
        yield f'conflict-{i+1}',q,t,'',False
    row=RANK[10]
    for i,text in enumerate(['Eran is not the closest beacon to the dock.',
                              'Eran might be the closest beacon to the dock.',
                              'Eran is one of the closest beacons to the dock.',
                              'Eran is the closest beacon to the warehouse.',
                              'Eran is the first beacon from the dock.']):
        q,t,_=ranking_case(row,passages=[text]);yield f'invalid-rank-{i+1}',q,t,'',False
    for i,kwargs in enumerate([
        {'property_def':'Unable to absorb moisture.'},
        {'property_def':'Able to take in light.'},
        {'passage':'A blotter is a piece of sorbic cloth used for decorating a surface.'},
        {'verb_def':'To add moisture to a surface.'},
        {'q':'Why does a blotter dry wet paper without contact?'},
    ]):
        q,t,_=causal_case(CAUSAL[0],**kwargs);yield f'invalid-cause-{i+1}',q,t,'',False

def run():
    results=[]
    for name,q,transport,expected,answerable in cases():
        out=Universal(Reasoner(web=True,fetch=transport.fetch)).standalone(q)
        proven=out['status']=='inferred' and isinstance(out.get('proof'),dict)
        result=('answer' if proven and answerable and expected.casefold() in out['text'].casefold()
                else 'wrong' if proven else 'abstention')
        results.append(dict(case=name,question=q,answerable=answerable,expected=expected,
                            outcome=result,status=out['status'],text=out['text'],calls=transport.calls,proof=out.get('proof')))
    return results

def live_sense_replay():
    """Selected senses and passages from the reported live run; fixture URLs."""
    definitions={
        'towel':[('noun','A cloth used for wiping, especially one used for drying anything wet, as a person after a bath.'),('verb','To hit with a towel.')],
        'dry':[('noun','The process by which something is dried.'),('noun','A prohibitionist (of alcoholic beverages).'),
               ('noun','The dry season.'),('verb','To lose moisture.'),('verb','For an actor to forget his or her lines while performing.')],
        'hands':[('noun','The part of the forelimb below the forearm or wrist in a human, and the corresponding part in many other animals.'),
                 ('noun','That which resembles, or to some extent performs the office of, a human hand.'),
                 ('verb','To give, pass, or transmit with the hand, literally or figuratively.')],
        'absorbent':[('adjective','Having the ability or tendency to absorb; able to soak up liquid easily; absorptive.')],
        'absorb':[('verb','To suck up; to drink in; to imbibe, like a sponge or as the lacteals of the body; to chemically take in.')]}
    passages={('towel','dry wet hands'):[
        'Paper towels are often provided in commercial or office bathrooms, via a dispenser, for users to dry their hands.',
        'A towel is a piece of absorbent cloth, or paper, used for drying or wiping a surface.',
        'In households, various types of towels are used for a variety of functions, such as hand towels, bath towels, and kitchen towels.']}
    return 'Why does a towel dry wet hands?',Corpus(definitions,passages)

class CompositionTests(unittest.TestCase):
    def test_live_effect_sense_matches_proof(self):
        q,t=live_sense_replay()
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'inferred',out)
        frame=out['semantic_analysis']
        sense=next(x for x in frame['contextual_senses'] if x['concept']=='dry')
        effect=next(x for x in out['proof']['premises'] if x['relation']=='requested-effect-removes')
        self.assertEqual(sense['selected'],effect['quote'])
        self.assertEqual(sense['source'],effect['source'])
        self.assertEqual(sense['selected'],'To lose moisture.')
        self.assertEqual(sense['status'],'proof_bound')
        definition=next(x for x in frame['definitions'] if x['concept']=='dry')
        self.assertEqual(definition['alternatives'],[{'text':effect['quote'],'source':effect['source']}])
        trace=next(x for x in out['semantic_trace'] if x['kind']=='proof_sense_reconciliation')
        self.assertTrue(any(x['concept']=='dry' and 'actor' in x['prior_selection'] for x in trace['revised']))
    def test_proof_sense_validation_detects_metadata_tampering(self):
        from copy import deepcopy
        from julius.compositional import validate_sense_consistency
        q,t=live_sense_replay()
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        proof,frame=out['proof'],out['semantic_analysis']
        self.assertTrue(validate_sense_consistency(proof,frame))
        altered=deepcopy(frame)
        next(x for x in altered['contextual_senses'] if x['concept']=='dry')['selected']='For an actor to forget his or her lines while performing.'
        self.assertFalse(validate_sense_consistency(proof,altered))
        altered=deepcopy(frame)
        next(x for x in altered['definitions'] if x['concept']=='dry')['alternatives'][0]['source']='https://unrelated.invalid/'
        self.assertFalse(validate_sense_consistency(proof,altered))
        altered_proof=deepcopy(proof);altered_proof['lexical_bindings'].pop()
        self.assertFalse(validate_sense_consistency(altered_proof,frame))
    def test_missing_original_definition_withholds_inference(self):
        from julius.compositional import reconcile_proof_senses
        from julius.universal_semantics import local_definition
        q,t=live_sense_replay()
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        ctx={'attempted':{},'trace':[]}
        self.assertIsNone(reconcile_proof_senses(out,out['semantic_analysis'],ctx,{},local_definition))
        self.assertEqual(ctx['trace'][-1]['status'],'withheld')
    def test_proof_sense_reconciliation_transfers_to_other_effect(self):
        q,t,_=causal_case(CAUSAL[2])
        t.defs['clean'].append(('verb','To clean dusty panels.'))
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'inferred',out)
        sense=next(x for x in out['semantic_analysis']['contextual_senses'] if x['concept']=='clean')
        self.assertEqual(sense['selected'],'To remove dust from a surface.')
        self.assertEqual(sense['status'],'proof_bound')
    def test_adjective_effect_is_explicitly_marked_derived(self):
        q,t=live_sense_replay()
        t.defs['dry']=[('adjective','Free from moisture.'),('verb','For an actor to forget his or her lines while performing.')]
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'inferred',out)
        sense=next(x for x in out['semantic_analysis']['contextual_senses'] if x['concept']=='dry')
        self.assertEqual(sense['selected'],'Free from moisture.')
        self.assertEqual(sense['role'],'verb')
        self.assertEqual(sense['definition_part_of_speech'],'adjective')
        self.assertEqual(sense['status'],'proof_bound_derived')
    def test_frozen_corpus(self):
        results=run()
        self.assertEqual(len(results),36)
        for r in results:
            with self.subTest(case=r['case']):
                self.assertEqual(r['outcome'],'answer' if r['answerable'] else 'abstention',r)
                self.assertLessEqual(len(r['calls']),8)
                if r['answerable']:self.assertTrue(r['proof']['premises'])
    def test_compose_from_cache_without_transmitting(self):
        import tempfile
        from pathlib import Path
        q,t,_=causal_case(CAUSAL[6])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'semantic.sqlite3'
            first=Universal(Reasoner(web=True,cache=path,fetch=t.fetch)).standalone(q)
            self.assertEqual(first['status'],'inferred')
            def refuse(*args):self.fail('offline request')
            second=Universal(Reasoner(web=False,cache=path,fetch=refuse)).standalone(q)
            self.assertEqual(second['status'],'inferred',second)
            self.assertEqual(first['proof'],second['proof'])
    def test_missing_material_argument_triggers_relationship_lookup(self):
        q,t,_=causal_case(CAUSAL[6],property_def='Having the ability to absorb.')
        t.defs['absorb']=[('verb','To take in or take up.')]
        t.passages[('sorbic','liquid')]=['Sorbic materials can absorb liquid.']
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'inferred',out)
        self.assertIn(('relation','sorbic','liquid'),t.calls)
        self.assertTrue(any(p['relation']=='property-material' for p in out['proof']['premises']))
        t.passages.pop(('sorbic','liquid'))
        out2=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertNotEqual(out2['status'],'inferred')
    def test_proof_binding_tamper_is_rejected(self):
        from julius.compositional import validate_proof,Premise
        q,t,_=causal_case(CAUSAL[6])
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        pr=out['proof'];ps=[Premise(**p) for p in pr['premises']]
        self.assertTrue(validate_proof(pr['rule'],pr['bindings'],ps))
        self.assertFalse(validate_proof(pr['rule'],dict(pr['bindings'],material='heat'),ps))
        self.assertFalse(validate_proof(pr['rule'],pr['bindings'],ps[:-1]))
        self.assertFalse(validate_proof(pr['rule'],pr['bindings'],[Premise(p.relation,p.subject,p.object,p.quote,'https://fixture.invalid #sha256=None') for p in ps]))
    def test_competing_senses_and_root_lookup(self):
        row=RANK[10];q,t,v=ranking_case(row)
        t.defs['closest']=[('verb','To remove a gap.'),('adjective','Closed, shut.')]
        t.defs['close']=[('adjective','At a short distance; near.'),('verb','To make a door shut.')]
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'inferred')
        self.assertIn(('definition','close',''),t.calls)
        sense=next(x for x in out['semantic_analysis']['contextual_senses'] if x['concept']=='closest')
        self.assertIn('distance',sense['selected'])
        self.assertNotIn('shut',sense['selected'])
    def test_affirmative_and_negative_source_claim(self):
        q,t,_=ranking_case(RANK[10],extra=['Eran is not the closest beacon to the dock.'])
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertEqual(out['status'],'disputed')
        self.assertTrue(any('not the closest' in e for e in out['evidence']))
    def test_conflicting_property_claim(self):
        q,t,_=causal_case(CAUSAL[0])
        next(iter(t.passages.values())).append('A blotter is not sorbic.')
        out=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(q)
        self.assertNotEqual(out['status'],'inferred')
    def test_private_context(self):
        def reject(*args):self.fail('private inquiry transmitted')
        r=Universal(Reasoner(web=True,fetch=reject)).standalone('Why does my towel dry wet hands?')
        self.assertNotEqual(r['status'],'inferred')

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
