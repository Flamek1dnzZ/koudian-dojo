import unittest
from collections import Counter
from strategy import simulate
from core import parse,analyse

class Threats(unittest.TestCase):
    def test_constraints(self):
        seen=Counter(parse('1111z123456789m'))
        x,n=simulate(seen,[[],[],[]],[True,False,None],[0,0,0])
        self.assertGreater(n,20)
        self.assertEqual(x[27],[0,0,0])
        self.assertTrue(all(v[1]==0 for v in x))
        self.assertTrue(all(x[j]==[0]*3 for j in range(5)))
        self.assertTrue(any(v[0] for v in x))
        self.assertEqual((x,n),simulate(seen,[[],[],[]],[True,False,None],[0,0,0]))
    def test_candidate(self):
        self.assertIn('推演',analyse(dict(hand='123456789m678p11z',ready=[True,None,False])))
    def test_model(self):
        self.assertIn('实验',analyse(dict(hand='123456789m678p11z',weights=[-3,0,0,0,0,0,-1])))
