"""Behavioral checks at the same conversation boundary used by local chat."""
import unittest
from julius.conversation import respond, initial


class English(unittest.TestCase):
    def setUp(self):
        self.state=initial()

    def ask(self,text,kind=None):
        answer=respond(self.state,text)
        if kind:
            self.assertEqual(answer['kind'],kind,answer)
        return answer['text']

    def test_precedence(self):
        self.assertEqual(self.ask('What is 12 minus 3 times 5?'),'-3')
        self.assertEqual(self.ask('Calculate five divided by two.'),'5/2')
        self.assertIn('undefined',self.ask('6/0'))

    def test_reverse(self):
        self.assertEqual(self.ask('Subtract 3 from 21.'),'18')

    def test_stock(self):
        self.assertEqual(self.ask('I had 20 pins. I sold 6 and bought two. How many remain?'),'16 pins.')
        self.assertIn('20 - 6 + 2',self.ask('Why?'))

    def test_wrong_units(self):
        self.ask('I had 20 pins and sold 6 apples. How many remain?','Clarification')

    def test_negative(self):
        self.ask('I had two pins and sold 6. How many remain?','Clarification')

    def test_owner(self):
        self.ask('Ada had two pins and sold one. How many do I have?','Clarification')

    def test_clock(self):
        self.assertEqual(self.ask('What time is 18 minutes after 11:55 pm?'),'12:13 am (+1 day offset)')
        self.assertEqual(self.ask('What time is an hour before 09:00?'),'08:00')
        self.assertEqual(self.ask('What time is 1 hour before 09:00?'),'08:00')

    def test_departure(self):
        self.assertEqual(self.ask('We must arrive by 7:15 am. It takes 30 minutes. When should we leave?'),'6:45 am')
        self.ask('It is 7:15 am. It takes 30 minutes. When should we leave?','Clarification')

    def test_report(self):
        self.ask('Kay put a tag in a bag and left. Ben moved it to the car.')
        self.ask('Ben told Kay the tag is in the shed.','Clarification')
        self.assertIn('bag',self.ask('Where does Kay think the tag is?'))
        self.ask('Ben told Kay the tag is in the car.','Scene')
        self.assertIn('car',self.ask('Where does Kay think the tag is?'))

    def test_wrong_time(self):
        self.ask('What time is 3 minutes after 26:15?','Clarification')
        self.ask('What time is 3 minutes or 8 minutes after 06:15?','Clarification')

    def test_tie(self):
        answer=self.ask('Walking takes 1 hour. Cycling takes 60 minutes. Which is quicker?','Duration comparison')
        self.assertIn('walking or cycling',answer.lower())

    def test_inverse(self):
        self.assertEqual(self.ask('Ari is younger than Bo. Bo is younger than Kim. Who is oldest?'),'Kim.')

    def test_disjoint(self):
        self.ask('A beat B. C beat D. Who won?','Clarification')

    def test_cycle(self):
        self.ask('A beat B. B beat C. C beat A. Who won?','Conflict')
        self.assertIn('b beat c',self.ask('Why?'))

    def test_mixed(self):
        self.ask('Ari is older than Bo. Bo is taller than Kim. Who is oldest?','Clarification')

    def test_nesting(self):
        self.ask('I placed a pen in a box. I moved the box into a crate. I moved the crate to Rome.')
        self.assertIn('rome',self.ask('Where is my pen?'))
        self.assertIn('pen → box → crate → rome',self.ask('Why?'))
        self.ask('I moved the crate into the pen.','Clarification')
        self.assertIn('rome',self.ask('Where is the pen?'))

    def test_view(self):
        self.ask('Ray hid a ring in a tin and left.')
        self.ask('Liz moved it to a bag.')
        self.ask('Ray returned.')
        self.assertIn('tin',self.ask('Where does Ray think the ring is?'))
        self.assertIn('bag',self.ask('Where is the ring?'))
        self.ask('Liz moved the ring to a desk.')
        self.assertIn('desk',self.ask('Where would Ray look for the ring?'))
        self.ask('Clear scene')
        self.ask('Where is the ring?','Clarification')

    def test_temporary(self):
        self.assertIn('green',self.ask('Every zot is green. Rio is a zot. Is Rio green?','Inference'))
        self.assertFalse(self.state['facts'] or self.state['rules'])

    def test_pattern(self):
        self.assertIn('chirps',self.ask('A cold drum chirps. A hot drum buzzes. A cold lid chirps. A hot lid buzzes. What does a cold mop do?','Pattern'))
        self.assertIn('buzzes',self.ask('What does a hot mop do?','Pattern'))
        self.assertIn('examples',self.ask('Why?'))

    def test_competing(self):
        self.ask('A cold drum chirps. A hot lid buzzes. What does a cold lid do?','Clarification')

    def test_conflicting(self):
        self.ask('A cold drum chirps. A cold drum buzzes. What does a cold drum do?','Clarification')

    def test_fit(self):
        template='The cart cannot pass through the gate because it is too {0}. What is too {0}?'
        self.assertIn('gate',self.ask(template.format('narrow')))
        self.assertIn('cart',self.ask(template.format('wide')))

    def test_contents(self):
        self.assertIn('No tea',self.ask('When we tilt an empty jug, can tea spill?'))
        self.assertIn('seal',self.ask('When we tilt a sealed jug, can tea spill?'))
        self.ask('When we tilt a full jug, can tea spill?','Clarification')

    def test_pronoun(self):
        r=self.ask('Kim left a book for Jo. They left. Who left?','Clarification')
        self.assertIn('Kim or Jo',r)
        self.assertEqual(r,self.ask('What detail do you need?'))

    def test_praise(self):
        self.assertIn('praise',self.ask('Excellent. Tim broke a world record.'))
        self.ask('Actually, I am disappointed.','Correction')
        self.assertIn('disappointed',self.ask('How do I feel?'))

    def test_intent(self):
        self.assertIn('pass the salt',self.ask('He asks, "Could you pass the salt?" What does he mean?','Request'))

    def test_causality(self):
        self.assertIn('does not establish',self.ask('Whenever I sing it rains. Does singing cause rain?'))

    def test_select(self):
        self.assertEqual(self.ask('Return only the second item: red, New York, plum.'),'New York')

    def test_unknown(self):
        self.ask('How many leaves are left outside?','Clarification')
        self.assertFalse(self.state['facts'])
