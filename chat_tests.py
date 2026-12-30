import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from julius.conversation import Conversations, initial, respond
from julius.core import ContractError
from run_chat import server


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.s = initial()

    def ask(self, msg):
        return respond(self.s,msg)['text']

    def test_chain_explanation(self):
        for msg in ['Nova is a robot.', 'Every robot is a machine.', 'Every machine is physical.']:
            self.ask(msg)
        self.assertIn('Nova is physical',self.ask('Is it physical?'))
        proof = self.ask('Why?')
        self.assertIn('every robot',proof)
        self.assertIn('every machine',proof)

    def test_contradiction_and_correction(self):
        self.ask('Nova is a robot')
        self.ask('Every robot is a machine')
        self.ask('Nova is not a robot')
        self.assertIn('Conflicting',self.ask('Is Nova a robot?'))
        self.assertIn('disputed',self.ask('Is it a machine?'))
        self.assertIn('not a robot',self.ask('why'))
        self.ask('Correct Nova is a robot')
        self.assertEqual(self.ask('Is it a machine?'),'Nova is a machine.')

    def test_rule_cycle(self):
        self.ask('Every a1 is b1')
        self.ask('Every b1 is a1')
        self.assertIn('don’t know',self.ask('Is Kai b1?'))
        self.ask('Kai is a1')
        self.assertEqual(self.ask('Is Kai b1?'),'Kai is b1.')

    def test_negative_rule(self):
        self.ask('Every robot is not alive')
        self.ask('Nova is a robot')
        self.assertEqual(self.ask('Is it alive?'),'Nova is not alive.')

    def test_hypothetical(self):
        self.ask('Nova is a robot')
        self.ask('Every robot is a machine')
        self.assertNotIn('machine',self.ask('What if it is not a robot?'))
        self.assertEqual(self.ask('Is it a machine?'),'Nova is a machine.')
        self.ask('Forget rule robot')
        self.assertIn('don’t know',self.ask('Is Nova a machine?'))

    def test_identity(self):
        self.ask('My name is Bryce')
        self.assertEqual(self.ask('What is my name?'),'Your name is Bryce.')
        self.ask('My name is Sam')
        self.assertEqual(self.ask('Who am I?'),'Your name is Bryce.')
        self.ask('Correct my name is Sam')
        self.assertEqual(self.ask('Who am I?'),'Your name is Sam.')

    def test_unsupported(self):
        for msg in ['Write a novel','Who is Rook?','It is cold?', 'Maybe this?', 'yes']:
            self.ask(msg)
        self.assertFalse(self.s['facts'])

    def test_ambiguous_teaching(self):
        for text in ('Maybe Nova is broken', 'I think Nova is blue', 'Every robot is red or blue',
                     'Nova and Kai are here', 'Correct 100111 = 1?', 'Remember Nova is red?'):
            self.ask(text)
        for category in ('rows','facts','rules'):
            self.assertFalse(self.s[category])

    def test_category_queries_are_read_only(self):
        self.ask('Red fox is a mammal')
        self.ask('Every mammal is an animal')
        for text in ('Do you know if the red fox is an animal?',
                     'Does it qualify as an animal?', 'Could you categorize it as an animal?'):
            self.assertEqual(self.ask(text),'Red fox is an animal.')
        self.assertIn('don’t know',self.ask('Is it true that the red fox is a machine?'))
        self.assertEqual(self.s['facts'],[['red fox','mammal',True]])

    def test_investigation(self):
        self.assertIn('alarm',self.ask('Investigate the pump'))
        self.assertIn('possibilities',self.ask('Why?'))
        self.assertIn('panel',self.ask('yes'))
        self.assertIn('clear the jam',self.ask('repair'))

    def test_learning(self):
        self.ask('Ask me a question')
        x = self.s['pending']
        self.ask('1')
        self.assertIn('= 1',self.ask('Predict '+x))
        self.ask('Teach '+x+' = 0')
        self.assertIn('= 1',self.ask('Predict '+x))
        self.ask('Correct '+x+' = 0')
        self.assertIn('= 0',self.ask('Predict '+x))

    def test_analogy_and_repair(self):
        self.assertIn('10 gaps',self.ask('run an analogy'))
        self.assertIn('14 correct',self.ask('test a reversal'))

    def test_planning(self):
        for step in ['I want delivered','I have document',
                     'I can email if I have document to get delivered in 4 minutes; available']:
            self.ask('Plan: '+step)
        self.assertIn('4 minutes',self.ask('Plan: solve my draft'))


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'data'/'chat.sqlite3'
        self.db = Conversations(self.path)
        self.a = self.db.call(dict(op='new'))['id']

    def send(self, key, rev, msg):
        return Conversations(self.path).call(dict(op='send',id=key,revision=rev,text=msg))

    def test_persistence_and_isolation(self):
        self.send(self.a,0,'Rook is blue')
        b = self.db.call(dict(op='new'))['id']
        self.assertIn('don’t know',self.send(b,0,'Is Rook blue?')['turns'][-1]['text'])
        self.assertEqual(self.send(self.a,1,'Is it blue?')['turns'][-1]['text'],'Rook is blue.')

    def test_stale(self):
        self.send(self.a,0,'Nova is a robot')
        with self.assertRaises(ContractError):
            self.send(self.a,0,'Forget Nova')
        self.assertEqual(self.send(self.a,1,'Is Nova a robot?')['turns'][-1]['text'],'Nova is a robot.')

    def test_delete(self):
        self.db.call(dict(op='delete',id=self.a,revision=0))
        self.assertEqual(self.db.call(dict(op='list')),[])
        with self.assertRaises(ContractError):
            self.db.call(dict(op='get',id=self.a))

    def test_validation(self):
        for msg in ['',None,'x'*601,'  ']:
            with self.assertRaises(ContractError):
                self.send(self.a,0,msg)
        self.assertEqual(self.db.call(dict(op='get',id=self.a))['turns'],[])

    def test_http(self):
        with server(self.path) as srv:
            thread = threading.Thread(target=srv.serve_forever,daemon=True)
            thread.start()
            try:
                def request(method,path,headers=None,payload=None):
                    conn = http.client.HTTPConnection(srv.authority,timeout=10)
                    conn.request(method,path,payload,headers or {})
                    response = conn.getresponse()
                    body = response.read()
                    conn.close()
                    return response.status,body
                for path in ('/','/app.js','/style.css','/mark.svg'):
                    self.assertEqual(request('GET',path)[0],200)
                self.assertEqual(request('GET','/../LICENSE')[0],404)
                self.assertEqual(request('GET','/',{'Host':'other'})[0],403)
                headers={'Content-Type':'application/json','Origin':'http://'+srv.authority,
                         'X-Julius':srv.token}
                body = json.dumps(dict(op='send',id=self.a,revision=0,text='Hello'))
                for key in ('Origin','X-Julius','Content-Type'):
                    self.assertEqual(request('POST','/api',{**headers,key:'wrong'},body)[0],403)
                self.assertEqual(request('POST','/api',headers,'{}')[0],400)
                status,data = request('POST','/api',headers,body)
                self.assertEqual(status,200)
                self.assertEqual(json.loads(data)['turns'][0]['kind'],'Julius')
            finally:
                srv.shutdown()
                thread.join()
