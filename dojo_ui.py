"""扣点研习室。所有输入、评分和记录均在本地完成。"""
import ctypes
import random
import sqlite3
from weakref import WeakKeyDictionary
import tkinter as tk
from tkinter import filedialog,ttk
from PIL import ImageTk
from tile_images import tile
from core import name,parse,tiles
from dojo import (ROOT,Book,Lesson,PengLesson,KongLesson,MeldLesson,THEMES,question,
                  lesson_for,capture_lesson,pick_name,KONG,DEFER,RetryRound,review_feedback)
from training import practice
from courses import CHAPTERS,TRACKS,course
from route_review import Review,river_clue

BG='#0b1321'
CARD='#152338'
EDGE='#213550'
TEXT='#ecf4ff'
DIM='#abc0d8'
BLUE='#71d2ff'
GREEN='#73e2c2'
GOLD='#ffc584'
FONT='Microsoft YaHei UI'
SEATS=('自己','下家','对家','上家')


def outcome(winner,loser):
    if winner is None:
        return '流局'
    return SEATS[winner]+('自摸' if loser is None else '胡牌，'+SEATS[loser]+'点炮')


def score_text(scores):
    return '    '.join('%s %+d'%(s,n) for s,n in zip(SEATS,scores))


def label(parent,value,color=TEXT,size=14,bold=False,**kwargs):
    return tk.Label(parent,text=value,fg=color,bg=parent['bg'],anchor='w',justify='left',
                    font=(FONT,-size,'bold' if bold else 'normal'),**kwargs)


def button(parent,title,fn,active=False):
    return tk.Button(parent,text=title,command=fn,bg=BLUE if active else EDGE,
                     fg=BG if active else TEXT,activebackground=BLUE,activeforeground=BG,
                     font=(FONT,-14,'bold'),relief='flat',borderwidth=0,cursor='hand2',padx=13,pady=7)


def bar(parent,bg=BG,pad=0):
    row=tk.Frame(parent,bg=bg)
    row.pack(fill='x',pady=pad)
    return row


def empty(frame):
    for w in frame.winfo_children():
        w.destroy()


