"""Regression checks for concept formation, feedback and interpretation."""
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from julius.concepts import Model, intervention
from julius.conversation import Conversations, initial, respond
from julius.core import ContractError
from julius.language import analyze


def simple():
    return [[dict(x=x, shade=y),x] for x,y in product(('on','off'),('a','b'))]


class Inference(unittest.TestCase):
    def test_repeated_support(self):
        rows = simple()
        self.assertFalse(Model([rows[0],rows[0],rows[-1],rows[-1]]).rules)
        m = Model(rows)
        self.assertEqual(m.predict(dict(x='on'))['answer'],'on')
        self.assertIsNone(m.predict(dict(shade='a'))['answer'])
        self.assertIsNone(m.predict(dict(x='unknown'))['answer'])
        self.assertEqual(m.predict(dict(x='on',shade='a'))['reason'],'observed')

    def test_unseen_composition(self):
        rows = [[dict(a=a,b=b,c=c),'hit' if a==b else 'miss']
                for a,b,c in product('xy','xy','ab')]
        m = Model(rows)
        self.assertEqual(m.report()['rules'],['a & b'])
        self.assertEqual(m.predict(dict(a='x',b='y',c='z'))['answer'],'miss')
        self.assertIsNone(m.predict(dict(a='x',b='z'))['answer'])

    def test_numeric_relation(self):
        m = Model([[dict(a=str(i),b=str(7-i)),'low' if i<4 else 'high'] for i in range(8)])
        self.assertEqual(m.predict(dict(a='32',b='8'))['answer'],'high')
        self.assertIsNone(m.predict(dict(a='2',b='2'))['answer'])
        self.assertIsNone(m.predict(dict(a='one',b='two'))['answer'])

    def test_probe_then_refit(self):
        rows = [[dict(x=x,y=x,z=z),x] for x,z in product('ab','uv')]
        m = Model(rows)
        q = m.probe()
        self.assertEqual(q['votes'],dict(a=1,b=1))
        self.assertIsNone(m.predict(q['fields'])['answer'])
        self.assertEqual(m.predict(dict(x='b',y='b'))['answer'],'b')
        x = q['fields']
        rows.append([x,x['x']])
        n = Model(rows)
        self.assertEqual(n.report()['rules'],['x'])
        self.assertEqual(n.predict(dict(x='a',y='b',z='other'))['answer'],'a')

    def test_probe_without_rule(self):
        m=Model([simple()[0],simple()[-1]])
        self.assertEqual(m.probe()['matched_neighbors'],2)

    def test_contradiction(self):
        m = Model(simple()+[[simple()[0][0],'off']])
        self.assertEqual(m.conflicts,[[1,5]])
        self.assertIsNone(m.predict(simple()[0][0])['answer'])
        self.assertIsNone(m.probe())
        with self.assertRaises(ContractError):
            m.contrast('x')

    def test_invalid(self):
        for bad in [[], simple()+[[{},'ok']], simple()+[[dict(x='one'),'off']],
                    [[dict(x=True),'off']],simple()*25,[[dict(x='on'),False]]]:
            with self.assertRaises(ContractError):
                Model(bad)

    def test_transfer(self):
        source = Model([[dict(p=p,q=q,r=r),'same' if p==q else 'diff']
                        for p,q,r in product('ab','ab','xy')])
        rows = [[dict(k=a,j=b),'same' if a==b else 'diff'] for a,b in product('ab','ab')]
        # Add an irrelevant field with unique values so an unseen instance is possible.
        for i,(x,_) in enumerate(rows):
            x['tag']='item'+str(i)
        x=dict(k='a',j='a',tag='fresh')
        self.assertIsNone(Model(rows).predict(x)['answer'])
        self.assertEqual(Model(rows).predict(x,source)['answer'],'same')
        self.assertIsNone(Model(rows[:3]).predict(x,source)['answer'])
        rows[0][1]='diff'
        self.assertIsNone(Model(rows).predict(x,source)['answer'])

    def test_ambiguous_mapping(self):
        rows = [[dict(k=a,j=a,tag=b),a] for a,b in product(('on','off'),'xy')]
        r = Model(rows).predict(dict(k='on',j='off'),Model(simple()))
        self.assertEqual(r['mapped'],2)
        self.assertIsNone(r['answer'])

    def test_paired_evidence(self):
        a,b,c,d = simple()
        self.assertEqual(intervention([(a,c),(b,d),(b,d)],'x')[0]['count'],2)
        with self.assertRaises(ContractError):
            intervention([(a,d)],'x')
        with self.assertRaises(ContractError):
            intervention([(a,c),(a,[c[0],'on'])],'x')


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.state=initial()

    def ask(self,text):
        return respond(self.state,text)['text']

    def teach(self):
        for x,y in product(('yes','no'),repeat=2):
            self.ask(f'Observe portable: small={x} red={y} -> {x}')

    def test_classification(self):
        self.teach()
        self.ask('Every bead is small')
        self.ask('Nira is a bead')
        self.assertTrue(self.ask('Classify portable: nira').startswith('yes'))
        self.ask('Nira is not a bead')
        self.assertIn('undisputed',self.ask('Classify portable: nira'))

    def test_counterfactual_is_temporary(self):
        self.teach()
        before=deepcopy(self.state['concepts'])
        self.assertIn('After: no',self.ask('Imagine portable: small=yes red=no | small=no'))
        self.assertEqual(before,self.state['concepts'])
        self.assertIn('0 of 2',self.ask('Contrast portable: red'))

    def test_trial_undo(self):
        self.ask('Trial lamp: switch=on -> lit | switch=off -> dark')
        self.assertIn('1 of 1',self.ask('Contrast lamp: switch'))
        self.assertIn("'count': 1",self.ask('Contrast lamp: switch'))
        self.ask('Undo example lamp')
        self.assertFalse(self.state['concepts'])

    def test_rejected_messages_do_not_write(self):
        self.teach()
        before=deepcopy(self.state['concepts'])
        for msg in ['Observe portable: small=yes -> yes','Observe portable: small=no small=yes -> yes',
                    'Trial portable: small=yes red=no -> yes | small=no red=yes -> no',
                    'Undo example portable?', 'Observe portable: small=yes red=no -> no?']:
            self.assertIn('Cannot proceed',self.ask(msg))
            self.assertEqual(before,self.state['concepts'])

    def test_chain(self):
        self.teach()
        for a,b in product(('yes','no'),repeat=2):
            label = 'pack' if a=='yes' else 'leave'
            self.ask(f'Observe travel: fits={a} clean={b} -> {label}')
        text=self.ask('Chain travel via fits=portable: small=yes red=unknown clean=unknown')
        self.assertIn('pack',text)
        self.assertIn('withheld',self.ask('Chain travel via fits=portable: small=unsure red=no clean=no'))

    def test_restart(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'state.db'
            c=Conversations(path).call(dict(op='new'))
            for text in ('Observe lamp: x=on -> lit','Observe lamp: x=on -> dark',
                         'Inspect lamp','Undo example lamp','Predict lamp: x=on'):
                c=Conversations(path).call(dict(op='send',text=text,id=c['id'],revision=len(c['turns'])))
            self.assertIn('conflicts',c['turns'][2]['text'])
            self.assertIn('lit (observed)',c['turns'][-1]['text'])

    def test_nuisance(self):
        self.ask('Learn from context on')
        for sentence in ['violet skiff boat','violet skiff river','violet deposit','violet cash']:
            self.ask('Interpret: bank '+sentence)
        self.assertIsNone(analyze(self.state,'bank violet')[0]['selected'])
        self.assertEqual(analyze(self.state,'bank skiff')[0]['selected'],2)
        self.ask('Interpret: bank skiff loan')
        self.assertIsNone(analyze(self.state,'bank skiff')[0]['selected'])

    def test_indistinguishable_terms(self):
        self.ask('Learn from context on')
        for sentence in ['violet skiff boat','violet skiff river','deposit','cash']:
            self.ask('Interpret: bank '+sentence)
        for cue in ('violet','skiff'):
            self.assertIsNone(analyze(self.state,'bank '+cue)[0]['selected'])


class Batch(unittest.TestCase):
    def test_example(self):
        import json
        from run_concepts import evaluate
        req=json.loads(Path(__file__).with_name('example-concepts.json').read_bytes())
        r=evaluate(req)
        self.assertEqual([x['answer'] for x in r['predictions']],['lit',None])
        self.assertIsNotNone(r['report']['question'])
        with self.assertRaises(ContractError):
            evaluate(dict(req,truth=['lit','dark']))

    def test_out_of_budget(self):
        from run_concepts import evaluate
        with self.assertRaises(ContractError):
            evaluate(dict(rows=simple(),queries=[dict(x='on')]*65))
