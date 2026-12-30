"""Native dialogue integration, state integrity and regression controls."""
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import unittest

from julius.conversation import Conversations
from julius.core import ContractError
from julius.expansion import Curriculum
from julius.expansion_store import ExpansionStore
from julius.knowledge_store import KnowledgeStore
from julius.dialogue_frames import parse
from expansion_fixture import generate
from knowledge_tests import corpus,typed


def send(store,chat,message):
    result=store.call(dict(op='send',id=chat['id'],revision=len(chat['turns']),text=message))
    chat.update(result)
    return result['turns'][-1]


def make_sources(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    k=root/'knowledge.db';e=root/'capabilities.db'
    c=corpus(root,[('a.txt','one',['Zorfin is a flier.','Flier is a creature.',
                                  'The color of Zorfin is red.','Zorfin is located in Meridia.']),
                   ('b.jsonl','two',[typed('zorfin','is_a','flier',evidence='Independent flight record.'),
                                    typed('flier','is_a','creature',evidence='Independent classification.'),
                                    typed('zorfin','attribute:color','red',evidence='Observed red.'),
                                    typed('zorfin','located_in','meridia',evidence='Independent location record.')])])
    with KnowledgeStore(k) as s:s.run(c,steps=100)
    with ExpansionStore(e) as s:s.run(Curriculum(generate(61301)),rounds=3)
    return k,e


class DialogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources=tempfile.TemporaryDirectory()
        cls.k,cls.e=make_sources(cls.sources.name)

    @classmethod
    def tearDownClass(cls):
        cls.sources.cleanup()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'chat.db'
        self.c=Conversations(self.path,self.k,self.e)
        self.q=self.c.call({'op':'new'})

    def say(self,*turns):
        return [send(self.c,self.q,m) for m in turns][-1]

    def state(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            return json.loads(db.execute('SELECT body FROM chats WHERE id=?',(self.q['id'],)).fetchone()[0])['state']

    def test_inventory_context_and_exact_evidence(self):
        a=self.say('I have 42 apples','I gave away 9','I received 3 more','How many do I have left?')
        self.assertEqual(a['text'],'You have 36 apples.')
        self.assertEqual(len(a['evidence']),3)

    def test_inventory_ambiguity(self):
        a=self.say('I have 12 apples','I have 4 pears','I sold 2')
        self.assertEqual(a['status'],'ambiguous')
        self.assertEqual(self.say('I mean the pears')['text'],'You have 2 pears.')
        self.assertEqual(self.say('How many apples do I have?')['text'],'You have 12 apples.')

    def test_inventory_correction_undo_and_zero_delta(self):
        self.say('I have 12 apples','I sold 0 apples')
        self.assertIn('9 apples',self.say('Correct the last change to 3')['text'])
        self.say('Undo last change')
        self.assertEqual(self.say('How many apples do I have?')['text'],'You have 12 apples.')

    def test_invalid_inventory_no_change(self):
        self.say('I have 7 apples')
        before=len(self.state()['dialogue']['events'])
        self.assertEqual(self.say('I sold 8 apples')['kind'],'Clarification')
        self.assertEqual(len(self.state()['dialogue']['events']),before)
        self.assertIn('7 apples',self.say('How many apples do I have?')['text'])

    def test_contradictory_inventory_does_not_replace(self):
        self.say('I have 7 apples')
        self.assertEqual(self.say('I have 2 apples')['kind'],'Conflict')
        self.assertIn('7 apples',self.say('How many apples do I have?')['text'])
        self.say('Actually, I have 2 apples')
        self.assertIn('2 apples',self.say('How many apples do I have?')['text'])

    def test_reference_ambiguity_then_select(self):
        self.say('Alice owns a mug and a vase')
        a=self.say('Who owns it?')
        self.assertEqual(a['status'],'ambiguous')
        self.assertIn('mug',a['text']);self.assertIn('vase',a['text'])
        self.assertEqual(self.say('second')['text'],'Alice owns vase.')

    def test_plural_reference_and_ellipsis(self):
        self.say('Alice owns a mug and a vase')
        self.assertEqual(self.say('Who owns both?')['text'],'Alice owns mug. Alice owns vase.')
        self.say('The mug is in pantry','The vase is in cabinet','Where is the mug?')
        self.assertIn('cabinet',self.say('What about the vase?')['text'])

    def test_correction_and_undo_dispute(self):
        self.say('The mug is in pantry','The mug is in kitchen')
        self.assertEqual(self.say('Where is it?')['status'],'disputed')
        self.say('Actually, the mug is in pantry')
        self.assertEqual(self.say('Where is it?')['text'],'Mug is at pantry.')
        self.say('Undo last change')
        self.assertEqual(self.say('Where is the mug?')['status'],'disputed')

    def test_unresolved_subject_no_write(self):
        before=len(self.state().get('dialogue',{}).get('events',[]))
        a=self.say('It is in the kitchen')
        self.assertEqual(a['kind'],'Clarification')
        self.assertEqual(len(self.state()['dialogue']['events']),before)

    def test_no_self_location(self):
        self.assertEqual(self.say('The mug is in the mug')['kind'],'Clarification')
        self.assertEqual(self.say('Where is the mug?')['status'],'unknown')

    def test_cancel_preserves_observations(self):
        self.say('Alice owns a mug and a vase','Where is it?','Cancel')
        self.assertEqual(self.say('Who owns the vase?')['text'],'Alice owns vase.')

    def test_unrelated_pending_choice_does_not_write(self):
        self.say('Alice owns a mug and a vase','It is in pantry')
        self.assertEqual(self.say('pineapple')['kind'],'Clarification')
        self.assertEqual(self.say('mug')['text'],'Mug is at pantry.')
        self.assertEqual(self.say('Where is the vase?')['status'],'unknown')

    def test_uncertain_observation_not_committed(self):
        self.say('I think the mug is in the kitchen','Perhaps Alice owns a mug')
        self.assertFalse(self.state()['dialogue']['events'])
        self.assertEqual(self.say('Where is the mug?')['status'],'unknown')

    def test_persistent_context_reopen(self):
        self.say('I have 8 pencils','I received 5')
        self.c=Conversations(self.path,self.k,self.e)
        self.assertEqual(self.say('How many do I have left?')['text'],'You have 13 pencils.')

    def test_isolation(self):
        self.say('I have 8 pencils')
        other=self.c.call({'op':'new'})
        self.assertEqual(send(self.c,other,'How many pencils do I have?')['status'],'unknown')

    def test_stale_revision(self):
        self.say('I have 8 pencils')
        with self.assertRaises(ContractError):
            self.c.call(dict(op='send',id=self.q['id'],revision=0,text='I sold 3 pencils'))
        self.assertEqual(self.say('How many pencils do I have?')['text'],'You have 8 pencils.')

    def test_topic_restore(self):
        self.say('Learn a numeric pattern called alpha','Learn a numeric pattern called beta','I have 8 apples')
        self.say('Back to the previous topic')
        self.assertIn('beta',self.say('Show conversation context')['text'])
        self.assertIn('beta',self.say('Show examples')['text'])

    def test_alias_learn_persist_remove(self):
        self.say('I have 11 apples','Teach phrase: stock check = how many apples do I have?')
        self.c=Conversations(self.path,self.k,self.e)
        a=self.say('stock check')
        self.assertEqual(a['text'],'You have 11 apples.')
        self.assertIn('Question phrase taught on turn 2',a['evidence'][-1])
        self.say('Forget phrase: stock check')
        self.assertNotEqual(self.say('stock check')['text'],'You have 11 apples.')

    def test_alias_never_mutates_or_replaces_command(self):
        for m in ('Teach phrase: stock check = I have 5 apples',
                  'Teach phrase: show memory = how many apples do I have?',
                  'Teach phrase: I sold 2 apples = how many apples do I have?',
                  'Teach phrase: stock check = delete database'):
            self.assertEqual(self.say(m)['kind'],'Clarification')
        self.assertFalse(self.state()['dialogue']['aliases'])

    def test_source_graph_and_local_disagreement(self):
        before=hashlib.sha256(self.k.read_bytes()).hexdigest()
        a=self.say('Is Zorfin a creature?')
        self.assertEqual(a['status'],'inferred')
        self.assertTrue(any('source' in e for e in a['evidence']))
        self.assertIn('meridia',self.say('Where is it?')['text'])
        self.say('The color of Zorfin is blue')
        a=self.say('What color is it?')
        self.assertEqual(a['status'],'mixed_sources')
        self.assertIn('blue',a['text']);self.assertIn('red',a['text'])
        self.assertEqual(hashlib.sha256(self.k.read_bytes()).hexdigest(),before)

    def test_missing_graph_abstains(self):
        self.c=Conversations(self.path,Path(self.tmp.name)/'missing.db')
        self.assertEqual(self.say('Where is the lantern?')['status'],'unavailable')
        self.assertFalse((Path(self.tmp.name)/'missing.db').exists())

    def test_checkpoint_as_conversation_rejected(self):
        before=self.k.read_bytes()
        with self.assertRaises(ContractError):Conversations(self.k)
        self.assertEqual(self.k.read_bytes(),before)
        with self.assertRaises(ContractError):Conversations(self.path,self.path)

    def test_pattern_insufficient_conflict_undo(self):
        self.say('Learn a numeric pattern called alpha','For 1 and 2 it gives 3')
        self.assertEqual(self.say('What does it give for 2 and 3?')['status'],'unknown')
        self.say('For 1 and 2 it gives 8')
        self.assertEqual(self.say('What does it give for 2 and 3?')['status'],'disputed')
        self.say('Undo last change')
        self.assertIn('[1, 2] → 3',self.say('Show examples')['text'])

    def test_named_patterns_and_arity(self):
        self.say('Learn a numeric pattern called alpha','For 1 and 2 it gives 3')
        self.assertEqual(self.say('For 1 and 2 and 3 it gives 6')['kind'],'Clarification')
        self.say('Learn a numeric pattern called beta','For 4 it gives 5','Switch to pattern alpha')
        self.assertIn('[1, 2] → 3',self.say('Show examples')['text'])
        self.assertNotIn('[4]',self.say('Show examples')['text'])

    def test_learned_capability_transfer(self):
        before=self.e.read_bytes()
        row=next(r for r in generate(73115)['holdout'] if r['id']=='held-square-third')
        self.say('Learn a numeric pattern called alpha')
        for x,y in row['train']:self.say('For '+' and '.join(map(str,x))+' it gives '+str(y))
        for x,y in row['test'][:3]:
            a=self.say('What does it give for '+' and '.join(map(str,x))+'?')
            self.assertEqual(a['text'],f'For {x}, I predict {y}.')
            self.assertTrue(any('Pinned read-only' in e for e in a['evidence']))
        self.assertEqual(self.e.read_bytes(),before)

    def test_classic_control_is_legacy(self):
        c=Conversations(Path(self.tmp.name)/'classic.db',classic=True)
        q=c.call(dict(op='new'))
        self.assertEqual(send(c,q,'Nova is a robot')['kind'],'Memory')
        self.assertEqual(send(c,q,'Is Nova a robot?')['text'],'Nova is a robot.')
        with closing(sqlite3.connect(c.path)) as db, db:
            self.assertNotIn('dialogue',json.loads(db.execute('SELECT body FROM chats').fetchone()[0])['state'])

    def test_followup_quantity_and_summary(self):
        self.say('I have 8 pencils','I have 3 apples','How many pencils do I have?')
        self.assertEqual(self.say('What about apples?')['text'],'You have 3 apples.')
        self.say('The mug is in pantry','The vase is in cabinet','Tell me about the mug')
        self.assertIn('cabinet',self.say('What about the vase?')['text'])

    def test_pending_context_does_not_cancel(self):
        self.say('Alice owns a mug and a vase','Who owns it?','Show conversation context')
        self.assertEqual(self.say('the vase')['text'],'Alice owns vase.')

    def test_legacy_database_migration_preserves_facts(self):
        c=Conversations(self.path,classic=True);q=c.call(dict(op='new'))
        send(c,q,'Nova is a robot')
        c=Conversations(self.path,self.k,self.e)
        self.assertEqual(send(c,q,'Is Nova a robot?')['text'],'Nova is a robot.')
        send(c,q,'I have 3 apples')
        self.assertEqual(send(c,q,'How many do I have left?')['text'],'You have 3 apples.')

    def test_ambiguity_parser_not_question_assertion(self):
        self.assertEqual(parse('Alice owns a mug?')['intent'],'invalid')
        self.assertIsNone(parse('Perhaps Alice owns a mug'))
        self.assertIsNone(parse('I think the mug is in the kitchen'))


if __name__=='__main__':unittest.main()
