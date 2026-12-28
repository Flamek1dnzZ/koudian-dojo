import unittest
from core import *

class Rules(unittest.TestCase):
    def test_nine(self):
        h = parse('1112345678999m')
        self.assertEqual(waits(h), (list(range(2,9)), list(range(5,9))))
        self.assertIn('九莲宝灯', patterns(h+[4]))
    def test_special(self):
        self.assertIn('十三幺', patterns(parse('19m19p19s12345677z')))
        self.assertIn('豪七', patterns(parse('11112233445566m')))
    def test_bad(self):
        with self.assertRaises(ValueError):
            parse('11111m')
    def test_peng(self):
        out = analyse(dict(hand='789m337p3z', groups='6666s222p', offer='3p'))
        for s in ['碰','七筒','西','过']:
            self.assertIn(s,out)
    def test_lock(self):
        out = analyse(dict(hand='789m3z', groups='6666s222333p', locked=True))
        self.assertIn('西',out)
        self.assertNotIn('打出',out)
    def test_win(self):
        self.assertIn('自摸',analyse(dict(hand='444567p11z', groups='4444s111p',locked=True)))

    def test_conflict(self):
        self.assertIn('核实',analyse(dict(hand='444567p11z',groups='4444s111p',locked=True,hu=False)))
        self.assertIn('胡牌',analyse(dict(hand='789m3z',groups='6666s222333p',locked=True,hu=True)))
    def test_unknown(self):
        s=dict(hand='789m337p3z',groups='6666s222p',offer='3p',ready=[None,False,True])
        self.assertIn('未知',analyse(s))
