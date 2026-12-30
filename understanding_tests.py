"""Acceptance tests for bounded concept learning and real runtime integration."""
import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from julius.understanding import solve,reuse,clean_request
from julius.understanding_dialogue import respond
from julius.conversation import Conversations
from julius.unified_store import UnifiedStore,read_state
from run_unified import host,ROOT

class UnderstandingTests(unittest.TestCase):
    def test_numeric_composition_and_transfer(self):
        xs=[[1,3],[5,1],[-4,6],[3,3],[-5,-2],[7,-1],[2,8],[8,7]]
        f=lambda x:abs(x[0]-x[1])+5
        r=solve('numeric',[[x,f(x)] for x in xs],[[9,-4],[-7,2]])
        self.assertEqual([a['answer'] for a in r['predictions']],[18,14])
        other=reuse(r['model'],[[15,3],[-2,-10]])
        self.assertEqual([a['answer'] for a in other['predictions']],[17,13])
        self.assertLessEqual(r['search']['attempts'],r['search']['budget'])
    def test_modular(self):
        xs=[[a,b] for a,b in zip(range(-9,7),[2,3,1,9,4,3,2,1,0,-8,5,-4,3,-5,9,-2])]
        f=lambda x:(2*x[0]-x[1]+1)%5
        r=solve('numeric',[[x,f(x)] for x in xs],[[12,3],[-10,0]])
        self.assertEqual([a['answer'] for a in r['predictions']],[2,1])
    def test_grid_object(self):
        a=[[0,2,2,0],[0,2,0,0],[3,0,0,0]]
        b=[[4,0,0,0],[0,0,7,7],[0,0,7,7]]
        x=[[9,0,0,0,0],[0,0,2,2,2],[0,0,2,0,0]]
        r=solve('grid',[[a,[[2,2],[2,0]]],[b,[[7,7],[7,7]]]], [x])
        self.assertEqual(r['predictions'][0]['answer'],[[2,2,2],[2,0,0]])
    def test_grid_shape_extension(self):
        x=[[1,0],[2,3]];y=[[1,1,0],[2,0,3]]
        f=lambda g:[r+r[::-1] for r in g]
        r=solve('grid',[[x,f(x)],[y,f(y)]],[[[4,2,1]]])
        self.assertEqual(r['predictions'][0]['answer'],[[4,2,1,1,2,4]])
    def test_relation_induction_renamed_entities(self):
        def graph(f,a,b):return dict(facts=f,query=[a,b])
        a=graph([['w','a','c'],['z','c','b']], 'a','b')
        b=graph([['w','a','c'],['z','e','b']], 'a','b')
        c=graph([['z','a','c'],['w','c','b']], 'a','b')
        t=graph([['w','m','n'],['z','n','o']], 'm','o')
        r=solve('relational',[[a,True],[b,False],[c,False]],[t])
        self.assertIs(r['predictions'][0]['answer'],True)
        self.assertIs(reuse(r['model'],[graph([['w','m','n'],['z','p','o']], 'm','o')])['predictions'][0]['answer'],False)
    def test_unknown_disagreement(self):
        # Equal-cost candidate paths both fit demonstrations; target separates them.
        a={'facts':[['r','a','b'],['s','a','b']],'query':['a','b']}
        b={'facts':[['r','a','c'],['s','a','c']],'query':['a','b']}
        x={'facts':[['r','p','q']],'query':['p','q']}
        r=solve('relational',[[a,True],[b,False]],[x])
        self.assertIsNone(r['predictions'][0]['answer']);self.assertEqual(r['query_candidates'],[0])
    def test_invalid_request_and_model(self):
        for a in ([['1']],[[1],[2]]):
            with self.assertRaises(ValueError):clean_request('numeric',[[[1],2]],a)
        with self.assertRaises(ValueError):clean_request('grid',[[[[0]],[[1]]]],[[[11]]])
        with self.assertRaises(ValueError):reuse({'engine':'other'},[[1]])
    def test_semantic_open_world_and_hypothesis(self):
        s={}
        r=respond(s,'If every xar is a lum and no lum is a pov, can a xar be a pov?')
        self.assertIs(r['answer'],False);self.assertNotIn('understanding',s)
        r=respond(s,'Understand: Is Sel a pov?');self.assertEqual(r['status'],'unknown')
        respond(s,'Understand: Sel is a xar. Every xar is a lum. No lum is a pov.')
        self.assertIs(respond(s,'Understand: Is Sel a pov?')['answer'],False)
        respond(s,'Understand: Sel is a pov.')
        self.assertEqual(respond(s,'Understand: Is Sel a pov?')['status'],'disputed')
    def test_semantic_direction_and_order(self):
        s={}
        self.assertEqual(respond(s,'M is east of N. N is south of K. Which direction is M from K?')['answer'],'southeast')
        self.assertIs(respond(s,'C happens before D. D happens before E. Does E happen before C?')['answer'],False)
        self.assertEqual(respond(s,'Understand: E before C. Does C happen before E?')['status'],'disputed')
        self.assertEqual(respond({},'Understand: A is east of B. C is west of A. Which direction is C from B?')['status'],'unknown')
    def test_parse_atomic(self):
        s={};r=respond(s,'Understand: Mark is a xen. unidentified clause')
        self.assertEqual(r['status'],'unknown');self.assertNotIn('understanding',s)
    def test_chat_persistent_and_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'chat.db';c=Conversations(p);a=c.call({'op':'new'});key=a['id']
            for msg in ['Understand: Sol is a vex. Every vex is a fon.','Understand: Is Sol a fon?']:
                a=c.call({'op':'send','id':key,'revision':len(a['turns']),'text':msg})
            self.assertIs(a['turns'][-1]['answer'],True)
            c=Conversations(p);a=c.call({'op':'get','id':key});self.assertIs(a['turns'][-1]['answer'],True)
            b=c.call({'op':'new'});b=c.call({'op':'send','id':b['id'],'revision':0,'text':'Understand: Is Sol a fon?'})
            self.assertEqual(b['turns'][-1]['status'],'unknown')
    def test_actual_mission_then_transfer(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'unified.db'
            h=host(SimpleNamespace(checkpoint=db,knowledge_manifest=ROOT/'knowledge_demo/manifest.json',
                          curriculum=ROOT/'example-expansion.json',world=ROOT/'example-asc.json'))
            with UnifiedStore(db) as store:
                store.initialize(h,research_limit=0);store.run(h,steps=100,seconds=120)
                request=dict(id='mirror',kind='understanding',domain='grid',train=[[[[1,0]],[[1,0,0,1]]],[[[2,3]],[[2,3,3,2]]]],targets=[[[4,5]]])
                store.submit([request]);store.run(h,steps=4,seconds=120,stop_on_missions=True)
                result=store.load()['missions']['mirror'];self.assertEqual(result['result']['predictions'][0]['answer'],[[4,5,5,4]])
                store.submit([dict(id='reuse',kind='understanding_transfer',source='mirror',targets=[[[6,7,8]]])])
                store.run(h,steps=4,seconds=120,stop_on_missions=True)
            state=read_state(db);r=state['missions']['reuse']
            self.assertEqual(r['result']['predictions'][0]['answer'],[[6,7,8,8,7,6]])
            self.assertEqual(r['source_anchor'],result['receipt'])

if __name__=='__main__':unittest.main()
