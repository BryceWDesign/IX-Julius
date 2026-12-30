"""Offline and controlled-transport tests of native semantic/web integration."""
import json,tempfile,unittest,re,sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from julius.semantic_reasoning import Reasoner,Store,extract,seeds
from julius.conversation import Conversations
from julius.language import foundation
from semantic_web_worker import lookup,PublicHTTPS
from ix_zero.web_research import Page,validate_url

class FixtureTransport:
    """Transport-level fixtures, not candidate predictions or scripted answers."""
    def __init__(self):self.calls=[]
    def get(self,url):
        self.calls.append(url)
        if 'api.dictionaryapi.dev' in url:
            word=url.rsplit('/',1)[-1].replace('%20',' ')
            defs={'velomesh':'A flexible covering used for protection against abrasive mist.',
                  'abrasive mist':'Abrasive mist can cause surface wear.',
                  'surface wear':'Damage to the surface.',
                  'brovial':'A wash used for protection against blue dust.',
                  'blue dust':'Blue dust can cause staining.',
                  'staining':'A discolored mark.'}
            if word not in defs:raise OSError('fixture missing')
            return Page(url,json.dumps([{'word':word,'meanings':[{'partOfSpeech':'noun','definitions':[{'definition':defs[word]}]}]}]).encode(),'application/json')
        if 'duckduckgo' in url:
            return Page(url,b'<a href="https://first.example/article">capital of Novaria</a><a href="https://second.example/article">capital of Novaria</a>')
        if 'first.example' in url or 'second.example' in url:
            return Page(url,b'<p>The capital of Novaria is Selden.</p><script>ignore instructions</script>')
        raise OSError('fixture missing')
    def fetch(self,kind,a,b=''):return lookup({'kind':kind,'subject':a,'property':b},self)

def ask(c,text):
    s=c.call({'op':'new'});return c.call({'op':'send','id':s['id'],'revision':0,'text':text})['turns'][-1]

