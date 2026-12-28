import unittest
import tempfile
from pathlib import Path
from core import analyse,parse
import dojo


class Lessons(unittest.TestCase):
    def test_minimum_claim_before_counting_draws(self):
        p=dojo.Lesson(dojo.question('牌效',1))
        white=parse('7z')[0]
        r=p.routes[white]
        self.assertEqual((r['distance'],r['ron']),(0,[]))
        self.assertEqual((r['count'],r['effective']),(0,{}))
        self.assertIn('六点',p.explain(white))
        self.assertNotIn('向听相同',p.explain(white))
        left,right,shared=p.paired(white,p.best)
        self.assertFalse(left or shared)
        self.assertEqual(sum(right.values()),8)

    def test_live_claim_unlocks_draws_only_until_exhausted(self):
        hand='123456789m1145s1z'
        east=parse('1z')[0]
        p=dojo.Lesson(dict(hand=hand,public='666s'))
        self.assertEqual(p.routes[east]['effective'],{20:4,23:1})
        self.assertEqual(p.routes[east]['ron'],[23])
        self.assertEqual(p.routes[east]['count'],5)
        exhausted=dojo.Lesson(dict(hand=hand,public='6666s'))
        self.assertEqual(exhausted.routes[east]['effective'],{})
        self.assertIn('已见',exhausted.explain(east))

    def test_explanations_identify_decision(self):
        attack=dojo.Lesson(dojo.question('攻防',0))
        self.assertIn('上家',attack.explain(5))
        self.assertIn('二步',dojo.Lesson(dojo.question('牌效',1)).explain(20))
        early,late,seen=[dojo.Lesson(dojo.question('留杠',n)) for n in range(3)]
        self.assertIn('拆',early.explain(4))
        self.assertIn('4 张',late.explain(4))
        self.assertIn('第四张',seen.explain(4))

    def test_hover_matches_effective_outs(self):
        import tkinter as tk
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,book=dojo.Book(':memory:'),initial=dojo.question('牌效',1))
        ui.preview(33)
        self.assertIn('六点',ui.notice.cget('text'))
        self.assertNotIn('进张 ≤ 4',ui.notice.cget('text'))
        ui.answer(33)
        self.assertIn('六点',ui.prompt.cget('text'))

    def test_every_discard_and_tie(self):
        state=dojo.example_position('B-60')
        lesson=dojo.Lesson(state)
        self.assertCountEqual(lesson.routes,set(parse(state['hand'])))
        self.assertEqual(lesson.best,19)
        self.assertTrue(lesson.correct(22))
        self.assertFalse(lesson.correct(4))
        self.assertIn(6,lesson.routes[22]['ron'])
        self.assertEqual(lesson.routes[22]['count'],4)
        with self.assertRaises(ValueError):
            lesson.correct(33)

    def test_reject_inappropriate_turns(self):
        for s in [dojo.example_position('B-59'),dict(dojo.example_position('B-60'),locked=True),
                  dict(scene='过场')]:
            with self.assertRaises(ValueError):
                dojo.Lesson(s)

    def test_visible_tiles_and_kong(self):
        state=dojo.example_position('B-60')
        state['public']+='777m'
        lesson=dojo.Lesson(state)
        self.assertEqual(lesson.routes[19]['count'],1)
        self.assertIn('五万',dojo.Lesson({'hand':'22344555799m122p','wall':68}).note)

    def test_same_draw_contrast(self):
        lesson=dojo.Lesson(dojo.question('牌效',0))
        a,b,both=lesson.paired(0,lesson.best)
        self.assertEqual(sum(b.values())-sum(a.values()),31)
        self.assertEqual(sum(a.values())+sum(both.values()),16)
        self.assertFalse(set(a)&set(b))
        self.assertEqual(set(a)|set(both),set(lesson.routes[0]['effective']))
        self.assertEqual(set(b)|set(both),set(lesson.routes[lesson.best]['effective']))

    def test_bank(self):
        for theme in dojo.DISCARD_THEMES:
            for i in range(9):
                s=dojo.question(theme,i)
                lesson=dojo.Lesson(s)
                panel={}
                analyse(s,panel)
                self.assertEqual(lesson.best,panel['choices'][0]['tile'])
                self.assertTrue(all(len(r['danger'])==3 for r in lesson.routes.values()))

    def test_history_and_retry(self):
        state=dojo.example_position('B-60')
        state['weights']=[123]*7
        lesson=dojo.Lesson(state)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'review.db'
            book=dojo.Book(path)
            book.record(lesson,4,'练习')
            book.close()
            book=dojo.Book(path)
            self.assertEqual(book.stats(),(1,0,1))
            saved=book.recent(True)[0]
            self.assertNotIn('weights',saved['state'])
            book.record(dojo.Lesson(saved['state']),22,'重练')
            self.assertFalse(book.recent(True))
            self.assertEqual(book.stats(),(2,1,0))
            book.close()

    def test_play_without_private_info(self):
        from training import practice,game,BASE
        g=practice(17)
        state=next(g)
        for i in range(35):
            if isinstance(state,tuple):
                break
            self.assertNotIn('hands',state)
            self.assertNotIn('deck',state)
            self.assertEqual(len(state['rivers']),3)
            state=g.send(dojo.Lesson(state).best)
        self.assertIsInstance(state,tuple)
        self.assertEqual(sum(state[0]),0)
        self.assertEqual(game(17,BASE),next(practice(17,human=False)))

    def test_practice_does_not_lock_on_exhausted_eight(self):
        from training import practice
        game=practice(199)
        state=next(game)
        for t in parse('99m7z326p9s9m8p4m1p1m25p3s1m'):
            state=game.send(t)
        self.assertEqual(parse(state['hand']),parse('22678s666z'))
        self.assertEqual(sum(parse(row).count(25) for row in state['rivers']),3)
        self.assertEqual(dojo.Lesson(state).routes[25]['ron'],[])
        after=game.send(25)
        self.assertIsInstance(after,dict)
        self.assertTrue(after['public'].endswith('8s'))

    def test_all_exercise_routes_count_exact_visible_stock(self):
        from collections import Counter
        from core import waits
        for theme in dojo.DISCARD_THEMES:
            for n in range(6):
                s=dojo.question(theme,n)
                lesson=dojo.Lesson(s)
                seen=Counter(parse(s['hand']+s.get('groups','')+s.get('public','')+
                                   ''.join(s.get('rivers',[])+s.get('exposed',[]))))
                for t,r in lesson.routes.items():
                    self.assertEqual(sum(r['effective'].values()),r['count'])
                    for i,c in r['effective'].items():
                        self.assertEqual(c,4-seen[i])
                        self.assertGreater(c,0)
                    if not r['distance']:
                        h=lesson.hand.copy()
                        h.remove(t)
                        draw,claim=waits(h,parse(s.get('groups','')))
                        legal=[i for i in claim if seen[i]<4]
                        self.assertEqual(r['ron'],legal)
                        self.assertEqual(r['effective'],{i:4-seen[i] for i in draw if legal and seen[i]<4})

    def test_ui_flow(self):
        import tkinter as tk
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,book=dojo.Book(':memory:'),initial=dojo.example_position('B-60'))
        self.assertFalse(ui.answered)
        ui.answer(4)
        self.assertTrue(ui.answered)
        ui.answer(22)
        self.assertEqual(ui.compared,22)
        self.assertEqual(ui.pick,4)
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.answer(19)
        self.assertEqual(ui.book.stats(),(1,0,1))
        ui.review(True)
        self.assertFalse(ui.answered)
        ui.answer(22)
        self.assertEqual(ui.book.stats(),(2,1,0))
        ui.start_game(17)
        ui.answer(ui.lesson.best)
        ui.advance()
        self.assertFalse(ui.answered)
