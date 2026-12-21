import json,sqlite3,tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event,Barrier
from julius.core import ContractError
from julius.runtime import Runtime,prepare
from julius.modes import create,Modes,REST
from study23 import CTX,ROOT,read,examples,switch


class ModeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'state.sqlite3'
        create(self.path,2)
        self.m=Modes(self.path)
        self.k,self.r=next(examples())
        self.d=read(ROOT/'fresh20.gz')[self.k]
        self.calls=[]

    def infer(self,r):
        self.calls.append(r)
        return self.d

    def anchor(self):return self.m.status()['anchor']

    def submit(self,key='A'):
        return self.m.submit({key:self.r},self.infer,self.anchor(),**CTX)[key]

    def test_old_runtime_cannot_dispatch(self):
        with self.assertRaises(ContractError):Runtime(self.path).submit('A',self.r,self.infer,**CTX)
        self.assertFalse(self.calls)

    def test_rest(self):
        self.assertEqual(self.m.status()['mode'],REST)
        with self.assertRaises(ContractError):self.submit()
        with self.assertRaises(ContractError):self.m.retry('A','fake',self.infer,self.anchor())
        self.assertFalse(self.calls)

    def test_epoch(self):
        initial=self.anchor()
        switch(self.m,'interactive')
        switch(self.m,REST)
        with self.assertRaises(ContractError):self.m.switch('accelerated',initial)

    def test_fenced(self):
        switch(self.m,'interactive')
        cfg=prepare(self.r,'x','v','y',2)
        reservation=self.m._reserve([('A',cfg,None)],self.anchor())
        switch(self.m,REST)
        switch(self.m,'interactive')
        with self.assertRaises(ContractError):self.m._dispatch(*reservation,self.infer)
        self.assertFalse(self.calls)
        self.assertEqual(self.m.status()['spent']['interactive'],1)

    def test_charge_and_grant(self):
        switch(self.m,'interactive')
        self.submit()
        self.submit()
        self.assertEqual(len(self.calls),1)
        switch(self.m,REST)
        switch(self.m,'interactive')
        self.submit('B')
        self.assertEqual(self.m.status()['mode'],REST)
        with self.assertRaises(ContractError):switch(self.m,'interactive')
        self.m.grant('interactive',1,self.anchor())
        switch(self.m,'interactive')
        self.submit('C')
        self.assertEqual(self.m.status()['spent']['interactive'],3)

    def test_bad_grants(self):
        for n in (True,-1,0):
            with self.assertRaises(ContractError):self.m.grant('interactive',n,self.anchor())
        switch(self.m,'interactive')
        with self.assertRaises(ContractError):self.m.grant('interactive',2,self.anchor())

    def test_no_questions(self):
        switch(self.m,'exploratory')
        q=self.m.explore('numbers',[(1,2)],[(3,4)],self.anchor())
        self.assertIsNone(q)
        self.assertEqual(self.m.status()['mode'],REST)

    def test_duplicate_input(self):
        switch(self.m,'exploratory')
        with self.assertRaises(ContractError):self.m.explore('numbers',[(1,2)],[(1,2)],self.anchor())

    def test_question(self):
        switch(self.m,'exploratory')
        q=self.m.explore('numbers',[(1,2)],[(3,4),(-3,2,1)],self.anchor())
        self.assertEqual(q['index'],1)
        self.assertEqual(Modes(self.path).status()['last_question']['index'],1)
        self.assertFalse(self.calls)

    def test_trial(self):
        switch(self.m,'experimental')
        v=self.submit()
        with self.assertRaises(ContractError):self.m.show('A')
        truth=json.loads((ROOT/'example-bits-answers.json').read_bytes())
        out=self.m.judge('A',v['anchor'],truth,self.anchor())
        self.assertEqual(out['scores']['combined']['wrong'],0)
        self.assertEqual(v,self.m.show('A',True))
        self.m.withdraw('A',v['anchor'],'obsolete',True)
        self.assertNotIn('last_review',self.m.status())

    def test_no_early_score(self):
        switch(self.m,'experimental')
        v=self.submit()
        with self.assertRaises(ContractError):self.m.judge('A',v['anchor'],[0],self.anchor())
        self.assertEqual(self.m.status()['spent']['experimental'],1)

    def test_index(self):
        switch(self.m,'interactive')
        v=self.submit()
        switch(self.m,REST)
        switch(self.m,'consolidation')
        s=self.m.consolidate(self.anchor())
        self.assertEqual(s['entries'][0][1],v['anchor'])
        self.m.withdraw('A',v['anchor'],'old')
        self.assertIsNone(self.m.status()['summary'])
        self.assertEqual(self.m.consolidate(self.anchor())['complete'],0)

    def test_disallowed_dispatch(self):
        for mode in ('exploratory','consolidation'):
            switch(self.m,mode)
            with self.assertRaises(ContractError):self.submit()
            switch(self.m,REST)
        self.assertFalse(self.calls)

    def test_parallel_execution(self):
        switch(self.m,'accelerated')
        b=Barrier(2)
        def paired(r):
            b.wait(timeout=10)
            return self.d
        v=self.m.submit({'A':self.r,'B':self.r},paired,self.anchor(),**CTX)
        self.assertEqual(len(v),2)
        self.assertEqual(self.m.status()['mode'],REST)

    def test_pair_budget(self):
        switch(self.m,'accelerated')
        self.submit()
        with self.assertRaises(ContractError):
            self.m.submit({'B':self.r,'C':self.r},self.infer,self.anchor(),**CTX)
        with self.assertRaises(ContractError):self.m.show('B')
        self.assertEqual(self.m.status()['spent']['accelerated'],1)

    def test_pair_rollback(self):
        switch(self.m,'accelerated')
        def bad(r):return self.d if r['domain']=='bits' else {}
        with self.assertRaises(ContractError):
            self.m.submit(dict(list(examples())[:2]),bad,self.anchor(),**CTX)
        for k,r in list(examples())[:2]:
            self.assertEqual(self.m.show(k)['phase'],'pending')
        self.assertEqual(self.m.status()['spent']['accelerated'],2)

    def test_rest_during_worker(self):
        switch(self.m,'interactive')
        entered,release=Event(),Event()
        def busy(r):
            entered.set()
            if not release.wait(10):raise TimeoutError()
            return self.d
        with ThreadPoolExecutor(2) as workers:
            task=workers.submit(self.m.submit,{'A':self.r},busy,self.anchor(),**CTX)
            try:
                self.assertTrue(entered.wait(10))
                anchor=self.anchor()
                rest=workers.submit(self.m.switch,REST,anchor)
                self.assertFalse(rest.done())
            finally:release.set()
            task.result()
            self.assertEqual(rest.result()['mode'],REST)
        self.assertEqual(self.m.show('A')['phase'],'complete')

    def test_corrupt_control(self):
        db=sqlite3.connect(self.path)
        try:
            db.execute("UPDATE control SET anchor='bad'")
            db.commit()
        finally:db.close()
        with self.assertRaises(ContractError):self.m.status()
