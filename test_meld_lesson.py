import tkinter as tk
import unittest
from copy import deepcopy
import dojo
from core import parse


class MeldQuiz(unittest.TestCase):
    def test_pass_preserves_two_claim_waits(self):
        s=dict(meld_quiz=True,hand='3334567m123p789s',offer='3m',source=1)
        original=deepcopy(s)
        q=dojo.lesson_for(s)
        self.assertEqual(original,s)
        self.assertTrue(q.correct(dojo.PASS))
        self.assertFalse(q.correct(dojo.PENG))
        self.assertFalse(q.correct(dojo.OPEN_KONG))
        self.assertEqual(q.keep['ron'],parse('78m'))
        self.assertEqual(q.opened['ron'],parse('7m'))
        self.assertEqual([r['count'] for r in (q.keep,q.claim,q.opened)],[13,6,6])
        self.assertIn('八万',q.explain(dojo.OPEN_KONG))
        self.assertEqual(q.after.hand.count(2),1)
        self.assertEqual(parse(q.after.state['groups']),[2]*3)

    def test_peng_improves_shape(self):
        q=dojo.lesson_for(dict(meld_quiz=True,hand='3334567m123p88s1z',offer='3m'))
        self.assertEqual(q.best,dojo.PENG)
        self.assertEqual(q.discard,27)
        self.assertEqual(q.claim['ron'],parse('8m'))
        self.assertEqual((q.keep['count'],q.opened['count']),(29,25))
        self.assertIn('打东',q.explain(dojo.PASS))
        with self.assertRaises(ValueError):
            q.correct(dojo.KONG)

    def test_dead_wait_and_prior_quad(self):
        s=dict(hand='555m123p3466s',offer='5m',groups='8888s',public='45s',scene='牌桌')
        q=dojo.capture_lesson(s)
        self.assertNotIn('meld_quiz',s)
        self.assertEqual(q.claim['count'],17)
        self.assertEqual(q.opened['effective'],{})
        self.assertIn('六点',q.explain(dojo.OPEN_KONG))
        q=dojo.capture_lesson(dict(s,hand='555m123p4566s',public='',rivers=['6s','','6s']))
        self.assertIn('已见四张',q.opened['blocked'])
        self.assertFalse(q.correct(dojo.OPEN_KONG))
        for r in (q.claim,q.keep,q.opened):
            self.assertNotIn(4,r['effective'])
            self.assertNotIn(25,r['effective'])

    def test_ties_and_book(self):
        q=dojo.lesson_for(dict(meld_quiz=True,hand='555m123789p4566s',offer='5m'))
        self.assertEqual(q.opened['effective'],{20:4,23:2})
        self.assertTrue(all(q.correct(i) for i in [dojo.PENG,dojo.OPEN_KONG,dojo.PASS]))
        self.assertIn('同',q.explain(dojo.OPEN_KONG))
        book=dojo.Book(':memory:')
        self.addCleanup(book.close)
        book.record(q,dojo.OPEN_KONG,'碰杠过')
        row=book.recent()[0]
        self.assertEqual(dojo.pick_name(row['pick']),'明杠')
        self.assertEqual(dojo.lesson_for(row['state']).key,q.key)

    def test_guardrails(self):
        s=dict(hand='555m123789p4566s',offer='5m',meld_quiz=True)
        for change in (dict(offer=''),dict(offer='1p'),dict(offer='5m5m'),dict(wall=0),
                       dict(locked=True),dict(hu=True),dict(hand_only=True),dict(public='5m'),
                       dict(unknown_melds=1),dict(source=8),dict(scene='大厅')):
            with self.subTest(change=change),self.assertRaises(ValueError):
                dojo.lesson_for(dict(s,**change))
        self.assertIsInstance(dojo.capture_lesson(dict(scene='牌桌',hand='112244557799m6p',
                                                     offer='1m')),dojo.PengLesson)

    def test_bank(self):
        self.assertIn('碰杠过',dojo.THEMES)
        questions=[dojo.lesson_for(dojo.question('碰杠过',i)) for i in range(6)]
        self.assertEqual(len({q.key for q in questions}),6)
        self.assertTrue(all(len(q.values)==3 for q in questions))
        self.assertTrue(any(q.correct(dojo.OPEN_KONG) for q in questions))
        self.assertTrue(any(q.best==dojo.PASS and not q.correct(dojo.PENG) for q in questions))

    def test_click_retry_and_layout(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,dojo.Book(':memory:'),dict(scene='牌桌',hand='3334567m123p789s',offer='3m'))
        self.assertEqual(ui.source,'局面转题')
        self.assertEqual(len(ui.moves),3)
        self.assertNotIn('八万',ui.prompt.cget('text'))
        ui.buttons[0].invoke()
        self.assertFalse(ui.answered)
        ui.moves[dojo.OPEN_KONG].invoke()
        ui.moves[dojo.PASS].invoke()
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.review(True)
        ui.moves[dojo.PASS].invoke()
        self.assertEqual(ui.book.stats(),(2,1,0))
        ui.begin('碰杠过')
        for i in range(6):
            ui.moves[ui.lesson.best].invoke()
            root.update_idletasks()
            self.assertLess(ui.nav.winfo_reqwidth(),930)
            self.assertLess(ui.actions.winfo_reqwidth(),865)
            self.assertLess(ui.result.winfo_reqwidth(),865)
            ui.advance()
        self.assertEqual(ui.book.stats(),(8,7,0))
