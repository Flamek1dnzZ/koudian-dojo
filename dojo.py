"""离线练习与判断。先作答再比较，题目仅包含作答时已知的信息。"""
import json
import math
import random
import sqlite3
from pathlib import Path
from collections import Counter
from core import (analyse,parse,code,name,tiles,can_claim_win,shape_route,shape_quality,
                  kong_actions,kong_comparison)

ROOT=Path(__file__).resolve().parent
DISCARD_THEMES=('牌效','留杠','攻防','特殊牌型','实局选题','随机起手')
THEMES=DISCARD_THEMES+('碰或过','开杠判断','碰杠过')
PASS,PENG,KONG,DEFER,OPEN_KONG=34,35,36,37,38
FIELDS=('hand','groups','public','rivers','ready','exposed','opened','wall','hand_only')


def example_position(key):
    """直接读取离线题面，保留原始牌序和未知听标。每题使用独立副本。"""
    with (ROOT/'example_positions.json').open(encoding='utf8') as f:
        return json.load(f)[key]


def question(theme,index):
    if theme=='碰杠过':
        cases=[
            ('3334567m123p789s','3m','',''),
            ('3334567m123p88s1z','3m','',''),
            ('555m123789p4566s','5m','',''),
            ('55567m123p456s99s','5m','',''),
            ('555m123p3466s','5m','8888s','45s'),
            ('555m123p4566s','5m','8888s','66s')]
        n=index%len(cases)
        hand,offer,groups,public=cases[n]
        return dict(meld_quiz=True,hand=hand,offer=offer,groups=groups,public=public,
                    source=n%3,ready=[False]*3)
    if theme=='开杠判断':
        cases=[
            ('5555m123789p3467s',''),
            ('111122334466m99s',''),
            ('5m123789p3467s','555m'),
            ('345m123789p11s','555m'),
            ('5555m123789p3466s',''),
            ('5555m123789p4566s','')]
        hand,groups=cases[index%len(cases)]
        return dict(kong_quiz=True,hand=hand,groups=groups,ready=[False]*3)
    if theme=='碰或过':
        n=index%5
        if n==0:
            return example_position('B-59')
        if n==2:
            return example_position('example-2')
        hand,offer,seat={
            1:('112244557799m6p','1m',0),
            3:('12233445m12366p','2m',1),
            4:('11223344m55689p','4m',2)
        }[n]
        return dict(hand=hand,offer=offer,source=seat,ready=[False]*3)
    if theme=='实局选题':
        n=(60,21,5,31,40,55)[index%6]
        return example_position('B-%d'%n)
    if theme=='随机起手':
        hand=random.Random(index).sample(list(range(34))*4,14)
        return dict(hand=code(sorted(hand[:-1])+hand[-1:]),wall=83,ready=[False]*3)
    packs={
        '牌效':[dict(hand='12334567m23456p1z'),dict(hand='12355m123p34789s7z'),
              dict(hand='345556m789p23466s')],
        '留杠':[dict(hand='22344555799m122p',wall=n) for n in (68,4)]+[
              dict(hand='22344555799m122p',wall=68,public='5m')],
        '攻防':[dict(hand=hand,ready=flags,wall=67,
                   rivers=['3s7p4z9m','2p1s6z1m','8p5m3z9s'],public='2z7m3p1z')
              for hand,alert in [('4566m4567p567899s',[True,False,False]),
                                 ('3456778899m345p8s',[False,True,False]),
                                 ('448m3456789p4567s',[True,False,True])]
              for flags in (alert,[False]*3)],
        '特殊牌型':[dict(hand='19m19p19s1234567z5m'),dict(hand='11224467m334466p'),
                   dict(hand='1112345678999s4z')]
    }
    cases=packs[theme]
    # 同一牌型轮换花色，保留字牌、点数与公开信息的对应关系。
    shift=index//len(cases)%3
    table=str.maketrans('mps',('mps','psm','smp')[shift])
    s=cases[index%len(cases)]
    for key in ('hand','public'):
        if key in s:
            s[key]=s[key].translate(table)
    if 'rivers' in s:
        s['rivers']=[r.translate(table) for r in s['rivers']]
    s.setdefault('ready',[False]*3)
    return s


