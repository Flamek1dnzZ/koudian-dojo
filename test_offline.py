"""离线入口与历史题面兼容性。所有作答使用内存数据库。"""
import sys
import tkinter as tk
import unittest
from unittest.mock import patch

import dojo
from dojo_ui import Studio
from core import parse


class OfflineStudio(unittest.TestCase):
    def setUp(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.addCleanup(root.update_idletasks)
        self.ui=Studio(root,dojo.Book(':memory:'))

    def test_saved_examples_are_independent_of_vision(self):
        with patch.dict(sys.modules,{'vision':None,'cv2':None,'samples':None}):
            for theme,count in [('碰或过',5),('实局选题',6)]:
                for i in range(count):
                    dojo.lesson_for(dojo.question(theme,i))
            case=dojo.question('实局选题',0)
            case['rivers'][0]=''
            self.assertTrue(dojo.question('实局选题',0)['rivers'][0])

    def test_manual_defense_and_small_window(self):
        ui=self.ui
        with patch.object(ui.book,'stats',return_value=(16758,12200,4558)):
            ui.update_stats()
        ui.root.update_idletasks()
        self.assertLessEqual(ui.stats.master.winfo_reqwidth(),930)
        original=ui.lesson
        editor=ui.manual_entry()
        editor.submit()
        self.assertIs(ui.lesson,original)
        state=dojo.question('攻防',0)
        for k in ('hand','public','wall'):
            editor.fields[k].insert(0,state[k])
        for seat,row in zip(('上家','对家','下家'),state['rivers']):
            editor.fields[seat].insert(0,row)
        editor.ready[0].set(True)
        editor.submit()
        self.assertEqual(ui.source,'手动录题')
        self.assertEqual(ui.lesson.choices,parse('4p5s'))
        self.assertEqual(ui.lesson.risk_alternative,parse('6m')[0])
        self.assertEqual(ui.book.stats(),(0,0,0))
        ui.answer(ui.lesson.best)
        self.assertEqual(ui.book.stats(),(1,1,0))
