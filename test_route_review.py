import unittest
from copy import deepcopy
from unittest.mock import patch

from core import parse
from dojo import Lesson, question
from route_review import Review, river_clue


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.q=Lesson(question('攻防',0))
        self.four,self.five,self.six=parse('4p5s6m')

    def test_attack_and_ranked_alternatives_are_distinct(self):
        q=self.q
        before=deepcopy(q.routes)
        with patch('core.forecast',side_effect=AssertionError('二次抽样')):
            review=Review(q,self.four,self.six)
            self.assertEqual(review.default,self.six)
            self.assertIn('综合次选',review.labels[self.five])
            self.assertIn('纯进攻',review.labels[self.six])
            self.assertEqual(review.totals(self.six),(17,15,21))
            self.assertEqual(review.totals(self.five),(16,16,21))
            self.assertIn('二步牌效',review.summary(self.five))
            self.assertIn('34.11',review.summary(self.five))
            self.assertIn('31.61',review.summary(self.five))
            self.assertIn('风险多扣 15.0',review.summary(self.six))
            reason=''.join(review.risks(self.six))
            for keyword in ('上家','九万','七八万','六九万','单钓六万','10 / 96','四筒','6 点'):
                self.assertIn(keyword,reason)
            self.assertNotIn('%',reason)
        self.assertEqual(q.routes,before)
        self.assertIn('九万',q.explain(self.four))

    def test_counts_keep_the_discard_visible_and_identify_sources(self):
        r=Review(self.q,self.four,self.six)
        self.assertEqual(r.sources[5],{'手牌':2})
        self.assertEqual(r.sources[6],{'自己弃牌':1})
        self.assertEqual(r.sources[4],{'手牌':1,'下家弃牌':1})
        self.assertEqual(r.sources[26],{'手牌':2,'下家弃牌':1})
        self.assertEqual(r.sources[15],{'手牌':1,'上家弃牌':1})
        self.assertIn('手牌',r.deduction(5))
        self.assertIn('下家弃牌',r.deduction(4))
        for t in self.q.routes:
            route=self.q.routes[t]
            self.assertEqual(route['count'],sum(4-sum(r.sources[i].values()) for i in route['effective']))

    def test_exclusive_draw_example_reaches_live_wait(self):
        from core import complete
        r=Review(self.q,self.four,self.six)
        for a,b in [(self.four,self.six),(self.six,self.four)]:
            draw,discard,wins=r.next_example(a,b)
            self.assertIn(draw,self.q.routes[a]['effective'])
            self.assertNotIn(draw,self.q.routes[b]['effective'])
            self.assertTrue(wins)
            hand=self.q.hand.copy()
            hand.remove(a)
            hand.append(draw)
            hand.remove(discard)
            for t in wins:
                self.assertTrue(complete(hand+[t]))
                self.assertLess(sum(r.sources[t].values())+int(t==draw),4)
        self.assertIn('五万',''.join(r.rules(self.six)))

    def test_review_window_preserves_first_pick(self):
        import tkinter as tk
        from dojo_ui import Studio
        from dojo import Book
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'),self.q.state)
        self.assertIsNone(ui.open_details())
        ui.answer(self.four)
        view=ui.open_details()
        view.win.withdraw()
        self.assertIn('共用 17 + 独有 21 = 38 张',view.box.get('1.0','end'))
        view.select(self.five)
        self.assertIn('共用 16 + 独有 21 = 37 张',view.box.get('1.0','end'))
        self.assertEqual(ui.pick,self.four)
        self.assertEqual(ui.book.stats(),(1,1,0))

    def test_do_not_claim_unseen_waits_or_ready_flags(self):
        s=question('攻防',0)
        for update in (dict(ready=[None,False,False]),dict(ready=[False]*3),
                       dict(opened=[4,0,0]),dict(public='7777m'),dict(rivers=['','',''])):
            q=Lesson(dict(s,**update))
            self.assertNotIn('七八万',river_clue(q,self.six))
        q=Lesson(dict(s,public='2z7m3p1z66m'))
        self.assertNotIn('单钓六万',river_clue(q,self.six))
        self.assertIn('七八万',river_clue(q,self.six))

    def test_exposed_groups_blocked_routes_and_unknowns(self):
        q=Lesson(dict(hand='12345678m123p',groups='9999s',exposed=['111s','',''],
                      ready=[None,False,False],opened=[1,0,0]))
        review=Review(q,q.best,q.choices[1])
        self.assertEqual(review.sources[26],{'自己碰杠':4})
        self.assertEqual(review.sources[18],{'上家碰杠':3})
        self.assertNotIn('上家已听',''.join(review.risks(q.choices[1])))
        q=Lesson(question('牌效',1))
        review=Review(q,33,q.best)
        self.assertEqual(review.default,33)
        self.assertIn(q.routes[33]['blocked'],review.rule(33))