class Lesson:
    def __init__(self,state):
        if (state.get('scene','牌桌')!='牌桌' or not state.get('hand')
                or any(state.get(k) for k in ('offer','locked','hu','unknown_melds'))):
            raise ValueError('请选取未报听、没有待处理按钮的出牌局面')
        self.state={k:state[k] for k in FIELDS if k in state}
        self.hand=parse(self.state['hand'])
        if len(self.hand)%3!=2:
            raise ValueError('请选取轮到自己打牌的画面')
        self.routes={}
        panel={}
        analyse(self.state,panel,review=self.routes)
        self.note=panel.get('kong','')
        self.choices=[r['tile'] for r in panel['choices']]
        self.best=self.choices[0]
        self.risk_alternative=self._risk_alternative()
        self.threats=panel['threats']
        self.key=json.dumps(self.state,sort_keys=True,separators=(',',':'))

    def correct(self,t):
        if t not in self.routes:
            raise ValueError('这张牌不在手中')
        return math.isclose(self.routes[self.best]['score'],self.routes[t]['score'],abs_tol=1e-8)

    def _risk_alternative(self):
        # 只还原本轮实际扣掉的风险分，沿用同一批推演和同一副可见牌。
        ready=self.state.get('ready',[])
        if not any(ready) or None in ready:
            return None
        def without_risk(t):
            r=self.routes[t]
            return r['score']+r['penalty']
        t=max(self.routes,key=without_risk)
        if (self.correct(t) or without_risk(t)<=without_risk(self.best)+1e-8
                or self.routes[t]['blocked'] or self.routes[self.best]['blocked']):
            return None
        return t

    def _lower_risk_seats(self,t):
        levels='—低中高'
        return '、'.join(seat+'家' for seat,flag,x,y in zip(
            '上对下',self.state.get('ready',[]),self.routes[t]['danger'],self.routes[self.best]['danger'])
            if flag is True and x in levels and y in levels and levels.index(x)>levels.index(y))

    def _defense_reason(self):
        t=self.risk_alternative
        a,b=self.routes[t],self.routes[self.best]
        seats=self._lower_risk_seats(t)
        why='不满六点，无法直接接炮' if not can_claim_win(self.best) else '的点炮风险估计更低'
        if a['distance']!=b['distance']:
            cost='向听从 %d 变为 %d'%(a['distance'],b['distance'])
        else:
            delta=b['count']-a['count']
            cost='仍可报听，' if b['ron'] else '向听不变，'
            cost+='进张上限'+('相同' if not delta else ('少' if delta<0 else '多')+' %d 张'%abs(delta))
        from route_review import river_clue
        return ('%s已听，%s%s。与打%s相比，打%s%s。'%(
            seats,name(self.best),why,name(t),name(self.best),cost)+river_clue(self,t))

    def reserve_reason(self,t):
        """只比较首选与拆刻路线。加回各自实际扣除的拆刻分，不改变评分。"""
        keep,split=self.routes[self.best],self.routes[t]
        if split['reserve']<=keep['reserve'] or keep['ron'] or self.correct(t):
            return ''
        delta=(keep['score']+keep['reserve'])-(split['score']+split['reserve'])
        intro='打%s会拆暗刻，第四张%s未见。'%(name(t),name(t))
        if abs(delta)<=1e-8:
            return intro+'不计等杠时两路同分，保留这组暗刻打破了平局。'
        if delta<0:
            return intro+'两路不计等杠时打%s领先，计入后打%s领先。'%(name(t),name(self.best))
        return intro+'两路不计等杠时打%s仍领先。'%name(self.best)

    def paired(self,a,b):
        """枚举同一未见牌池中下一张对两条路线的帮助，不推断牌墙顺序。"""
        left,right=(self.routes[i]['effective'] for i in (a,b))
        def counts(source,keys):
            return {i:source[i] for i in sorted(keys)}
        return (counts(left,left.keys()-right.keys()),counts(right,right.keys()-left.keys()),
                counts(left,left.keys()&right.keys()))

    def explain(self,t):
        a=self.routes[t]
        b=self.routes[self.best]
        if a['blocked']:
            reason='打%s后结构上已听，但%s，不能按可报听计算。'%(name(t),a['blocked'])
        elif self.risk_alternative is not None and t in (self.best,self.risk_alternative):
            reason=self._defense_reason()
        elif self.correct(t):
            reason='与参考首选同分，保留了另一条路线。' if t!=self.best else '与参考首选一致。'
            if (t==self.best and len(self.choices)>1 and self.state.get('ready')==[False]*3
                    and any(self.state.get('rivers',[]))):
                other=self.choices[1]
                alt=self.routes[other]
                if (not alt['blocked'] and a['distance']==alt['distance'] and a['count']>alt['count']):
                    reason='三家均未听。向听相同，打%s比打%s的进张上限多 %d 张。'%(
                        name(t),name(other),a['count']-alt['count'])
            if self.hand.count(t)==3 and a['distance']>0:
                if a['seen']==4:
                    reason+='第四张%s已经可见，不能再摸到它开杠。'%name(t)
                elif self.state.get('wall') is not None:
                    reason+='余牌 %d 张，保留暗刻的估值不足以改变排序。'%self.state['wall']
        elif a['reserve']>b['reserve'] and not b['ron']:
            reason=self.reserve_reason(t)
        elif a['penalty']>b['penalty'] and any(self.state.get('ready',[])):
            seats=self._lower_risk_seats(t)
            reason=('面对已听的%s，打%s的点炮风险估计低于打%s。'%(
                seats,name(self.best),name(t)) if seats else '三家综合风险估计更低。')
        elif a['distance']>b['distance']:
            reason='打%s比打%s多 %d 向听。'%(name(t),name(self.best),a['distance']-b['distance'])
        elif a['distance']<b['distance']:
            reason='参考策略多留 %d 向听，换取后续进张或防守空间。'%(b['distance']-a['distance'])
        elif b['ron'] and not a['ron']:
            reason='首选仍有达到扣点门槛的接炮听口。'
        elif b['count']>a['count']:
            reason='向听相同，首选多 %d 张未见进张。'%(b['count']-a['count'])
        elif b['speed']>a['speed']:
            reason='同为一向听，首选二步牌效估分更高（%.1f 对 %.1f），考虑了下一次换牌后的听口。'%(b['speed'],a['speed'])
        else:
            reason='首选综合考虑了后续进张、接炮点数、留杠和三家风险。'
        return reason+('  '+self.note if self.note else '')


