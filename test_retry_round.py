import sqlite3
import tkinter as tk
import unittest
from unittest.mock import patch

import dojo
from dojo_ui import Studio


class RetryRoundTests(unittest.TestCase):
    def setUp(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.book=dojo.Book(':memory:')
        self.ui=Studio(root,self.book)

    def wrong(self,theme,index,pick):
        q=dojo.lesson_for(dojo.question(theme,index))
        self.assertFalse(q.correct(pick))
        self.book.record(q,pick,theme)
        return q

    def test_retry_is_one_pass_with_skips_and_repeated_mistakes(self):
        a=self.wrong('牌效',1,33)
        b=self.wrong('开杠判断',0,dojo.DEFER)
        c=self.wrong('攻防',0,5)
        ui=self.ui
        ui.review(True)
        self.assertEqual(ui.lesson.key,c.key)
        self.assertEqual(ui.next.cget('text'),'跳过')
        ui.next.invoke()
        self.assertEqual(self.book.stats(),(3,0,3))
        self.assertEqual(ui.lesson.key,b.key)
        ui.moves[dojo.DEFER].invoke()
        ui.moves[dojo.KONG].invoke()
        self.assertIn('仍需练习',ui.review_line.cget('text'))
        ui.next.invoke()
        self.assertEqual(ui.lesson.key,a.key)
        ui.answer(a.best)
        self.assertEqual(ui.next.cget('text'),'本轮小结')
        ui.next.invoke()
        self.assertEqual(ui.source,'本轮小结')
        for flag in ['通过 1','未通过 1','跳过 1']:
            self.assertIn(flag,ui.prompt.cget('text'))
        self.assertEqual(self.book.stats(),(5,1,2))
        self.assertEqual(ui.next.cget('text'),'再练剩余')
        ui.next.invoke()
        self.assertEqual(ui.lesson.key,b.key)
        ui.answer(b.best)
        ui.advance()
        self.assertEqual(ui.lesson.key,c.key)
        ui.answer(c.best)
        ui.advance()
        self.assertEqual(self.book.stats(),(7,3,0))
        self.assertEqual(ui.next.cget('text'),'返回练习')
        ui.next.invoke()
        self.assertFalse(ui.answered)
        self.assertIsNone(ui.retry)
        self.assertEqual(ui.source,'牌效')

    def test_last_error_revealed_after_answer_only(self):
        self.wrong('牌效',1,0)
        q=self.wrong('牌效',1,33)
        ui=self.ui
        ui.review(True)
        self.assertNotIn('打白',ui.prompt.cget('text')+ui.notice.cget('text'))
        self.assertEqual(ui.review_line.cget('text'),'')
        with patch.object(ui,'route',wraps=ui.route) as show:
            ui.answer(q.best)
            self.assertEqual(show.call_args.args[1:3],('上次选择',33))
        line=ui.review_line.cget('text')
        self.assertIn('上次打白',line)
        self.assertIn('本次打九条',line)
        self.assertIn('0 → 8 张',line)
        ui.answer(0)
        self.assertEqual(ui.review_line.cget('text'),line)
        self.assertEqual(self.book.stats(),(3,1,0))
        ui.advance()
        self.assertEqual(ui.source,'本轮小结')

    def test_decision_actions_use_names_and_do_not_leak_between_themes(self):
        for theme,i,wrong in [('碰或过',1,dojo.PENG),('碰杠过',0,dojo.OPEN_KONG),
                              ('开杠判断',0,dojo.DEFER)]:
            q=self.wrong(theme,i,wrong)
            ui=self.ui
            ui.review(True)
            self.assertEqual(ui.review_line.cget('text'),'')
            ui.moves[q.best].invoke()
            text=ui.review_line.cget('text')
            self.assertIn('上次'+dojo.pick_name(wrong),text)
            self.assertIn('本次'+dojo.pick_name(q.best),text)
            ui.begin('牌效')
            self.assertIsNone(ui.retry)
            self.assertIsNone(ui.previous)
            ui.answer(ui.lesson.best)
            ui.advance()
            self.assertEqual(ui.source,'牌效')

    def test_history_compares_selected_record_and_not_latest(self):
        q=self.wrong('牌效',1,33)
        self.wrong('牌效',1,0)
        ui=self.ui
        ui.review(True)
        ui.review(False)
        win=next(w for w in ui.root.winfo_children() if isinstance(w,tk.Toplevel))
        win.withdraw()
        box=next(w for w in win.winfo_children() if isinstance(w,tk.Listbox))
        box.selection_set(1)
        next(w for w in win.winfo_children() if isinstance(w,tk.Button)).invoke()
        self.assertEqual(ui.source,'复盘重做')
        self.assertIsNone(ui.retry)
        self.assertEqual(ui.review_line.cget('text'),'')
        ui.answer(q.best)
        self.assertIn('原记录打白',ui.review_line.cget('text'))
        self.assertEqual(self.book.stats(),(3,1,0))

    def test_failed_save_keeps_original_pending(self):
        q=self.wrong('牌效',1,33)
        ui=self.ui
        ui.review(True)
        with patch.object(self.book,'record',side_effect=sqlite3.OperationalError('busy')):
            ui.answer(q.best)
        self.assertIn('未能保存',ui.notice.cget('text'))
        ui.advance()
        self.assertEqual(self.book.stats(),(1,0,1))
        self.assertIn('未保存 1',ui.prompt.cget('text'))
        self.assertIn('通过 0',ui.prompt.cget('text'))
        self.assertEqual(ui.next.cget('text'),'再练剩余')
