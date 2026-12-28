import tkinter as tk
import unittest

from curriculum import LEVELS,catalog
from dojo import Book,Lesson,question
from core import complete,parse,waits,known_rates
from courses import CHAPTERS,TRACKS,course


class Courses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=catalog()

    def test_topics_ramp_up_after_short_examples(self):
        covered=set()
        for key,spec in TRACKS.items():
            steps=course(key,self.rows)
            self.assertGreater(len(steps),10)
            self.assertIsNone(steps[0].item)
            bank=[s.item for s in steps if s.item]
            levels=[LEVELS.index(r['level']) for r in bank]
            self.assertEqual(levels,sorted(levels))
            self.assertEqual({r['topic'] for r in bank},set(spec.topics))
            for r in bank:
                self.assertNotIn(r['hand'],covered)
                covered.add(r['hand'])
            for step in steps[:len(steps)-len(bank)+1]:
                q=Lesson(step.state)
                self.assertTrue(step.prompt)
                self.assertTrue(step.feedback(q))
        self.assertEqual(len(covered),len(self.rows))

    def test_threshold_examples_and_guide(self):
        steps=course('听口',[])
        a,b=[Lesson(s.state) for s in steps]
        self.assertEqual(a.routes[27]['ron'],parse('6s'))
        self.assertTrue(b.routes[27]['blocked'])
        self.assertEqual(waits(parse('23477m234p45789s')),(parse('36s'),parse('6s')))
        self.assertEqual(set(c.track for c in CHAPTERS),set(TRACKS))
        for c in CHAPTERS:
            self.assertTrue(c.explain)
            self.assertEqual(len(set(c.options)),3)
            self.assertIn(c.correct,range(3))
            self.assertIn('答对',c.feedback(c.correct))
            self.assertNotIn('答对',c.feedback((c.correct+1)%3))
            for group in c.groups:
                self.assertTrue(parse(group))
        self.assertTrue(complete(parse(''.join(CHAPTERS[0].groups))))

    def test_special_examples_cover_every_confirmed_rate(self):
        rates=set()
        for s in course('特殊牌型',[]):
            q=Lesson(s.state)
            left=q.hand.copy()
            left.remove(q.best)
            for t in q.routes[q.best]['ron']:
                rates.update(known_rates(left+[t]))
        self.assertEqual(rates,{('十三幺',8),('清一色豪华七对',8),('豪华七对',4),
                                ('清一色七对',4),('清一色一条龙',4),('清一色',2),('一条龙',2)})

    def test_rules_do_not_touch_attempts_or_current_question(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'),question('牌效',0))
        ui.answer(ui.lesson.best)
        previous=ui.lesson
        view=ui.open_rules()
        view.win.withdraw()
        for i,c in enumerate(CHAPTERS):
            view.show(i)
            view.choose(c.correct)
            self.assertIn('答对',view.feedback.cget('text'))
        view.win.destroy()
        self.assertIs(ui.lesson,previous)
        self.assertTrue(ui.answered)
        self.assertEqual(ui.book.stats(),(1,1,0))
        ui.start_track('听口')
        first=ui.lesson.key
        ui.answer(ui.lesson.best)
        ui.advance()
        self.assertTrue(ui.lesson.routes[27]['blocked'])
        ui.advance()
        self.assertEqual(ui.item['topic'],'扣点听口')
        ui.start_track('听口')
        self.assertNotEqual(ui.lesson.key,first)
        self.assertEqual(ui.book.stats(),(2,2,0))
        self.assertLess(ui.nav.winfo_reqwidth(),930)
        self.assertLess(ui.stats.master.winfo_reqwidth(),930)