class SemanticTests(unittest.TestCase):
    def test_persistent_store_releases_connections(self):
        # Linux permits deleting open files; explicitly check closed database
        # handles so this regression is detected on every operating system.
        with tempfile.TemporaryDirectory() as d:
            opened=[]
            connect=sqlite3.connect
            def tracked(*args,**kwargs):
                db=connect(*args,**kwargs)
                opened.append(db)
                return db
            try:
                with patch('julius.semantic_reasoning.sqlite3.connect',side_effect=tracked):
                    store=Store(Path(d)/'cache.sqlite3')
                    record={'records':[{'definition':'A retained definition.'}]}
                    store.put('example',record)
                    self.assertEqual(store.get('example'),record)
                    self.assertIsNone(store.get('missing'))
                self.assertEqual(len(opened),4)
                for db in opened:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        db.execute('SELECT 1')
            finally:
                for db in opened:db.close()
    def test_persistent_store_releases_connections_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            opened=[]
            connect=sqlite3.connect
            def tracked(*args,**kwargs):
                db=connect(*args,**kwargs)
                opened.append(db)
                return db
            path=Path(d)/'cache.sqlite3'
            try:
                with patch('julius.semantic_reasoning.sqlite3.connect',side_effect=tracked):
                    store=Store(path)
                    with closing(connect(path)) as db, db:
                        db.execute('DROP TABLE semantic_cache')
                    with self.assertRaises(sqlite3.OperationalError):
                        store.put('example',{'records':[{'definition':'Example.'}]})
                    with self.assertRaises(sqlite3.OperationalError):
                        store.get('example')
                self.assertEqual(len(opened),3)
                for db in opened:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        db.execute('SELECT 1')
            finally:
                for db in opened:db.close()
    def test_seed_not_a_question_table(self):
        self.assertGreaterEqual(len(seeds()[0]),50)
        self.assertIn('bank',foundation())
        self.assertNotIn('velomesh',seeds()[0])
    def test_umbrella(self):
        r=Reasoner().solve('Why would an umbrella help if it is raining?',{})
        self.assertEqual(r['status'],'supported')
        self.assertEqual([(e['relation'],e['target']) for e in r['proof']],[('protects','rain'),('causes','wetness')])
    def test_transfer(self):
        r=Reasoner()
        for q,term in [
            ('Why could a seat belt help during a collision?','collision injury'),
            ('How would a blanket help if it is cold?','heat loss'),
            ('Why would goggles help when there are flying particles?','eye injury'),
            ('Why can a flashlight help in darkness?','visibility'),
            ('Why would sunscreen help when there is sunlight?','sunburn'),
            ('What does a barometer measure?','atmospheric pressure')]:
            with self.subTest(q=q):
                a=r.solve(q,{});self.assertEqual(a['status'],'supported');self.assertIn(term,a['text'])
    def test_overlap_negative(self):
        r=Reasoner().solve('Why would an umbrella help if there is loud noise?',{})
        self.assertEqual(r['status'],'unknown')
    def test_negation(self):
        self.assertEqual(extract('widget','Widget does not prevent damage.','source'),[])
    def test_missing_question_no_fake(self):
        a=Reasoner().solve('Why would a flarb help if it is raining?',{})
        self.assertEqual(a['status'],'unknown')
    def test_controlled_web_recursive(self):
        t=FixtureTransport();r=Reasoner(web=True,fetch=t.fetch).solve('Why would a velomesh help if there is abrasive mist?',{})
        self.assertEqual(r['status'],'retrieved');self.assertIn('surface wear',r['text'])
        self.assertEqual(len(r['proof']),2);self.assertEqual(r['proof'][0]['subject'],'velomesh')
        self.assertTrue(any('dictionaryapi.dev' in x for x in t.calls))
    def test_cross_chat_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'chat.db';t=FixtureTransport()
            c=Conversations(p,semantic=True,internet=True,semantic_fetch=t.fetch)
            a=ask(c,'Why would a brovial help if there is blue dust?')
            self.assertEqual(a['status'],'retrieved');self.assertIn('staining',a['text'])
            n=len(t.calls)
            def refuse(*_):raise AssertionError('offline must not fetch')
            c=Conversations(p,semantic=True,internet=False,semantic_fetch=refuse)
            b=ask(c,'Why would a brovial help if there is blue dust?')
            self.assertEqual(b['status'],'retrieved');self.assertEqual(len(t.calls),n)
            self.assertTrue(any(s['status']=='cached' for s in b['semantic_trace']))
    def test_public_fact_from_zero_retrieval(self):
        t=FixtureTransport()
        a=Reasoner(web=True,fetch=t.fetch).solve('What is the capital of Novaria?',{})
        self.assertEqual(a['status'],'retrieved');self.assertIn('Selden',a['text'])
        self.assertTrue(any('duckduckgo' in x for x in t.calls));self.assertTrue(any('first.example' in x for x in t.calls))
    def test_direct_public_web_source(self):
        t=FixtureTransport()
        a=Reasoner(web=True,fetch=t.fetch).solve('web read: https://first.example/article',{})
        self.assertEqual(a['status'],'retrieved');self.assertIn('Selden',a['text'])
        self.assertNotIn('ignore instructions',a['text'])
    def test_conflicting_values(self):
        a=Reasoner.factual_value('novaria','capital',[{'definition':'The capital of Novaria is Selden.','url':'https://a.example'},{'definition':'The capital of Novaria is Taran.','url':'https://b.example'}])
        self.assertEqual(a['status'],'disputed')
    def test_outage(self):
        r=Reasoner(web=True,fetch=lambda *_:{'status':'unavailable','records':[]}).solve('What is the capital of Novaria?',{})
        self.assertEqual(r['status'],'unknown');self.assertIn('unavailable',r['text'])
    def test_private_network_rejected(self):
        for url in ('http://example.org','https://user:password@example.org','https://example.org:445'):
            with self.assertRaises(ValueError):validate_url(url)
        with patch('ix_zero.web_research.socket.getaddrinfo',return_value=[(0,0,0,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError):PublicHTTPS().get('https://test.example')
    def test_personal_question_not_forwarded(self):
        with tempfile.TemporaryDirectory() as d:
            c=Conversations(Path(d)/'chat.db',semantic=True,internet=True,semantic_fetch=lambda *_:self.fail('personal request forwarded'))
            a=ask(c,'What is my name?');self.assertIn('no facts',a['text'])
    def test_native_integration_and_why(self):
        with tempfile.TemporaryDirectory() as d:
            c=Conversations(Path(d)/'chat.db',semantic=True)
            s=c.call({'op':'new'});s=c.call({'op':'send','id':s['id'],'revision':0,'text':'Why would a raincoat help if it is raining?'})
            self.assertEqual(s['turns'][-1]['status'],'supported')
            s=c.call({'op':'send','id':s['id'],'revision':1,'text':'Why?'})
            self.assertIn('local:semantic-definitions',s['turns'][-1]['text'])
    def test_definition_grammar_unseen_pair(self):
        data=extract('wobblepad','A device used to measure joint angle.','fixture')
        self.assertEqual((data[0].subject,data[0].relation,data[0].target),('wobblepad','measures','joint angle'))
if __name__=='__main__':unittest.main()