class Studio:
    def __init__(self,root,book=None,initial=None):
        self.root=root
        self.book=book or Book()
        self.images={}
        self.board_images={}
        self.tile_widgets=WeakKeyDictionary()
        self.hand_width=49
        self.theme=THEMES[0]
        self.index=0
        self.session=None
        self.answered=False
        self.lesson=None
        root.title('扣点研习室  ·  山西麻将')
        root.configure(bg=BG)
        root.geometry('1020x%d'%min(748,max(580,root.winfo_screenheight()-96)))
        root.minsize(930,580)
        root.bind('<Destroy>',self.closed,add='+')
        head=tk.Frame(root,bg=BG,padx=16,pady=14)
        head.pack(fill='x')
        label(head,'扣点研习室',BLUE,22,True).pack(side='left',padx=(0,14))
        for title,fn in [('新手规则',self.open_rules),('连续新题',self.fresh),('分级题库',self.bank_window),('一局对练',self.start_game),
                         ('错题重练',lambda:self.review(True)),('复盘记录',lambda:self.review(False))]:
            b=button(head,title,fn,active=title=='新手规则')
            b.config(padx=5)
            b.pack(side='left',padx=2)
        entry=tk.Menubutton(head,text='导入牌局 ▾',bg=EDGE,fg=TEXT,activebackground=BLUE,
                            activeforeground=BG,font=(FONT,-14,'bold'),padx=6,pady=7,cursor='hand2')
        menu=tk.Menu(entry,tearoff=False,font=(FONT,-14))
        menu.add_command(label='手动录题',command=self.manual_entry)
        if all((ROOT/f).is_file() for f in ('vision.py','samples.py','catalog.py','faces.npz','catalog.npz')):
            menu.add_command(label='截图转题',command=self.open_image)
        entry.config(menu=menu)
        entry.pack(side='left',padx=2)
        self.stats=label(head,'',DIM,12)
        self.stats.pack(side='right')
        self.nav=bar(root,CARD)
        canvas=tk.Canvas(root,bg=BG,highlightthickness=0)
        scroll=tk.Scrollbar(root,orient='vertical',command=canvas.yview)
        canvas.config(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        canvas.pack(fill='both',expand=True)
        self.body=tk.Frame(canvas,bg=BG,padx=22,pady=8)
        frame=canvas.create_window((0,0),anchor='nw',window=self.body)
        canvas.bind('<Configure>',lambda e:self.resize_board(frame,e.width,e.height))
        root.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'),add='+')
        self.body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        self.canvas=canvas
        self.notice=label(root,'',DIM,13)
        self.notice.pack(fill='x',padx=22,pady=6)
        if initial is None:
            self.fresh()
        else:
            try:
                self.present(capture_lesson(initial),'局面转题')
            except ValueError as exc:
                self.begin(self.theme)
                self.notice.config(text=str(exc)+'，已进入牌效练习。',fg=GOLD)

    def closed(self,event):
        if event.widget is self.root:
            self.book.close()

    def update_stats(self):
        self.stats.config(text='已答 %d  通过 %d  待练 %d'%self.book.stats())

    def image(self,t,w):
        if (t,w) not in self.images:
            self.images[t,w]=ImageTk.PhotoImage(tile(t,w),master=self.root)
        return self.images[t,w]

    def resize_board(self,frame,width,height):
        self.canvas.itemconfigure(frame,width=width)
        # 预留两侧内边距和每张牌的边框、间距，碰杠后仍沿用 14 张的比例。
        size=max(36,min((width-44)//14-12,max(50,height//6)))
        if size==self.hand_width:
            return
        self.hand_width=size
        self.board_images.clear()
        for widget,(t,base) in list(self.tile_widgets.items()):
            if widget.winfo_exists():
                self.set_face(widget,t,base)

    def set_face(self,widget,t,base):
        w=round(base*self.hand_width/49)
        if (t,w) not in self.board_images:
            self.board_images[t,w]=ImageTk.PhotoImage(tile(t,w),master=self.root)
        widget.face_image=self.board_images[t,w]
        widget.configure(image=widget.face_image)
        self.tile_widgets[widget]=(t,base)
        return widget

    def begin(self,theme):
        self.session=None
        self.theme=theme
        self.index=random.randrange(10**8) if theme=='随机起手' else 0
        self.present(lesson_for(question(theme,self.index)),theme)

    def open_rules(self):
        view=getattr(self,'rules_view',None)
        if view is None or not view.win.winfo_exists():
            self.rules_view=view=RulesWindow(self)
        else:
            view.win.deiconify()
            view.win.lift()
        return view

    def start_track(self,key):
        import curriculum
        try:
            rows=curriculum.catalog()
        except (OSError,ValueError):
            rows=[]
        steps=course(key,rows,self.book)
        if not steps:
            self.notice.config(text='本专项已完成。可从「分级题库」选择「全部」复习，或点「错题重练」。',fg=GREEN)
            return
        self.course_steps=steps
        self.session=None
        self.show_step(0)

    def show_step(self,index):
        self.course_index=index
        step=self.course_steps[index]
        self.present(Lesson(step.state),step.key,item=step.item,step_info=step)

    def fresh(self):
        import curriculum
        try:
            rows=curriculum.catalog()
            pack=curriculum.select(rows,self.book,mode='未做题')
            if pack:
                self.graded(curriculum.mix_topics(pack))
                return
            note='分级题库已全部做完，可在「分级题库」选择「全部」复习。' if rows else '分级题库暂无题目。'
        except (OSError,ValueError,sqlite3.Error) as exc:
            note='题库暂时不可用。'+str(exc)
        self.begin('牌效')
        self.notice.config(text=note+' 当前为牌效示例。',fg=GOLD)

    def bank_window(self):
        import curriculum
        try:
            return BankWindow(self,curriculum.catalog())
        except (OSError,ValueError) as exc:
            self.notice.config(text='题库暂时不可用，仍可练习其他专项。'+str(exc),fg=GOLD)

    def graded(self,pack,index=0):
        import curriculum
        self.session=None
        self.pack_items=pack
        self.pack_index=index
        item=pack[index]
        self.present(Lesson(curriculum.position(item)),'分级题库',item=item)

    def present(self,lesson,source,*,retry=None,previous=None,item=None,step_info=None):
        self.lesson,self.source=lesson,source
        self.step_info=step_info
        self.draw_button=None
        self.details_button=None
        self.item=item
        self.retry=retry
        self.previous=retry.current if retry else previous
        self.recorded=False
        self.answered=False
        empty(self.body)
        empty(self.nav)
        self.canvas.yview_moveto(0)
        self.update_stats()
        s=lesson.state
        is_peng=isinstance(lesson,PengLesson)
        is_kong=isinstance(lesson,KongLesson)
        is_meld=isinstance(lesson,MeldLesson)
        if self.session:
            label(self.nav,'一局对练    /    第 %d 次决策    ·    三家固定策略，碰、暗杠、报听和胡牌自动处理'%self.turn,
                  GREEN,14,True).pack(side='left',padx=22,pady=10)
        else:
            label(self.nav,'专项训练',DIM).pack(side='left',padx=10)
            for t in (*TRACKS,*(t for t in THEMES if t not in TRACKS)):
                run=self.start_track if t in TRACKS else self.begin
                title={'听口':'扣点听口','特殊牌型':'多对与特型'}.get(t,t)
                b=button(self.nav,title,lambda v=t,fn=run:fn(v),source==t)
                b.config(padx=8)
                b.pack(side='left',padx=3,pady=7)
        title=bar(self.body,pad=6)
        if is_kong:
            self.set_face(tk.Label(title,bg=BG),lesson.target,32).pack(side='left',padx=(0,10))
            label(title,lesson.kind+name(lesson.target)+'，可杠还是暂缓？',TEXT,20,True).pack(side='left')
        elif is_peng:
            seat=s.get('source')
            who='对手' if seat is None else ('上家','对家','下家')[seat]
            label(title,who+'打出',TEXT,20,True).pack(side='left')
            self.set_face(tk.Label(title,bg=BG),lesson.incoming,32).pack(side='left',padx=10)
            ask='，假设可以明杠，你会怎么选？' if is_meld else '，碰还是过？'
            label(title,name(lesson.incoming)+ask,TEXT,20,True).pack(side='left')
        else:
            label(title,'这一手，你会打哪张？',TEXT,21,True).pack(side='left')
        wall=s.get('wall')
        caption=source+('    %d / %d'%(retry.index+1,len(retry.rows)) if retry else '')
        if step_info:
            stage=item['level']+' · '+item['topic'] if item else '引导题'
            caption='%s    ·    %s    %d / %s'%(TRACKS[source].title,stage,self.course_index+1,format(len(self.course_steps),','))
        elif item:
            caption='分级题库    ·    %s    ·    %s    %d / %s'%(item['level'],item['topic'],self.pack_index+1,format(len(self.pack_items),','))
        label(title,caption+('    /    余牌 %d 张'%wall if wall is not None else ''),BLUE).pack(side='right')
        table=tk.Frame(self.body,bg=CARD,padx=16,pady=8)
        table.pack(fill='x')
        has_public=any(s.get(k) for k in ('public','groups')) or any(s.get('rivers',[])) or any(s.get('exposed',[]))
        if not has_public and not is_peng:
            label(table,'仅手牌练习    ·    暂无公开牌，请根据手牌判断进张和扣点门槛。',DIM).pack(anchor='w')
        for j,seat in enumerate(('上家','对家','下家','自己') if has_public or any(s.get('ready',[])) else ()):
            line=bar(table,CARD,1)
            label(line,seat,TEXT,14,True,width=5).pack(side='left')
            flag=s.get('ready',[None]*3)[j] if j<3 else False
            label(line,('已听' if flag else '未听' if flag is False else '待核') if j<3 else '明牌',
                  GOLD if flag else DIM,13,width=6).pack(side='left')
            river=s.get('rivers',['']*3)[j] if j<3 else s.get('public','')
            meld=s.get('exposed',['']*3)[j] if j<3 else s.get('groups','')
            if meld:
                label(line,'碰杠',BLUE,12).pack(side='left',padx=4)
                for t in parse(meld):
                    self.set_face(tk.Label(line,bg=CARD,bd=0),t,17).pack(side='left',padx=1)
            label(line,'弃牌' if river else '—',DIM,12,height=2).pack(side='left',padx=6)
            for t in parse(river):
                self.set_face(tk.Label(line,bg=CARD,bd=0),t,17).pack(side='left',padx=1)
        hand=bar(self.body,pad=10)
        self.buttons=[]
        for t in lesson.hand:
            b=tk.Button(hand,bg=EDGE,activebackground=BLUE,
                        cursor='hand2',relief='flat',bd=3,command=lambda v=t:self.answer(v))
            self.set_face(b,t,49)
            b.pack(side='left',padx=2)
            if is_peng or is_kong:
                target=lesson.target if is_kong else lesson.incoming
                b.config(command=lambda:None,cursor='arrow',bg=BLUE if t==target else EDGE)
            else:
                b.bind('<Enter>',lambda event,v=t:self.preview(v))
                b.bind('<Leave>',lambda event:self.preview(None))
            self.buttons.append(b)
        self.actions=bar(self.body,pad=2)
        self.moves={}
        hint='点击手牌提交选择，随后查看两种打法。'
        if is_peng or is_kong:
            hint='比较补牌前与不杠的牌效。' if is_kong else '选碰或过，比较两条路线的牌效。'
            if is_meld:
                hint='选出即时牌效最好的路线，同分均通过。'
            for move in ((KONG,DEFER) if is_kong else lesson.moves):
                b=button(self.actions,'  '+pick_name(move)+'  ',lambda v=move:self.answer(v))
                b.pack(side='left',padx=(0,10))
                self.moves[move]=b
        self.prompt=label(self.actions,hint,DIM,15)
        self.prompt.pack(side='left')
        self.next=button(self.actions,'下一手' if self.session else '下一题',self.advance,True)
        self.next.pack(side='right')
        if step_info and self.course_index+1==len(self.course_steps):
            self.next.config(text='回到题库')
        elif not step_info and item and self.pack_index+1==len(self.pack_items):
            self.next.config(text='再选一组')
        self.review_line=None
        if self.previous:
            self.review_line=label(self.body,'',BLUE,14,True,wraplength=840)
            self.next.config(text='跳过' if retry else '返回本局' if 'game_id' in self.previous else '返回记录')
        if self.session:
            self.next.config(state='disabled')
        self.result=bar(self.body,pad=6)
        if is_kong:
            label(self.result,'开杠判断',BLUE,14,True).pack(anchor='w')
            label(self.result,'先看扣点门槛，再比向听和未见进张。杠后听口受限或牌效下降就选暂缓，其余选可杠。',DIM).pack(anchor='w',pady=4)
            self.notice.config(text='只比较牌效，不计杠分、抢杠风险和补牌结果。实际能否开杠以牌桌按钮为准。',fg=DIM)
            return
        if is_meld:
            label(self.result,'碰、明杠或过',BLUE,14,True).pack(anchor='w')
            label(self.result,'碰后要舍牌，明杠先看补牌前的牌形，过牌保留暗手。先比有效听形和向听，再比未见进张。',DIM).pack(anchor='w',pady=4)
            self.notice.config(text='题设允许明杠，未核验实际杠按钮。只看牌效，不计杠分、补牌结果和点炮损失。',fg=DIM)
            return
        if is_peng:
            label(self.result,'碰牌判断',BLUE,14,True).pack(anchor='w')
            label(self.result,'碰后还要舍一张。先比较能否有效报听，再看向听和未见进张。',DIM).pack(anchor='w',pady=4)
            self.notice.config(text='本题只评牌效。碰后按固定策略选打，另列点炮风险，未模拟后续摸牌次数和结算。',fg=DIM)
            return
        if step_info:
            label(self.result,TRACKS[source].title,BLUE,14,True).pack(anchor='w')
            label(self.result,step_info.prompt,DIM,14,wraplength=810).pack(anchor='w',pady=4)
            self.preview(None)
            return
        if source=='攻防':
            label(self.result,'同手牌攻防对照',BLUE,14,True).pack(anchor='w')
            label(self.result,'每两题只有三家听标不同。先看谁已报听，再权衡进张与点炮风险。',DIM,14).pack(anchor='w',pady=4)
            self.preview(None)
            return
        label(self.result,'扣点提示',BLUE,14,True).pack(anchor='w')
        label(self.result,'自摸看 3 点，接炮看 6 点。先找能报听的路线，再看已听对手的弃牌。',DIM,14).pack(anchor='w',pady=4)
        self.preview(None)

    def preview(self,t):
        if self.answered:
            return
        if t is None:
            text='悬停手牌可预览牌效。通过表示与固定策略首选同分，风险等级为推测。'
        else:
            r=self.lesson.routes[t]
            text='试打%s    ·    %d 向听    ·    进张 ≤ %d 张    ·    %s'%(name(t),r['distance'],r['count'],
                r['blocked'] or '接炮听口 '+tiles(r['ron']))
        self.notice.config(text=text,fg=DIM)

    def route(self,parent,title,t,r,*,pending='',narrow=False):
        keep=bool(pending)
        width=225 if narrow else 365
        box=tk.Frame(parent,bg=CARD,padx=14,pady=10)
        box.pack(side='left',fill='both',expand=True,padx=3)
        top=bar(box,CARD)
        self.set_face(tk.Label(top,bg=CARD),t,33).pack(side='left',padx=(0,10))
        label(top,title if keep else title+'   '+name(t),BLUE,17,True).pack(side='left')
        status=('%d 向听'%r['distance'] if r['distance'] else ('听形' if keep else '可报听') if r['ron'] else '无有效接炮口')
        status+='   ·   进张 ≤ %d 张'%r['count']
        if narrow:
            label(box,status,TEXT,14,True).pack(anchor='w')
        else:
            label(top,status,TEXT,14,True).pack(side='right')
        label(box,r['blocked'] or ('潜在听口    ' if keep else '接炮听口    ')+tiles(r['ron']),GREEN if r['ron'] else DIM,13,wraplength=width).pack(anchor='w',pady=3)
        details='  '.join(name(i)+'×'+str(n) for i,n in r['effective'].items()) or '暂无'
        label(box,('潜在进张    ' if keep else '有效进张    ')+details,TEXT,13,wraplength=width).pack(anchor='w')
        if keep:
            label(box,pending,DIM,13).pack(anchor='w',pady=(5,0))
            return
        danger='     '.join(x+'家 '+v for x,v in zip('上对下',r['danger']))
        label(box,'点炮风险    '+danger,GOLD,13,wraplength=width).pack(anchor='w',pady=(5,0))

    def answer(self,t):
        if self.answered:
            if not self.moves:
                self.compare(t)
            return
        ok=self.lesson.correct(t)
        self.answered=True
        self.pick=t
        if not self.moves:
            self.notice.config(text='再点任意手牌比较路线，首次选择已锁定。进张按可见牌扣减，实际牌墙可能更少。',fg=DIM)
        try:
            attempt=self.book.record(self.lesson,t,self.source)
            if self.session:
                self.game_turns.append((attempt,self.lesson.best))
            self.recorded=True
            self.update_stats()
        except sqlite3.Error as exc:
            self.notice.config(text='本次未能保存记录  '+str(exc),fg=GOLD)
        self.next.config(state='normal')
        if self.previous:
            self.review_line.config(text=review_feedback(self.lesson,self.previous,t,self.retry is not None))
            self.review_line.pack(before=self.result,anchor='w',pady=(4,0))
            if self.retry:
                self.next.config(text='本轮小结' if self.retry.last else '下一题')
        if self.moves:
            self.show_decision(ok)
        else:
            self.compare(t)
            if self.item or self.previous or self.source=='攻防' or self.lesson.risk_alternative is not None:
                # 首次提交后将攻防对照移入视野，后续试打不改变滚动位置。
                self.canvas.update_idletasks()
                self.canvas.yview_moveto(1)

    def show_decision(self,ok):
        lesson=self.lesson
        color=GREEN if ok else GOLD
        for move,b in self.moves.items():
            b.config(cursor='arrow',state='disabled',disabledforeground=BG if move==self.pick else DIM,
                     bg=color if move==self.pick else EDGE)
        prefix='通过    ' if ok else '待重练    '
        self.prompt.config(text=prefix+lesson.explain(self.pick),fg=color,wraplength=430 if len(self.moves)==3 else 525)
        empty(self.result)
        routes=bar(self.result)
        if isinstance(lesson,MeldLesson):
            self.route(routes,'碰后打',lesson.discard,lesson.claim,narrow=True)
            self.route(routes,'明杠 · 补牌前',lesson.incoming,lesson.opened,pending='补牌后另做判断。',narrow=True)
            self.route(routes,'过 · 保留暗手',lesson.incoming,lesson.keep,pending='过牌不会自动报听。',narrow=True)
            note='三路均已扣除来牌。碰后按牌效选打，只有碰牌这一路需要立即舍牌。'
        elif isinstance(lesson,KongLesson):
            self.route(routes,'不杠打',lesson.before['discard'],lesson.before)
            self.route(routes,lesson.kind+' · 补牌前',lesson.target,lesson.after,pending='先补一张，再重新判断。')
            note='两条路线共用相同的未见牌。杠牌已计入可见牌，不重复扣减。'
        else:
            self.route(routes,'碰后打',lesson.discard,lesson.claim)
            self.route(routes,'过 · 保留暗手',lesson.incoming,lesson.keep,pending='本次不出牌，过牌不会自动报听。')
            note='两边均已扣除来牌。过牌一侧的潜在听口还需等待本人报听。'
        label(self.result,note,DIM,13).pack(anchor='w',pady=4)
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1)

    def compare(self,t):
        self.compared=t
        ok=self.lesson.correct(self.pick)
        for b,item in zip(self.buttons,self.lesson.hand):
            b.config(bg=(GREEN if ok else GOLD) if item==self.pick else BLUE if item==t else EDGE)
        prefix=('通过    ' if ok else '待重练    ') if t==self.pick else '试打%s    '%name(t)
        reason=self.lesson.explain(t)
        if self.step_info and not self.item and self.lesson.correct(t):
            reason=self.step_info.feedback(self.lesson)
        if self.item and self.lesson.correct(t):
            from curriculum import explanation
            reason=('与参考同分。' if t!=self.lesson.best else '')+explanation(self.lesson,self.item)
        if self.lesson.risk_alternative is not None:
            clue=river_clue(self.lesson,self.lesson.risk_alternative)
            if clue and clue in reason and self.recorded:
                reason=reason.replace(clue,'')
                self.notice.config(text=clue+' 点击「进张与风险」看逐张扣减。',fg=DIM)
        self.prompt.config(text=prefix+reason,fg=(GREEN if ok else GOLD) if t==self.pick else BLUE,wraplength=700)
        empty(self.result)
        routes=bar(self.result)
        self.route(routes,'你的选择' if t==self.pick else '尝试路线',t,self.lesson.routes[t])
        self.draw_button=None
        other=next((v for v in self.lesson.choices if v!=t),None)
        title='参考首选' if other==self.lesson.best else '参考次选'
        if self.previous and t==self.pick and ok and t!=self.previous['pick']:
            other=self.previous['pick']
            title='上次选择' if self.retry else '原记录'
        elif t==self.lesson.best and self.lesson.risk_alternative is not None:
            other=self.lesson.risk_alternative
            title='不计风险'
        elif self.item and self.lesson.correct(t):
            other=self.item['alternative']
            title='对照打法'
        if other is not None:
            self.route(routes,title,other,self.lesson.routes[other])
            left,right,shared=self.lesson.paired(t,other)
            comparison='共用 %d 张'%sum(shared.values())
            for item,unique in ((t,left),(other,right)):
                comparison+='   /   打%s独有 %d 张'%(name(item),sum(unique.values()))
            if title=='不计风险' and other not in self.lesson.choices:
                comparison+='    ·    计入风险后次选打'+name(self.lesson.choices[1])
            self.draw_choices=(t,other)
            self.draw_button=button(self.result,'同牌序推演',self.open_draws,True)
            self.draw_button.pack(side='right',padx=(8,0),pady=4)
            self.details_button=button(self.result,'进张与风险',self.open_details,True)
            self.details_button.pack(side='right',padx=(6,0),pady=4)
            wall=self.lesson.state.get('wall')
            if wall is not None and wall<4:
                self.draw_button.config(state='disabled',text='余牌不足一巡')
            label(self.result,comparison,BLUE,13,True,wraplength=600).pack(anchor='w',pady=5)
        if self.item and not self.lesson.correct(t):
            from curriculum import explanation
            label(self.result,explanation(self.lesson,self.item),DIM,14,wraplength=835).pack(anchor='w')
        elif self.step_info and not self.lesson.correct(t):
            label(self.result,self.step_info.feedback(self.lesson),DIM,14,wraplength=835).pack(anchor='w')

    def open_details(self):
        if self.answered and self.details_button is not None and self.details_button.winfo_exists():
            return ReviewWindow(self,Review(self.lesson,*self.draw_choices))

    def open_draws(self):
        if self.answered and self.draw_button is not None and self.draw_button.winfo_exists():
            from paired_draws import PairedDraws
            return DrawWindow(self,PairedDraws(self.lesson,*self.draw_choices))

    def advance(self):
        if self.session:
            if not self.answered:
                return
            self.step(self.session.send(self.pick))
        elif self.retry:
            passed=self.lesson.correct(self.pick) if self.answered else None
            if self.retry.advance(passed,self.recorded):
                self.present(lesson_for(self.retry.current['state']),'错题重练',retry=self.retry)
            else:
                self.finish_retry()
        elif self.source=='复盘重做':
            if 'game_id' in self.previous:
                self.game_history(self.previous['game_id'],self.previous['turn'])
            else:
                self.review(False)
        elif self.source in ('本轮小结','对练结算'):
            return
        elif self.step_info:
            if self.course_index+1<len(self.course_steps):
                self.show_step(self.course_index+1)
            else:
                self.bank_window()
        elif self.source=='分级题库':
            if self.pack_index+1<len(self.pack_items):
                self.graded(self.pack_items,self.pack_index+1)
            else:
                self.bank_window()
        else:
            self.index+=1
            self.present(lesson_for(question(self.theme,self.index)),self.theme)

    def finish_retry(self):
        summary=self.retry.summary()
        self.source='本轮小结'
        self.retry=self.previous=self.lesson=None
        self.moves={}
        self.buttons=[]
        self.answered=True
        empty(self.body)
        self.canvas.yview_moveto(0)
        remaining=self.book.stats()[2]
        label(self.body,'本轮小结',TEXT,22,True).pack(anchor='w',pady=(26,12))
        self.prompt=label(self.body,summary,BLUE,17,True)
        self.prompt.pack(anchor='w',pady=8)
        message='还有 %d 题待练，跳过的题目不计成绩。'%remaining if remaining else '错题已全部通过。'
        self.notice.config(text=message,fg=DIM if remaining else GREEN)
        if remaining:
            self.next=button(self.body,'再练剩余',lambda:self.review(True),True)
        else:
            self.next=button(self.body,'返回练习',lambda:self.begin(self.theme),True)
        self.next.pack(anchor='w',pady=12)

    def start_game(self,seed=None):
        self.turn=0
        self.game_turns=[]
        self.session=practice(random.randrange(10**8) if seed is None else seed)
        self.step(next(self.session))

    def step(self,data):
        if isinstance(data,dict):
            self.turn+=1
            self.present(Lesson(data),'一局对练')
            return
        scores,_,winner,loser=data
        self.session=None
        game=None
        notice='决策记录不完整，本局未归档。已保存的单题可在复盘记录中查看。'
        if self.turn and len(self.game_turns)==self.turn:
            try:
                game=self.book.save_game(self.game_turns,scores,winner,loser)
                notice='已保存整局。点击整局回看可逐手对照，也可以从复盘记录打开。'
            except (sqlite3.Error,ValueError) as exc:
                notice='本局未归档，保留单题记录。'+str(exc)
        self.source='对练结算'
        self.answered=True
        self.lesson=None
        self.buttons=[]
        empty(self.body)
        empty(self.nav)
        self.canvas.yview_moveto(0)
        label(self.nav,'一局对练    /    简化模拟结算',BLUE,14,True).pack(side='left',padx=22,pady=10)
        self.prompt=label(self.body,outcome(winner,loser)+'    ·    本局模拟净分 %+d   /   共 %d 次决策'%(scores[0],self.turn),TEXT,20,True)
        self.prompt.pack(anchor='w',pady=(26,12))
        label(self.body,score_text(scores),BLUE,16).pack(anchor='w')
        actions=bar(self.body,pad=16)
        if game is not None:
            button(actions,'整局回看',lambda:self.game_history(game),True).pack(side='left',padx=(0,12))
        self.next=button(actions,'再来一局',self.start_game)
        self.next.pack(side='left')
        self.notice.config(text=notice,fg=DIM if game is not None else GOLD)

    def game_history(self,game_id=None,turn=1):
        games=self.book.games()
        if not games:
            self.notice.config(text='还没有完成的对练。',fg=DIM)
            return
        return GameReview(self,games,game_id,turn)

    def review(self,mistakes):
        rows=self.book.recent(mistakes)
        if not rows:
            self.notice.config(text='当前没有待重练题目。' if mistakes else '还没有记录，先完成一道题。',fg=GREEN)
            return
        if mistakes:
            self.session=None
            self.present(lesson_for(rows[0]['state']),'错题重练',retry=RetryRound(rows))
            return
        win=tk.Toplevel(self.root)
        win.title('复盘记录  ·  双击重做')
        win.configure(bg=BG)
        box=tk.Listbox(win,bg=CARD,fg=TEXT,font=(FONT,-15),width=76,height=18,bd=0,selectbackground=EDGE)
        box.pack(padx=12,pady=12,fill='both',expand=True)
        for row in rows:
            box.insert('end','   %s     %s     %s     %s'%(row['created'],row['source'],pick_name(row['pick']),'通过' if row['passed'] else '待重练'))
        def replay(event=None):
            if box.curselection():
                self.session=None
                previous=rows[box.curselection()[0]]
                self.present(lesson_for(previous['state']),'复盘重做',previous=previous)
                win.destroy()
        box.bind('<Double-1>',replay)
        button(win,'重新判断这一手',replay,True).pack(pady=8)
        if self.book.games():
            def games():
                win.destroy()
                self.game_history()
            button(win,'整局回看',games).pack(pady=(0,8))

    def manual_entry(self):
        return PositionEditor(self)

    def open_image(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('牌局截图','*.png *.jpg *.jpeg')])
        if not path:
            return
        try:
            import cv2
            from samples import load
            from vision import read
        except (ImportError,OSError):
            self.notice.config(text='截图转题需要 OpenCV、NumPy 和本地模板，可改用手动录题。',fg=GOLD)
            return
        try:
            image=load(path)
            if image is None:
                raise ValueError('无法读取图片')
            lesson=capture_lesson(read(image))
        except cv2.error:
            self.notice.config(text='无法识别这张图片，请更换完整的牌桌截图。',fg=GOLD)
            return
        except (OSError,ValueError) as exc:
            self.notice.config(text=str(exc),fg=GOLD)
            return
        self.session=None
        self.present(lesson,'截图转题')


class PositionEditor:
    """保留离线牌码录入。验证成功后才切换当前题目。"""
    def __init__(self,studio):
        self.studio=studio
        win=self.win=tk.Toplevel(studio.root)
        win.title('手动录题')
        win.configure(bg=BG,padx=22,pady=18)
        win.transient(studio.root)
        label(win,'还原一手牌',TEXT,20,True).pack(anchor='w')
        label(win,'m 万    p 筒    s 条    1z 至 7z 东南西北中发白',BLUE).pack(anchor='w',pady=6)
        label(win,'手牌含摸牌，碰杠另填全组。来牌和被碰杠的牌不重复计入弃牌。',DIM).pack(anchor='w')
        self.fields={}
        self.ready=[]
        for key,title in [('hand','手牌'),('groups','我的碰杠'),('offer','当前来牌'),
                          ('public','其他明牌'),('上家','上家弃牌'),('对家','对家弃牌'),
                          ('下家','下家弃牌'),('wall','剩余牌数')]:
            row=bar(win,pad=4)
            label(row,title,width=9).pack(side='left')
            field=tk.Entry(row,bg=CARD,fg=TEXT,insertbackground=BLUE,font=('Consolas',12),
                           width=32,relief='flat')
            field.pack(side='left',ipady=4)
            self.fields[key]=field
            if key in ('上家','对家','下家'):
                flag=tk.BooleanVar(win)
                self.ready.append(flag)
                tk.Checkbutton(row,text='已听',variable=flag,bg=BG,fg=GOLD,selectcolor=CARD,
                               activebackground=BG,activeforeground=GOLD).pack(side='left',padx=6)
        self.message=label(win,'示例  4566m4567p567899s    其他明牌可填自己的弃牌和对手碰杠。\n余牌可留空。未勾选按未听处理，对手碰杠只扣张数。',DIM,13)
        self.message.pack(anchor='w',pady=8)
        button(win,'生成练习题',self.submit,True).pack(fill='x')
        win.bind('<Return>',lambda event:self.submit())
        win.bind('<Escape>',lambda event:win.destroy())
        self.fields['hand'].focus_set()

    def submit(self):
        data={k:f.get().strip() for k,f in self.fields.items()}
        wall=data.pop('wall')
        if wall and (not wall.isdecimal() or len(wall)>2 or not 1<=int(wall)<=84):
            self.message.config(text='余牌可留空，填写时请输入 1 至 84。',fg=GOLD)
            return
        data.update(scene='牌桌',wall=int(wall) if wall else None,
                    rivers=[data.pop(k) for k in ('上家','对家','下家')],
                    ready=[flag.get() for flag in self.ready])
        try:
            lesson=capture_lesson(data)
        except ValueError as exc:
            self.message.config(text=str(exc),fg=GOLD)
            return
        self.studio.session=None
        self.studio.present(lesson,'手动录题')
        self.win.destroy()


class DrawWindow:
    """推演只操作独立的练习副本，主窗口切换题目不会改变已打开的牌序。"""
    def __init__(self,studio,model):
        self.studio=studio
        self.model=model
        win=self.win=tk.Toplevel(studio.root)
        win.title('同牌序推演  ·  假设摸牌')
        win.configure(bg=BG,padx=16,pady=12)
        header=bar(win,pad=4)
        label(header,'同牌序推演',TEXT,20,True).pack(side='left')
        self.sequence=label(header,'',BLUE,15,True)
        self.sequence.pack(side='right')
        label(win,'两路共用同一张假设摸牌。满足扣点门槛就报听，锁手后只可摸切或自摸。',DIM,14).pack(anchor='w',pady=4)
        if model.groups:
            label(win,'已有碰杠    '+tiles(model.groups),DIM,13).pack(anchor='w')
        cards=bar(win,pad=6)
        self.hands=[]
        self.status=[]
        self.details=[]
        for i,t in enumerate(model.discards):
            card=tk.Frame(cards,bg=CARD,padx=10,pady=8)
            card.grid(row=0,column=i,padx=3,sticky='nsew')
            cards.columnconfigure(i,weight=1,uniform='routes',minsize=387)
            label(card,'先打'+name(t),BLUE if i==0 else GREEN,17,True).pack(anchor='w')
            self.hands.append(bar(card,CARD,6))
            status=label(card,'',TEXT,15,True)
            status.pack(anchor='w')
            detail=label(card,'',DIM,13,wraplength=360)
            detail.pack(anchor='w')
            self.status.append(status)
            self.details.append(detail)
        controls=bar(win,pad=6)
        label(controls,'选下一摸    ·    进张',TEXT,14).pack(side='left')
        label(controls,'左路',BLUE,14,True).pack(side='left',padx=6)
        label(controls,'右路',GREEN,14,True).pack(side='left')
        self.legend=label(controls,'两路共有',GOLD,14,True)
        self.legend.pack(side='left',padx=6)
        self.random=button(controls,'随机摸一张',lambda:self.change(model.random_draw),True)
        self.back=button(controls,'撤回',lambda:self.change(model.undo))
        self.restart=button(controls,'重来',lambda:self.change(model.reset))
        for b in (self.restart,self.back,self.random):
            b.pack(side='right',padx=3)
        self.tiles=[]
        grid=bar(win,pad=4)
        for t in range(34):
            b=tk.Button(grid,image=studio.image(t,30),text='',compound='top',
                        font=(FONT,-13,'bold'),bg=CARD,fg=TEXT,activebackground=BLUE,
                        disabledforeground=DIM,relief='flat',bd=1,cursor='hand2',
                        command=lambda x=t:self.change(lambda:model.draw(x)))
            grid.columnconfigure(t%17,weight=1)
            b.grid(row=t//17,column=t%17,padx=2,pady=2,sticky='ew')
            self.tiles.append(b)
        label(win,'按四家正常轮摸估算，最多推演自己三摸。只比牌效，不模拟对手出牌、碰杠和得分。',DIM,13).pack(anchor='w',pady=(6,0))
        label(win,'数字为未见张数上限，随机摸牌按此抽取，可能包含对手暗手。推演不计成绩。',DIM,13).pack(anchor='w')
        self.change()

    def change(self,action=None):
        if action:
            action()
        p=self.model
        self.sequence.config(text='假设摸牌 %d / %d    %s%s'%(
            len(p.draws),p.limit,' → '.join(map(name,p.draws)) or '待选择','    已结束' if p.done else ''))
        for i,b in enumerate(p.branches):
            row=self.hands[i]
            empty(row)
            for t in b.hand:
                tk.Label(row,image=self.studio.image(t,23),bg=CARD,bd=0).pack(side='left',padx=1)
            if b.won:
                self.status[i].config(text='自摸'+name(b.hand[-1]),fg=GREEN)
                self.details[i].config(text='此路线已结束。')
                continue
            r=b.route
            state='已报听' if b.locked else '%d 向听'%r['distance'] if not r['blocked'] else '暂不能报听'
            move='打'+name(b.discard)+'    ·    ' if p.draws else ''
            self.status[i].config(text=move+state+'    ·    进张 ≤ %d 张'%r['count'],fg=TEXT)
            detail=r['blocked'] or ('接炮口    '+tiles(r['ron']) if b.locked else '下方亮色数字标出进张')
            self.details[i].config(text=detail)
        self.back.config(state='normal' if p.draws else 'disabled')
        self.restart.config(state='normal' if p.draws else 'disabled')
        self.random.config(state='disabled' if p.done else 'normal')
        for t,n in enumerate(p.stock):
            a,b=(not r.won and t in r.route['effective'] for r in p.branches)
            color=GOLD if a and b else BLUE if a else GREEN if b else DIM
            self.tiles[t].config(text=str(n),fg=color,state='normal' if n and not p.done else 'disabled')


class ReviewWindow:
    def __init__(self,studio,model):
        self.studio,self.model=studio,model
        self.win=win=tk.Toplevel(studio.root)
        win.title('打法详解 · 进张与点炮风险')
        win.geometry('800x%d'%min(720,win.winfo_screenheight()-100))
        win.configure(bg=BG,padx=18,pady=14)
        win.bind('<Escape>',lambda event:win.destroy())
        self.tabs=bar(win,pad=5)
        scroll=tk.Scrollbar(win)
        scroll.pack(side='right',fill='y')
        self.box=tk.Text(win,bg=CARD,fg=TEXT,font=(FONT,-15),bd=0,wrap='char',
                         padx=16,pady=10,spacing3=6,yscrollcommand=scroll.set)
        self.box.pack(fill='both',expand=True)
        scroll.config(command=self.box.yview)
        self.box.tag_configure('heading',font=(FONT,-16,'bold'),foreground=GREEN,spacing1=8)
        self.box.tag_configure('hint',foreground=BLUE)
        self.select(model.default)

    def select(self,t):
        m=self.model
        empty(self.tabs)
        for i,title in m.labels.items():
            button(self.tabs,title+' · '+name(i),lambda v=i:self.select(v),i==t).pack(side='left',padx=4)
        button(self.tabs,'返回原题',self.win.destroy).pack(side='right')
        box=self.box
        box.config(state='normal')
        box.delete('1.0','end')
        for title,formula,_ in m.breakdown(t):
            box.insert('end',title+'      '+formula+'\n','heading')
        box.insert('end',m.summary(t)+'\n','hint')
        box.insert('end','当前点炮风险\n','heading')
        for line in m.risks(t):
            box.insert('end',line+'\n')
        box.insert('end','进张从哪里来\n','heading')
        for line in m.rules(t):
            box.insert('end',line+'\n')
        for title,total,entries in m.groups(t):
            box.insert('end',f'{title}    ·    {total} 张\n','heading')
            for i,formula,n in entries:
                box.image_create('end',image=self.studio.image(i,24),padx=4)
                box.insert('end',f'  {name(i)}      {formula}      余 {n} 张\n')
        box.yview_moveto(0)
        box.config(state='disabled')


class RulesWindow:
    def __init__(self,studio):
        self.studio=studio
        self.win=win=tk.Toplevel(studio.root)
        win.title('新手规则 · 山西扣点')
        win.configure(bg=BG,padx=22,pady=17)
        win.transient(studio.root)
        win.resizable(False,False)
        win.bind('<Escape>',lambda event:win.destroy())
        top=bar(win)
        label(top,'新手规则',TEXT,21,True).pack(side='left')
        button(top,'返回原题',win.destroy).pack(side='right')
        self.tabs=bar(win,pad=12)
        self.page=bar(win)
        self.show(0)

    def show(self,index):
        self.chapter=c=CHAPTERS[index]
        empty(self.tabs)
        empty(self.page)
        for i,chapter in enumerate(CHAPTERS):
            button(self.tabs,chapter.title,lambda n=i:self.show(n),i==index).pack(side='left',padx=3)
        label(self.page,c.heading,TEXT,18,True).pack(anchor='w',pady=(0,9))
        table=tk.Frame(self.page,bg='#10574e',pady=12)
        table.pack(fill='x')
        hand=tk.Frame(table,bg=table['bg'])
        hand.pack()
        for group in c.groups:
            groupbar=tk.Frame(hand,bg=table['bg'])
            groupbar.pack(side='left',padx=5)
            for t in parse(group):
                tk.Label(groupbar,bg=table['bg'],bd=0,image=self.studio.image(t,35)).pack(side='left',padx=1)
        label(table,c.caption,TEXT,13).pack(pady=(6,0))
        for line in c.lines:
            label(self.page,line,DIM,14,wraplength=656).pack(anchor='w',pady=(7,0))
        label(self.page,'试一试    '+c.quiz,BLUE,14,True).pack(anchor='w',pady=(13,4))
        choices=bar(self.page)
        for i,title in enumerate(c.options):
            button(choices,title,lambda n=i:self.choose(n)).pack(side='left',padx=(0,6))
        self.feedback=label(self.page,'这道小测不计分，可反复尝试。',DIM,13,width=78,wraplength=656,height=2)
        self.feedback.pack(anchor='w')
        foot=bar(self.page)
        label(foot,'按研习室经典场规则讲解，其他房间以实际规则为准。',DIM,12).pack(side='left')
        button(foot,'去练'+TRACKS[c.track].title,self.practice,True).pack(side='right')

    def choose(self,index):
        self.feedback.config(text=self.chapter.feedback(index),fg=GREEN if index==self.chapter.correct else GOLD)

    def practice(self):
        if self.studio.session or self.studio.retry:
            self.feedback.config(text='请先完成对练或错题重练，再进入专项。',fg=GOLD)
            return
        self.win.destroy()
        self.studio.start_track(self.chapter.track)


class BankWindow:
    def __init__(self,studio,rows):
        from curriculum import LEVELS,MODES
        self.studio=studio
        self.rows=rows
        win=self.win=tk.Toplevel(studio.root)
        win.title('分级题库  ·  训练局面')
        win.configure(bg=BG,padx=24,pady=20)
        label(win,'选一组练习',TEXT,21,True).pack(anchor='w')
        label(win,'共 %s 题    ·    精选基础 %d    ·    复演中盘 %d'%(
            format(len(rows),','),sum(r['core'] for r in rows),sum('state' in r for r in rows)),BLUE,14).pack(anchor='w',pady=(4,18))
        from collections import Counter
        counts=Counter(r['level'] for r in rows)
        label(win,'    '.join('%s %d'%(level,counts[level]) for level in LEVELS),DIM,13).pack(anchor='w',pady=(0,8))
        self.level,self.topic,self.mode=[tk.StringVar(win,'全部') for _ in range(3)]
        self.mode.set('未做题')
        topics=['全部']+sorted({item['topic'] for item in rows})
        for text,variable,values in [('难度',self.level,('全部',)+LEVELS),
                                     ('知识点',self.topic,topics),('范围',self.mode,MODES)]:
            row=bar(win,CARD,3)
            label(row,text,TEXT,14,True,width=10).pack(side='left',padx=14,pady=10)
            box=ttk.Combobox(row,textvariable=variable,values=values,state='readonly',
                             width=23,font=(FONT,-14))
            box.pack(side='right',padx=14)
            box.bind('<<ComboboxSelected>>',lambda event:self.refresh())
        self.note=label(win,'',DIM,13,wraplength=440)
        self.note.pack(anchor='w',pady=(12,6))
        action=bar(win,pad=5)
        self.count=label(action,'',GREEN,14,True)
        self.count.pack(side='left')
        self.go=button(action,'开始练习',self.start,True)
        self.go.pack(side='right')
        self.refresh()

    def refresh(self):
        from curriculum import select,recommendation_note
        summary={}
        choices=select(self.rows,self.studio.book,self.level.get(),self.topic.get(),self.mode.get(),summary=summary)
        self.count.config(text='匹配 %d 题    ·    本组 %d 题'%(len(choices),min(10,len(choices))))
        self.go.config(state='normal' if choices else 'disabled')
        note='题目来源为模拟训练。难度按打法分差和决策复杂度估算，答案采用扣点规则与固定策略。'
        if self.mode.get()=='针对弱项':
            note=recommendation_note(summary)
        self.note.config(text=note if choices else '此组合没有匹配题目，请放宽筛选条件。')
        return choices

    def start(self):
        choices=self.refresh()
        if choices:
            self.studio.graded(choices[:10])
            self.win.destroy()


class GameReview:
    """只展示当时决策和已结算信息，重做以单独作答入库。"""
    def __init__(self,studio,games,game_id,turn):
        self.studio=studio
        self.games=games
        win=self.win=tk.Toplevel(studio.root)
        win.title('整局回看  ·  模拟对练')
        win.configure(bg=BG,padx=16,pady=10)
        nav=bar(win,pad=4)
        self.older=button(nav,'上一局',lambda:self.show(self.index+1))
        self.older.pack(side='left')
        self.newer=button(nav,'下一局',lambda:self.show(self.index-1))
        self.newer.pack(side='right')
        self.heading=label(nav,'',TEXT,16,True)
        self.heading.pack(side='left',padx=16)
        self.summary=label(win,'',BLUE,14)
        self.summary.pack(anchor='w',pady=6)
        table=bar(win,pad=4)
        self.box=tk.Listbox(table,bg=CARD,fg=TEXT,font=(FONT,-15),width=72,height=10,
                            bd=0,selectbackground=EDGE,selectforeground=GREEN,exportselection=False)
        scroll=tk.Scrollbar(table,command=self.box.yview)
        self.box.config(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        self.box.pack(side='left',fill='both',expand=True)
        self.box.bind('<<ListboxSelect>>',self.preview)
        self.box.bind('<Double-1>',self.replay)
        self.box.bind('<Return>',self.replay)
        self.hand=bar(win,pad=8)
        self.detail=label(win,'',DIM,14)
        self.detail.pack(anchor='w')
        button(win,'重做这一手',self.replay,True).pack(pady=8)
        index=next((i for i,g in enumerate(games) if g['id']==game_id),0)
        self.show(index,turn)

    def show(self,index,turn=1):
        self.index=index
        self.game=g=self.games[index]
        self.older.config(state='normal' if index+1<len(self.games) else 'disabled')
        self.newer.config(state='normal' if index else 'disabled')
        self.heading.config(text=g['created']+'    '+outcome(g['winner'],g['loser']))
        self.summary.config(text='模拟净分    '+score_text(g['scores'])+'    /    通过 %d 手，共 %d 手'%(g['passed'],g['count']))
        self.rows=self.studio.book.game_rows(g['id'])
        self.box.delete(0,'end')
        for row in self.rows:
            self.box.insert('end','  第 %02d 手    余牌 %02d    选择%s    参考%s    %s'%(
                row['turn'],row['state']['wall'],pick_name(row['pick']),pick_name(row['reference']),
                '通过' if row['passed'] else '待重练'))
        self.box.selection_set(turn-1)
        self.box.see(turn-1)
        self.preview()

    def preview(self,event=None):
        if not self.box.curselection():
            return
        row=self.rows[self.box.curselection()[0]]
        empty(self.hand)
        for t in parse(row['state']['hand']):
            color=BLUE if t==row['pick'] else GREEN if t==row['reference'] else EDGE
            tk.Label(self.hand,image=self.studio.image(t,36),bg=color,bd=2).pack(side='left',padx=1)
        self.detail.config(text='当时暗手    ·    蓝色为你的选择，绿色为不同的参考选择。重做不改变原局成绩。')

    def replay(self,event=None):
        if self.box.curselection():
            row=self.rows[self.box.curselection()[0]]
            self.studio.session=None
            self.studio.present(lesson_for(row['state']),'复盘重做',previous=row)
            self.win.destroy()


if __name__=='__main__':
    ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    ui=Studio(root)
    root.mainloop()
