import unittest
import tkinter as tk
from collections import Counter
from copy import deepcopy
from random import Random
from core import parse
from dojo import Book, Lesson, question
from paired_draws import PairedDraws


class PairedDrawTests(unittest.TestCase):
    def test_both_locked_draw_lock_and_win_independently(self):
        q=Lesson(question('攻防',2))
        original=deepcopy(vars(q))
        p=PairedDraws(q,2,25)
        self.assertEqual([b.route['ron'] for b in p.branches],[[25],[5,8]])
        self.assertEqual(p.stock[8],1)
        p.draw(0)
        self.assertEqual([b.discard for b in p.branches],[0,0])
        self.assertTrue(all(b.locked for b in p.branches))
        p.draw(2)
        left,right=p.branches
        self.assertFalse(left.won)
        self.assertTrue(right.won)
        self.assertEqual(right.hand[-1],2)
        self.assertEqual(p.stock[2],2)
        p.draw(25)
        self.assertTrue(p.done)
        self.assertTrue(p.branches[0].won)
        self.assertEqual(p.branches[1],right)
        self.assertEqual(p.draws,(0,2,25))
        self.assertEqual(vars(q),original)
        with self.assertRaises(ValueError):
            p.draw(1)
        p.undo()
        self.assertFalse(p.done)
        self.assertEqual(p.branches,(left,right))
        self.assertEqual(p.stock[25],3)
        p.reset()
        self.assertEqual(p.draws,())
        self.assertEqual(p.stock[2],3)

    def test_no_win_from_blocked_shape(self):
        p=PairedDraws(Lesson(dict(hand='123456789m1145s1z',public='6666s')),27,8)
        self.assertTrue(p.branches[0].route['blocked'])
        self.assertFalse(p.branches[0].locked)
        self.assertEqual(p.stock[23],0)
        with self.assertRaises(ValueError):
            p.draw(23)
        p.draw(20)
        self.assertFalse(p.branches[0].won)
        self.assertIsNotNone(p.branches[0].discard)

    def test_same_draw_improves_one_route_and_allows_later_win(self):
        q=Lesson(question('牌效',1))
        p=PairedDraws(q,26,20)
        p.draw(19)
        left,right=p.branches
        self.assertTrue(left.locked)
        self.assertFalse(right.locked)
        win=left.route['ron'][0]
        p.draw(win)
        self.assertTrue(p.branches[0].won)
        self.assertFalse(p.branches[1].won)

    def test_seen_stock_and_undo_with_groups(self):
        s=dict(hand='789m337p33z',groups='6666s222p',rivers=['7p','3m','8s'],
               exposed=['1111m','555p',''],public='337p',wall=8)
        q=Lesson(s)
        p=PairedDraws(q,15,11)
        visible=Counter(parse(s['hand']+s['groups']+s['public']+''.join(s['rivers']+s['exposed'])))
        self.assertEqual(p.limit,2)
        self.assertEqual(list(p.stock),[4-visible[i] for i in range(34)])
        self.assertEqual(p.stock[10],1)  # 碰牌仍有第四张，暗杠没有。
        for t in [0,11,23,34,-1,True]:
            with self.subTest(t=t),self.assertRaises(ValueError):
                p.draw(t)
        p.draw(15)
        self.assertEqual(p.stock[15],0)
        with self.assertRaises(ValueError):
            p.draw(15)
        self.assertEqual(p.draws,(15,))
        p.draw(2)
        self.assertTrue(p.done)
        p.undo()
        p.undo()
        self.assertEqual(p.stock[15],1)

    def test_wall_limits_and_random_without_replacement(self):
        q=Lesson(dict(question('牌效',1),wall=3))
        self.assertTrue(PairedDraws(q,26,20).done)
        for a,b in [(26,26),(26,32)]:
            with self.assertRaises(ValueError):
                PairedDraws(q,a,b)
        q=Lesson(question('随机起手',71))
        p=PairedDraws(q,*q.choices)
        start=p.stock
        r=Random(17)
        while not p.done:
            p.random_draw(r)
        self.assertEqual(len(p.draws),3)
        for t,n in Counter(p.draws).items():
            self.assertEqual(p.stock[t],start[t]-n)

    def test_unseen_draw_sequence_does_not_depend_on_route_order(self):
        q=Lesson(question('牌效',1))
        p=PairedDraws(q,26,20)
        other=PairedDraws(q,20,26)
        for t in [19,0,2]:
            p.draw(t)
            other.draw(t)
            self.assertEqual(p.branches,other.branches[::-1])
            self.assertEqual(p.stock,other.stock)
            for b in p.branches:
                if b.won:
                    continue
                self.assertEqual(sum(b.route['effective'].values()),b.route['count'])
                for tile,n in b.route['effective'].items():
                    self.assertEqual(n,p.stock[tile])

    def test_short_wall_disables_button(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.addCleanup(root.update_idletasks)
        ui=Studio(root,Book(':memory:'),dict(question('牌效',1),wall=3))
        ui.answer(ui.lesson.best)
        self.assertEqual(ui.draw_button.cget('state'),'disabled')
        self.assertIn('余牌不足',ui.draw_button.cget('text'))

    def test_ui_only_after_grading_and_no_attempts_on_draw(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.addCleanup(root.update_idletasks)
        ui=Studio(root,Book(':memory:'),question('攻防',2))
        self.assertIsNone(ui.draw_button)
        ui.answer(2)
        self.assertEqual(ui.draw_button.cget('text'),'同牌序推演')
        view=ui.open_draws()
        view.win.withdraw()
        self.assertEqual(view.model.discards,(2,25))
        self.assertEqual(len(view.tiles),34)
        self.assertIn('两路',view.legend.cget('text'))
        self.assertNotEqual(view.tiles[2].cget('fg'),view.tiles[25].cget('fg'))
        self.assertNotEqual(view.tiles[2].cget('fg'),view.tiles[0].cget('fg'))
        view.tiles[2].invoke()
        self.assertIn('自摸',view.status[1].cget('text'))
        view.tiles[25].invoke()
        self.assertTrue(view.model.done)
        self.assertEqual(view.tiles[0].cget('state'),'disabled')
        view.back.invoke()
        self.assertFalse(view.model.done)
        self.assertEqual(view.tiles[0].cget('state'),'normal')
        view.restart.invoke()
        self.assertEqual(view.model.draws,())
        ui.answer(8)
        self.assertEqual(ui.draw_choices,(8,2))
        self.assertEqual(view.model.discards,(2,25))
        self.assertEqual(ui.book.stats(),(1,1,0))
        ui.begin('碰杠过')
        self.assertIsNone(ui.draw_button)
        self.assertFalse(ui.answered)
        self.assertEqual(ui.book.stats(),(1,1,0))
