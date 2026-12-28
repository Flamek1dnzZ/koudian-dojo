import tkinter as tk
import unittest
from unittest.mock import patch

import curriculum
from dojo import Book, Lesson
from dojo_ui import Studio


class BankEntry(unittest.TestCase):
    def test_mix_preserves_positions_and_limits_dominant_topic(self):
        rows=[dict(topic=t) for t,n in [('进张比较',130),('二步牌效',20),('攻防取舍',10),
                                        ('扣点听口',10),('向听取舍',10),('多对取舍',10)] for _ in range(n)]
        result=curriculum.mix_topics(rows)
        self.assertCountEqual(map(id,result),map(id,rows))
        for i in range(0,100,10):
            self.assertEqual(len({r['topic'] for r in result[i:i+10]}),6)
        self.assertEqual(curriculum.mix_topics([]),[])

    def studio(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        return Studio(root,Book(':memory:'))

    def test_default_opens_unseen_bank_and_does_not_cycle_after_ten(self):
        ui=self.studio()
        self.assertEqual(ui.source,'分级题库')
        self.assertEqual(len(ui.pack_items),len(curriculum.catalog()))
        seen=set()
        for _ in range(12):
            seen.add(ui.lesson.key)
            ui.advance()
        self.assertEqual(len(seen),12)
        answered=ui.item
        ui.answer(ui.lesson.best)
        ui.fresh()
        self.assertNotIn(answered,ui.pack_items)
        self.assertEqual(ui.book.stats(),(1,1,0))
        view=ui.bank_window()
        view.win.withdraw()
        self.assertEqual(view.mode.get(),'未做题')

    def test_missing_bank_and_completed_bank_preserve_examples(self):
        with patch.object(curriculum,'catalog',side_effect=OSError('missing')):
            ui=self.studio()
            self.assertEqual(ui.source,'牌效')
            self.assertIn('题库',ui.notice.cget('text'))
        row=curriculum.catalog()[0]
        q=Lesson(curriculum.position(row))
        ui.book.record(q,q.best,'分级题库')
        with patch.object(curriculum,'catalog',return_value=[row]):
            ui.fresh()
        self.assertIn('已全部',ui.notice.cget('text'))
        self.assertEqual(ui.book.stats(),(1,1,0))