def pick_name(pick):
    if pick==PASS:
        return '过'
    if pick==PENG:
        return '碰'
    if pick==KONG:
        return '可杠'
    if pick==DEFER:
        return '暂缓'
    if pick==OPEN_KONG:
        return '明杠'
    return '打'+name(pick)


def capture_lesson(state):
    """只在转题时提出明杠假设，不修改识别结果或推断按钮。"""
    if state.get('scene')=='牌桌' and state.get('offer'):
        offer=parse(state['offer'])
        if len(offer)==1 and parse(state.get('hand','')).count(offer[0])==3:
            state=dict(state,meld_quiz=True)
    return lesson_for(state)


def lesson_for(state):
    if state.get('meld_quiz'):
        return MeldLesson(state)
    # 存档中的老何切题没有 scene，仍按舍牌题重放，避免把原作答解释成开杠。
    if state.get('kong_quiz') or (
            state.get('scene')=='牌桌' and state.get('hand') and not state.get('offer') and not state.get('hand_only')
            and state.get('wall')!=0 and len(kong_actions(parse(state['hand']),parse(state.get('groups','')),[]))==1):
        return KongLesson(state)
    return PengLesson(state) if state.get('offer') else Lesson(state)


class KongLesson:
    """比较暗杠或补杠的补牌前牌效，不猜测补到的牌和赔付。"""
    def __init__(self,state):
        if state.get('hand_only') or state.get('wall')==0:
            raise ValueError('开杠判断需要完整牌面和可补摸的余牌')
        base=Lesson(state)
        self.hand=base.hand
        self.state=dict(base.state,kong_quiz=True)
        self.key=json.dumps(self.state,sort_keys=True,separators=(',',':'))
        groups=parse(state.get('groups',''))
        actions=kong_actions(self.hand,groups,[])
        if len(actions)!=1:
            raise ValueError('开杠判断需要一组可暗杠或补杠的牌')
        visible=state.get('public','')+''.join(state.get('rivers',[]))+''.join(state.get('exposed',[]))
        seen=Counter(self.hand+groups+parse(visible))
        plan=kong_comparison(self.hand,groups,[],seen,actions)
        self.kind,self.target=plan['kind'],plan['tile']
        self.before,self.after=plan['before'],plan['after']
        self.before['danger']=base.routes[self.before['discard']]['danger']
        self.best=KONG if plan['available'] else DEFER

    def correct(self,pick):
        if pick not in (KONG,DEFER):
            raise ValueError('请选择可杠或暂缓')
        return pick==self.best

    def explain(self,pick):
        self.correct(pick)
        a,b=self.before,self.after
        if b['blocked']:
            return '暂缓。杠后补牌前'+b['blocked']+'，不能按有效听形计算。'
        if self.best==KONG:
            return '可杠。补牌前的牌效不低于不杠路线，补牌后重新判断。'
        if shape_quality(a)[0]>shape_quality(b)[0]:
            return '暂缓。打'+name(a['discard'])+'能保留更好的向听，开杠会损失进度。'
        return '暂缓。打%s比开杠后补牌前多 %d 张未见进张。'%(name(a['discard']),a['count']-b['count'])


