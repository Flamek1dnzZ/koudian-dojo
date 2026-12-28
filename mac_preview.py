"""Qt 研习室共用牌桌和只读练习入口。"""
import os
import sys
from functools import lru_cache
from pathlib import Path

from qt_api import (Qt, QSize, QRectF, QColor, QFont, QFontDatabase, QFontMetrics, QIcon,
                    QPainter, QPixmap, QLinearGradient, QSvgRenderer, QApplication, QComboBox,
                    QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QSizeGrip,
                    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from vector_tiles import render_tile
from core import name, parse
from dojo import Lesson, question
from curriculum import catalog, explanation, mix_topics, position
from courses import CHAPTERS,TRACKS,FOCUS,course
from route_review import Review
import random


ALIGN=Qt.AlignmentFlag
TEAL='#087864'
INK='#1b2933'
GRAY='#69767e'
ICONS={
    '新手规则':'<path d="M12 6Q6 2 2 5v14q5-3 10 1 5-4 10-1V5q-4-3-10 1v14"/>',
    '听口':'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    '分级题库':'<path d="M4 5a2 2 0 0 1 2-2h14v18H6a2 2 0 0 1-2-2zm0 14a2 2 0 0 1 2-2h14M9 7h6M9 11h4"/>',
    '牌效':'<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M4 10h16M10 10v10"/>',
    '攻防':'<path d="M12 3l8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6zM9 12l2 2 4-4"/>',
    '留杠':'<rect x="3" y="5" width="12" height="16" rx="3"/><path d="M8 2h10q3 0 3 3v11M9 10v6m-3-3h6"/>',
    '特殊牌型':'<path d="M10 4q1 9 8 9-7 1-8 9-1-8-8-9 7 0 8-9zM18 2v6m-3-3h6"/>',
    '随机起手':'<path d="M3 6h3c6 0 6 12 12 12h3m-3-3 3 3-3 3M3 18h3c6 0 6-12 12-12h3m-3-3 3 3-3 3"/>',
    'left':'<path d="M15 5l-7 7 7 7"/>',
    'right':'<path d="M9 5l7 7-7 7"/>',
    'bulb':'<path d="M9 18h6m-5 3h4M8 15c0-2-3-3-3-7a7 7 0 0 1 14 0c0 4-3 5-3 7z"/>',
}


def icon(key,color):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[key]}</svg>'
    pic=QPixmap(44,44)
    pic.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pic)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pic)


@lru_cache(180)
def face(t,w):
    result=QPixmap.fromImage(render_tile(t,w*2))
    result.setDevicePixelRatio(2)
    return result


def row(parent=None,gap=0):
    layout=QHBoxLayout(parent)
    layout.setContentsMargins(0,0,0,0)
    layout.setSpacing(gap)
    return layout


def text(value,size=14,color=INK,bold=False):
    label=QLabel(value)
    label.setStyleSheet(f'font-size:{size}px;color:{color};font-weight:{600 if bold else 400};background:transparent;')
    label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return label


def button(title,callback):
    b=QPushButton(title)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda checked=False:callback())
    return b


def clear(layout):
    while layout.count():
        item=layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class Title(QWidget):
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.window().zoom()


class Traffic(Title):
    def __init__(self,window):
        super().__init__()
        self.setFixedHeight(58)
        line=row(self,8)
        line.setContentsMargins(10,0,0,0)
        self.dots=[]
        for color,sign,title,call in [('#ff6058','×','关闭窗口',window.close),
                                      ('#ffbd44','−','最小化',window.showMinimized),
                                      ('#28c840','+','最大化或还原',window.zoom)]:
            b=button('',call)
            b.setAccessibleName(title)
            b.setToolTip(title)
            b.setFixedSize(14,14)
            b.setStyleSheet(f'border:0;border-radius:7px;background:{color};color:#453226;font: bold 12px Arial;')
            self.dots.append((b,sign))
            line.addWidget(b)
        line.addStretch()

    def enterEvent(self,event):
        for b,sign in self.dots:
            b.setText(sign)

    def leaveEvent(self,event):
        for b,_ in self.dots:
            b.setText('')


class Felt(QFrame):
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.window().fit_table()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad=QLinearGradient(0,0,self.width(),self.height())
        grad.setColorAt(0,QColor('#196c61'))
        grad.setColorAt(1,QColor('#09463f'))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(self.rect()),18,18)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QColor(235,255,241,10))
        for radius in range(125,500,15):
            p.drawEllipse(self.width()-radius,-radius,radius*2,radius*2)
        p.end()


