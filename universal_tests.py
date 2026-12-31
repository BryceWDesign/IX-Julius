"""Universal entry-point checks; actual native chat, CLI, mission, and retrieval."""
import json, tempfile, unittest
from pathlib import Path
from julius.conversation import Conversations
from julius.semantic_reasoning import Reasoner
from julius.universal_semantics import Universal,analyze
from semantic_tests import FixtureTransport,EncyclopediaFixture
from julius.unified_store import UnifiedStore,read_state
from run_unified import host
import subprocess,sys
ROOT=Path(__file__).resolve().parent

def send(c,s,q):
    return c.call({'op':'send','id':s['id'],'revision':len(s['turns']),'text':q})

class UniversalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.c=Conversations(self.p/'chat.db')
    def tearDown(self):self.tmp.cleanup()
    def ask(self,q):
        return send(self.c,self.c.call({'op':'new'}),q)['turns'][-1]
    def check(self,q,rule,expected):
        a=self.ask(q);self.assertEqual(a['status'],'supported',a)
        self.assertEqual(a['proof']['rule'],rule,a)
        self.assertIn(expected,a['text'].casefold());self.assertEqual(a['semantic_analysis']['pipeline'],'universal-semantic-first-v1')
    def test_thermal_direction_reversal(self):
        self.check('A warm brass coin touches a cool ceramic plate. Does the coin gain or lose heat?','passive-temperature-gradient','loses heat')
        self.check('A cool ceramic plate touches a warm brass coin. Does the plate gain or lose heat?','passive-temperature-gradient','gains heat')
    def test_impact_selects_surface_not_fragile_object(self):
        self.check('A porcelain figurine lands on a mattress instead of a tile floor. Which landing is less likely to break it?','compliance-impact-comparison','mattress')
        self.check('A ceramic vase falls onto concrete or foam. Which is more likely to cause damage?','compliance-impact-comparison','concrete')
    def test_mass_reversal_and_unknown(self):
        self.check('There are identical buckets, one empty and one filled with sand. Which weighs more?','mass-addition-comparison','full bucket')
        self.check('Two identical jars, one full of juice and the other empty. Which is lighter?','mass-addition-comparison','empty jar')
        a=self.ask('Two different bottles, one full of water, one empty. Which is heavier?')
        self.assertFalse(isinstance(a.get('proof'),dict) and a['proof'].get('rule')=='mass-addition-comparison')
    def test_boundary_qualification(self):
        self.check('A sealed pouch with dry salt is dropped into water. Does salt necessarily become wet?','conditional-boundary','not necessarily')
        self.check('A waterproof sealed case is submerged in water. Will its contents get wet?','conditional-boundary','no')
        a=self.ask('An open pouch is dropped into water. Does its content necessarily remain dry?')
        self.assertFalse(isinstance(a.get('proof'),dict) and a['proof'].get('rule')=='conditional-boundary')
    def test_dependency_transfer(self):
        self.check('When the radio stops playing after its battery is removed, what is the likely explanation?','resource-dependency-interruption','electrical energy')
        a=self.ask('An electric motor is still connected to mains when its battery is removed. Why does it stop?')
        self.assertFalse(isinstance(a.get('proof'),dict) and a['proof'].get('rule')=='resource-dependency-interruption')
    def test_hypothetical_dependency_and_other_supply(self):
        a=self.ask('A battery-powered clock is connected to external power. Must the clock stop when its battery is removed?')
        self.assertNotEqual((a.get('proof') or {}).get('rule'),'resource-dependency-interruption')
        self.assertNotIn('likely explanation',a['text'])
        a=self.ask('Must a radio necessarily stop when its battery is removed?')
        self.assertIn('not necessarily',a['text'].casefold())
    def test_containment_polarity(self):
        self.check('An intact waterproof jar is placed underwater. Will the contents remain dry?','conditional-boundary','yes')
        self.check('A closed jar is submerged in water. Must its contents stay dry?','conditional-boundary','not necessarily')
    def test_impact_polarity(self):
        self.check('A vase drops onto foam or concrete. Which landing is less likely to survive?','compliance-impact-comparison','concrete')
    def test_comparison_harm_and_protective_polarity(self):
        self.check('A delicate cup falls on concrete or a pillow. Which landing causes greater damage?','compliance-impact-comparison','concrete')
        self.check('A porcelain cup falls onto foam or tile. Which landing presents lower injury risk?','compliance-impact-comparison','foam')
        self.check('A vase falls on a hard floor or a mattress. Which is more likely to remain intact?','compliance-impact-comparison','mattress')
        a=self.ask('A glass drops onto concrete or a pillow. Which landing will definitely break it?')
        self.assertNotEqual((a.get('proof') or {}).get('rule'),'compliance-impact-comparison')
    def test_unsupported_question_reports_unknown(self):
        a=self.ask('Why do distant planets have rings?')
        self.assertEqual(a['status'],'unknown')
        self.assertNotIn('Nova',a['text'])
    def test_not_just_keywords(self):
        a=self.ask('A hot plate sits beside a cold cup without contact. Does the cup gain heat by contact?')
        self.assertFalse(isinstance(a.get('proof'),dict) and a['proof'].get('rule')=='passive-temperature-gradient')
        a=self.ask('What is the definition of the word cold?')
        # Multiple lexical senses are preserved in the analysis.
        definitions=[d for d in a['semantic_analysis']['definitions'] if d['concept']=='cold']
        self.assertTrue(definitions);self.assertGreater(len(definitions[0]['alternatives']),1)
    def test_native_memory_and_calculation(self):
        s=self.c.call({'op':'new'});s=send(self.c,s,'My name is Arlo.');s=send(self.c,s,'What is my name?')
        self.assertIn('arlo',s['turns'][-1]['text'].casefold())
        a=self.ask('What is 17 plus 8?');self.assertIn('25',a['text'])
        self.assertEqual(a['semantic_analysis']['intent'],'question')
    def test_condition_from_prior_turn(self):
        s=self.c.call({'op':'new'});s=send(self.c,s,'A cold coin is placed in hot water.')
        s=send(self.c,s,'Will the coin gain or lose heat?')
        a=s['turns'][-1];self.assertIn('gains heat',a['text']);self.assertTrue(a['semantic_analysis']['context_reused'])
    def test_multiple_questions(self):
        a=self.ask('What does a clock measure? What does an electric motor require?')
        self.assertEqual(len(a['parts']),2);self.assertIn('time',a['parts'][0]['text']);self.assertIn('electrical energy',a['parts'][1]['text'])
    def test_paraphrase_semantic_relation(self):
        a=self.ask('Why is a helmet useful for falling objects?');self.assertIn('head injury',a['text'])
        self.assertEqual(a['status'],'supported')
    def test_unknown_definition_recursive_public_fixture(self):
        t=FixtureTransport()
        c=Conversations(self.p/'live.db',internet=True,semantic_fetch=t.fetch)
        s=send(c,c.call({'op':'new'}),'Why is a velomesh useful against abrasive mist?');a=s['turns'][-1]
        self.assertEqual(a['status'],'retrieved',a)
        self.assertIn('surface wear',a['text'])
        self.assertTrue(any('dictionaryapi.dev' in q for q in t.calls))
    def test_general_knowledge_public_fixture(self):
        t=FixtureTransport();c=Conversations(self.p/'live.db',internet=True,semantic_fetch=t.fetch)
        a=send(c,c.call({'op':'new'}),'What is the capital of Novaria?')['turns'][-1]
        self.assertEqual(a['status'],'retrieved',a);self.assertIn('Selden',a['text'])
    def test_live_provider_regression_planet_and_towel(self):
        # Run both normal CLI coordinator and chat dispatch with controlled
        # transport. No production dictionary entries or answer tables added.
        for use_chat in (False,True):
            for question,terms,relation,expected in (
                ('Which planet is closest to the Sun?',['planet','closest','sun'],('planet','closest to the sun'),'Mercury is the closest planet'),
                ('Why does a towel dry wet hands?',['towel','dry','hands'],('towel','dry wet hands'),'absorb liquid')):
                with self.subTest(chat=use_chat,question=question):
                    t=EncyclopediaFixture()
                    if use_chat:
                        c=Conversations(self.p/('chat-'+terms[0]+'.db'),internet=True,semantic_fetch=t.fetch)
                        a=send(c,c.call({'op':'new'}),question)['turns'][-1]
                    else:a=Universal(Reasoner(web=True,fetch=t.fetch)).standalone(question)
                    self.assertEqual(a['status'],'inferred',a)
                    self.assertIn(expected,a['text'])
                    self.assertTrue(a['proof']['premises'])
                    self.assertEqual(t.requests[:len(terms)],[('definition',term,'') for term in terms])
                    self.assertEqual(t.requests[len(terms)],('relation',*relation))
                    if terms[0]=='towel':
                        self.assertIn(('definition','absorbent',''),t.requests)
                        self.assertIn(('definition','absorb',''),t.requests)
                    self.assertEqual(a['semantic_analysis']['initial_unresolved_concepts'],terms)
                    self.assertTrue(a['semantic_analysis']['contextual_senses'])
                    self.assertEqual(a['semantic_analysis']['definition_lookup_attempts'],terms)
                    self.assertTrue(any(t.extract_hash in s for s in a['evidence']))
                    self.assertTrue(any(x.get('kind')=='relation' and x.get('provider_trace') for x in a['semantic_trace']))
                    self.assertFalse(any('duckduckgo' in x for x in t.calls))
    def test_bounded_research_and_unavailable(self):
        t=EncyclopediaFixture(fail=True)
        a=Universal(Reasoner(web=True,fetch=t.fetch)).standalone('Which planet is closest to the Sun?')
        self.assertEqual(a['status'],'unknown')
        self.assertFalse(a['evidence'])
        self.assertTrue(any(x.get('kind')=='relation' and x.get('provider_trace') for x in a['semantic_trace']))
        calls=[]
        def unavailable(kind,a,b):
            calls.append((kind,a,b));return {'status':'unavailable','records':[]}
        a=Universal(Reasoner(web=True,fetch=unavailable)).standalone('Why does flarnix glorbex jantix kelvox lornax mavrix nordix praxel quarnix rixal solvex trunax?')
        self.assertLessEqual(len(calls),8)
        self.assertEqual(len([x for x in calls if x[0]=='definition']),6)
        self.assertTrue(any(x[0]=='relation' for x in calls))
        self.assertTrue(a['semantic_analysis']['definition_lookup_deferred'])
        self.assertEqual(a['status'],'unknown')
    def test_private_not_transmitted(self):
        c=Conversations(self.p/'live.db',internet=True,semantic_fetch=lambda *_:self.fail('private query transmitted'))
        a=send(c,c.call({'op':'new'}),'What is my password?')['turns'][-1];self.assertNotEqual(a.get('status'),'retrieved')
    def test_cli_shared_coordinator(self):
        r=json.loads(subprocess.check_output([sys.executable,'-B','run_semantic.py','A warm coin touches a cold plate. Which gains heat?','--offline','--cache',str(self.p/'cli.db')],cwd=ROOT))
        self.assertIn('plate gains heat',r['text']);self.assertEqual(r['semantic_analysis']['pipeline'],'universal-semantic-first-v1')
    def test_unified_mission_receipt(self):
        db=self.p/'unified.db'
        cmd=[sys.executable,'-B','run_unified.py']
        subprocess.run(cmd+['init',str(db),'--research-limit','0'],cwd=ROOT,check=True,capture_output=True)
        task=self.p/'mission.json';task.write_text(json.dumps([{'id':'thermo','kind':'semantic','question':'A warm coin touches a cold plate. Which gains heat?'}]))
        subprocess.run(cmd+['submit',str(db),str(task)],cwd=ROOT,check=True,capture_output=True)
        subprocess.run(cmd+['run',str(db),'--steps','40','--until-missions'],cwd=ROOT,check=True,capture_output=True)
        s=read_state(db);m=s['missions']['thermo']
        self.assertEqual(m['status'],'complete');self.assertIn('plate gains heat',m['result']['text']);self.assertTrue(m['receipt'])
        c=Conversations(self.p/'unified-chat.db',unified=db)
        a=send(c,c.call({'op':'new'}),'A warm coin touches a cold plate. Which gains heat?')['turns'][-1]
        self.assertEqual(a['status'],'supported');self.assertIn('unified_snapshot',a)
