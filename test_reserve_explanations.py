import unittest
from copy import deepcopy

from core import code, parse
from curriculum import explanation
from dojo import Lesson, question


class ReserveExplanations(unittest.TestCase):
    def compare(self,hand,best,split):
        q=Lesson(dict(hand=code(parse(hand)),wall=83,ready=[False]*3))
        keep,discard=parse(best+split)
        self.assertEqual(q.best,keep)
        self.assertFalse(q.correct(discard))
        before=deepcopy(q.routes)
        row=dict(alternative=discard,trained=keep)
        note=explanation(q,row)
        self.assertIn('暗刻',note)
        self.assertIn('第四张',note)
        self.assertIn('不计等杠',note)
        self.assertIn('不计等杠',q.explain(discard))
        self.assertEqual(before,q.routes)
        return note

    def test_reserve_overrides_four_extra_outs(self):
        note=self.compare('26m55567p33577s1z4m','6p','5p')
        self.assertIn('78 张',note)
        self.assertIn('82 张',note)
        self.assertIn('打五筒领先',note)

    def test_reserve_breaks_tie_with_rounding_noise(self):
        note=self.compare('3345m137p23668s5z3m','1p','3m')
        self.assertIn('两路同分',note)

    def test_reserve_is_not_decisive(self):
        note=self.compare('13477m35p122239s5p','1s','2s')
        self.assertIn('打一条仍领先',note)
        note=self.compare('99m33345p13579s1z8m','1z','3p')
        self.assertIn('打东仍领先',note)
        self.assertIn('2 向听',note)
        self.assertIn('3 向听',note)

    def test_no_claim_when_fourth_is_visible_or_direct_win_available(self):
        q=Lesson(question('留杠',2))
        self.assertNotIn('不计等杠',q.explain(q.best))
        self.assertIn('已经可见',q.explain(q.best))
        q=Lesson(question('牌效',2))
        self.assertTrue(q.routes[q.best]['ron'])
        self.assertNotIn('不计等杠',q.explain(q.best))
