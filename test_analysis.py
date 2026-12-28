import unittest
from core import parse,analyse,dist


class HandShapes(unittest.TestCase):
    def test_complete(self):
        import random
        from core import complete
        rng=random.Random(864)
        cases=[parse(s) for s in ('19m19p19s12345677z','19m19p19s1234567z5s',
                                     '11112233445566m','123456789m11p','555m11p','11123456789999m')]
        for n in [2,5,8,11,14]:
            cases.extend(rng.sample(list(range(34))*4,n) for _ in range(100))
        for h in cases:
            self.assertEqual(complete(h),dist(h)==-1,h)


class Kong(unittest.TestCase):
    def plan(self,hand,**extras):
        p={}
        verdict=analyse(dict(hand=hand,**extras),p)
        return verdict,p

    def test_hidden_and_blocked(self):
        h='555m123789p3467s'
        v,p=self.plan(h,wall=68)
        self.assertIn('五万',v)
        self.assertIn('五万',p['kong'])
        self.assertNotIn('kong',self.plan(h,public='5m')[1])
        self.assertNotIn('kong',self.plan(h,locked=True)[1])
        self.assertNotIn('kong',self.plan(h,wall=0)[1])
        self.assertIn('暗杠',self.plan('5555m123789p3467s',wall=54)[1]['kong'])
        self.assertIn('明杠',self.plan(h,offer='5m',wall=54)[1]['kong'])
        self.assertIn('补杠',self.plan('5m123789p3467s',groups='555m',wall=54)[1]['kong'])

    def test_preserving_triplet(self):
        from core import kong_value
        from collections import Counter
        seen=Counter(parse('555m'))
        early=kong_value(4,seen,68)
        self.assertGreater(early,0)
        self.assertGreater(early,kong_value(4,seen,8))
        self.assertGreater(kong_value(7,Counter(parse('888m')),68),early)
        self.assertEqual(kong_value(4,Counter(parse('5555m')),68),0)
        self.assertEqual(kong_value(4,seen,0),0)
        h='22344555799m122p'
        p=self.plan(h,wall=68)[1]
        self.assertEqual(p['choices'][0]['tile'],9)
        self.assertIn('五万',p['kong'])
        late=self.plan(h,wall=4)[1]
        self.assertEqual(late['choices'][0]['tile'],4)
        self.assertNotIn('kong',late)
        win=self.plan('345556m789p23466s',wall=68)[1]
        self.assertEqual(win['choices'][0]['tile'],4)
        self.assertTrue(win['choices'][0]['ron'])
        self.assertNotIn('kong',win)