class RulesPage(QWidget):
    def __init__(self,studio):
        super().__init__()
        self.studio=studio
        layout=QVBoxLayout(self)
        layout.setContentsMargins(32,0,32,20)
        layout.setSpacing(0)
        top=Title()
        top.setFixedHeight(58)
        tools=row(top)
        tools.addWidget(text('新手规则    /    山西扣点 · 经典场',14,GRAY))
        tools.addStretch()
        self.back=button('返回原题    →',studio.close_rules)
        self.back.setStyleSheet('color:#087864;font-size:14px;font-weight:bold;padding:8px;')
        tools.addWidget(self.back)
        layout.addWidget(top)
        line=QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet('background:#e6ebec;')
        layout.addWidget(line)
        layout.addStretch(1)
        center=QWidget()
        center.setMaximumWidth(1050)
        content=QVBoxLayout(center)
        content.setContentsMargins(0,8,0,0)
        content.setSpacing(14)
        tabs=row(None,6)
        self.tabs=[]
        for i,c in enumerate(CHAPTERS):
            b=button(f'{i+1:02d}   {c.title}',lambda n=i:self.select(n))
            b.setFixedHeight(36)
            tabs.addWidget(b,1)
            self.tabs.append(b)
        content.addLayout(tabs)
        self.heading=text('',24,INK,True)
        content.addWidget(self.heading)
        table=QFrame()
        table.setObjectName('example')
        table.setStyleSheet('#example {background:#10574e;border-radius:16px;}')
        field=QVBoxLayout(table)
        field.setContentsMargins(12,16,12,15)
        field.setSpacing(10)
        self.example=row(None,3)
        field.addLayout(self.example)
        self.caption=text('',14,'#d4f1e9')
        self.caption.setAlignment(ALIGN.AlignCenter)
        field.addWidget(self.caption)
        content.addWidget(table)
        self.lines=[]
        for i in range(3):
            paragraph=row(None,10)
            paragraph.addWidget(text('●',10,TEAL))
            line=text('',15,INK)
            line.setWordWrap(True)
            paragraph.addWidget(line,1)
            self.lines.append(line)
            content.addLayout(paragraph)
        card=QFrame()
        card.setObjectName('quiz')
        card.setStyleSheet('#quiz {background:#f1f5f5;border:1px solid #e3ebeb;border-radius:14px;}')
        quiz=QVBoxLayout(card)
        quiz.setContentsMargins(18,14,18,10)
        quiz.setSpacing(9)
        self.quiz=text('',15,INK,True)
        quiz.addWidget(self.quiz)
        options=row(None,10)
        self.choices=[]
        for i in range(3):
            b=button('',lambda n=i:self.choose(n))
            b.setFixedHeight(36)
            options.addWidget(b,1)
            self.choices.append(b)
        quiz.addLayout(options)
        self.feedback=text('',14,TEAL)
        self.feedback.setWordWrap(True)
        self.feedback.setMinimumHeight(30)
        quiz.addWidget(self.feedback)
        content.addWidget(card)
        foot=row()
        foot.addWidget(text('按研习室经典场规则讲解，其他房间以实际规则为准。',13,GRAY))
        foot.addStretch()
        self.practice=button('',lambda:studio.enter(self.chapter.track))
        self.practice.setStyleSheet('background:#087864;color:white;border-radius:10px;padding:10px 18px;font-weight:bold;')
        foot.addWidget(self.practice)
        content.addLayout(foot)
        strip=row()
        strip.addStretch(1)
        strip.addWidget(center,10000)
        strip.addStretch(1)
        layout.addLayout(strip)
        layout.addStretch(2)
        self.select(0)

    def select(self,index):
        self.chapter=c=CHAPTERS[index]
        for i,b in enumerate(self.tabs):
            bg,fg=('#d6e9e5','#066956') if index==i else ('#f1f4f5',GRAY)
            b.setStyleSheet(f'background:{bg};color:{fg};border-radius:9px;font-size:14px;font-weight:bold;')
        self.heading.setText(c.heading)
        clear(self.example)
        self.example.addStretch()
        for j,group in enumerate(c.groups):
            if j:
                self.example.addSpacing(10)
            for t in parse(group):
                pic=QLabel()
                pic.setPixmap(face(t,44 if len(c.groups)>3 else 52))
                pic.setAccessibleName(name(t))
                self.example.addWidget(pic)
        self.example.addStretch()
        self.caption.setText(c.caption)
        for label,value in zip(self.lines,c.lines):
            label.setText(value)
        self.quiz.setText('试一试    '+c.quiz)
        self.practice.setText('去练'+TRACKS[c.track].title+'    →')
        self.choose(None)

    def choose(self,index):
        c=self.chapter
        for i,b in enumerate(self.choices):
            b.setText(c.options[i])
            bg,fg='white',INK
            if i==index:
                bg,fg=('#d6e9e5',TEAL) if i==c.correct else ('#ffead7','#9b4919')
            b.setStyleSheet(f'background:{bg};color:{fg};border:1px solid #dae5e4;border-radius:8px;')
        self.feedback.setText('这道小测不计分，可以反复尝试。' if index is None else c.feedback(index))


