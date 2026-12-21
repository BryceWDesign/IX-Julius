import json,subprocess,unittest
from unittest.mock import patch
from pathlib import Path
from campaign import prepare
from tasks import tasks
from julius.core import ContractError,Phase,fingerprint
from julius.live import Batch,parents
from compare import read,compare

PATHS={'zero':'.','vincent':'.'}

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.c=next(tasks())
        self.batch=prepare(0,self.c)
        self.packets=[]
        self.revealed=[]

    def reply(self,arm,path,data):
        self.packets.append(data)
        self.assertEqual(set(data),{'domain','training','inputs'})
        return dict(binding=fingerprint([arm,data]),values=[0]*24,work={'count':1},cpu=.01)

    def labels(self,m,indices):
        self.revealed.append(m)
        self.assertTrue(all(e.phase in (Phase.FROZEN,Phase.SEALED) for e in self.batch.episodes.values()))
        return {i:0 for i in indices}

    def run_fake(self):
        with patch('julius.live.invoke',self.reply):
            return self.batch.run(PATHS,self.labels)

    def test_freeze_all_before_audit(self):
        result=self.run_fake()
        self.assertEqual(len(self.packets),3)
        self.assertEqual(len(self.revealed),3)
        self.assertEqual(len(result['views']),3)
        self.assertTrue(all(p==self.packets[0] for p in self.packets))

    def test_single_use(self):
        self.run_fake()
        with self.assertRaises(ContractError):self.run_fake()

    def test_timeout_charged(self):
        with patch('julius.live.invoke',side_effect=subprocess.TimeoutExpired('worker',60)):
            with self.assertRaises(subprocess.TimeoutExpired):self.batch.run(PATHS,self.labels)
        self.assertEqual([x['status'] for x in self.batch.log],['failed'])
        self.assertFalse(self.revealed)
        self.assertTrue(all(e.phase==Phase.RETIRED for e in self.batch.episodes.values()))

    def test_missing_parent(self):
        with self.assertRaises(ContractError):self.batch.run({'zero':'.'},self.labels)
        self.assertFalse(self.batch.log)

    def test_stale_packet(self):
        def stale(a,p,d):
            r=self.reply(a,p,d)
            if len(self.packets)==2:r['binding']='wrong-context'
            return r
        with patch('julius.live.invoke',stale):
            with self.assertRaises(ContractError):self.batch.run(PATHS,self.labels)
        self.assertEqual([x['status'] for x in self.batch.log],['accepted','failed'])
        self.assertFalse(self.revealed)

    def test_worker_crash(self):
        with patch('julius.live.invoke',side_effect=RuntimeError('no worker')):
            with self.assertRaises(RuntimeError):self.batch.run(PATHS,self.labels)
        self.assertFalse(self.revealed)

    def test_bad_response(self):
        def broken(a,p,d):return dict(self.reply(a,p,d),values=[1])
        with patch('julius.live.invoke',broken):
            with self.assertRaises(ContractError):self.batch.run(PATHS,self.labels)
        self.assertFalse(self.revealed)

    def test_target_injection(self):
        def leak(m,idx):return {i:0 for i in (*idx,self.c['target'][0])}
        with patch('julius.live.invoke',self.reply):
            with self.assertRaises(ContractError):self.batch.run(PATHS,leak)
        self.assertTrue(all(e.phase==Phase.RETIRED for e in self.batch.episodes.values()))

    def test_unrecognized_archive(self):
        with self.assertRaises(ContractError):
            with parents([Path(__file__)]):self.fail()

    def test_altered_trace(self):
        rows=read(Path(__file__).with_name('forward.json.gz'))
        rows[0]['views']['random']['decisions'][0]['value']=7
        with self.assertRaises(ContractError):compare(rows)
