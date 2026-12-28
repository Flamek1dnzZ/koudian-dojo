"""扣点研习室 · Qt 正式版。复用题库、判题、对练和旧版 SQLite 记录。"""
import os
import random
import sqlite3
import sys
from pathlib import Path

from qt_api import (Qt, QSize, QApplication, QWidget, QFrame, QVBoxLayout, QGridLayout,
                    QScrollArea, QComboBox, QLineEdit, QCheckBox, QListWidget, QLabel,
                    QFont, QIcon, QMessageBox, QFileDialog, QEvent, QSizePolicy)
from mac_preview import (Preview, Title, ICONS, TEAL, INK, GRAY, ALIGN,
                         button, text, face, row, clear)
from core import name, tiles, parse
from courses import TRACKS, course
from curriculum import LEVELS, MODES, select, recommendation_note, mix_topics, position
from dojo import (ROOT, Book, Lesson, PengLesson, MeldLesson, KongLesson, KONG, DEFER,
                  RetryRound, question, pick_name, lesson_for, capture_lesson, review_feedback)
from paired_draws import PairedDraws
from training import practice

VERSION='0.2.0-alpha.1'
SEATS=('自己','下家','对家','上家')
ACTIONS=('碰或过','开杠判断','碰杠过','实局选题')
ICONS.update({
    '连续新题':'<path d="M5 4l10 8-10 8zM19 4v16"/>',
    '操作练习':'<rect x="3" y="6" width="11" height="15" rx="2"/><path d="M8 6V3h12v14h-6M6 13h5M8.5 10.5v5"/>',
    '一局对练':'<circle cx="8" cy="8" r="3"/><path d="M2 20v-2a6 5 0 0 1 12 0v2M15 5a3 3 0 0 1 0 6M17 14q5 0 5 6"/>',
    '导入牌局':'<path d="M12 2v13m-5-5 5 5 5-5M4 14v6h16v-6"/>',
    '错题重练':'<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6M9 9l6 6m0-6-6 6"/>',
    '复盘记录':'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l5 3"/>'
})
LINK='color:#087864;font-weight:bold;font-size:14px;padding:4px 8px;'
FIELDS="""
QLineEdit,QComboBox,QListWidget {background:#fff;border:1px solid #d9e4e3;border-radius:8px;
 color:#21383c;padding:8px;font-size:14px;}
QLineEdit:focus,QComboBox:focus {border-color:#087864;}
QComboBox QAbstractItemView {background:white;color:#1b2933;selection-background-color:#d6e9e5;selection-color:#066956;}
QListWidget::item {padding:9px;border-radius:6px;}
QListWidget::item:selected {background:#d6e9e5;color:#066956;}
QListWidget::item:hover {background:#edf5f3;}
QCheckBox {color:#35464d;font-size:14px;}
"""


def action(label,fn,primary=False):
    b=button(label,fn)
    bg,fg,hover=('#087864','white','#096353') if primary else ('#e7f1ef',TEAL,'#d6e9e5')
    b.setStyleSheet(f'QPushButton {{background:{bg};color:{fg};font-weight:bold;border-radius:8px;'
                    f'padding:8px 14px;}} QPushButton:hover {{background:{hover};}}'
                    'QPushButton:disabled {background:#eef0f1;color:#96a6a6;}')
    return b


def strip(layout,hand,w=32,marks=None):
    marks=marks or {}
    for t in hand:
        pic=QLabel()
        pic.setPixmap(face(t,w))
        pic.setToolTip(name(t))
        if t in marks:
            pic.setStyleSheet(f'background:{marks[t]};border:3px solid {marks[t]};border-radius:6px;')
        layout.addWidget(pic)
    layout.addStretch()


def line_label(layout,value,size=14,color=GRAY,bold=False):
    lab=text(value,size,color,bold)
    lab.setWordWrap(True)
    layout.addWidget(lab)
    return lab


def game_result(g):
    w,l=g['winner'],g['loser']
    result='流局' if w is None else SEATS[w]+('自摸' if l is None else '胡牌，'+SEATS[l]+'点炮')
    return result+'     ·     '+'    '.join('%s %+d'%(s,v) for s,v in zip(SEATS,g['scores']))


