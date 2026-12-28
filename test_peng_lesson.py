import unittest
import tkinter as tk
from copy import deepcopy
from core import parse
import dojo


class PengLessons(unittest.TestCase):
    def test_replay_offer_counts_once(self):
        state=dojo.example_position('B-59')
        original=deepcopy(state)
        q=dojo.lesson_for(state)
        self.assertEqual(state,original)
        self.assertEqual(q.incoming,18)
        self.assertEqual(q.state['source'],2)
        self.assertTrue(q.correct(dojo.PENG))
        self.assertFalse(q.correct(dojo.PASS))
        self.assertEqual(q.after.best,19)
        self.assertEqual(q.after.routes[19]['ron'],[6])
        self.assertEqual(q.after.routes[19]['count'],4)
        self.assertEqual(q.keep['distance'],1)
        self.assertEqual(q.keep['count'],13)
        self.assertEqual(q.keep['effective'][18],1)
        self.assertNotIn(18,q.after.hand)
        self.assertEqual(parse(q.after.state['groups']),[18,18,18])
        self.assertIn('二条',q.explain(dojo.PASS))
        self.assertIn('七万',q.explain(dojo.PASS))

    def test_melds_and_exhausted_claim(self):
        state=dojo.example_position('example-2')
        q=dojo.lesson_for(state)
        self.assertEqual(q.after.hand,parse('789m7p3z'))
        self.assertEqual(parse(q.after.state['groups']),parse('6666s222333p'))
        self.assertEqual(q.after.routes[q.after.best]['ron'],parse('7p'))
        # 来牌和已有暗杠只计一次，七筒四张已见后不能宣称可报听。
        changed=dojo.lesson_for(dict(state,public=state['public']+'777p'))
        self.assertFalse(changed.after.routes[29]['ron'])
        self.assertFalse(changed.after.routes[29]['effective'])
        self.assertNotIn('可报听七筒',changed.explain(dojo.PENG))

    def test_keep_seven_pairs(self):
        q=dojo.lesson_for(dict(hand='112244557799m6p',offer='1m',source=0))
        self.assertTrue(q.correct(dojo.PASS))
        self.assertFalse(q.correct(dojo.PENG))
        self.assertIn('七对',q.explain(dojo.PENG))
        self.assertEqual(q.keep['effective'],{14:3})
        self.assertEqual(q.after.routes[q.after.best]['distance'],2)
        with self.assertRaises(ValueError):
            q.correct(0)

    def test_no_fabricated_options(self):
        s=dojo.example_position('B-59')
        for change in [dict(offer='3m'),dict(offer='1s2s'),dict(hu=True),dict(locked=True),
                       dict(unknown_melds=1),dict(hand_only=True),dict(source=4),dict(wall=0),
                       dict(scene='结算'),dict(hand='111s123456m789p1z')]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                dojo.lesson_for(dict(s,**change))
        self.assertIsInstance(dojo.lesson_for(dojo.example_position('B-60')),dojo.Lesson)

    def test_history(self):
        book=dojo.Book(':memory:')
        self.addCleanup(book.close)
        q=dojo.lesson_for(dojo.example_position('B-59'))
        book.record(q,dojo.PASS,'碰或过')
        saved=book.recent(True)[0]
        self.assertEqual(dojo.pick_name(saved['pick']),'过')
        restored=dojo.lesson_for(saved['state'])
        self.assertEqual(restored.key,q.key)
        self.assertEqual(restored.incoming,18)
        book.record(restored,dojo.PENG,'错题重练')
        self.assertEqual(book.stats(),(2,1,0))
        self.assertEqual(dojo.pick_name(0),'打一万')

    def test_practice_bank(self):
        self.assertIn('碰或过',dojo.THEMES)
        answers=set()
        for n in range(9):
            q=dojo.lesson_for(dojo.question('碰或过',n))
            answers.add(q.best)
            self.assertTrue(q.correct(q.best))
        self.assertEqual(answers,{dojo.PENG,dojo.PASS})

    def test_click_and_review(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,dojo.Book(':memory:'),dojo.example_position('B-59'))
        self.assertFalse(ui.answered)
        self.assertEqual(ui.source,'局面转题')
        self.assertNotIn('二条',ui.prompt.cget('text'))
        ui.buttons[0].invoke()
        self.assertEqual(ui.book.stats(),(0,0,0))
        ui.moves[dojo.PASS].invoke()
        self.assertTrue(ui.answered)
        self.assertIn('七万',ui.prompt.cget('text'))
        ui.moves[dojo.PENG].invoke()
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.review(True)
        self.assertFalse(ui.answered)
        ui.moves[dojo.PENG].invoke()
        self.assertEqual(ui.book.stats(),(2,1,0))
        ui.review(False)
        ui.begin('碰或过')
        ui.advance()
        self.assertIsInstance(ui.lesson,dojo.PengLesson)
        ui.begin('牌效')
        ui.buttons[0].invoke()
        self.assertEqual(ui.book.stats()[0],3)

    def test_short_window_reveals_comparison_and_resets_scroll(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,dojo.Book(':memory:'),dojo.example_position('B-59'))
        root.geometry('930x580+24000+24000')
        root.deiconify()
        root.update()
        ui.moves[dojo.PENG].invoke()
        root.update()
        self.assertAlmostEqual(ui.canvas.yview()[1],1,places=2)
        ui.begin('碰或过')
        root.update()
        self.assertAlmostEqual(ui.canvas.yview()[0],0,places=2)
        self.assertFalse(ui.answered)
