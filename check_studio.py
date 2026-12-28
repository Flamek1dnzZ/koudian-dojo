"""完整界面回归测试。使用临时数据库，支持在单文件程序内执行。"""
import os
from pathlib import Path
import sys
import tempfile

from courses import course, TRACKS
from dojo import Book
from mac_preview import face


def run(app, Studio, database):
    with tempfile.TemporaryDirectory() as directory:
        if getattr(sys,'frozen',False):
            os.environ['LOCALAPPDATA']=directory
            path=database()
            assert path==Path(directory)/'KoudianDojo'/'dojo.sqlite3'
        else:
            path=Path(directory)/'dojo.sqlite3'
        errors=[]
        original=sys.excepthook
        def catch(kind,value,tb):
            errors.append(value)
            original(kind,value,tb)
        sys.excepthook=catch
        book=Book(path)
        try:
            w=Studio(book)
            w.show()
            app.processEvents()
            if sys.platform=='win32':
                from qt_api import Qt
                assert w.windowType()==Qt.WindowType.Dialog and not w.isModal()
            assert all(k in w.navigation for k in ('一局对练','导入牌局','错题重练','复盘记录'))
            assert w.key=='连续新题' and len(w.bank_rows)==16758
            assert all(face(t,50).width()==100 for t in range(34))
            for key in TRACKS:
                w.navigation[key].click()
                assert w.step_info and w.key==key
            w.begin('攻防',course('攻防',[]))
            w.resize(1050,680)
            app.processEvents()
            width=w.tile_width
            w.resize(1480,920)
            app.processEvents()
            assert w.tile_width>width
            w.guide.click()
            w.rules.back.click()
            assert w.pages.currentWidget()==w.board
            for t in (12,5):
                next(b for b,v in w.buttons if v==t).click()
                assert w.comparison[0]==t
            assert w.pick==12 and book.stats()==(1,1,0)
            w.details.click()
            assert w.pages.currentWidget()==w.review
            w.close_rules()
            w.draw_button.click()
            next(b for b in w.draw_choices if b.isEnabled()).click()
            assert len(w.model.draws)==1
            w.change_draw(w.model.undo)
            assert not w.model.draws
            w.back.click()
            w.next_button.click()
            w.prev.click()
            assert w.pick==12 and book.stats()==(1,1,0)
            w.bank()
            for i in range(w.filters[2].count()):
                w.filters[2].setCurrentIndex(i)
            w.filters[2].setCurrentText('未做题')
            w.start_set.click()
            assert w.key=='分级题库' and w.item
            w.navigation['随机起手'].click()
            assert w.key=='随机起手'
            for theme in ('碰或过','开杠判断','碰杠过','实局选题'):
                w.special(theme)
                for n in range(len(w.batch)):
                    if n:
                        w.next_button.click()
                    assert w.index==n
                    if w.move_buttons:
                        w.move_buttons[w.lesson.best].click()
                        w.details.click()
                        assert w.pages.currentWidget()==w.extra
                        w.back.click()
                    else:
                        w.answer(w.lesson.best)
                    assert w.pick==w.lesson.best
                app.processEvents()
            w.editor()
            w.submit()
            assert w.pages.currentWidget()==w.extra
            w.fill_example()
            w.submit()
            assert w.key=='导入牌局'
            w.answer(next(t for t in w.lesson.routes if not w.lesson.correct(t)))
            assert book.stats()[2]==1
            w.mistakes()
            w.answer(w.lesson.best)
            w.step(1)
            assert w.retry is None and book.stats()[2]==0
            w.history()
            w.redo.click()
            assert w.pick is None
            w.game(17)
            while w.session is not None:
                assert not w.next_button.isEnabled()
                w.answer(w.lesson.best)
                w.next_button.click()
                app.processEvents()
            assert w.last_game and len(w.turns)>1
            before=book.game_rows(w.last_game)
            w.games()
            w.listing.setCurrentRow(1)
            w.redo.click()
            assert w.previous['turn']==2 and w.pick is None
            w.answer(w.lesson.best)
            w.next_button.click()
            assert w.listing.currentRow()==1
            assert book.game_rows(w.last_game)==before
            saved=book.stats()
            w.close()
            app.processEvents()
            if errors:
                raise errors[0]
        finally:
            sys.excepthook=original
            book.close()
        reopened=Book(path)
        try:
            assert reopened.stats()==saved and reopened.game_rows(w.last_game)==before
        finally:
            reopened.close()
        if sys.stdout:
            print('Studio checks passed',saved,len(before))