class PengLesson:
    """单独的碰牌牌效题。来牌已经从牌河移除，过牌与碰牌分支均只计一次。"""
    copies=2
    moves=(PENG,PASS)
    def __init__(self,state):
        if (state.get('scene','牌桌')!='牌桌' or state.get('wall')==0 or
                any(state.get(k) for k in ('locked','hu','unknown_melds','hand_only'))):
            raise ValueError('请选择碰牌信息完整、未报听且没有胡牌按钮的局面')
        seat=state.get('source')
        if seat is not None and (type(seat)!=int or seat not in range(3)):
            raise ValueError('来牌方位不明，请核对')
        self.hand=parse(state.get('hand',''))
        offer=parse(state.get('offer',''))
        if len(offer)!=1 or self.hand.count(offer[0])!=self.copies:
            raise ValueError('需要明确一张来牌，手中恰有 %d 张同牌'%self.copies)
        self.incoming=offer[0]
        self.state={k:state[k] for k in FIELDS+('offer','source','meld_quiz') if k in state}
        self.key=json.dumps(self.state,sort_keys=True,separators=(',',':'))
        groups=parse(state.get('groups',''))
        left=self.hand.copy()
        left.remove(self.incoming)
        left.remove(self.incoming)
        post={k:v for k,v in self.state.items() if k in FIELDS}
        post.update(hand=code(left),groups=code(groups+offer*3))
        self.after=Lesson(post)
        visible=state.get('public','')+''.join(state.get('rivers',[]))+''.join(state.get('exposed',[]))
        seen=Counter(self.hand+groups+offer+parse(visible))
        self.keep=shape_route(self.hand,groups,seen)
        self.discard=self.reference_discard()
        self.claim=self.after.routes[self.discard]
        self.values={PASS:shape_quality(self.keep),PENG:shape_quality(self.claim)}
        if OPEN_KONG in self.moves:
            left.remove(self.incoming)
            self.opened=shape_route(left,groups+offer*4,seen)
            self.values[OPEN_KONG]=shape_quality(self.opened)
        self.best=max(self.values,key=self.values.get)

    def reference_discard(self):
        return self.after.best

    def correct(self,pick):
        if pick not in self.values:
            raise ValueError('请选择'+'、'.join(map(pick_name,self.moves)))
        return self.values[pick]==self.values[self.best]

    def explain(self,pick):
        self.correct(pick)
        if self.values[PASS]==self.values[PENG]:
            return '两条路线牌效相同。过牌保留暗手，碰牌后还要打出一张。'
        if self.best==PENG:
            route='碰后打'+name(self.discard)
            if self.claim['ron']:
                return route+'可报听'+tiles(self.claim['ron'])+'，过牌保留原手。'
            return route+'，'+('向听更低。' if self.values[PENG][0]>self.values[PASS][0] else '未见进张更多。')
        if len(self.hand)==13 and sum(n//2 for n in Counter(self.hand).values())==6:
            return '建议过，保留六对。碰牌会失去七对路线。'
        if self.values[PASS][0]>self.values[PENG][0]:
            return '建议过，保留当前牌形。碰后需要更多步骤才能有效报听。'
        return '建议过，同等进度下保留的未见进张更多。'


class MeldLesson(PengLesson):
    """假设可明杠，比较碰后舍牌、明杠补牌前和过牌的即时牌效。"""
    copies=3
    moves=(PENG,OPEN_KONG,PASS)

    def reference_discard(self):
        routes=self.after.routes
        return max(routes,key=lambda t:(shape_quality(routes[t]),routes[t]['score']))

    def correct(self,pick):
        if pick==OPEN_KONG and self.opened['blocked']:
            return False
        return super().correct(pick)

    def explain(self,pick):
        self.correct(pick)
        leaders=[pick_name(v) for v in self.moves if self.correct(v)]
        if len(leaders)>1:
            return '、'.join(leaders)+'牌效相同。碰后需打'+name(self.discard)+'，明杠看补牌前。'
        if self.best==PASS:
            if self.keep['ron']:
                return '过牌保留潜在接炮口'+tiles(self.keep['ron'])+'，未见进张上限 %d 张。'%self.keep['count']
            return '过牌保留暗手，碰杠会降低牌效。'
        if self.best==OPEN_KONG:
            return '明杠后补牌前牌效领先，补牌后还需重新判断。'
        start='碰后打'+name(self.discard)
        if self.opened['blocked']:
            return start+'。明杠后补牌前'+self.opened['blocked']+'。'
        if self.claim['ron']:
            return start+'可报听'+tiles(self.claim['ron'])+'，未见进张上限 %d 张。'%self.claim['count']
        return start+'，保留更好的向听或更多未见进张。'


class RetryRound:
    """一轮只遍历开始时的待练记录。跳过不改变数据库中的最后一次选择。"""
    def __init__(self,rows):
        self.rows=rows
        self.index=0
        self.counts=Counter()

    @property
    def current(self):
        return self.rows[self.index]

    @property
    def last(self):
        return self.index+1==len(self.rows)

    def advance(self,passed,saved):
        if passed is None:
            outcome='跳过'
        elif not saved:
            outcome='未保存'
        else:
            outcome='通过' if passed else '未通过'
        self.counts[outcome]+=1
        self.index+=1
        return self.index<len(self.rows)

    def summary(self):
        return '    ·    '.join('%s %d'%(k,self.counts[k]) for k in ('通过','未通过','跳过','未保存')
                               if k!='未保存' or self.counts[k])


def review_feedback(lesson,row,pick,retry):
    old=row['pick']
    first='上次' if retry else '原记录'
    then='通过' if row['passed'] else '未通过'
    now='通过' if lesson.correct(pick) else '仍需练习'
    text='%s%s（%s）    →    本次%s（%s）'%(first,pick_name(old),then,pick_name(pick),now)
    if isinstance(lesson,Lesson) and old!=pick:
        before,after=lesson.routes[old],lesson.routes[pick]
        def shape(r):
            if r['blocked']:
                return '无有效听口'
            return '%d 向听'%r['distance'] if r['distance'] else '可报听'
        text+='    ·    %s → %s    ·    进张上限 %d → %d 张'%(
            shape(before),shape(after),before['count'],after['count'])
    return text


class Book:
    def __init__(self,path=ROOT/'dojo.sqlite3'):
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute("""CREATE TABLE IF NOT EXISTS attempts(
            id INTEGER PRIMARY KEY, position TEXT NOT NULL, pick INTEGER,
            passed INTEGER, source TEXT, created TEXT DEFAULT (datetime('now','localtime')))""")
        self.db.execute('CREATE INDEX IF NOT EXISTS position_index ON attempts(position,id)')
        # 不按时间猜测历史题目属于哪局。只为新完成的对练建立关联。
        self.db.execute("""CREATE TABLE IF NOT EXISTS practice_games(
            id INTEGER PRIMARY KEY, created TEXT DEFAULT (datetime('now','localtime')),
            scores TEXT NOT NULL, winner INTEGER, loser INTEGER)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS practice_turns(
            game_id INTEGER NOT NULL REFERENCES practice_games(id),
            turn INTEGER NOT NULL, attempt_id INTEGER UNIQUE NOT NULL REFERENCES attempts(id),
            reference INTEGER NOT NULL, PRIMARY KEY(game_id,turn))""")

    def record(self,lesson,pick,source):
        with self.db:
            return self.db.execute('INSERT INTO attempts(position,pick,passed,source) VALUES(?,?,?,?)',
                                   (lesson.key,pick,int(lesson.correct(pick)),source)).lastrowid

    def save_game(self,turns,scores,winner,loser):
        """单题已独立保存。整局仅关联当时的作答、参考弃牌和模拟结算。"""
        if not turns or len(scores)!=4 or sum(scores)!=0:
            raise ValueError('缺少决策或结算数据有误')
        with self.db:
            game=self.db.execute('INSERT INTO practice_games(scores,winner,loser) VALUES(?,?,?)',
                                 (json.dumps(scores),winner,loser)).lastrowid
            self.db.executemany('INSERT INTO practice_turns(game_id,turn,attempt_id,reference) VALUES(?,?,?,?)',
                                ((game,i,a,t) for i,(a,t) in enumerate(turns,1)))
        return game

    def games(self):
        sql="""SELECT g.id,g.created,g.scores,g.winner,g.loser,count(*),sum(a.passed)
               FROM practice_games g JOIN practice_turns t ON t.game_id=g.id
               JOIN attempts a ON a.id=t.attempt_id GROUP BY g.id ORDER BY g.id DESC"""
        return [dict(id=i,created=created,scores=json.loads(scores),winner=w,loser=l,count=n,passed=p)
                for i,created,scores,w,l,n,p in self.db.execute(sql)]

    def game_rows(self,game):
        sql="""SELECT t.turn,t.reference,a.position,a.pick,a.passed,a.source,a.created
               FROM practice_turns t JOIN attempts a ON a.id=t.attempt_id
               WHERE t.game_id=? ORDER BY t.turn"""
        return [dict(game_id=game,turn=i,reference=t,state=json.loads(s),pick=p,passed=ok,source=src,created=dt)
                for i,t,s,p,ok,src,dt in self.db.execute(sql,(game,))]

    def recent(self,mistakes=False):
        where=(' WHERE passed=0 AND id IN (SELECT max(id) FROM attempts GROUP BY position)'
               if mistakes else '')
        query='SELECT position,pick,passed,source,created FROM attempts'+where+' ORDER BY id DESC'
        return [dict(state=json.loads(s),pick=p,passed=ok,source=src,created=dt)
                for s,p,ok,src,dt in self.db.execute(query)]

    def stats(self):
        n,ok=self.db.execute('SELECT count(*),total(passed) FROM attempts').fetchone()
        return n,int(ok),len(self.recent(True))

    def close(self):
        self.db.close()
