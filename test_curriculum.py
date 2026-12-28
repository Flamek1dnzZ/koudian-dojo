import unittest
import random
import tkinter as tk
import dojo
import curriculum as bank
from core import code,parse
from training import BASE


class Curriculum(unittest.TestCase):
    def test_dealer_draw_matches_training(self):
        for i in range(13):
            deck=list(range(34))*4
            random.Random('train:'+str(i)).shuffle(deck)
            hands=[[deck.pop() for _ in range(13)] for _ in range(4)]
            self.assertEqual(bank.deal(i),sorted(hands[i%4])+[deck.pop()])

    def test_renaming_suits_is_not_a_new_problem(self):
        h=parse('123567m2245p179s1z')
        self.assertEqual(bank.signature(h),bank.signature(parse('2245s123567p179m1z')[::-1]))
        self.assertNotEqual(bank.signature(h),bank.signature(h[:-1]+[28]))

    def test_exclude_illegal_and_tied(self):
        self.assertIsNone(bank.assess(parse('5555m123789p3467s'),BASE))
        self.assertIsNone(bank.assess(parse('123m456p789s11122z'),BASE))

    def test_scores_and_explanations_are_local(self):
        found=0
        for i in range(40):
            h=bank.deal(i)
            original=h.copy()
            r=bank.assess(h,BASE)
            self.assertEqual(h,original)
            if not r:continue
            q=dojo.Lesson(bank.position(r))
            self.assertEqual(q.best,r['best'])
            self.assertFalse(q.correct(r['alternative']))
            self.assertIn(r['level'],bank.LEVELS)
            self.assertTrue(r['topic'])
            self.assertNotIn('weights',q.state)
            found+=1
        self.assertGreater(found,2)

    def test_bank_counts_no_overlap_and_personalized_practice(self):
        data=bank.load_bank()
        rows=data['items']
        self.assertGreaterEqual(sum(r['core'] for r in rows),1000)
        self.assertGreaterEqual(sum(not r['core'] for r in rows),10000)
        self.assertEqual(len({bank.signature(parse(r['hand'])) for r in rows}),len(rows))
        self.assertEqual(set(r['level'] for r in rows),set(bank.LEVELS))
        b=dojo.Book(':memory:')
        self.addCleanup(b.close)
        for lv in bank.LEVELS:
            pack=bank.select(rows,b,level=lv)
            self.assertTrue(pack)
            self.assertTrue(all(i['level']==lv for i in pack))
        r=rows[0]
        q=dojo.Lesson(bank.position(r))
        b.record(q,r['alternative'],'分级题库')
        pack=bank.select(rows,b,mode='针对弱项')
        self.assertEqual(pack[0]['topic'],r['topic'])
        self.assertNotEqual(pack[0]['hand'],r['hand'])
        self.assertNotIn(r,bank.select(rows,b,mode='未做题'))

    def test_ui_answer_and_return(self):
        from dojo_ui import Studio
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,dojo.Book(':memory:'))
        view=ui.bank_window()
        view.win.withdraw()
        view.level.set('高级')
        view.topic.set('进张比较')
        view.rows=[i for i in view.rows if 'state' not in i]
        view.start()
        self.assertEqual(ui.source,'分级题库')
        self.assertEqual(ui.item['level'],'高级')
        self.assertNotIn('训练策略',ui.prompt.cget('text'))
        ui.answer(ui.lesson.best)
        self.assertIn('训练策略',ui.prompt.cget('text'))
        self.assertIn('进张',ui.prompt.cget('text'))
        self.assertIn('参考',ui.prompt.cget('text'))
        ui.answer(ui.item['alternative'])
        self.assertEqual(ui.book.stats(),(1,1,0))
        old=ui.lesson.key
        ui.advance()
        self.assertNotEqual(old,ui.lesson.key)
        ui.begin('留杠')
        self.assertIsNone(ui.item)

    def test_verified_midgame_preserves_visible_history(self):
        s=dojo.question('攻防',0)
        row=bank.assess(parse(s['hand']),BASE,state=s,played=5)
        self.assertEqual(bank.position(row),s)
        self.assertEqual(row['topic'],'攻防取舍')
        self.assertIn('复演',bank.explanation(dojo.Lesson(s),row))
        self.assertNotIn('训练策略',bank.explanation(dojo.Lesson(s),row))
        self.assertIn('六万',bank.explanation(dojo.Lesson(s),row))

    def test_visible_choice_explained_for_all_levels(self):
        b=dojo.Book(':memory:')
        self.addCleanup(b.close)
        rows=bank.catalog()
        for level in bank.LEVELS:
            r=next(x for x in rows if x['level']==level)
            lesson=dojo.Lesson(bank.position(r))
            reason=bank.explanation(lesson,r)
            self.assertIn('进张',reason)
            self.assertIn(dojo.pick_name(lesson.best),reason)
        for r in bank.select(rows,b,mode='复演中盘')[:2]:
            q=dojo.Lesson(bank.position(r))
            self.assertEqual(q.best,r['best'])
            self.assertIn('复演当时',bank.explanation(q,r))
