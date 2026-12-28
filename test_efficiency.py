"""结构进张对照来自 mahjong-helper/util/shanten_search_test.go，许可见 third_party。"""
import unittest
from collections import Counter
from core import parse
from efficiency import structural, advances, speed_score

class Efficiency(unittest.TestCase):
    def test_local_limits(self):
        from core import waits
        self.assertEqual(waits(parse('123456789m1134s')),([22],[]))
        self.assertEqual(waits(parse('123456789m1145s')),([20,23],[23]))
        self.assertEqual(waits(parse('123456789m111p1z')),([27],[27]))
    def test_upstream(self):
        cases=[('1122334455667z',0,3),('123456789m1135s',0,4),('123456789m1134s',0,8),
               ('3456m3456s44456p',1,61),('123456789m1234z',2,12),('11357m13579p135s',3,32),
               ('5p',0,3),('1234p',0,6)]
        for hand,d,count in cases:
            h=parse(hand)
            self.assertEqual(sum(4-h.count(i) for i in structural(tuple(sorted(h)),d)),count,hand)

    def test_blocked(self):
        h=parse('123456789m1234z')
        self.assertNotIn(27,advances(h,2,Counter(h+parse('111z')))[0])
        h=parse('45689m23456s')
        a,s=advances(h,1,Counter(h+parse('7777m')))
        self.assertNotIn(6,a)
        exhausted=Counter({i:4 for i in range(34) if i>=27 or i%9>=5})
        a,s=advances(h,1,Counter(h)|exhausted)
        self.assertEqual(a,set())
        self.assertEqual(s,0)

    def test_same_outs(self):
        self.assertAlmostEqual(speed_score(1,1,2),100*(1-12/2048))
        self.assertEqual(speed_score(0,1,3),0)
