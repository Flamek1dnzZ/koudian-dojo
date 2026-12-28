import tkinter as tk
import unittest
from unittest.mock import patch

from core import name,parse
from dojo import Book,Lesson,question


class DefenseLessonTests(unittest.TestCase):
    def test_pairs_change_only_ready_flags(self):
        for i in range(0,18,2):
            with self.subTest(pair=i//2):
                danger,calm=[question('攻防',n) for n in (i,i+1)]
                self.assertTrue(any(danger['ready']))
                self.assertEqual(dict(danger,ready=[False]*3),calm)
                guard,attack=Lesson(danger),Lesson(calm)
                self.assertNotEqual(guard.best,attack.best)
                self.assertEqual(guard.risk_alternative,attack.best)
                self.assertIsNone(attack.risk_alternative)
                self.assertTrue(guard.correct(guard.best))
                self.assertFalse(guard.correct(attack.best))
                for t in guard.routes:
                    self.assertEqual(guard.routes[t]['effective'],attack.routes[t]['effective'])
                    self.assertAlmostEqual(guard.routes[t]['score']+guard.routes[t]['penalty'],
                                           attack.routes[t]['score'])

    def test_concrete_cost_and_confirmed_seats(self):
        for i,seats,sacrifice in [(0,'上家',6),(2,'对家',4),(4,'上家、下家',3)]:
            with self.subTest(pair=i//2):
                q=Lesson(question('攻防',i))
                base=Lesson(question('攻防',i+1))
                self.assertEqual(q.routes[base.best]['count']-q.routes[q.best]['count'],sacrifice)
                for pick in (q.best,base.best):
                    why=q.explain(pick)
                    for text in (seats,name(q.best),name(base.best),'少 %d 张'%sacrifice,'六点'):
                        self.assertIn(text,why)
                self.assertIn('均未听',base.explain(base.best))
                self.assertIn('多 %d 张'%sacrifice,base.explain(base.best))

    def test_claim_routes_keep_distinct_waits(self):
        q=Lesson(question('攻防',2))
        self.assertEqual(q.routes[q.best]['ron'],parse('8s'))
        self.assertEqual(q.routes[q.risk_alternative]['ron'],parse('69m'))
        self.assertIn('仍可报听',q.explain(q.best))

    def test_no_assumed_switch_on_unknown_or_tied_scores(self):
        q=Lesson(dict(question('攻防',0),ready=[None,None,None]))
        self.assertIsNone(q.risk_alternative)
        self.assertNotIn('已听',q.explain(q.best))
        self.assertNotIn('均未听',q.explain(q.best))
        plain=Lesson(question('牌效',1))
        self.assertIsNone(plain.risk_alternative)
        self.assertIn('六点',plain.explain(33))
        tied=Lesson(question('实局选题',0))
        self.assertTrue(tied.correct(tied.choices[1]))
        self.assertIsNone(tied.risk_alternative)

    def test_ui_shows_counterfactual_only_after_answer(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'))
        ui.begin('攻防')
        q=ui.lesson
        four, six=parse('4p6m')
        self.assertEqual(q.best,four)
        self.assertNotIn(six,q.choices)
        self.assertNotIn('六万',ui.prompt.cget('text'))
        self.assertNotIn('少 6 张',ui.notice.cget('text'))
        with patch.object(ui,'route',wraps=ui.route) as show:
            ui.answer(four)
            self.assertEqual(show.call_args.args[1:3],('不计风险',six))
            self.assertIn('少 6 张',ui.prompt.cget('text'))
            self.assertIn('次选打五条',ui.result.winfo_children()[-1].cget('text'))
            ui.answer(six)
            self.assertEqual(show.call_args.args[1:3],('参考首选',four))
            self.assertEqual(ui.book.stats(),(1,1,0))
        ui.advance()
        self.assertFalse(ui.answered)
        ui.answer(four)
        self.assertEqual(ui.book.stats(),(2,1,1))
        ui.review(True)
        self.assertEqual(ui.lesson.best,six)
        ui.answer(six)
        self.assertEqual(ui.book.stats(),(3,2,0))

    def test_short_window_shows_full_result_once(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'))
        root.geometry('930x580+24000+24000')
        ui.begin('攻防')
        root.deiconify()
        root.update()
        ui.answer(ui.lesson.best)
        root.update()
        self.assertAlmostEqual(ui.canvas.yview()[1],1,places=2)
        self.assertTrue(ui.buttons[0].winfo_rooty()>=ui.canvas.winfo_rooty())
        ui.canvas.yview_moveto(0)
        ui.answer(ui.lesson.risk_alternative)
        root.update()
        self.assertAlmostEqual(ui.canvas.yview()[0],0,places=2)
        ui.advance()
        root.update()
        self.assertAlmostEqual(ui.canvas.yview()[0],0,places=2)
