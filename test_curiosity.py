import unittest,tempfile,json
from fractions import Fraction
from pathlib import Path
from julius.curiosity import DOMAIN,select,library,gain
from julius.core import ContractError
from julius.questions import Questions
from julius.modes import create
from study23 import switch,ROOT,examples,CTX
from compare import read
from study24 import world


class Selection(unittest.TestCase):
    def test_count(self):
        self.assertEqual(library()[0].bit_count(),4524)

    def test_full(self):
        self.assertEqual(select([(x,x[1]) for x in DOMAIN])['reason'],'identified')

    def test_impossible(self):
        self.assertEqual(select([(x,sum(x)%2) for x in DOMAIN])['reason'],'inconsistent')

    def test_blocked(self):
        self.assertEqual(select([],DOMAIN[:8],DOMAIN[8:])['reason'],'no_distinguishing_input')

    def test_scratch(self):
        d=select([])
        self.assertIn(d['question'],DOMAIN)
        self.assertEqual(sum(d['votes']),4524)

    def test_protected(self):
        for m in ('intrinsic','directed','split'):
            self.assertEqual(select([],DOMAIN[:63],method=m)['question'],DOMAIN[-1])

    def test_validate(self):
        with self.assertRaises(ContractError):select([(DOMAIN[1],True)])
        with self.assertRaises(ContractError):select([],DOMAIN,DOMAIN)
        with self.assertRaises(ContractError):select([],tolerate=True)

    def test_gain_independent(self):
        rows,t,_=world(241000,'majority')
        mask,cols=library()
        for x,y in rows:mask &= cols[x] if y else ~cols[x]
        q=select(rows,t,method='directed')['question']
        states=[i for i in range(mask.bit_length()) if mask>>i&1]
        def metrics(ids):
            ps=[Fraction(sum(cols[x]>>i&1 for i in ids),len(ids)) for x in t]
            return sum(p in (0,1) for p in ps),sum(p*(1-p) for p in ps)
        fixed,var=metrics(states)
        g,v=-fixed,var
        for y in (0,1):
            ids=[i for i in states if (cols[q]>>i&1)==y]
            f,w=metrics(ids)
            g+=Fraction(len(ids),len(states))*f
            v-=Fraction(len(ids),len(states))*w
        self.assertEqual(gain(mask,q,t)[:2],(g,v))

    def test_tolerance(self):
        rows=[(x,x[0]^int(i==0)) for i,x in enumerate(DOMAIN)]
        self.assertEqual(select(rows,tolerate=1)['models'],1)


class Durable(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'q.sqlite3'
        create(self.path)
        self.db=Questions(self.path)
        switch(self.db,'exploratory')
        self.spec=json.loads((ROOT/'example24.json').read_bytes())

    def start(self):
        return self.db.start('q',self.spec,self.db.status()['anchor'])

    def reply(self,v,y):
        return self.db.answer('q',v['anchor'],v['source'],y,self.db.status()['anchor'])

    def test_reopen(self):
        v=self.start()
        self.assertEqual(Questions(self.path).inspect('q'),v)
        self.assertEqual(self.db.status()['spent']['exploratory'],1)
        self.assertEqual(self.reply(v,0)['used'],2)

    def test_stale(self):
        v=self.start()
        current=self.reply(v,0)
        with self.assertRaises(ContractError):self.reply(v,1)
        self.assertEqual(current,self.db.inspect('q'))

    def test_wrong_source(self):
        v=self.start()
        with self.assertRaises(ContractError):self.reply(dict(v,source='v2'),1)
        self.assertEqual(v,self.db.inspect('q'))

    def test_budget(self):
        v=self.start()
        for y in (0,1,1,0):v=self.reply(v,y)
        self.assertEqual(v['decision']['reason'],'budget')
        self.assertEqual(self.db.status()['mode'],'resting')
        self.assertEqual(self.db.status()['spent']['exploratory'],4)

    def test_rest(self):
        v=self.start()
        switch(self.db,'resting')
        with self.assertRaises(ContractError):self.reply(v,1)
        switch(self.db,'exploratory')
        self.assertEqual(v,self.db.inspect('q'))

    def test_reject_labels(self):
        self.spec['answers']=[0]
        with self.assertRaises(ContractError):self.start()

    def test_job_retired(self):
        switch(self.db,'resting')
        switch(self.db,'interactive')
        k,r=next(examples())
        d=read(ROOT/'fresh20.gz')[k]
        v=self.db.submit({k:r},lambda _:d,self.db.status()['anchor'],**CTX)[k]
        switch(self.db,'resting')
        switch(self.db,'exploratory')
        self.spec=dict(source='host-v1',job=k)
        self.start()
        self.db.withdraw(k,v['anchor'],'retire')
        with self.assertRaises(ContractError):self.db.inspect('q')

    def test_duplicate(self):
        self.start()
        with self.assertRaises(ContractError):self.start()
        self.assertEqual(self.db.status()['spent']['exploratory'],1)