class ReviewPage(QWidget):
    """只在提交后打开，切换对照牌不会改变原题或首次作答。"""
    def __init__(self,studio):
        super().__init__()
        layout=QVBoxLayout(self)
        layout.setContentsMargins(30,0,24,18)
        layout.setSpacing(8)
        top=Title()
        top.setFixedHeight(58)
        tools=row(top)
        tools.addWidget(text('打法详解    /    进张与点炮风险',16,INK,True))
        tools.addStretch()
        self.back=button('返回原题    →',studio.close_rules)
        self.back.setStyleSheet('color:#087864;font-size:14px;font-weight:bold;padding:8px;')
        tools.addWidget(self.back)
        layout.addWidget(top)
        self.options=row(None,8)
        layout.addLayout(self.options)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet('QScrollArea, #reviewBody {background:#fcfdfd;}')
        layout.addWidget(self.scroll,1)

    def open(self,model):
        self.model=model
        clear(self.options)
        self.tabs={}
        self.options.addWidget(text('对比',14,GRAY))
        for t,title in model.labels.items():
            b=button(title+' · '+name(t),lambda v=t:self.select(v))
            b.setIcon(QIcon(face(t,21)))
            b.setIconSize(QSize(20,29))
            b.setFixedHeight(40)
            self.options.addWidget(b)
            self.tabs[t]=b
        self.options.addStretch()
        self.select(model.default)

    def select(self,t):
        m=self.model
        self.selected=t
        for i,b in self.tabs.items():
            bg,fg=('#d6e9e5',TEAL) if i==t else ('#edf1f3',GRAY)
            b.setStyleSheet(f'background:{bg};color:{fg};padding:0 12px;border-radius:9px;font-weight:bold;')
        page=QWidget()
        page.setObjectName('reviewBody')
        layout=QVBoxLayout(page)
        layout.setContentsMargins(0,6,12,12)
        layout.setSpacing(10)
        def paragraph(s,color=GRAY,size=14,bold=False):
            p=text(s,size,color,bold)
            p.setWordWrap(True)
            layout.addWidget(p)
        totals=row(None,12)
        for tile,(title,formula,rule) in zip((m.q.best,t),m.breakdown(t)):
            card=QFrame()
            card.setObjectName('total')
            card.setStyleSheet('#total {background:#eef5f3;border-radius:12px;}')
            body=row(card,14)
            body.setContentsMargins(16,12,12,12)
            pic=QLabel()
            pic.setPixmap(face(tile,42))
            body.addWidget(pic)
            col=QVBoxLayout()
            col.addWidget(text(title,15,TEAL,True))
            col.addWidget(text(formula,17,INK,True))
            body.addLayout(col,1)
            totals.addWidget(card,1)
        layout.addLayout(totals)
        paragraph(m.summary(t),INK,15,True)
        paragraph('当前点炮风险',TEAL,16,True)
        for note in m.risks(t):
            paragraph(note,INK)
        paragraph('进张从哪里来',TEAL,16,True)
        for note in m.rules(t):
            paragraph(note)
        for title,total,entries in m.groups(t):
            paragraph(f'{title}    ·    {total} 张',INK,15,True)
            for i,formula,n in entries:
                line=row(None,12)
                card=QLabel()
                card.setPixmap(face(i,23))
                line.addWidget(card)
                line.addWidget(text(name(i),14,INK,True))
                line.addWidget(text(formula,14,GRAY),1)
                line.addWidget(text(f'余 {n} 张',14,TEAL,True))
                layout.addLayout(line)
        layout.addStretch()
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(0)


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('扣点研习室 · 界面预览')
        # Windows 的 Qt 平台插件在普通顶层窗口显示时会调用 Direct3DCreate9
        # 查询显卡。无父窗口的非模态 Dialog 可绕过此路径，保留自绘窗口按钮。
        kind=Qt.WindowType.Dialog if sys.platform=='win32' else Qt.WindowType.Window
        self.setWindowFlags(kind|Qt.WindowType.FramelessWindowHint|
                            Qt.WindowType.WindowMinMaxButtonsHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(1110,720)
        self.setMinimumSize(1050,680)
        self.setStyleSheet('QPushButton {border:0;background:transparent;color:#39464c;font-size:14px;}'
                           'QPushButton:hover {background:#e7ecec;border-radius:7px;}'
                           'QPushButton:disabled {color:#abb5b9;}')
        self.navigation={}
        body=row(self)
        sidebar=QFrame()
        sidebar.setObjectName('side')
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet('#side {background:#eff2f4;border:1px solid #dadfe1;border-top-left-radius:15px;border-bottom-left-radius:15px;}')
        body.addWidget(sidebar)
        nav=QVBoxLayout(sidebar)
        nav.setContentsMargins(14,0,14,22)
        nav.setSpacing(5)
        self.traffic=Traffic(self)
        nav.addWidget(self.traffic)
        brand=row(None,10)
        logo=text('研',18,'white',True)
        logo.setFixedSize(34,34)
        logo.setAlignment(ALIGN.AlignCenter)
        logo.setStyleSheet('background:#087864;color:white;border-radius:10px;font-size:18px;font-weight:bold;')
        brand.addSpacing(8)
        brand.addWidget(logo)
        brand.addWidget(text('扣点研习室',18,INK,True))
        brand.addStretch()
        nav.addLayout(brand)
        try:
            self.deck=catalog()
        except (OSError,ValueError):
            self.deck=[]
        self.themes={}
        self.bank_index=0
        if self.deck:
            random.SystemRandom().shuffle(self.deck)
            self.deck=mix_topics(self.deck)
            self.themes['分级题库']=('分级题库',len(self.deck))
        else:
            nav.addWidget(text('   题库暂不可用',13,GRAY))
        self.courses={k:course(k,self.deck) for k in TRACKS}
        self.indices={}
        for key,steps in self.courses.items():
            self.themes[key]=(TRACKS[key].title,len(steps))
        self.themes['随机起手']=('随机起手',None)
        self.sidebar(nav)
        main=QFrame()
        main.setObjectName('main')
        main.setStyleSheet('#main {background:#fcfdfd;border:1px solid #dadfe1;border-left:0;border-top-right-radius:15px;border-bottom-right-radius:15px;}')
        body.addWidget(main,1)
        self.pages=QStackedWidget()
        row(main).addWidget(self.pages)
        self.board=QWidget()
        self.pages.addWidget(self.board)
        self.rules=RulesPage(self)
        self.pages.addWidget(self.rules)
        self.review=ReviewPage(self)
        self.pages.addWidget(self.review)
        layout=QVBoxLayout(self.board)
        layout.setContentsMargins(32,0,32,22)
        layout.setSpacing(0)
        toolbar=Title()
        toolbar.setFixedHeight(58)
        tools=row(toolbar,5)
        self.prev=button('',lambda:self.step(-1))
        for b,k,title in [(self.prev,'left','上一题'),(button('',lambda:self.step(1)),'right','下一题')]:
            b.setIcon(icon(k,GRAY))
            b.setToolTip(title)
            b.setFixedSize(28,28)
            tools.addWidget(b)
        self.forward=b
        self.tools=tools
        self.crumb=text('',14,GRAY)
        tools.addSpacing(9)
        tools.addWidget(self.crumb)
        tools.addStretch()
        self.bank_rows=self.deck
        self.topic_indices={}
        self.active_topic=None
        self.topic_filter=QComboBox()
        self.topic_filter.setAccessibleName('按知识点选题')
        self.topic_filter.setStyleSheet('QComboBox {border:1px solid #dce6e3;border-radius:7px;padding:5px 10px;color:#087864;background:white;font-size:13px;}')
        self.topic_filter.addItem('全部知识点',None)
        for topic in sorted({r['topic'] for r in self.deck}):
            self.topic_filter.addItem(topic,topic)
        self.topic_filter.currentIndexChanged.connect(self.filter_bank)
        tools.addWidget(self.topic_filter)
        tools.addSpacing(9)
        self.number=text('',14,GRAY)
        tools.addWidget(self.number)
        layout.addWidget(toolbar)
        divider=QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet('background:#e6ebec;')
        layout.addWidget(divider)
        head=row()
        self.title=text('这一手，你会打哪张？',26,INK,True)
        head.addWidget(self.title)
        self.move_bar=row(None,6)
        head.addLayout(self.move_bar)
        head.addStretch()
        self.next_button=button('下一题    →',lambda:self.step(1))
        self.next_button.setFixedSize(102,38)
        self.next_button.setStyleSheet('QPushButton {background:#087864;color:white;border-radius:10px;font-weight:bold;} QPushButton:hover {background:#096353;}')
        head.addWidget(self.next_button)
        layout.addSpacing(20)
        layout.addLayout(head)
        layout.addSpacing(18)
        self.table=Felt()
        # 旧牌图尺寸不能成为窗口还原时的最小宽度。
        self.table.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored)
        layout.addWidget(self.table,5)
        field=QVBoxLayout(self.table)
        field.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        field.setContentsMargins(26,20,26,20)
        field.setSpacing(8)
        self.rivers=row(None,14)
        field.addLayout(self.rivers)
        field.addStretch()
        self.mine=row(None,5)
        field.addLayout(self.mine)
        line=QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet('background:rgba(255,255,255,46);')
        field.addWidget(line)
        info=row()
        info.addWidget(text('我的手牌',14,'#e2f6ef',True))
        info.addStretch()
        self.wall=text('',13,'#c5dfdb')
        info.addWidget(self.wall)
        field.addLayout(info)
        self.hand=row(None,1)
        field.addLayout(self.hand)
        layout.addSpacing(18)
        self.heading=text('',17,INK,True)
        analysis=row()
        analysis.addWidget(self.heading)
        analysis.addStretch()
        self.analysis=analysis
        self.details=button('进张与风险详解    →',self.open_details)
        self.details.setStyleSheet('color:#087864;font-weight:bold;font-size:14px;padding:2px 6px;')
        analysis.addWidget(self.details)
        layout.addLayout(analysis)
        layout.addSpacing(9)
        self.compare=row(None,12)
        layout.addLayout(self.compare)
        layout.addSpacing(10)
        self.reason=text('',14,GRAY)
        self.reason.setWordWrap(True)
        self.reason.setMinimumHeight(46)
        self.reason.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Minimum)
        layout.addWidget(self.reason)
        self.grip=QSizeGrip(self)
        self.start()

    def start(self):
        self.load('分级题库' if self.deck else '攻防',0)

    def sidebar(self,nav):
        nav.addSpacing(15)
        self.guide=button('   新手规则',self.open_rules)
        self.guide.setIconSize(QSize(19,19))
        self.guide.setFixedHeight(40)
        nav.addWidget(self.guide)
        for key,(title,_) in self.themes.items():
            if key in ('牌效','随机起手'):
                nav.addSpacing(14)
                nav.addWidget(text('   专项训练' if key=='牌效' else '   自由练习',12,GRAY,True))
                nav.addSpacing(3)
            b=button('   '+title,lambda k=key:self.enter(k))
            b.setFixedHeight(40)
            b.setIconSize(QSize(19,19))
            nav.addWidget(b)
            self.navigation[key]=b
        nav.addStretch()
        nav.addWidget(text('   本地预览',13,TEAL,True))
        nav.addWidget(text('   不计入练习成绩',12,GRAY))

    def resizeEvent(self,event):
        self.grip.move(self.width()-20,self.height()-20)
        self.fit_cards()
        super().resizeEvent(event)

    def fit_table(self):
        if not getattr(self,'buttons',None):
            return
        # 按完整手牌留位。纵向给三家牌河、碰杠、自己的弃牌和各行文字留空间。
        area=self.table.layout().contentsRect()
        width=(area.width()-13-8)//14-4
        available=area.height()-110
        scale=min(width/48,available/(1.39*(48+self.public_height)))
        w=max(34,int(scale*48))
        if self.tile_width==w:
            return
        # 复用高分辨率图标，拖动窗口时只在跨档后重新采样。
        icon_width=max(128,((w+63)//64)*64)
        self.tile_width=w
        h=round(w*1.39)+2
        for b,t in self.buttons:
            if self.icon_width!=icon_width:
                b.setIcon(QIcon(face(t,icon_width)))
            b.setFixedSize(w+4,h+8)
            b.setIconSize(QSize(w,h))
        self.icon_width=icon_width
        for img,t,base in self.mini_tiles:
            img.setPixmap(face(t,max(10,int(base*w/48))))

    def fit_cards(self):
        scale=max(1,min((self.width()-320)/790,(self.height()-400)/320))
        width=int(39*scale)
        for frame,pic,t in self.cards:
            frame.setFixedHeight(max(90,round(width*1.39)+26))
            if t is not None:
                pic.setPixmap(face(t,width))

    def zoom(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def highlight(self,key):
        for k,b in [('新手规则',self.guide),*self.navigation.items()]:
            b.setIcon(icon(k,TEAL if k==key else GRAY))
            style='background:#d6e9e5;color:#066956;font-weight:bold;' if k==key else ''
            b.setStyleSheet('QPushButton {text-align:left;padding-left:12px;border-radius:9px;'+style+'}')

    def open_rules(self):
        self.pages.setCurrentWidget(self.rules)
        self.highlight('新手规则')

    def close_rules(self):
        self.pages.setCurrentWidget(self.board)
        self.highlight(self.key)

    def enter(self,key):
        if key==self.key:
            self.close_rules()
            return
        self.load(key,self.bank_index if key=='分级题库' else self.indices.get(key,0))

    def filter_bank(self,index):
        self.topic_indices[self.active_topic]=self.bank_index
        self.active_topic=self.topic_filter.itemData(index)
        self.deck=([r for r in self.bank_rows if r['topic']==self.active_topic]
                   if self.active_topic else self.bank_rows)
        self.themes['分级题库']=('分级题库',len(self.deck))
        self.load('分级题库',self.topic_indices.get(self.active_topic,0))

    def step(self,by):
        count=self.themes[self.key][1]
        n=self.index+by
        self.load(self.key,n%count if count else max(0,n))

    def load(self,key,n):
        self.pages.setCurrentWidget(self.board)
        self.key,self.index=key,n
        self.indices[key]=n
        self.step_info=self.courses[key][n] if key in self.courses else None
        self.item=self.deck[n] if key=='分级题库' else self.step_info.item if self.step_info else None
        state=self.step_info.state if self.step_info else position(self.item) if self.item else question(key,n)
        self.lesson=Lesson(state)
        self.pick=None
        title,count=self.themes[key]
        self.topic_filter.setVisible(key=='分级题库')
        if key=='分级题库':
            self.bank_index=n
            self.crumb.setText(f"分级题库   /   {self.item['level']}   ·   {self.item['topic']}")
        elif self.step_info:
            stage=self.item['level']+'   ·   '+self.item['topic'] if self.item else '引导题'
            self.crumb.setText(f'专项训练   /   {title}   /   {stage}')
        else:
            self.crumb.setText('自由练习   /   '+title)
        self.number.setText(f'第 {n+1:02d} 题'+(f'   /   {count:,}' if count else ''))
        self.prev.setEnabled(n>0)
        self.highlight(key)
        self.show_hand(key)

    def show_hand(self,key):
        s=self.lesson.state
        clear(self.rivers)
        clear(self.mine)
        clear(self.hand)
        self.buttons=[]
        self.tile_width=None
        self.icon_width=None
        self.mini_tiles=[]
        tallest=0
        for j,seat in enumerate(('上家','对家','下家')):
            col=QVBoxLayout()
            col.setSpacing(5)
            namebar=row(None,10)
            namebar.addWidget(text(seat,14,'white',True))
            on=s.get('ready',[False]*3)[j]
            namebar.addWidget(text('● 已听' if on else '待核' if on is None else '未听',12,'#ffd280' if on else '#adcec9',bool(on)))
            namebar.addStretch()
            col.addLayout(namebar)
            meld=s.get('exposed',['']*3)[j]
            if meld:
                shown=row(None,1)
                shown.addWidget(text('碰杠 ',12,'#ffd280'))
                self.mini(shown,meld,14)
                col.addLayout(shown)
            raw=s.get('rivers',['']*3)[j]
            tiles=parse(raw)
            river_width=19 if len(tiles)>6 else 31
            tallest=max(tallest,(14 if meld else 0)+river_width*((len(tiles)+10)//11))
            for start in range(0,max(1,len(tiles)),11):
                river=row(None,1)
                self.mini(river,tiles[start:start+11],river_width)
                col.addLayout(river)
            self.rivers.addLayout(col,1)
        self.public_height=tallest+(15 if s.get('groups') else 21)
        if s.get('groups'):
            self.mine.addWidget(text('碰杠  ',13,'#ffd280'))
            self.mini(self.mine,s['groups'],15)
        self.mine.addWidget(text('其他明牌   ' if key=='导入牌局' else '我的弃牌   ',13,'#c5dfdb'))
        self.mini(self.mine,s.get('public',''),15 if s.get('groups') else 21)
        self.wall.setText(f"余牌  {s['wall']} 张" if s.get('wall') is not None else '余牌未知' if any(s.get('rivers',[])) else '手牌练习')
        self.hand.addStretch()
        for i,t in enumerate(self.lesson.hand):
            if i==13 and key=='随机起手':
                self.hand.addSpacing(8)
            b=button('',lambda v=t,pos=i:self.answer(v,pos))
            b.setToolTip(name(t))
            b.setAccessibleName(name(t))
            self.hand.addWidget(b)
            self.buttons.append((b,t))
        self.hand.addStretch()
        self.fit_table()
        self.render()

    def mini(self,line,raw,w):
        if not raw:
            line.addWidget(text('暂无弃牌',13,'#a4c9c4'))
        for t in (parse(raw) if isinstance(raw,str) else raw):
            img=QLabel()
            self.mini_tiles.append((img,t,w))
            line.addWidget(img)
        line.addStretch()

    def open_details(self):
        if self.pick is not None:
            self.review.open(Review(self.lesson,*self.comparison))
            self.pages.setCurrentWidget(self.review)

    def answer(self,t,pos=None):
        if self.pick is None:
            self.pick=t
            if self.step_info:
                self.indices[self.key]=(self.index+1)%len(self.courses[self.key])
        self.render(t,self.lesson.hand.index(t) if pos is None else pos)

    def render(self,t=None,pos=None):
        clear(self.compare)
        self.cards=[]
        self.details.setVisible(t is not None)
        for i,(b,v) in enumerate(self.buttons):
            bg='#f6bf67' if i==pos else 'transparent'
            b.setStyleSheet('QPushButton {border-radius:6px;background:'+bg+';} QPushButton:hover {background:#a4ded0;}')
        if t is None:
            self.heading.setText('本题怎么想' if self.step_info else '选一张手牌，看看两种打法')
            hints=FOCUS[self.key] if self.step_info else (('先看牌效','哪些牌可以降低向听？'),
                                                        ('再看风险','谁已经报听，哪些牌能接炮？'))
            for title,desc in hints:
                self.card(title,desc,None)
            self.fit_cards()
            self.reason.setText(self.step_info.prompt if self.step_info else '扣点提示    自摸至少 3 点，接炮至少 6 点。提交后可点击其他手牌比较。')
            return
        q=self.lesson
        self.heading.setText('打法对照   ·   '+('试打' if t!=self.pick else '通过' if q.correct(self.pick) else '再想一想'))
        if len(q.choices)<2:
            self.details.hide()
            self.comparison=None
            self.card('唯一选择    打'+name(t),'没有其他舍牌路线',t)
            self.fit_cards()
            self.reason.setText(q.explain(t))
            return
        if t!=q.best:
            other,label=q.best,'综合首选'
        elif q.risk_alternative is not None:
            other,label=q.risk_alternative,'纯进攻'
        elif self.item:
            other,label=self.item['alternative'],'对照打法'
        else:
            other,label=q.choices[1],'参考次选'
        self.comparison=t,other
        first='你的选择' if self.pick==t else '试打路线'
        if q.correct(t):
            first+=' · '+('综合首选' if t==q.best else '并列首选')
        for value,title in [(t,first),(other,label)]:
            r=q.routes[value]
            state=r['blocked'] or ('可报听' if r['ron'] else f"{r['distance']} 向听")
            self.card(title+'    打'+name(value),state+f"    ·    进张上限 {r['count']} 张",value)
        self.fit_cards()
        reason=q.explain(t)
        if self.item and t==q.best:
            reason=explanation(q,self.item)
        elif self.step_info and not self.item and q.correct(t):
            reason=self.step_info.feedback(q)
        elif self.step_info and not self.item and self.key!='攻防':
            reason+=' '+self.step_info.feedback(q)
        if q.risk_alternative is not None and t in (q.best,q.risk_alternative):
            # 分级题的首选解析已包含攻防原因，还要保留进张上限和题源。
            if not self.item or t!=q.best:
                reason=q.explain(t)
            if q.choices[1]!=q.risk_alternative:
                reason+=' 综合次选是'+name(q.choices[1])+'（'+str(q.routes[q.choices[1]]['count'])+' 张）。'
        self.reason.setText(reason)

    def card(self,title,desc,t):
        frame=QFrame()
        frame.setObjectName('card')
        frame.setStyleSheet('#card {background:#f1f5f5;border:1px solid #e3ebeb;border-radius:13px;}')
        line=row(frame,14)
        line.setContentsMargins(17,10,12,10)
        pic=QLabel()
        self.cards.append((frame,pic,t))
        if t is None:
            pic.setPixmap(icon((self.key if self.step_info else '攻防') if len(self.cards)==2 else 'bulb',TEAL).pixmap(26,26))
        line.addWidget(pic)
        col=QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(text(title,15,TEAL,True))
        description=text(desc,13,GRAY)
        description.setWordWrap(True)
        col.addWidget(description)
        line.addLayout(col,1)
        self.compare.addWidget(frame,1)


if __name__=='__main__':
    testing='--check' in sys.argv
    if testing:
        os.environ['QT_QPA_PLATFORM']='offscreen'
    app=QApplication([])
    if 'Microsoft YaHei UI' not in QFontDatabase.families():
        for f in ('msyh.ttc','msyhbd.ttc'):
            if os.environ.get('WINDIR'):
                QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/f))
    app.setFont(QFont('Microsoft YaHei UI',10))
    win=Preview()
    win.show()
    if testing:
        assert QFontMetrics(app.font()).inFont('麻')
        app.processEvents()
        assert win.key=='分级题库' and win.item==win.deck[0]
        assert len(win.deck)==len(catalog()) and f'{len(win.deck):,}' in win.number.text()
        for _ in range(12):
            win.next_button.click()
        assert win.index==12
        win.load('攻防',0)
        win.navigation['分级题库'].click()
        assert win.index==12
        for i in range(1,win.topic_filter.count()):
            win.topic_filter.setCurrentIndex(i)
            assert win.index==0 and win.deck
            assert all(r['topic']==win.topic_filter.currentData() for r in win.deck)
            win.next_button.click()
        win.topic_filter.setCurrentIndex(1)
        assert win.index==1
        win.topic_filter.setCurrentIndex(0)
        assert win.index==12 and win.deck is win.bank_rows
        # 同分首选可能占据两张卡片，题库解析需要展示有差异的对照选项。
        i=next(j for j,r in enumerate(win.deck) if r['topic']=='保留暗刻' and not r['unique'])
        win.load('分级题库',i)
        win.answer(win.lesson.best)
        assert win.cards[1][2]==win.item['alternative'] and '不计等杠' in win.reason.text()
        win.answer(win.lesson.choices[1])
        assert win.cards[1][2]==win.lesson.best and '同分' in win.reason.text()
        # 不依赖洗题顺序，复核防守改变首选时的题库解析。
        for j,r in enumerate(win.deck):
            if r['topic']=='攻防取舍' and 'state' in r:
                win.load('分级题库',j)
                if win.lesson.risk_alternative is not None:
                    win.answer(win.lesson.best)
                    assert '进张上限' in win.reason.text() and '复演当时' in win.reason.text()
                    break
        else:
            raise AssertionError('缺少攻防取舍测试题')
        win.resize(1050,680)
        for measure in (lambda s:len(s['groups']),lambda s:max(map(len,s['rivers'])),
                        lambda s:max(map(len,s['exposed']))):
            i=max((j for j,r in enumerate(win.deck) if 'state' in r),key=lambda j:measure(win.deck[j]['state']))
            win.load('分级题库',i)
            win.answer(win.lesson.best)
            original=win.lesson
            sizes=[]
            for w,h in ((1050,680),(1366,768),(1920,1080),(2560,1440),(1920,680),(1050,680)):
                win.resize(w,h)
                app.processEvents()
                app.processEvents()
                assert win.size()==QSize(w,h)
                assert win.lesson is original and win.pick==original.best
                assert win.table.layout().minimumSize().boundedTo(win.table.size())==win.table.layout().minimumSize()
                assert win.table.layout().contentsRect().contains(win.buttons[-1][0].geometry())
                sizes.append((win.buttons[0][0].iconSize().width(),
                              win.mini_tiles[0][0].pixmap().width(),win.cards[0][1].pixmap().width()))
            for series in zip(*sizes):
                assert series[0]<series[1]<series[2]<series[3] and series[-1]==series[0],series
        win.resize(1110,720)
        win.load('攻防',0)
        app.processEvents()
        def snapshot(filename):
            if '--no-snapshots' not in sys.argv:
                assert win.grab().save(str(Path(__file__).parent/'docs'/filename))
        snapshot('mac-preview-start.png')
        win.answer(5)
        app.processEvents()
        snapshot('mac-preview.png')
        assert win.pick==5 and win.lesson.best==12
        assert '九万' in win.reason.text()
        win.details.click()
        app.processEvents()
        assert win.review.selected==5 and 22 in win.review.tabs
        win.review.tabs[22].click()
        assert win.review.selected==22 and win.review.model.totals(22)==(16,16,21)
        win.review.back.click()
        assert win.pick==5 and win.pages.currentWidget()==win.board
        win.next_button.click()
        assert win.index==1 and win.pick is None and win.details.isHidden()
        for key,b in win.navigation.items():
            b.click()
            assert win.key==key
            win.buttons[0][0].click()
            assert win.pick==win.lesson.hand[0]
        win.resize(1050,680)
        app.processEvents()
        assert win.buttons[-1][0].geometry().right()<win.table.width()
        original,first_pick=win.lesson,win.pick
        win.guide.click()
        assert win.pages.currentWidget()==win.rules
        for i,c in enumerate(CHAPTERS):
            win.rules.tabs[i].click()
            assert win.rules.chapter==c and '不计分' in win.rules.feedback.text()
            win.rules.choices[(c.correct+1)%3].click()
            assert '再想想' in win.rules.feedback.text()
            win.rules.choices[c.correct].click()
            assert '答对' in win.rules.feedback.text()
            app.processEvents()
            assert win.size()==QSize(1050,680)
            snapshot(f'guide-{i}.png')
        win.rules.back.click()
        assert win.pages.currentWidget()==win.board and win.lesson is original and win.pick==first_pick
        for i,c in enumerate(CHAPTERS):
            win.guide.click()
            win.rules.tabs[i].click()
            win.rules.practice.click()
            assert win.key==c.track and win.pages.currentWidget()==win.board
            assert win.topic_filter.isHidden()
            n=len(TRACKS[c.track].examples)
            win.load(c.track,n-1)
            win.next_button.click()
            assert win.item['topic'] in TRACKS[c.track].topics
            win.answer(win.lesson.best)
            assert '进张' in win.reason.text()
        win.traffic.dots[2][0].click()
        assert win.isMaximized()
        win.traffic.dots[2][0].click()
        win.traffic.dots[1][0].click()
        assert win.isMinimized()
        win.traffic.dots[0][0].click()
        assert not win.isVisible()
        print('Preview checks passed')
    else:
        sys.exit(app.exec())
