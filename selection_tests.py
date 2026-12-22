import json
import unittest
from unittest.mock import patch
from julius.selection import STRATEGIES,choose,combine,partitions,predict,select
from run_neural import checkpoint
from run_select import run
from selection_audit import case


class Selection(unittest.TestCase):
    def setUp(self):
        self.rows,self.req,self.inputs,_=case(1038,'signed')
        self.state=checkpoint(dict(format='plastic-1',source='a',rows=self.rows[:-10]))
        self.stub=dict(probes=[1,3],decisions=[dict(status='none',direct=None,
                                                  julius=None,combined=None)]*8)

    def test_split(self):
        seen=[]
        for fit,valid in partitions(self.rows):
            self.assertFalse({tuple(x) for x,y in fit}&{tuple(x) for x,y in valid})
            seen.extend(valid)
        self.assertEqual(sorted(seen),sorted(self.rows))
        with self.assertRaises(ValueError):
            select(self.rows+self.rows[:1],32)

    def test_loss_and_tie(self):
        tally={k:dict(correct=5,wrong=1,held=4) for k in STRATEGIES}
        self.assertEqual(choose(tally),'abstain')
        for k in ('neural','linear'):
            tally[k]=dict(correct=6,wrong=1,held=3)
        self.assertEqual(choose(tally),'linear')
        tally['threshold']=dict(correct=2,wrong=0,held=8)
        self.assertEqual(choose(tally),'linear')
        tally['threshold']=dict(correct=3,wrong=0,held=7)
        self.assertEqual(choose(tally),'threshold')

    def test_agreement(self):
        self.assertEqual(combine([0.,.9,-.7]),0.)
        self.assertEqual(combine([-.9,-.6,.2]),-.6)
        self.assertEqual(combine([-.9,.1]),0.)

    def test_selection(self):
        for family,expected in [('signed','threshold'),('paired','pair'),('random','abstain')]:
            rows,_,_,_=case(1038,family)
            choice,tally=select(rows,32)
            self.assertEqual(choice,expected)
            self.assertEqual((choice,tally),select(rows[::-1],32))
            self.assertTrue(all(sum(r.values())==60 for r in tally.values()))

    def test_refit_matches_screen(self):
        values=predict(self.rows,self.inputs[:24],32)
        for name in STRATEGIES:
            self.assertEqual(values[name],predict(self.rows,self.inputs[:24],32,name)[name])

    def test_frozen_choice(self):
        with patch('run_select.infer',return_value=self.stub):
            a,state=run(self.req,'a',self.state,32)
            self.assertTrue(a['audit_pass'])
            self.req['audit'][0][1]^=1
            with patch('run_select.predict',wraps=predict) as fit:
                b,other=run(self.req,'a',self.state,32)
                self.assertEqual(fit.call_count,1)
            self.assertFalse(b['audit_pass'])
            self.assertEqual(b['experimental'],[None]*8)
            for k in ('strategy','validation','scores'):
                self.assertEqual(a[k],b[k])
            self.assertEqual(state,other)
            self.req['targets'].reverse()
            c,_=run(self.req,'a',self.state,32)
            self.assertEqual(b['strategy'],c['strategy'])
            self.assertEqual(b['scores'][::-1],c['scores'])

    def test_transfer_and_scope(self):
        with self.assertRaises(ValueError):
            run(self.req,'wrong',self.state,32)
        with patch('run_select.infer',return_value=self.stub):
            a,state=run(self.req,'a',self.state,32)
            b,_=run(self.req,'a',json.loads(json.dumps(state)),32)
            self.assertEqual(a,b)
            self.req['targets'][0]=self.rows[0][0]
            with self.assertRaises(ValueError):
                run(self.req,'a',self.state,32)

    def test_live(self):
        a,_=run(self.req,'a',self.state,32)
        self.assertEqual(a['rows'],60)
        for d,v in zip(a['baseline']['decisions'],a['experimental'],strict=True):
            if d['status']=='conflict' or any(d[k] is not None for k in ('combined','direct','julius')):
                self.assertEqual(v,d['combined'])
