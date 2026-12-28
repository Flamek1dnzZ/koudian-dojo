import tkinter as tk
import unittest

from dojo import Book, question
from dojo_ui import Studio


class ResponsiveStudio(unittest.TestCase):
    def test_resize_keeps_hand_and_selected_answer(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'),question('攻防',0))
        ui.answer(ui.lesson.best)
        original=ui.lesson
        button=ui.buttons[0]
        def resize(w,h):
            ui.canvas.event_generate('<Configure>',width=w,height=h)
            root.update_idletasks()
            self.assertLessEqual(button.master.winfo_reqwidth(),w-44)
            return int(root.tk.call('image','width',button['image']))
        before=resize(913,440)
        self.assertGreater(resize(1903,940),before*1.8)
        self.assertEqual(resize(913,440),before)
        self.assertIs(ui.lesson,original)
        self.assertIs(ui.buttons[0],button)
        self.assertEqual(ui.pick,original.best)
        self.assertEqual(ui.book.stats(),(1,1,0))

    def test_live_layout_shrinks_after_switching_question(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        ui=Studio(root,Book(':memory:'),question('攻防',0))
        root.geometry('1920x1080+24000+24000')
        root.deiconify()
        root.update()
        ui.begin('攻防')
        ui.answer(ui.lesson.best)
        root.update()
        def widths():
            return {base:widget.face_image.width() for widget,(_,base) in ui.tile_widgets.items()
                    if widget.winfo_exists()}
        large=widths()
        root.geometry('930x580+24000+24000')
        root.update()
        small=widths()
        for base in (17,33,49):
            self.assertGreater(large[base],small[base])
        last=ui.buttons[-1]
        self.assertTrue(last.winfo_ismapped())
        self.assertLessEqual(last.winfo_x()+last.winfo_width(),last.master.winfo_width())
        self.assertEqual(ui.book.stats(),(1,1,0))
