"""为已经作答的何切题解释两路差异。使用本次判题的可见信息和同一批推演结果。"""
from collections import Counter
from core import name,parse,dist
from efficiency import structural
from koudian import can_claim_win,point,live_waits

SEATS=('上家','对家','下家')


def visible(q):
    s=q.state
    sources=[{} for _ in range(34)]
    def add(label,hand):
        for t,n in Counter(hand).items():
            sources[t][label]=n
    add('手牌',q.hand)
    add('自己碰杠',parse(s.get('groups','')))
    add('自己弃牌',parse(s.get('public','')))
    for key,label in [('rivers','弃牌'),('exposed','碰杠')]:
        for seat,cards in zip(SEATS,s.get(key,[])):
            add(seat+label,parse(cards))
    return sources


def _open_sets(q,k):
    if 'opened' in q.state:
        return q.state['opened'][k]
    return len(set(parse(q.state.get('exposed',['']*3)[k])))


def river_clue(q,t):
    """仅提示两端均够接炮点数且中间搭子仍可能存在的两面听。"""
    if t>=27 or point(t) not in (6,9):
        return ''
    lo=t-t%9+5
    hi=lo+3
    other=hi if t==lo else lo
    stock=visible(q)
    if any(sum(stock[i].values())>=4 for i in (lo+1,lo+2)):
        return ''
    for k,(flag,row) in enumerate(zip(q.state.get('ready',[]),q.state.get('rivers',[]))):
        if flag is not True or other not in parse(row) or _open_sets(q,k)>=4:
            continue
        suit=name(t)[-1]
        single='，也可能单钓'+name(t) if sum(stock[t].values())<4 else ''
        return '%s打过%s，仍可能持七八%s听六九%s%s。'%(SEATS[k],name(other),suit,suit,single)
    return ''


