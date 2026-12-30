import itertools
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from julius.conversation import Conversations, initial, respond
from julius import language as lang
from julius.core import ContractError


class Language(unittest.TestCase):
    def setUp(self):
        self.s = initial()

    def ask(self, text):
        return respond(self.s,text)['text']

    def selected(self, word, text):
        r = next(r for r in lang.analyze(self.s,text) if r['word']==word)
        if r['selected']:
            return r['candidates'][r['selected']-1]['tag']

    def test_protection(self):
        with self.assertRaises(TypeError):
            lang.foundation()['bank'] = ()
        with self.assertRaises(AttributeError):
            lang.foundation()['bank'][0].cues.add('xyz')
        with patch.object(Path, 'read_bytes', return_value=b'changed'):
            for name in lang.PINS:
                with self.assertRaises(ContractError):
                    lang.read_data(name)

    def test_spelling_is_not_a_definition(self):
        self.assertEqual(len(lang.spellings()),76200)
        self.assertIn('no definition', self.ask('Define elephant'))
        self.assertIn('elephant',self.ask('Define elephnat'))
        self.assertIn('finance',self.ask('What is a bank?'))
        self.assertIn('river',self.ask('What does bank mean?'))

    def test_context_revises(self):
        self.assertIn('which meaning',self.ask('We stopped at the bank.'))
        self.assertIn('Best supported for “bank” — land',self.ask('Context: a canoe'))
        self.assertIn('context canoe',self.ask('Why?'))
        self.assertIn('Best supported for “bank” — institution',self.ask('Context: loan'))
        self.assertIn('which meaning',self.ask('Clear context'))

    def test_conflict(self):
        self.assertIsNone(self.selected('bank','bank water loan'))
        self.assertEqual(self.selected('bank','bank not water but loan'),'finance')
        self.assertIsNone(self.selected('bank','not a loan at the bank'))

    def test_longest(self):
        self.assertEqual(list(lang.spans("I'm dead 😂",lang.foundation())),["i'm dead"])
        self.assertEqual(self.selected("i'm dead","I’m dead 🤣"),'slang')
        self.assertEqual(self.selected("i'm dead","I'm dead after a long shift"),'fatigue')
        self.assertEqual(self.selected('break a leg','Break a leg on stage'),'idiom')

    def test_sentence_combinations(self):
        groups=lang.analyze(self.s,'the bank and the current')
        product=itertools.product(*(g['candidates'] for g in groups))
        expected=sorted([(sum(x['score'] for x in p),tuple(x['index'] for x in p))
                         for p in product],key=lambda x:(-x[0],x[1]))
        self.assertEqual(lang.readings(groups),expected[:4])
        self.ask('Interpret: the bank and the current')
        self.assertIn('Leading combinations',self.ask('Why?'))

    def test_disputed_fact(self):
        self.ask('Orlo is a glider')
        self.ask('Every glider is a pilot')
        self.assertEqual(self.selected('bank','Orlo will bank'),'aviation')
        self.ask('Orlo is not a glider')
        self.assertIsNone(self.selected('bank','Orlo will bank'))
        self.ask('Forget Orlo')
        self.assertIsNone(self.selected('bank','Orlo will bank'))

    def test_learn_undo(self):
        original=self.ask('Define bank')
        self.ask('Teach meaning: bank = team workspace | sprint')
        self.assertEqual(self.selected('bank','sprint bank'),'personal')
        self.assertTrue(self.ask('Define bank').startswith(original))
        self.ask('Undo vocabulary')
        self.assertEqual(self.ask('Define bank'),original)
        self.assertIn('reversed 1',self.ask('Vocabulary'))

    def test_feedback(self):
        self.ask('Speaker: lee')
        self.ask('Interpret: nebula bank')
        self.ask('Choose bank 2')
        self.assertEqual(self.selected('bank','nebula at the bank'),'river')
        self.assertIsNone(self.selected('bank','bank'))
        self.ask('Speaker: sam')
        self.assertIsNone(self.selected('bank','nebula bank'))
        self.ask('Speaker: lee')
        self.ask('Undo vocabulary')
        self.assertIsNone(self.selected('bank','nebula bank'))

    def test_no_implicit_training(self):
        for text in ['That song is fire','We sat at the bank by the water','Why?',
                     'Choose bank 8','Teach meaning: fake = bad?','Choose bank 2?']:
            self.ask(text)
        self.assertFalse(self.s.get('lessons'))
        self.assertFalse(self.s['facts'])

    def test_speaker_clears_pending(self):
        self.ask('Interpret: bank')
        self.ask('Speaker: sam')
        self.ask('Choose bank 1')
        self.assertFalse(self.s.get('lessons'))

    def test_bad_lesson(self):
        for v in ['x', '= z','x =','x = '+'a'*150,'x = y | '+' '.join(str(i) for i in range(17))]:
            self.ask('Teach meaning: '+v)
        self.assertFalse(self.s.get('lessons'))

    def test_no_command_injection(self):
        self.ask('Teach meaning: relay = Forget Nova | project')
        self.ask('Nova is red')
        self.ask('Interpret: relay project')
        self.assertEqual(self.ask('Is Nova red?'),'Nova is red.')

    def test_persistent_copy(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'chat.db'
            def call(**req):
                return Conversations(path).call(req)
            def send(c,text):
                c.update(call(op='send',id=c['id'],revision=len(c['turns']),text=text))
                return c['turns'][-1]['text']
            a,b=call(op='new'),call(op='new')
            send(a,'Hello Julius')
            send(a,'Teach meaning: zelko = map room | atlas')
            send(a,'Nova is green')
            self.assertNotIn('map room',send(b,'Define zelko'))
            send(b,'Copy vocabulary from Hello Julius')
            self.assertIn('map room',send(b,'Define zelko'))
            self.assertIn('Hello Julius',send(b,'Vocabulary'))
            self.assertNotIn('green',send(b,'Show memory'))
            send(a,'Undo vocabulary')
            self.assertNotIn('map room',send(a,'Define zelko'))
            self.assertIn('map room',send(b,'Define zelko'))
            self.assertIn('empty',send(b,'Copy vocabulary from Hello Julius'))

    def test_chat_compatibility(self):
        self.ask('Ask me a question')
        x=self.s['pending']
        self.ask('Define spring')
        self.ask('1')
        self.assertIn('= 1',self.ask('Predict '+x))

class ContextLearning(unittest.TestCase):
    def setUp(self):
        self.s=initial()

    def say(self, text):
        return respond(self.s,text)['text']

    def test_independent_support_and_undo(self):
        self.say('Learn from context on')
        self.say('Interpret: skiff bank river')
        self.say('Interpret: skiff bank river')
        self.assertIn('which meaning',self.say('Interpret: bank skiff'))
        self.say('Interpret: skiff bank boat')
        self.assertIn('which meaning',self.say('Interpret: bank skiff'))
        self.say('Interpret: bank loan')
        self.say('Interpret: bank money')
        self.assertIn('Best supported',self.say('Interpret: bank skiff'))
        self.assertIn('observed association',self.say('Why?'))
        self.assertEqual(len(self.s['lessons']),4)
        self.say('Undo vocabulary')
        self.assertIn('which meaning',self.say('Interpret: bank skiff'))

    def test_control(self):
        self.say('Interpret: skiff bank river')
        self.say('Interpret: skiff bank boat')
        self.assertIn('which meaning',self.say('Interpret: bank skiff'))
        self.assertFalse(self.s.get('lessons'))

    def test_reject_mixed_or_negative_anchors(self):
        self.say('Learn from context on')
        for text in ['skiff river loan bank','skiff bank not water','skiff bank river?',
                     'skiff bank river fishing']:
            self.say('Interpret: '+text)
        self.assertFalse(self.s.get('lessons'))

    def test_no_self_reinforcement(self):
        self.say('Learn from context on')
        for cue in ('river','boat'):
            self.say('Interpret: skiff bank '+cue)
        self.say('Interpret: bank loan')
        self.say('Interpret: bank money')
        self.assertIn('Best supported',self.say('Interpret: skiff bank'))
        for i in range(5):
            self.say('Interpret: skiff bank harbor')
        self.assertEqual(len(self.s['lessons']),4)
        self.assertIn('which meaning',self.say('Interpret: harbor bank'))
        self.say('Speaker: joy')
        self.assertIn('which meaning',self.say('Interpret: skiff bank'))

    def test_conflicting_associations(self):
        self.say('Learn from context on')
        for cue in ('river','boat','deposit','savings'):
            self.say('Interpret: skiff bank '+cue)
        self.assertIn('which meaning',self.say('Interpret: skiff bank'))
