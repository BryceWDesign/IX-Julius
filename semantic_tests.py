"""Offline and controlled-transport tests of native semantic/web integration."""
import json,tempfile,unittest,re,sqlite3
from contextlib import closing
from hashlib import sha256
from urllib.parse import parse_qs,urlsplit,unquote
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

class EncyclopediaFixture:
    """Controlled HTTP responses; not a recording of a live MediaWiki request."""
    def __init__(self,*,fail=False,empty=False):
        self.calls=[];self.requests=[];self.fail=fail;self.empty=empty;self.extract_hash=None
    def get(self,url):
        self.calls.append(url)
        u=urlsplit(url);params=parse_qs(u.query)
        if self.fail:raise OSError('HTTP 202' if 'duckduckgo' in u.netloc else 'HTTP 503')
        if u.netloc=='api.dictionaryapi.dev':
            word=unquote(u.path.rsplit('/',1)[-1])
            defs={'planet':'A celestial body orbiting a star.',
                  'closest':'At the smallest distance.',
                  'sun':'The star at the center of the Solar System.',
                  'towel':'A cloth used for wiping, especially one used for drying anything wet, as a person after a bath.',
                  'dry':'To remove liquid from a surface.',
                  'hands':'The parts of the body at the ends of the arms.',
                  'absorbent':'Having the ability to absorb liquid.',
                  'absorb':'To take in liquid.',
                  'close':'At a short distance; near.'}
            if word not in defs:raise OSError('HTTP 404')
            data=[{'meanings':[{'partOfSpeech':'noun' if word in ('planet','sun','towel','hands') else 'adjective' if word in ('absorbent','close','closest') else 'verb','definitions':[{'definition':defs[word]}]}]}]
            if word=='towel':data[0]['meanings'].append({'partOfSpeech':'verb','definitions':[{'definition':'To dry by using a towel.'}]})
        elif u.netloc=='en.wikipedia.org' and params.get('list')==['search']:
            query=params['srsearch'][0]
            if query=='planet closest to the sun':pid,title=19694,'Mercury (planet)'
            elif query=='towel dry wet hands':pid,title=101,'Towel'
            else:pid,title=102,'Test article'
            data={'query':{'search':[{'ns':0,'title':title,'pageid':pid,
                                      'snippet':'This deliberately misleading snippet must never be returned.'},
                                     {'ns':1,'title':'Talk:Other','pageid':999}]}}
        elif u.netloc=='en.wikipedia.org' and params.get('prop')==['extracts']:
            pid=int(params['pageids'][0]);assert pid!=999
            title,extract={19694:('Mercury (planet)','Mercury is the first planet from the Sun and the smallest in the Solar System. Being the most interior orbiting planet, it always appears close to the Sun in the sky.'),
                           101:('Towel','A towel is a piece of absorbent cloth used for drying or wiping a surface. Towels draw moisture through direct contact.'),
                           102:('Test article','An unrelated article.') }[pid]
            data={'query':{'pages':[{'pageid':pid,'title':title,'extract':'' if self.empty else extract}]}}
        else:raise OSError('HTTP 202')
        body=json.dumps(data).encode()
        if params.get('prop')==['extracts']:self.extract_hash=sha256(body).hexdigest()
        return Page(url,body,'application/json')
    def fetch(self,kind,a,b=''):
        self.requests.append((kind,a,b))
        return lookup({'kind':kind,'subject':a,'property':b},self)


def ask(c,text):
    s=c.call({'op':'new'});return c.call({'op':'send','id':s['id'],'revision':0,'text':text})['turns'][-1]

class SemanticTests(unittest.TestCase):
    def test_dictionary_pos_budget_balanced(self):
        class ManyDefinitions:
            def get(self,url):
                data=[{'meanings':[{'partOfSpeech':'noun','definitions':[{'definition':f'Noun sense {i}.'} for i in range(20)]},
                                   {'partOfSpeech':'verb','definitions':[{'definition':f'Verb sense {i}.'} for i in range(20)]},
                                   {'partOfSpeech':'adjective','definitions':[{'definition':'At a short distance.'}]}]}]
                return Page(url,json.dumps(data).encode(),'application/json')
        r=lookup({'kind':'definition','subject':'close','property':''},ManyDefinitions())
        self.assertEqual(r['status'],'retrieved')
        self.assertIn('adjective',[x['part_of_speech'] for x in r['records']])
        self.assertGreater(len(r['records']),12)
        self.assertLessEqual(len(r['records']),32)
    def test_mediawiki_search_discovery_then_article_evidence(self):
        t=EncyclopediaFixture();r=t.fetch('relation','planet','closest to the sun')
        self.assertEqual(r['status'],'retrieved')
        self.assertEqual(len(t.calls),2)
        self.assertEqual(r['records'][0]['title'],'Mercury (planet)')
        self.assertEqual(r['records'][0]['url'],'https://en.wikipedia.org/?curid=19694')
        self.assertEqual(r['records'][0]['sha256'],t.extract_hash)
        self.assertIn('Mercury is the first planet',r['records'][0]['definition'])
        self.assertNotIn('misleading snippet',json.dumps(r))
        self.assertEqual([x['action'] for x in r['trace']],['search','extracts'])
    def test_mediawiki_hit_without_article_is_not_evidence(self):
        t=EncyclopediaFixture(empty=True)
        r=t.fetch('relation','planet','closest to the sun')
        self.assertEqual(r['status'],'insufficient_evidence')
        self.assertFalse(r['records'])
        self.assertTrue(any('duckduckgo' in q for q in t.calls))
    def test_mediawiki_unrelated_article_not_relation(self):
        t=EncyclopediaFixture();r=t.fetch('relation','flarnix','glorbex')
        self.assertFalse(r['records'])
    def test_old_search_excerpt_cache_not_a_definition(self):
        t=EncyclopediaFixture();r=Reasoner(web=True,fetch=t.fetch)
        r.store.put(json.dumps(['definition','towel','']),{'records':[{'kind':'search_excerpt','definition':'Unrelated passage.','url':'https://example.org'}]})
        x=r.solve('What is a towel?',{})
        self.assertEqual(x['status'],'retrieved')
        self.assertIn('cloth',x['text'])
        self.assertEqual(t.requests,[('definition','towel','')])
    def test_mediawiki_unrelated_title_not_definition(self):
        t=EncyclopediaFixture();r=t.fetch('definition','flarnix')
        self.assertFalse(r['records'])
        self.assertTrue(any('dictionaryapi' in q for q in t.calls))
    def test_both_provider_failures_visible(self):
        t=EncyclopediaFixture(fail=True);r=t.fetch('relation','planet','closest to the sun')
        self.assertEqual(r['status'],'unavailable')
        self.assertFalse(r['records'])
        self.assertTrue(any(x.get('provider')=='mediawiki' and '503' in x.get('error','') for x in r['trace']))
        self.assertTrue(any(x.get('provider')=='zero-public-search' and '202' in x.get('error','') for x in r['trace']))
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