class Review:
    def __init__(self,q,pick,other):
        self.q=q
        self.sources=visible(q)
        self.labels={}
        for t,label in [(q.choices[1] if len(q.choices)>1 else None,'综合次选'),
                        (q.risk_alternative,'纯进攻'),(pick,'试打'),(other,'对照打法')]:
            if t is not None and t!=q.best:
                self.labels.setdefault(t,'并列首选' if q.correct(t) else label)
        self.default=pick if pick!=q.best else other

    def totals(self,t):
        left,right,shared=self.q.paired(self.q.best,t)
        return tuple(sum(group.values()) for group in (shared,left,right))

    def deduction(self,i):
        sources=self.sources[i]
        if not sources:
            return '尚未见到，最多 4 张'
        return '4 − '+' − '.join(f'{k} {n}' for k,n in sources.items())+' = '+str(4-sum(sources.values()))

    def rule(self,t):
        r=self.q.routes[t]
        if r['blocked']:
            return r['blocked']+'，有效进张按 0 张计。'
        if r['distance']==0:
            return '已满足报听条件，进张含能自摸的牌。可接炮的是'+'、'.join(map(name,r['ron']))+'。'
        if r['distance']==1:
            return '一向听。摸入列出的牌，再舍一张，能留下至少一个够 6 点且未见完的接炮口。'
        return '%d 向听。这里只统计下一摸能降低向听数的牌。'%r['distance']

    def risks(self,t):
        q=self.q
        ready=q.state.get('ready',[False]*3)
        if q.state.get('hand_only') or 'ready' not in q.state:
            return ['没有三家听标，风险无法核实。未见张数仅按已提供的牌计算。']
        if all(f is False for f in ready):
            return ['三家均未报听，当前评分没有扣除直接点炮风险。下一巡的听牌情况仍会变化。']
        notes=[]
        for tile in (q.best,t):
            r=q.routes[tile]
            if not can_claim_win(tile):
                notes.append('%s只有 %d 点，低于接炮所需的 6 点。按当前规则不能直接点炮。'%(name(tile),point(tile)))
                continue
            for k,flag in enumerate(ready):
                if flag is False:
                    continue
                seat=SEATS[k]+('已听' if flag else '听标未确认，假设已听')
                if r['samples']>=16:
                    hit='推演命中 %d / %d'%(r['hits'][k],r['samples'])
                else:
                    hit='有效样本不足，按可见张数和弃牌花色估计'
                level={'—':'未计入','未知':'待核'}.get(r['danger'][k],r['danger'][k])
                notes.append('%s。打%s达到接炮门槛，%s，风险%s。'%(seat,name(tile),hit,level))
            clue=river_clue(q,tile)
            if clue:
                block=('七八九' if point(tile)==6 else '六七八')+name(tile)[-1]
                end=('九' if point(tile)==6 else '六')+name(tile)[-1]
                notes.append(clue+'例如从'+block+'里打出'+end+'就能留下这组搭子。只看这一张弃牌，无法判断两面听的概率降了多少。')
            remaining=4-sum(self.sources[tile].values())
            can_meld=any(flag is not False and _open_sets(q,k)<4 for k,flag in enumerate(ready))
            fragments=[]
            if can_meld and tile<27:
                for start in range(tile-2,tile+1):
                    if start//9!=tile//9 or start%9>6:
                        continue
                    need=[i for i in range(start,start+3) if i!=tile]
                    if all(sum(self.sources[i].values())<4 for i in need):
                        fragments.append(''.join(name(i)[0] for i in need)+name(tile)[-1])
            if remaining:
                msg='%s还有 %d 张未见。'%(name(tile),remaining)
                if not clue:
                    msg+='仍可能单钓。'
                if remaining>=2 and can_meld:
                    msg+='若对方有一对，也可能等它凑刻子。'
                notes.append(msg)
            if fragments:
                notes.append('按剩余张数，手里有'+'、'.join(fragments)+'都能用'+name(tile)+'凑顺子。这些只是可能的局部搭子。')
        if any(can_claim_win(i) for i in (q.best,t)):
            notes.append('推演按可见牌和弃牌花色构造可能的听牌手牌。命中数仅供比较，无法当作实战点炮概率。')
        return notes

    def next_example(self,t,other):
        """取一种有可见扣减的独有进张，演示能够报听的后续舍牌。"""
        if self.q.routes[t]['distance']!=1:
            return None
        exclusive=self.q.paired(t,other)[0]
        if not exclusive:
            return None
        draw=max(exclusive,key=lambda i:(len(self.sources[i]),exclusive[i],-i))
        stock=[4-sum(src.values()) for src in self.sources]
        stock[draw]-=1
        hand=self.q.hand.copy()
        hand.remove(t)
        hand.append(draw)
        candidates=[]
        for discard in sorted(set(hand)):
            left=hand.copy()
            left.remove(discard)
            if dist(left)!=0:
                continue
            own,ron=live_waits(structural(tuple(sorted(left)),0),stock)
            if ron:
                candidates.append((sum(stock[i] for i in own),discard,ron))
        if candidates:
            _,discard,ron=max(candidates,key=lambda x:x[0])
            return draw,discard,ron

    def rules(self,t):
        yield '每种牌 4 张，扣除手牌、四家弃牌和碰杠。打出的牌仍然可见，只扣一次。未见牌可能在对手手中，上限不等于牌墙余量。'
        left,right=self.rule(self.q.best),self.rule(t)
        if left==right:
            yield left
        else:
            yield '打'+name(self.q.best)+'后，'+left
            yield '打'+name(t)+'后，'+right
        for tile,other in ((self.q.best,t),(t,self.q.best)):
            result=self.next_example(tile,other)
            if result:
                draw,discard,ron=result
                yield '例如打%s后，若摸%s，可再打%s，留下接炮口%s。'%(name(tile),name(draw),name(discard),'、'.join(map(name,ron)))

    def groups(self,t):
        q=self.q
        left,right,shared=q.paired(q.best,t)
        for title,group in [('两路共用',shared),('只在打'+name(q.best)+'后有效',left),
                           ('只在打'+name(t)+'后有效',right)]:
            yield title,sum(group.values()),[(i,self.deduction(i),n) for i,n in group.items()]

    def breakdown(self,t):
        common,a,b=self.totals(t)
        for tile,extra,label in [(self.q.best,a,'综合首选'),(t,b,self.labels[t])]:
            yield label+' · 打'+name(tile),'共用 %d + 独有 %d = %d 张'%(common,extra,common+extra),self.rule(tile)

    def summary(self,t):
        a,b=self.q.routes[self.q.best],self.q.routes[t]
        delta=b['count']-a['count']
        diff=b['penalty']-a['penalty']
        score=(b['score']+b['penalty'])-(a['score']+a['penalty'])
        if self.q.correct(t):
            return '两条路线综合评分相同，都能通过。'
        if diff>0 and score>1e-8:
            return ('打%s的进攻评分高 %.1f，但风险多扣 %.1f，综合后打%s领先 %.1f。'%(
                name(t),score,diff,name(self.q.best),diff-score))
        if a['distance']!=b['distance']:
            return '打%s后 %d 向听，打%s后 %d 向听。不同向听阶段的进张不能只比张数。'%(
                name(self.q.best),a['distance'],name(t),b['distance'])
        if a['distance']==1 and diff==0 and a['reserve']==b['reserve']:
            return ('一向听时，每张进张计 0.35 分，再加二步牌效，反映进张后能留下多少有效听口。'
                    '打%s得 %d × 0.35 + %.2f，打%s得 %d × 0.35 + %.2f，前者领先 %.2f 分。'%(
                        name(self.q.best),a['count'],a['speed'],name(t),b['count'],b['speed'],a['score']-b['score']))
        if b['reserve']>a['reserve'] and not a['ron']:
            return self.q.reserve_reason(t)
        if delta:
            return '打%s比打%s的进张上限%s %d 张。排序还会考虑听口、后续牌效、等杠和风险。'%(
                name(self.q.best),name(t),'少' if delta>0 else '多',abs(delta))
        return '两条路线的进张上限相同，进张牌种和后续听口仍可能不同。'
