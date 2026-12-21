import shutil
import tempfile
import unittest
from pathlib import Path
from julius.adaptive_nos import AdaptiveMemory, pack, unpack
from julius.core import ContractError
from julius.curiosity import DOMAIN
from julius.consolidation import Memory
from study28 import setup


class Admission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.source = Path(tmp.name)/'original.db'
        setup(cls.source, 6)

    def setUp(self):
        self.path = self.source.with_name('test.db')
        shutil.copyfile(self.source, self.path)
        self.db = AdaptiveMemory(self.path, 2, 200)

    def test_all_codes(self):
        rows = [(x,y) for x in DOMAIN for y in (0,1)]
        self.assertEqual(pack(rows), bytes(range(128)))
        self.assertEqual(unpack(pack(rows)), rows)

    def test_settings(self):
        for args in ((True,64),(-1,0),(129,64),(1,False),(1,65537),(1,-1)):
            with self.assertRaises(ContractError):
                AdaptiveMemory(self.path,*args)

    def test_no_space(self):
        for slots, limit in ((0,1000),(1,0),(1,32)):
            m = AdaptiveMemory(self.path, slots, limit)
            for _ in range(3):
                self.assertEqual(m.inspect('q0'), Memory(self.path).inspect('q0'))
            self.assertEqual(m.stats()['encoded_bytes'], 0)

    def test_limits(self):
        for limit in (44,45,46,47,77,78,92,110,127,128,200):
            m = AdaptiveMemory(self.path, 2, limit)
            for i in [0,0,1,1,2,2,3,4,5,0,0]:
                m.inspect('q'+str(i))
                s = m.stats()
                self.assertLessEqual(s['encoded_bytes'], limit)
                self.assertLessEqual(s['entries'], 2)
                self.assertEqual(s['encoded_bytes'], 32*(s['entries']+s['tracked'])+
                                 sum(map(len,m._hot.values())))

    def test_second_touch(self):
        v = self.db.inspect('q0')
        self.assertEqual(self.db.stats()['entries'],0)
        self.db.inspect('q0')
        self.assertEqual(self.db.stats()['entries'],1)
        v['decision']['answers'].clear()
        self.assertEqual(self.db.inspect('q0'),Memory(self.path).inspect('q0'))
        self.assertEqual(self.db.stats()['hits'],1)
        self.db.clear()
        self.assertEqual(self.db.stats()['encoded_bytes'],0)
        self.assertEqual(self.db.stats()['hits'],0)

    def test_scan(self):
        for i in (0,0,1,2,3,4,5,0):
            self.db.inspect('q'+str(i))
        self.assertEqual(self.db.stats()['hits'],1)
        self.assertEqual(self.db.stats()['admissions'],1)

    def test_replacement(self):
        for i in (0,0,1,1,2,2):
            self.db.inspect('q'+str(i))
        self.assertEqual(self.db.stats()['evictions'],1)
        self.assertEqual(self.db.stats()['entries'],2)

    def test_changed_episode(self):
        for _ in range(3):
            self.db.inspect('q0')
        with self.db.transaction(True) as ((db,_),_,_):
            db.execute("UPDATE questions SET anchor='gone' WHERE id='world0'")
        with self.assertRaises(ContractError):
            self.db.inspect('q0')

    def test_missing_archive(self):
        for _ in range(3):
            self.db.inspect('q0')
        with self.db.transaction(True) as ((db,_),_,_):
            db.execute("DELETE FROM memories WHERE name='world0'")
        with self.assertRaises(ContractError):
            self.db.inspect('q0')

    def test_answers(self):
        self.db.switch("exploratory", self.db.status()["anchor"])
        basepath = self.path.with_name('base.db')
        shutil.copyfile(self.path,basepath)
        base = Memory(basepath)
        for _ in range(3):
            v = self.db.inspect('q0')
        self.assertIsNotNone(v['decision']['question'])
        args = ('q0',v['anchor'],v['source'],1,self.db.status()['anchor'])
        self.assertEqual(self.db.answer(*args),base.answer(*args))
        with self.assertRaises(ContractError):
            self.db.answer(*args)
        self.assertEqual(self.db.status(),base.status())