def database():
    if not getattr(sys,'frozen',False):
        return ROOT/'dojo.sqlite3'
    folder=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData'/'Local')/'KoudianDojo'
    folder.mkdir(parents=True,exist_ok=True)
    return folder/'dojo.sqlite3'


class Studio(Preview):
    def __init__(self,book):
        self.book=book
        self.session=self.retry=self.previous=None
        self.last_game=None
        self.key=None
        self.seed=random.randrange(10**8)
        super().__init__()
        self.setWindowTitle('扣点研习室 · 山西麻将')
        self.traffic.dots[0][0].setToolTip('关闭研习室')

    def sidebar(self,nav):
        nav.setSpacing(2)
        nav.setContentsMargins(14,0,14,13)
        nav.addSpacing(10)
        def link(k,title,fn):
            b=button('   '+title,fn)
            b.setFixedHeight(32)
            b.setIconSize(QSize(17,17))
            nav.addWidget(b)
            return b
        self.guide=link('新手规则','新手规则',self.open_rules)
        self.nav_actions={'连续新题':self.fresh,'分级题库':self.bank,
                          '操作练习':lambda:self.special('碰或过'),
                          '一局对练':self.game,'导入牌局':self.editor,
                          '错题重练':self.mistakes,'复盘记录':self.history}
        for k in ('连续新题','分级题库',*TRACKS,'操作练习','随机起手','一局对练','导入牌局','错题重练','复盘记录'):
            if k in ('牌效','随机起手'):
                nav.addSpacing(7)
                nav.addWidget(text('    '+('专项训练' if k=='牌效' else '自由练习与复盘'),12,GRAY,True))
                nav.addSpacing(2)
            title=TRACKS[k].title if k in TRACKS else '碰杠与实局' if k=='操作练习' else k
            self.navigation[k]=link(k,title,lambda key=k:self.enter(key))
        nav.addStretch(1)
        self.stats=text('',12,TEAL,True)
        self.saved=text('',12,GRAY)
        nav.addWidget(self.stats)
        nav.addWidget(self.saved)

    def start(self):
        self.pages.setStyleSheet(FIELDS)
        self.extra=QWidget()
        self.pages.addWidget(self.extra)
        area=QVBoxLayout(self.extra)
        area.setContentsMargins(30,0,24,18)
        top=Title()
        top.setFixedHeight(58)
        bar=row(top)
        self.section=text('',16,INK,True)
        bar.addWidget(self.section)
        bar.addStretch()
        self.back=button('返回原题    →',self.close_rules)
        self.back.setStyleSheet(LINK)
        bar.addWidget(self.back)
        area.addWidget(top)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet('QScrollArea,#panel {background:#fcfdfd;}')
        area.addWidget(self.scroll,1)
        self.draw_button=button('同牌序推演',self.draws)
        self.draw_button.setStyleSheet(LINK)
        self.analysis.insertWidget(2,self.draw_button)
        self.topic_filter.hide()
        self.variant=QComboBox()
        self.variant.addItems(ACTIONS)
        self.variant.activated.connect(lambda i:self.special(ACTIONS[i]))
        self.tools.addWidget(self.variant)
        self.filter_button=button('筛选题目',self.bank)
        self.filter_button.setStyleSheet(LINK)
        self.tools.addWidget(self.filter_button)
        self.stats_update()
        self.fresh()

    def stats_update(self):
        n,ok,wrong=self.book.stats()
        self.stats.setText(f'   已答 {n}   ·   通过 {ok}')
        self.saved.setText(f'   待练 {wrong}   ·   本地保存')

    def panel(self,key,title,subtitle=''):
        self.highlight(key)
        self.section.setText(title)
        self.back.setVisible(self.key is not None)
        page=QWidget()
        page.setObjectName('panel')
        panel=QVBoxLayout(page)
        panel.setContentsMargins(1,5,10,8)
        panel.setSpacing(14)
        if subtitle:
            line_label(panel,subtitle,15)
        old=self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(0)
        self.pages.setCurrentWidget(self.extra)
        return panel

    def enter(self,key):
        if key in self.nav_actions:
            self.nav_actions[key]()
        elif key in TRACKS:
            steps=course(key,self.bank_rows,self.book)
            if not steps:
                out=self.panel(key,'本专项已完成','你已完成这个专题的练习。可以重温引导题，也可以按知识点选择复习题。')
                out.addWidget(action('重温引导题',lambda:self.begin(key,course(key,[])),True))
                out.addWidget(action('进入分级题库',self.bank))
                out.addStretch()
            else:
                self.begin(key,steps)
        elif key=='随机起手':
            self.seed=random.randrange(10**8)
            self.begin(key,None)

    def leave_round(self):
        if self.session is not None or self.retry is not None:
            if QMessageBox.question(self,'离开当前练习','已作答的题目会保留。离开后本轮无法继续，确认离开吗？',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                return False
        self.session=self.retry=None
        return True

    def fresh(self):
        pack=mix_topics(select(self.bank_rows,self.book,mode='未做题'))
        if pack:
            self.begin('连续新题',pack)
        elif self.key is None:
            self.begin('随机起手',None)
            self.bank()
        else:
            self.bank()

    def special(self,theme):
        self.begin('操作练习',list(range({'碰或过':5,'开杠判断':6,'碰杠过':6,'实局选题':6}[theme])),theme=theme)

    def begin(self,key,items,*,theme=None,previous=None):
        if not self.leave_round():
            return
        self.batch=items
        self.previous=previous
        self.theme=theme or key
        self.submitted={}
        self.show_index(key,0)

    def show_index(self,key,n):
        entry=self.batch[n] if self.batch is not None else None
        step=entry if key in TRACKS else None
        item=entry if key in ('分级题库','连续新题') else step.item if step else None
        if item:
            q=Lesson(position(item))
            caption=key+'   /   '+item['level']+'   ·   '+item['topic']
        elif step:
            q=Lesson(step.state)
            caption='专项训练   /   '+TRACKS[key].title+'   /   引导题'
        elif key=='随机起手':
            q=Lesson(question(key,self.seed+n))
            caption='自由练习   /   随机起手'
        elif key=='操作练习':
            q=lesson_for(question(self.theme,n))
            caption='专项训练   /   碰杠与实局'
        else:
            q=entry
            caption=key+('   /   重做这一手' if self.previous else '')
        self.present(q,key,n,len(self.batch) if self.batch else 0,caption,item,step)

    def present(self,q,key,n,total,caption,item=None,step=None):
        self.key,self.index,self.lesson=key,n,q
        self.item,self.step_info=item,step
        self.pick=None
        self.comparison=None
        self.pages.setCurrentWidget(self.board)
        self.highlight(key)
        self.crumb.setText(caption)
        self.number.setText(f'第 {n+1} 手' if self.session else f'第 {n+1} 题'+(f'   /   {total:,}' if total else ''))
        self.prev.setEnabled(n>0 and not (self.session or self.retry))
        self.variant.setVisible(key=='操作练习')
        if key=='操作练习':
            self.variant.setCurrentText(self.theme)
        self.filter_button.setVisible(key in ('连续新题','分级题库'))
        clear(self.move_bar)
        self.title.setText('这一手，你会打哪张？')
        self.move_buttons={}
        if isinstance(q,KongLesson):
            self.title.setText(q.kind+name(q.target)+'，现在开杠吗？')
            self.add_moves((KONG,DEFER))
        elif isinstance(q,PengLesson):
            seat=q.state.get('source')
            who='对手' if seat is None else ('上家','对家','下家')[seat]
            self.title.setText(who+'打出'+name(q.incoming))
            self.add_moves(q.moves)
        self.next_button.setEnabled(not self.session)
        self.forward.setEnabled(not self.session)
        self.next_button.setText('下一手  →' if self.session else '跳过  →' if self.retry else
                                 '返回记录' if self.previous else '再录一题' if key=='导入牌局' else
                                 '选一组' if total and n+1==total and key!='操作练习' else '下一题  →')
        self.draw_button.hide()
        self.show_hand(key)
        for b,t in self.buttons:
            if self.move_buttons:
                b.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.setCursor(Qt.CursorShape.ArrowCursor)
            else:
                b.installEventFilter(self)
        if n in self.submitted:
            self.answer(self.submitted[n])

    def add_moves(self,moves):
        for t in moves:
            b=action(pick_name(t),lambda v=t:self.answer(v))
            self.move_bar.addWidget(b)
            self.move_buttons[t]=b

    def eventFilter(self,watched,event):
        if self.pick is None and not self.move_buttons and event.type() in (QEvent.Type.Enter,QEvent.Type.Leave):
            if event.type()==QEvent.Type.Leave:
                self.heading.setText('本题怎么想' if self.step_info else '选一张手牌，看看两种打法')
            else:
                for btn,t in self.buttons:
                    if btn is watched:
                        r=self.lesson.routes[t]
                        hint=r['blocked'] or (f"{r['distance']} 向听" if r['distance'] else '听 '+tiles(r['ron']))
                        self.heading.setText(f"打{name(t)}   ·   {hint}   ·   进张上限 {r['count']} 张")
                        break
        return super().eventFilter(watched,event)

    def answer(self,t,pos=None):
        if self.move_buttons and (t not in self.move_buttons or self.pick is not None):
            return
        first=self.pick is None
        if first:
            self.pick=t
            if self.index not in self.submitted:
                self.submitted[self.index]=t
                self.recorded=False
                try:
                    uid=self.book.record(self.lesson,t,self.theme)
                    self.recorded=True
                    if self.session:
                        self.turns.append((uid,self.lesson.best))
                    self.stats_update()
                except sqlite3.Error:
                    self.saved.setText('   本次记录未保存')
        self.render(t,self.lesson.hand.index(t) if not self.move_buttons and pos is None else pos)
        if self.previous:
            self.reason.setText(review_feedback(self.lesson,self.previous,self.pick,bool(self.retry))+'\n'+self.reason.text())
        self.next_button.setEnabled(True)
        self.forward.setEnabled(True)
        if self.retry:
            self.next_button.setText('本轮小结' if self.retry.last else '下一题  →')

    def render(self,t=None,pos=None):
        if not self.move_buttons:
            super().render(t,pos)
            self.draw_button.setVisible(t is not None and self.comparison is not None)
            return
        q=self.lesson
        clear(self.compare)
        self.cards=[]
        self.heading.setText('选择操作，比较两条路线' if t is None else
                             '打法对照   ·   '+('通过' if q.correct(t) else '再想一想'))
        self.details.setVisible(t is not None)
        for move,b in self.move_buttons.items():
            if t is not None:
                b.setStyleSheet('background:'+('#087864' if q.correct(move) else '#a45835' if move==t else '#e7efef')+
                                ';color:'+('white' if q.correct(move) or move==t else GRAY)+';padding:8px 14px;border-radius:8px;')
        if t is None:
            self.card('先看牌形','向听是否改变？还能留下哪些听口？',None)
            self.card('再数进张','来牌和已见的碰杠都只扣一次。',None)
            self.reason.setText('假设允许明杠。'*(isinstance(q,MeldLesson))+'比较即时牌效，开杠按补牌前计算。暂不计杠分、补牌结果与抢杠风险。')
        else:
            for title,tile,r in self.routes():
                self.card(title,route_caption(r),tile)
            self.reason.setText('你选了'+pick_name(t)+'。'+q.explain(t))
        self.fit_cards()

    def routes(self):
        q=self.lesson
        if isinstance(q,KongLesson):
            return [('暂缓 · 打'+name(q.before['discard']),q.before['discard'],q.before),('开杠 · 补牌前',q.target,q.after)]
        rows=[('碰后打'+name(q.discard),q.discard,q.claim),('过 · 保留暗手',q.incoming,q.keep)]
        if isinstance(q,MeldLesson):
            rows.insert(1,('明杠 · 补牌前',q.incoming,q.opened))
        return rows

    def open_details(self):
        if not self.move_buttons:
            return super().open_details()
        panel=self.panel(self.key,'操作对照   /   进张与听口','补牌前的进张上限不包含额外杠分。过牌不会自动报听。')
        for title,t,r in self.routes():
            line_label(panel,title+'    ·    '+route_caption(r),17,TEAL,True)
            line_label(panel,r['blocked'] or '潜在接炮口    '+tiles(r['ron']))
            line_label(panel,'未见进张    '+'    '.join(name(i)+' × '+str(n) for i,n in r['effective'].items()))
            if r.get('danger'):
                line_label(panel,'点炮风险    '+'    '.join(k+'家 '+v for k,v in zip('上对下',r['danger'])))
        panel.addStretch()

    def step(self,by):
        if self.session:
            if by==1 and self.pick is not None:
                self.turn(self.session.send(self.pick))
            return
        if self.retry:
            if by==1:
                self.retry_step()
            return
        if self.previous:
            return self.games(self.previous['game_id'],self.previous['turn']) if 'game_id' in self.previous else self.history()
        if self.key=='导入牌局':
            return self.editor()
        n=self.index+by
        if n<0:
            return
        if self.batch and n>=len(self.batch):
            if self.key!='操作练习':
                return self.bank()
            return self.special(self.theme)
        self.show_index(self.key,n)


    def bank(self):
        out=self.panel('分级题库','分级题库    /    选择一组练习')
        rows=self.bank_rows
        line_label(out,f'{len(rows):,} 道题',26,INK,True)
        line_label(out,f"精选基础  {sum(r['core'] for r in rows):,}    ·    复演中盘  {sum('state' in r for r in rows):,}")
        self.filters=[]
        for heading,values in [('难度',['全部',*LEVELS]),('知识点',['全部',*sorted({r['topic'] for r in rows})]),('范围',MODES)]:
            bar=row(None,22)
            bar.addWidget(text(heading,15,INK,True))
            bar.addStretch()
            combo=QComboBox()
            combo.setMinimumWidth(320)
            combo.setAccessibleName(heading)
            combo.addItems(values)
            if heading=='范围':
                combo.setCurrentText('未做题')
            self.filters.append(combo)
            bar.addWidget(combo)
            out.addLayout(bar)
        self.matches=line_label(out,'',16,TEAL,True)
        self.tip=line_label(out,'')
        self.start_set=action('开始练习   →',lambda:self.begin('分级题库',self.selected),True)
        out.addWidget(self.start_set,0,ALIGN.AlignRight)
        out.addStretch()
        for combo in self.filters:
            combo.currentIndexChanged.connect(self.refresh_set)
        self.refresh_set()

    def refresh_set(self):
        summary={}
        level,topic,mode=[c.currentText() for c in self.filters]
        pool=select(self.bank_rows,self.book,level,topic,mode,summary=summary)
        self.selected=pool[:10]
        self.matches.setText(f'匹配 {len(pool):,} 题   ·   本组 {len(self.selected)} 题')
        self.tip.setText('这个组合没有匹配题目，请放宽条件。' if not pool else
                         recommendation_note(summary) if mode=='针对弱项' else
                         '每组最多十题。难度由题目特点估计，参考答案按固定策略计算。')
        self.start_set.setEnabled(bool(pool))

    def game(self,seed=None):
        if not self.leave_round():
            return
        self.session=practice(random.randrange(10**8) if seed is None else seed)
        self.theme='一局对练'
        self.previous=None
        self.submitted={}
        self.turns=[]
        self.turn(next(self.session))

    def turn(self,state):
        if isinstance(state,dict):
            self.present(Lesson(state),'一局对练',len(self.submitted),0,'一局对练    /    碰杠、报听和胡牌自动处理')
            return
        scores,_,winner,loser=state
        self.session=None
        self.last_game=None
        if self.turns and len(self.turns)==len(self.submitted):
            try:
                self.last_game=self.book.save_game(self.turns,scores,winner,loser)
            except (sqlite3.Error,ValueError):
                pass
        out=self.panel('一局对练','对练结算    /    模拟分数')
        self.finish_page()
        line_label(out,game_result(dict(scores=scores,winner=winner,loser=loser)),21,INK,True)
        if self.last_game:
            turns=self.book.game_rows(self.last_game)
            line_label(out,f"本局共 {len(turns)} 手，首次作答通过 {sum(r['passed'] for r in turns)} 手。",16,TEAL)
            out.addWidget(action('整局回看',lambda:self.games(self.last_game),True))
        else:
            line_label(out,'本局记录不完整，未保存整局。已保存的单题可在复盘记录中查看。')
        out.addWidget(action('再来一局',self.game))
        out.addStretch()

    def finish_page(self):
        self.key=None
        self.back.hide()
        self.session=self.retry=self.previous=None

    def close_rules(self):
        if self.key is None:
            return self.fresh() if self.bank_rows else self.enter('随机起手')
        super().close_rules()

    def mistakes(self):
        rows=self.book.recent(True)
        if not rows:
            out=self.panel('错题重练','错题重练','目前没有待练题。每个局面只看最近一次作答。')
            out.addWidget(action('继续新题',self.fresh,True))
            out.addStretch()
            return
        if not self.leave_round():
            return
        self.retry=RetryRound(rows)
        self.theme='错题重练'
        self.submitted={}
        self.retry_item()

    def retry_item(self):
        self.previous=self.retry.current
        self.present(lesson_for(self.previous['state']),'错题重练',self.retry.index,
                     len(self.retry.rows),'错题重练   /   '+self.previous['source'])

    def retry_step(self):
        ok=self.lesson.correct(self.pick) if self.pick is not None else None
        if self.retry.advance(ok,self.pick is not None and self.recorded):
            self.retry_item()
            return
        out=self.panel('错题重练','错题重练    /    本轮小结')
        self.summary=self.retry.summary()
        self.finish_page()
        line_label(out,self.summary,22,INK,True)
        left=self.book.stats()[2]
        line_label(out,f'还有 {left} 道待练题。跳过的题目不计入本轮成绩。' if left else '本轮错题已全部通过。')
        if left:
            out.addWidget(action('再练剩余题',self.mistakes,True))
        out.addWidget(action('继续新题',self.fresh))
        out.addStretch()

    def history(self):
        out=self.panel('复盘记录','复盘记录    /    单题')
        out.addWidget(action('整局回看    →',self.games))
        self.history_list(out,self.book.recent())

    def games(self,game_id=None,turn=1):
        out=self.panel('复盘记录','复盘记录    /    整局回看')
        games=self.book.games()
        bar=row(None,12)
        out.addLayout(bar)
        bar.addWidget(action('单题记录',self.history))
        if not games:
            line_label(out,'完成一局对练后，可以在这里逐手回看。')
            out.addStretch()
            return
        choice=QComboBox()
        for g in games:
            choice.addItem(f"{g['created']}     ·     {g['count']} 手     ·     通过 {g['passed']} 手")
        idx=next((i for i,g in enumerate(games) if g['id']==game_id),0)
        choice.setCurrentIndex(idx)
        choice.activated.connect(lambda i:self.games(games[i]['id']))
        bar.addWidget(choice,1)
        game=games[idx]
        line_label(out,game_result(game),16,TEAL,True)
        self.history_list(out,self.book.game_rows(game['id']),turn-1)

    def history_list(self,out,rows,index=0):
        if not rows:
            line_label(out,'还没有答题记录。先试一题，提交选择后就能在这里重做。')
            out.addStretch()
            return
        self.records=rows
        listing=self.listing=QListWidget()
        listing.setMinimumHeight(154)
        listing.setUniformItemSizes(True)
        out.addWidget(listing,1)
        for r in rows:
            title=(f"第 {r['turn']} 手    ·    余牌 {r['state']['wall']} 张" if 'turn' in r
                   else r['created']+'    ·    '+r['source'])
            listing.addItem(title+'      '+pick_name(r['pick'])+'      '+('通过' if r['passed'] else '待重练'))
        cards=row(None,4)
        out.addLayout(cards)
        detail=line_label(out,'',15,TEAL,True)
        def preview(i):
            if i<0:
                return
            clear(cards)
            r=rows[i]
            q=lesson_for(r['state'])
            best=r.get('reference',q.best)
            strip(cards,q.hand,39,{r['pick']:'#edaf50',best:TEAL})
            detail.setText('当时选择  '+pick_name(r['pick'])+'      ·      参考  '+pick_name(best)+'      ·      重做保留原记录')
        listing.currentRowChanged.connect(preview)
        listing.setCurrentRow(index)
        def redo():
            r=rows[listing.currentRow()]
            self.begin('复盘记录',[lesson_for(r['state'])],theme='复盘重做',previous=r)
        listing.itemDoubleClicked.connect(lambda item:redo())
        self.redo=action('重做这一手',redo,True)
        out.addWidget(self.redo,0,ALIGN.AlignRight)

    def editor(self):
        out=self.panel('导入牌局','导入牌局    /    手动录题',
                       '万 m    筒 p    条 s    东南西北中发白 1z – 7z。手牌含摸牌，碰杠请另填全组。')
        grid=QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)
        self.fields={}
        self.flags=[]
        for i,(k,label,hint) in enumerate([
            ('hand','我的手牌','例如 4566m4567p567899s'),('groups','我的碰杠','例如 6666s222p'),
            ('offer','当前来牌','判断碰或杠时填写一张，不重复计入牌河'),
            ('public','其他明牌','我的弃牌和其他三家的碰杠'),
            ('up','上家弃牌',''),('across','对家弃牌',''),('down','下家弃牌',''),
            ('wall','剩余牌数','可留空，或输入 1 至 84')]):
            grid.addWidget(text(label,14,INK,True),i,0)
            f=QLineEdit()
            f.setMaxLength(272)
            f.setPlaceholderText(hint)
            f.setAccessibleName(label)
            f.returnPressed.connect(self.submit)
            self.fields[k]=f
            grid.addWidget(f,i,1)
            if 4<=i<=6:
                flag=QCheckBox('已听')
                self.flags.append(flag)
                grid.addWidget(flag,i,2)
        grid.setColumnStretch(1,1)
        out.addLayout(grid)
        self.error=line_label(out,'已被碰杠的牌从牌河移除。对手明牌只扣余量，不推断副露组数。',13)
        bar=row(None,10)
        out.addLayout(bar)
        if all((ROOT/f).is_file() for f in ('vision.py','catalog.py','samples.py','faces.npz','catalog.npz')):
            bar.addWidget(action('截图转题',self.open_image))
        bar.addStretch()
        bar.addWidget(action('填入示例',self.fill_example))
        bar.addWidget(action('生成练习题    →',self.submit,True))
        out.addStretch()
        self.fields['hand'].setFocus()

    def fill_example(self):
        s=question('攻防',0)
        for k,val in zip(self.fields,[s['hand'],'','',s['public'],*s['rivers'],str(s['wall'])]):
            self.fields[k].setText(val)
        for flag,on in zip(self.flags,s['ready']):
            flag.setChecked(on)

    def submit(self):
        data={k:f.text().strip() for k,f in self.fields.items()}
        wall=data.pop('wall')
        try:
            if wall and (not wall.isdecimal() or len(wall)>2 or not 1<=int(wall)<=84):
                raise ValueError('剩余牌数请填 1 至 84，或留空。')
            data.update(scene='牌桌',wall=int(wall) if wall else None,
                        rivers=[data.pop(k) for k in ('up','across','down')],
                        ready=[flag.isChecked() for flag in self.flags])
            q=capture_lesson(data)
        except ValueError as error:
            self.error.setText(str(error))
            return
        self.begin('导入牌局',[q],theme='手动录题')

    def open_image(self):
        path=QFileDialog.getOpenFileName(self,'导入截图','','牌桌图片 (*.png *.jpg *.jpeg)')[0]
        if not path:
            return
        try:
            from samples import load
            from vision import read
            image=load(path)
            if image is None:
                raise ValueError('无法读取图片')
            q=capture_lesson(read(image))
        except (ImportError,OSError,ValueError,RuntimeError) as e:
            self.error.setText('无法导入，请核对图片或手动录题。'+str(e))
            return
        self.begin('导入牌局',[q],theme='截图转题')


    def draws(self):
        if not self.comparison:
            return
        self.model=PairedDraws(self.lesson,*self.comparison)
        self.draw_view()

    def draw_view(self):
        m=self.model
        out=self.panel(self.key,'同牌序推演    /    两路各摸同一张')
        for i,b in enumerate(m.branches):
            title='打'+name(m.discards[i])+'    ·    '
            status='自摸' if b.won else route_caption(b.route)
            if m.draws and not b.won:
                status+='    ·    本轮打'+name(b.discard)
            line_label(out,title+status,15,TEAL,True)
            bar=row(None,3)
            strip(bar,b.hand,31)
            out.addLayout(bar)
        bar=row(None,8)
        bar.addWidget(text(f'已摸 {len(m.draws)} / {m.limit}    '+tiles(m.draws),14,INK,True))
        bar.addStretch()
        def control(label,fn,enabled):
            b=action(label,lambda:self.change_draw(fn))
            b.setEnabled(enabled)
            bar.addWidget(b)
        control('撤回',m.undo,bool(m.draws))
        control('重来',m.reset,bool(m.draws))
        control('随机摸牌',m.random_draw,not m.done)
        out.addLayout(bar)
        line_label(out,'蓝色仅第一路有效，绿色仅第二路有效，金色两路都有效。数字为未见上限。',13)
        grid=QGridLayout()
        grid.setSpacing(5)
        self.draw_choices=[]
        for t,count in enumerate(m.stock):
            a,b=[not x.won and t in x.route['effective'] for x in m.branches]
            bg='#ffedbc' if a and b else '#d9ecfa' if a else '#ccefe2' if b else '#eef2f3'
            btn=button(str(count),lambda tile=t:self.change_draw(lambda:m.draw(tile)))
            btn.setIcon(QIcon(face(t,24)))
            btn.setIconSize(QSize(24,35))
            btn.setToolTip(name(t))
            btn.setAccessibleName(name(t))
            btn.setStyleSheet('QPushButton {background:'+bg+';border-radius:6px;padding:3px;} QPushButton:hover {border:1px solid #087864;}')
            btn.setEnabled(bool(count) and not m.done)
            self.draw_choices.append(btn)
            grid.addWidget(btn,t//9,t%9)
        out.addLayout(grid)
        line_label(out,'推演已结束，可撤回或重来。' if m.done else '只看自己的后续摸打，未加入其他三家的动作。推演不计成绩。',13)
        out.addStretch()

    def change_draw(self,fn):
        fn()
        self.draw_view()


def route_caption(r):
    shape=r['blocked'] or (f"{r['distance']} 向听" if r['distance'] else '听 '+tiles(r['ron']))
    return shape+f"  ·  进张上限 {r['count']} 张"


def main():
    test='--self-test' in sys.argv
    if test:
        os.environ['QT_QPA_PLATFORM']='offscreen'
    app=QApplication([])
    app.setStyle('Fusion')
    from qt_api import QFontDatabase
    if 'Microsoft YaHei UI' not in QFontDatabase.families() and os.environ.get('WINDIR'):
        for font in ('msyh.ttc','msyhbd.ttc'):
            QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/font))
    app.setFont(QFont('Microsoft YaHei UI',10))
    if (ROOT/'dojo.ico').exists():
        app.setWindowIcon(QIcon(str(ROOT/'dojo.ico')))
    if test:
        from check_studio import run
        run(app,Studio,database)
        return 0
    try:
        book=Book(database())
    except (OSError,sqlite3.Error):
        QMessageBox.critical(None,'扣点研习室','无法打开练习记录，请检查数据目录权限及可用空间。')
        return 1
    try:
        win=Studio(book)
        win.show()
        return app.exec()
    finally:
        book.close()


if __name__=='__main__':
    sys.exit(main())
