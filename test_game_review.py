import sqlite3
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import dojo
from dojo_ui import Studio
from training import practice


class ArchiveTests(unittest.TestCase):
    def test_upgrade_preserves_singles_and_reopens_exact_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'old.db'
            legacy=sqlite3.connect(path)
            legacy.execute('CREATE TABLE attempts(id INTEGER PRIMARY KEY,position TEXT NOT NULL,'
                           'pick INTEGER,passed INTEGER,source TEXT,created TEXT)')
            q=dojo.Lesson(dojo.question('攻防',0))
            legacy.execute("INSERT INTO attempts VALUES(1,?,5,0,'一局对练','before')",(q.key,))
            legacy.commit()
            legacy.close()
            b=dojo.Book(path)
            try:
                self.assertEqual(b.games(),[])
                self.assertEqual(b.stats(),(1,0,1))
                a=b.record(q,q.best,'一局对练')
                b.record(q,q.best,'牌效')
                c=b.record(q,5,'一局对练')
                game=b.save_game([(a,q.best),(c,q.best)],[0,6,-6,0],1,2)
                self.assertEqual(b.stats(),(4,2,1))
            finally:
                b.close()
            b=dojo.Book(path)
            try:
                info=b.games()[0]
                self.assertEqual((info['id'],info['passed'],info['count']),(game,1,2))
                self.assertEqual(info['scores'],[0,6,-6,0])
                rows=b.game_rows(game)
                self.assertEqual([r['turn'] for r in rows],[1,2])
                self.assertEqual([r['pick'] for r in rows],[q.best,5])
                self.assertEqual([r['reference'] for r in rows],[q.best]*2)
                self.assertEqual(b.recent()[-1]['created'],'before')
                self.assertEqual(b.stats(),(4,2,1))
            finally:
                b.close()

    def test_invalid_turn_rolls_back_archive_only(self):
        b=dojo.Book(':memory:')
        self.addCleanup(b.close)
        q=dojo.Lesson(dojo.question('攻防',0))
        a=b.record(q,q.best,'一局对练')
        with self.assertRaises(sqlite3.IntegrityError):
            b.save_game([(a,q.best),(a,q.best)],[0]*4,None,None)
        self.assertEqual(b.games(),[])
        self.assertEqual(b.stats(),(1,1,0))
        b.save_game([(a,q.best)],[0]*4,None,None)
        self.assertIsNone(b.games()[0]['winner'])


class GameReviewTests(unittest.TestCase):
    def setUp(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.book=dojo.Book(':memory:')
        self.ui=Studio(root,self.book)

    def play(self,seed=17):
        ui=self.ui
        ui.start_game(seed)
        for _ in range(35):
            if not ui.session:
                return
            ui.answer(ui.lesson.best)
            ui.answer(ui.lesson.hand[0])
            ui.advance()
        self.fail('对练未结束')

    def test_turns_match_public_decisions_and_scores(self):
        self.play()
        info=self.book.games()[0]
        self.assertEqual(info['count'],12)
        self.assertEqual(info['passed'],12)
        self.assertEqual(info['scores'],[-10,-10,30,-10])
        self.assertEqual((info['winner'],info['loser']),(2,None))
        self.assertEqual(self.book.stats(),(12,12,0))
        self.ui.review(False)
        win=next(w for w in self.ui.root.winfo_children() if isinstance(w,tk.Toplevel))
        win.withdraw()
        with patch.object(self.ui,'game_history') as go:
            next(w for w in win.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='整局回看').invoke()
            go.assert_called_once()
        g=practice(17)
        state=next(g)
        for row in self.book.game_rows(info['id']):
            self.assertLessEqual(set(row['state']),set(dojo.FIELDS))
            self.assertEqual(row['state'],dojo.Lesson(state).state)
            self.assertEqual(row['reference'],row['pick'])
            state=g.send(row['pick'])
        self.assertIsInstance(state,tuple)
        self.assertEqual(state[0],info['scores'])

    def test_abandon_and_failed_save_never_mix_turns(self):
        ui=self.ui
        ui.start_game(17)
        ui.answer(ui.lesson.best)
        ui.begin('牌效')
        self.assertEqual(self.book.games(),[])
        self.assertEqual(self.book.stats(),(1,1,0))
        ui.start_game(17)
        with patch.object(self.book,'record',side_effect=sqlite3.OperationalError('busy')):
            ui.answer(ui.lesson.best)
        ui.advance()
        while ui.session:
            ui.answer(ui.lesson.best)
            ui.advance()
        self.assertIn('未归档',ui.notice.cget('text'))
        self.assertEqual(self.book.games(),[])
        self.play()
        self.assertEqual(len(self.book.game_rows(self.book.games()[0]['id'])),12)
        self.assertEqual(self.book.stats(),(24,24,0))

    def test_select_game_turn_replay_and_return_without_regrading_original(self):
        self.play()
        first=self.book.games()[0]['id']
        self.play(24)
        self.assertEqual(len(self.book.games()),2)
        ui=self.ui
        view=ui.game_history()
        view.win.withdraw()
        self.assertIn('上家胡牌，下家点炮',view.heading.cget('text'))
        view.older.invoke()
        self.assertEqual(view.game['id'],first)
        self.assertIn('对家自摸',view.heading.cget('text'))
        self.assertEqual(view.box.size(),12)
        self.assertIn('参考',view.box.get(0))
        original=self.book.game_rows(first)
        view.box.selection_clear(0,'end')
        view.box.selection_set(3)
        view.replay()
        self.assertEqual(ui.source,'复盘重做')
        self.assertEqual(ui.lesson.state,original[3]['state'])
        self.assertEqual(ui.review_line.cget('text'),'')
        self.assertEqual(self.book.stats(),(24,24,0))
        ui.answer(ui.lesson.best)
        self.assertIn('原记录',ui.review_line.cget('text'))
        with patch.object(ui,'game_history') as reopen:
            ui.next.invoke()
            reopen.assert_called_once_with(first,4)
        self.assertEqual(self.book.game_rows(first),original)
        self.assertEqual(self.book.stats(),(25,25,0))
        back=ui.game_history(first,4)
        back.win.withdraw()
        self.assertEqual(back.box.curselection(),(3,))
        self.assertEqual(len(back.hand.winfo_children()),len(dojo.parse(original[3]['state']['hand'])))
        back.newer.invoke()
        self.assertNotEqual(back.game['id'],first)
        self.assertEqual(back.box.curselection(),(0,))
