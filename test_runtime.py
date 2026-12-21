import json,sqlite3,shutil,unittest,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier,Event
from unittest.mock import patch
from julius.runtime import create,Runtime,prepare
from julius.core import ContractError
from study22 import ROOT,CTX,batch,read


class Persistence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test #22.sqlite3'
        create(self.path)
        self.rt=Runtime(self.path)
        self.key,self.r,_=next(batch())
        self.d=read(ROOT/'fresh20.gz')[self.key]

    def submit(self,infer=None,**options):
        return self.rt.submit(self.key,self.r,infer or (lambda r:self.d),**dict(CTX,**options))

    def pending(self,limit=2):
        def fail(_):raise RuntimeError('interrupted')
        with self.assertRaises(RuntimeError):self.submit(fail,limit=limit)
        return self.rt.show(self.key)

    def test_exclusive_init(self):
        v=self.submit()
        with self.assertRaises(FileExistsError):create(self.path)
        self.assertEqual(v,self.rt.show(self.key))

    def test_missing_does_not_recreate(self):
        f=self.path.with_suffix('.absent')
        with self.assertRaises(sqlite3.Error):Runtime(f).show(self.key)
        self.assertFalse(f.exists())

    def test_stale_backup(self):
        v=self.submit()
        copy=self.path.with_suffix('.old')
        shutil.copyfile(self.path,copy)
        retired=self.rt.withdraw(self.key,v['anchor'],'new source')
        with self.assertRaises(ContractError):Runtime(copy).show(self.key,retired['anchor'])
        self.assertEqual(Runtime(copy).show(self.key),v)

    def test_wrong_revision(self):
        self.submit()
        with self.assertRaises(ContractError):self.submit(revision='v2')

    def test_changed_labels(self):
        self.submit()
        self.r['train'][0][1]^=1
        with self.assertRaises(ContractError):self.submit()

    def test_code_change(self):
        self.submit()
        with patch('julius.compat.implementation',return_value='different'):
            with self.assertRaises(ContractError):self.rt.show(self.key)

    def test_redaction(self):
        cfg=prepare(self.r,'project','v1','origin',2)
        self.assertEqual(sum(v is not None for x,v in cfg['request']['pool']),2)

    def test_tamper(self):
        self.submit()
        db=sqlite3.connect(self.path)
        try:
            db.execute("UPDATE jobs SET anchor='different'")
            db.commit()
        finally:db.close()
        with self.assertRaises(ContractError):self.rt.show(self.key)

    def test_exhausted(self):
        p=self.pending(limit=1)
        with self.assertRaises(ContractError):self.rt.retry(self.key,p['anchor'],lambda r:self.d)
        self.assertEqual(p,self.rt.show(self.key))

    def test_bad_limit(self):
        for limit in (False,0,17,1.0):
            with self.assertRaises(ContractError):self.submit(limit=limit)

    def test_bad_result(self):
        self.d['probes'].reverse()
        with self.assertRaises(ContractError):self.submit()
        self.assertIsNone(self.rt.show(self.key)['outputs'])

    def test_old_ticket(self):
        p=self.pending()
        fresh=self.rt.retry(self.key,p['anchor'],lambda r:self.d)
        with self.assertRaises(ContractError):self.rt._publish(self.key,p['anchor'],self.d)
        self.assertEqual(self.rt.show(self.key),fresh)

    def test_pending_retired(self):
        p=self.pending()
        retired=self.rt.withdraw(self.key,p['anchor'],'changed')
        with self.assertRaises(ContractError):self.rt._publish(self.key,p['anchor'],self.d)
        self.assertEqual(retired,self.submit())

    def test_racing_submissions(self):
        start=Barrier(4)
        calls=[]
        def worker(i):
            start.wait(timeout=10)
            def infer(r):
                calls.append(i)
                return self.d
            return self.submit(infer)
        with ThreadPoolExecutor(4) as pool:
            views=list(pool.map(worker,range(4)))
        self.assertEqual(len(calls),1)
        self.assertTrue(all(v['attempt']==1 for v in views))
        self.assertEqual(self.rt.show(self.key)['phase'],'complete')

    def test_race_with_late_completion(self):
        entered,release=Event(),Event()
        def slow(r):
            entered.set()
            if not release.wait(timeout=15):raise TimeoutError()
            return self.d
        with ThreadPoolExecutor(1) as pool:
            delayed=pool.submit(self.submit,slow)
            try:
                self.assertTrue(entered.wait(timeout=10))
                p=self.rt.show(self.key)
                v=self.rt.retry(self.key,p['anchor'],lambda r:self.d)
            finally:release.set()
            with self.assertRaises(ContractError):delayed.result()
        self.assertEqual(self.rt.show(self.key),v)

    def test_duplicate_retirement(self):
        done=self.submit()
        retired=self.rt.withdraw(self.key,done['anchor'],'superseded')
        with self.assertRaises(ContractError):self.rt.withdraw(self.key,retired['anchor'],'again')
        self.assertEqual(self.submit()['phase'],'withdrawn')

    def test_invalid_revision_precedes_reservation(self):
        with self.assertRaises(ContractError):self.submit(revision='')
        with self.assertRaisesRegex(ContractError,'unknown job'):self.rt.show(self.key)
