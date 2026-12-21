from copy import deepcopy
from unittest import TestCase
from julius.core import ContractError
from julius.adapt import Selector,encode,compile_path,expand,single,validate,BUDGET
from julius.recency import Recent
from julius.reconstruct import DOMAIN,catalog
from worlds15 import suite


class AdaptTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stream=suite(153012)
        cls.data=[t[0] for t in cls.stream]

    def test_bijection(self):
        p=((0,1,2,8),(3,0,4,2),(5,2,3,4))
        self.assertEqual(set(compile_path(p)),set(DOMAIN))
        for x in DOMAIN:self.assertEqual(encode(encode(x,p),p[::-1]),x)

    def test_depth_cap(self):
        with self.assertRaises(ContractError):encode(DOMAIN[0],((0,1,2,8),)*4)

    def test_score_audit(self):
        data=validate(self.data[2])
        parent=((0,1,2,8),)
        values=expand(data,parent)
        for i in (0,1,7,93,330):
            p=parent+(catalog()[i],) if i else parent
            self.assertEqual(single(data,p),values[i])

    def test_invalid_cohort(self):
        for data in [[],self.data[1][:2],[[((1,)*6,False)]]*3,[[((0,)*6,1)]*2]*3]:
            with self.assertRaises(ContractError):Selector().decide(data)

    def test_raw_stop(self):
        decision=Selector().decide(self.data[0])
        self.assertEqual(decision['action'],'raw')
        self.assertEqual(decision['work'],331)

    def test_return(self):
        agent=Selector()
        initial=agent.decide(self.data[1])
        agent.decide(self.data[4])
        restored=agent.decide(self.data[1])
        self.assertEqual(initial['selected'],restored['selected'])
        self.assertEqual(restored['action'],'reuse')

    def test_raw_after_learning(self):
        agent=Selector()
        for group in self.data[:3]:agent.decide(group)
        result=agent.decide(self.data[-1])
        self.assertEqual(result['selected'],())
        self.assertTrue(result['after'])

    def test_direct_unaffected(self):
        agent=Selector('direct')
        for data in self.data[:4]:
            d=agent.decide(data)
            self.assertEqual(d['after'],())
            self.assertEqual(d['selected'],Recent(False).decide(data)['selected'])

    def test_adverse_budget(self):
        agent=Selector()
        for data in self.data:
            result=agent.decide(data)
            self.assertLessEqual(result['work'],BUDGET)
            self.assertLessEqual(len(result['after']),6)
            self.assertLessEqual(len(result['selected']),3)

    def test_no_future_state(self):
        x,y=Selector(),Selector()
        early=x.decide(self.data[1])
        other=deepcopy(self.data[1])
        self.assertEqual(y.decide(other),early)
        other[0].clear()
        self.assertEqual(x.decide(self.data[2]),y.decide(self.data[2]))

    def test_recent_limit(self):
        agent=Recent()
        for d in self.data:
            r=agent.decide(d)
            self.assertLessEqual(r['work'],993)
            self.assertEqual(len(r['scans']),len(set(r['scans'])))

    def test_impossible_fallback(self):
        labels=tuple((x,int(x==DOMAIN[0])) for x in DOMAIN)
        d=Selector().decide([labels]*3)
        self.assertEqual(d['action'],'fallback')
        self.assertEqual(d['after'],())

    def test_screen(self):
        from julius.screen import screen
        path=((0,1,2,8),)
        raw=[(x,x[0]^x[3]) for x in DOMAIN]
        hidden=[(x,encode(x,path)[0]^x[3]) for x in DOMAIN]
        self.assertEqual(screen(raw,path)['choice'],'raw')
        self.assertEqual(screen(hidden,path)['choice'],'recent')
        self.assertEqual(screen(raw,())['choice'],'raw')
