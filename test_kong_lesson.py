import tkinter as tk
import unittest
from copy import deepcopy
import dojo
from core import analyse


class KongDecision(unittest.TestCase):
    def test_blocked_shape_cannot_justify_kong(self):
        state=dict(hand='5555m123789p3466s',wall=47)
        panel={}
        analyse(state,panel)
        self.assertNotIn('kong_action',panel)
        self.assertIn('暂缓',panel['kong'])
        q=dojo.lesson_for(dict(state,scene='牌桌'))
        self.assertTrue(q.correct(dojo.DEFER))
        self.assertEqual(q.after['effective'],{})
        self.assertEqual(q.before['count'],19)
        self.assertIn('六点',q.explain(dojo.KONG))

    def test_draw_before_replacement_has_no_extra_tile(self):
        q=dojo.lesson_for(dict(scene='牌桌',hand='5555m123789p3467s',wall=44))
        self.assertEqual(q.kind,'暗杠')
        self.assertEqual(q.target,4)
        self.assertEqual(q.after['effective'],{19:4,20:3,21:3,22:4})
        self.assertEqual(q.before['count'],14)
        self.assertEqual(q.before['discard'],4)
        self.assertTrue(q.correct(dojo.KONG))
        self.assertIn('补牌',q.explain(dojo.KONG))

    def test_add_kong_and_public_stock(self):
        s=dict(scene='牌桌',hand='5m123789p3467s',groups='555m',wall=44,
               public='2s',rivers=['2s','3s',''],exposed=['','','555s'])
        original=deepcopy(s)
        q=dojo.lesson_for(s)
        self.assertEqual(q.kind,'补杠')
        self.assertEqual(q.after['effective'],{19:2,20:2,21:3,22:1})
        self.assertEqual(s,original)
        self.assertTrue(q.correct(dojo.KONG))
        with self.assertRaises(ValueError):
            q.correct(4)

    def test_reduce_live_outs(self):
        q=dojo.lesson_for(dict(scene='牌桌',hand='111122334466m99s'))
        self.assertEqual((q.before['count'],q.after['count']),(6,4))
        self.assertEqual(q.before['discard'],3)
        self.assertFalse(q.correct(dojo.KONG))
        self.assertIn('2 张',q.explain(dojo.KONG))

    def test_only_claim_tile_exhausted(self):
        state=dict(scene='牌桌',hand='5555m123789p4566s',rivers=['6s','','6s'])
        q=dojo.lesson_for(state)
        self.assertIn('已见四张',q.explain(dojo.DEFER))
        self.assertEqual(q.after['count'],0)
        self.assertTrue(q.correct(dojo.DEFER))
        # 第四张由对手打出时，明杠同样需要检查接炮口库存。
        offered=dict(state,hand='555m123789p4566s',offer='5m')
        panel={}
        analyse(offered,panel)
        self.assertNotIn('kong_action',panel)
        analyse(dict(offered,rivers=['6s','','']),panel)
        self.assertEqual(panel['kong_action']['kind'],'明杠')

    def test_invalid_or_ambiguous_cases(self):
        state=dict(kong_quiz=True,hand='5555m123789p3467s')
        for change in (dict(locked=True),dict(hu=True),dict(unknown_melds=1),
                       dict(wall=0),dict(hand_only=True),dict(offer='1m'),
                       dict(hand='555m123789p34678s'),dict(public='5m'),
                       dict(hand='5555m1111p345678s'),dict(scene='大厅')):
            with self.subTest(change=change),self.assertRaises(ValueError):
                dojo.lesson_for(dict(state,**change))
        old=dojo.Lesson(dict(hand=state['hand']))
        self.assertIsInstance(dojo.lesson_for(old.state),dojo.Lesson)
        self.assertIsInstance(dojo.lesson_for(dict(scene='牌桌',hand=state['hand'],wall=0)),dojo.Lesson)

    def test_question_bank_and_history(self):
        self.assertIn('开杠判断',dojo.THEMES)
        kinds=set()
        for n in range(6):
            q=dojo.lesson_for(dojo.question('开杠判断',n))
            kinds.add((q.kind,q.best))
            panel={}
            analyse(q.state,panel)
            self.assertEqual('kong_action' in panel,q.best==dojo.KONG)
        self.assertEqual(kinds,{(k,p) for k in ('暗杠','补杠') for p in (dojo.KONG,dojo.DEFER)})
        book=dojo.Book(':memory:')
        self.addCleanup(book.close)
        q=dojo.lesson_for(dojo.question('开杠判断',0))
        book.record(q,dojo.DEFER,'开杠判断')
        item=book.recent(True)[0]
        self.assertEqual(dojo.pick_name(item['pick']),'暂缓')
        restored=dojo.lesson_for(item['state'])
        self.assertEqual(restored.key,q.key)
        book.record(restored,dojo.KONG,'错题重练')
        self.assertEqual(book.stats(),(2,1,0))

    def test_ui_click_and_retry(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,dojo.Book(':memory:'))
        ui.begin('开杠判断')
        self.assertFalse(ui.answered)
        self.assertNotIn('14 张',ui.prompt.cget('text'))
        ui.buttons[0].invoke()
        self.assertEqual(ui.book.stats(),(0,0,0))
        ui.moves[dojo.DEFER].invoke()
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.moves[dojo.KONG].invoke()
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.review(True)
        ui.moves[dojo.KONG].invoke()
        self.assertEqual(ui.book.stats(),(2,1,0))
        self.assertIn('补牌',ui.prompt.cget('text'))
        ui.review(False)
        ui.begin('碰或过')
        ui.moves[dojo.PENG].invoke()
        self.assertEqual(ui.book.stats(),(3,2,0))
