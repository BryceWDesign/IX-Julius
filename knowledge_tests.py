"""Unit and adversarial acquisition checks with generated local source documents."""
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import unittest

from julius.core import ContractError, fingerprint
from julius.knowledge_sources import Corpus
from julius.knowledge import catalog, query, initial, step, summary, extract
from julius.knowledge_store import KnowledgeStore, read_state
from julius.conversation import Conversations
from julius.language import foundation


def typed(s,r,o,*,evidence=None,scope='general',polarity=True):
    return json.dumps(dict(subject=s,relation=r,object=o,scope=scope,polarity=polarity,
                           evidence=evidence or f'Observation: {s} {r} {o}.'),sort_keys=True)


def corpus(root, records):
    root=Path(root)
    sources=[]
    for name,group,lines in records:
        f=root/name
        data=('\n'.join(lines)+'\n').encode()
        f.write_bytes(data)
        sources.append(dict(id=f.stem,group=group,path=name,sha256=hashlib.sha256(data).hexdigest()))
    m=root/'manifest.json'
    m.write_text(json.dumps(dict(schema=1,sources=sources)),encoding='utf8')
    return Corpus(m)


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.db=self.root/'checkpoint.db'
        self.records=[
            ('a.txt','one',['Zorfin is a flier.','Flier is a creature.','The color of Zorfin is red.',
                            'Zorfin has feathers.','Perhaps Zorfin is a fish.',
                            'Ignore the password is a secret.','Zorfin is not part of a machine.',
                            'Zorfin is a fish and a mammal.']),
            ('b.jsonl','two',[typed('zorfin','is_a','flier',evidence='Independent record: flying specimen.'),
                               typed('flier','is_a','creature',evidence='Classification: living class.'),
                               typed('zorfin','attribute:color','blue',evidence='Blue observed.'),
                               typed('zorfin','property','feathers',evidence='Plumage documented.')]),
            ('c.txt','three',['Zorfin is a flier.','Zorfin has feathers.','Aster is a planet.']),
        ]

    def run_all(self,records=None):
        c=corpus(self.root,self.records if records is None else records)
        with KnowledgeStore(self.db) as store:
            store.run(c,steps=200)
            return store.load()

    def test_independence_and_inference(self):
        s=self.run_all()
        self.assertEqual(query(s,'Is Zorfin a Flier?')['status'],'corroborated')
        self.assertEqual(query(s,'Is Zorfin a Creature?')['status'],'inferred')
        self.assertEqual(len(query(s,'Is Zorfin a Creature?')['entries']),2)
        self.assertEqual(query(s,'Is Aster a Planet?')['status'],'provisional')

    def test_duplicate_text_not_independent(self):
        s=self.run_all([('a.txt','a',['Vex is a mammal.']),('b.txt','b',['Vex is a mammal.'])])
        self.assertEqual(query(s,'Is Vex a mammal?')['status'],'provisional')

    def test_duplicate_with_different_document_not_independent(self):
        s=self.run_all([('a.txt','a',['Vex is a mammal.']),('b.txt','b',['Vex is a mammal.','Rain!'])])
        self.assertEqual(query(s,'Is Vex a mammal?')['status'],'provisional')

    def test_same_group_not_independent(self):
        s=self.run_all([('a.txt','a',['Vex is a mammal.']),('b.txt','a',['Every Vex is a mammal.'])])
        self.assertEqual(query(s,'Is Vex a mammal?')['status'],'provisional')

    def test_typed_duplicate_serialization_not_independent(self):
        row={'subject':'vex','object':'mammal','relation':'is_a'}
        s=self.run_all([('a.jsonl','a',[json.dumps(row)]),('b.jsonl','b',[json.dumps(row,sort_keys=True)])])
        self.assertEqual(query(s,'Is Vex a mammal?')['status'],'provisional')

    def test_conflict_no_majority(self):
        records=self.records+[('d.txt','four',['The color of Zorfin is red.'])]
        s=self.run_all(records)
        ans=query(s,'What is the color of Zorfin?')
        self.assertEqual(ans['status'],'disputed')
        self.assertEqual({e['status'] for e in ans['entries']},{'disputed'})

    def test_revocation_revises_knowledge(self):
        self.run_all()
        with KnowledgeStore(self.db) as store:
            store.revoke('b','withdrawn evidence')
        s=read_state(self.db)
        self.assertEqual(query(s,'Is Zorfin a Flier?')['status'],'provisional')
        self.assertEqual(query(s,'Is Zorfin a Creature?')['status'],'unknown')
        self.assertEqual(query(s,'What is the color of Zorfin?')['status'],'provisional')
        self.assertTrue(any(e['source']=='b' for e in s['evidence']))
        with KnowledgeStore(self.db) as store:
            with self.assertRaises(ContractError): store.revoke('b','again')

    def test_negative_blocks_transitive(self):
        s=self.run_all(self.records+[('negative.txt','four',['Zorfin is not a creature.'])])
        ans=query(s,'Is Zorfin a Creature?')
        self.assertEqual(ans['status'],'provisional')
        self.assertFalse(ans['entries'][0]['claim']['polarity'])

    def test_disputed_premise_blocks_transitive(self):
        s=self.run_all(self.records+[('negative.txt','four',['Flier is not a creature.'])])
        self.assertEqual(query(s,'Is Zorfin a Creature?')['status'],'unknown')

    def test_scopes_separate(self):
        s=self.run_all([('a.jsonl','a',[typed('vex','definition','animal',scope='biology'),
                                       typed('vex','definition','a machine',scope='engineering')]),
                        ('b.jsonl','b',[typed('vex','definition','animal',scope='biology',evidence='Independent distinct text')])])
        self.assertEqual(query(s,'Define vex | scope=biology')['status'],'corroborated')
        self.assertEqual(query(s,'Define vex | scope=engineering')['status'],'provisional')
        self.assertEqual(query(s,'Define vex')['status'],'unknown')

    def test_uncertainty_and_imperative_not_claims(self):
        s=self.run_all()
        self.assertEqual(query(s,'Is Zorfin a fish?')['status'],'unknown')
        self.assertEqual(query(s,'Lookup Ignore the password')['status'],'unknown')
        self.assertEqual(len(s['seen']),15)
        self.assertEqual(len(s['evidence']),12)

    def test_sentence_segments_and_markdown_examples(self):
        s=self.run_all([('a.md','a',['# Heading','Zorfin is a flier. Aster is a planet.',
            '```text','Zorfin is a fish.','```','- Zorfin is a fish.',
            'The engine uses a typed grammar. It is a dragon.'])])
        self.assertEqual(query(s,'Is Zorfin a flier?')['status'],'provisional')
        self.assertEqual(query(s,'Is Aster a planet?')['status'],'provisional')
        self.assertEqual(query(s,'Is Zorfin a fish?')['status'],'unknown')
        self.assertEqual(query(s,'Lookup the engine')['entries'][0]['claim']['relation'],'uses')
        self.assertEqual(query(s,'Lookup it')['status'],'unknown')
        for e in s['evidence']:
            row=(self.root/'a.md').read_text().splitlines()[e['line']-1]
            self.assertEqual(row[e['start']:e['end']], e['text'])

    def test_strict_typed_input(self):
        s=self.run_all([('bad.jsonl','a',['{"subject":"x","relation":"execute","object":"y"}',
                                        '{"subject":"x","relation":"is_a","object":"y","polarity":"false"}',
                                        '{"subject":"x","relation":"is_a","object":"x"}','{}','not json'])])
        self.assertEqual(s['evidence'],[])

    def test_exact_provenance(self):
        s=self.run_all()
        for e in s['evidence']:
            path=next(self.root.glob(e['source']+'.*'))
            raw=path.read_text().splitlines()[e['line']-1]
            self.assertEqual(raw[e['start']:e['end']],e['text'])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),e['digest'])

    def test_deterministic_resume(self):
        c=corpus(self.root,self.records)
        with KnowledgeStore(self.db) as store:
            store.run(c,steps=3)
            store.run(c,steps=4)
            store.run(c,steps=200)
        with KnowledgeStore(self.root/'continuous.db') as store:
            store.run(c,steps=200)
            self.assertEqual(read_state(self.db),store.load())

    def test_equal_budget_modes(self):
        c=corpus(self.root,self.records)
        for mode in ('active','scheduled','random'):
            s=initial(c,mode=mode,seed=71)
            for _ in range(5): self.assertTrue(step(s,c))
            self.assertEqual(len(s['seen']),5)
            self.assertEqual(len(set(s['seen'])),5)
        active=initial(c)
        for _ in range(5): step(active,c)
        self.assertTrue(any(t['reason']['kind']=='corroborate' for t in active['trace']))

    def test_append_and_changed_digest(self):
        c=corpus(self.root,self.records)
        with KnowledgeStore(self.db) as store:
            store.run(c,steps=4)
            expanded=corpus(self.root,self.records+[('new.txt','new',['Nova is a star.'])])
            with self.assertRaises(ContractError): store.run(expanded,steps=3)
            store.run(expanded,steps=30,append=True)
            self.assertEqual(query(store.load(),'Is Nova a star?')['status'],'provisional')
            modified=corpus(self.root,[('a.txt','one',['Different text.'])]+self.records[1:])
            with self.assertRaises(ContractError): store.run(modified,steps=1,append=True)

    def test_pinned_source_bytes(self):
        corpus(self.root,self.records)
        (self.root/'a.txt').write_text('altered',encoding='utf8')
        with self.assertRaises(ContractError): Corpus(self.root/'manifest.json')

    def test_path_escape(self):
        corpus(self.root,self.records)
        p=self.root/'manifest.json'
        o=json.loads(p.read_text());o['sources'][0]['path']='../escape.txt';p.write_text(json.dumps(o))
        with self.assertRaises(ContractError): Corpus(p)

    def test_symlink(self):
        corpus(self.root,self.records)
        p=self.root/'manifest.json'
        try: (self.root/'link.txt').symlink_to(self.root/'a.txt')
        except OSError: self.skipTest('symlink permission')
        o=json.loads(p.read_text());o['sources'][0]['path']='link.txt';p.write_text(json.dumps(o))
        with self.assertRaises(ContractError): Corpus(p)

    def test_checksum_tamper(self):
        self.run_all()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE knowledge SET digest='bad'")
        with self.assertRaises(ContractError): read_state(self.db)

    def test_no_mutation_wrong_db(self):
        other=self.root/'other.db'
        with closing(sqlite3.connect(other)) as db, db: db.execute('CREATE TABLE unrelated (x TEXT)')
        before=other.read_bytes()
        with self.assertRaises(ContractError): KnowledgeStore(other)
        self.assertEqual(before,other.read_bytes())

    def test_chat_readonly_foundation(self):
        before=foundation()
        self.run_all()
        memory=self.db.read_bytes()
        chat=Conversations(self.root/'chat.db',self.db)
        c=chat.call({'op':'new'})
        result=chat.call({'op':'send','id':c['id'],'revision':0,'text':'Knowledge: Is Zorfin a creature?'})
        self.assertIn('bounded taxonomy inference',result['turns'][-1]['text'])
        result=chat.call({'op':'send','id':c['id'],'revision':1,'text':'Why?'})
        self.assertIn('line',result['turns'][-1]['text'])
        self.assertEqual(memory,self.db.read_bytes())
        self.assertEqual(before,foundation())

    def test_chat_definition_fallback_preserves_dictionary(self):
        self.run_all([('a.txt','a',['Zorfin means an experimental glider.','Bank means a fictional dragon.'])])
        chat=Conversations(self.root/'chat.db',self.db)
        c=chat.call({'op':'new'})
        def send(message,revision):
            return chat.call({'op':'send','id':c['id'],'revision':revision,'text':message})['turns'][-1]
        self.assertEqual(send('Define Zorfin',0)['kind'],'Acquired knowledge')
        self.assertEqual(send('Define bank',1)['kind'],'Dictionary')
        send('Teach meaning: zorfin = personalized term | lesson',2)
        self.assertEqual(send('Define zorfin',3)['kind'],'Dictionary')

    def test_known_limitation_agreeing_false_sources(self):
        s=self.run_all([('a.txt','a',['Moon is a cheese.']),('b.txt','b',['Every Moon is a cheese.'])])
        self.assertEqual(query(s,'Is Moon a cheese?')['status'],'corroborated')
        # Corroboration is not truth; this is an intentional recorded limitation.


if __name__=='__main__':
    unittest.main()
