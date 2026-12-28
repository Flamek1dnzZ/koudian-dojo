"""从训练编号重建庄家第一手。离线筛题与在线判题共用 Lesson。"""
import json
import random
from collections import Counter
from pathlib import Path

from core import code,dist,parse,name,tiles
from dojo import Lesson
from training import choose

LEVELS=('入门','初级','中级','高级','大师')
ROOT=Path(__file__).resolve().parent
BANK=ROOT/'graded_bank.json'
MID=ROOT/'replayed_bank.json'
MODES=('全部','精选基础','复演中盘','策略分歧','未做题','针对弱项')


def deal(index):
    deck=list(range(34))*4
    random.Random('train:'+str(index)).shuffle(deck)
    deck.reverse()
    offset=13*(index%4)
    return sorted(deck[offset:offset+13])+[deck[52]]


def signature(hand):
    suits=[[],[],[],[]]
    for t in sorted(hand):
        suits[t//9].append(t%9)
    return tuple(sorted(tuple(row) for row in suits[:3]))+(tuple(suits[3]),)


def position(item):
    if 'state' in item:
        return item['state']
    return dict(hand=item['hand'],wall=83,ready=[False]*3)


def assess(hand,weights,*,state=None,played=None):
    counts=Counter(hand)
    if (state is None and len(hand)!=14) or max(counts.values())>=4 or dist(hand)<0:
        return None
    item=dict(hand=code(hand))
    if state is not None:
        if played not in hand or parse(state['hand'])!=hand:
            raise ValueError('复演手牌或选择不一致')
        item['state']=state
    lesson=Lesson(position(item))
    best=lesson.best
    routes=lesson.routes
    top=routes[best]
    if top['blocked'] or not top['count'] or top['distance']>4:
        return None
    order=sorted(routes,key=lambda t:(-routes[t]['score'],t))
    tied=[t for t in order if lesson.correct(t)]
    if len(tied)>2 or len(tied)==len(order):
        return None
    alt=order[len(tied)]
    other=routes[alt]
    margin=top['score']-other['score']
    if margin<0.5 or other['blocked']:
        return None
    learned=played
    if learned is None:
        learned,_=choose(hand,[[],[],[]],[False]*3,weights,None,False)
    delta=top['count']-other['count']
    same=top['distance']==other['distance']
    distinct=not lesson.correct(learned)
    if lesson.risk_alternative is not None:
        topic='攻防取舍'
    elif top['ron']:
        topic='扣点听口'
    elif top['distance']==1:
        topic='二步牌效'
    elif counts[alt]==3 and other['reserve']:
        topic='保留暗刻'
    elif sum(n//2 for n in counts.values())>=4:
        topic='多对取舍'
    elif not same:
        topic='向听取舍'
    else:
        topic='进张比较'
    if not same and top['distance']>other['distance']:
        return None
    # 分级描述判断难度，非玩家段位。优先选择有具体差异且不依赖平分顺序的题。
    if len(tied)==1 and (not same or (delta>=12 and margin>=10)):
        level=0
    elif len(tied)==1 and delta>=6 and margin>=5:
        level=1
    elif margin>=3 and (not distinct or len(tied)==1):
        level=2
    elif margin>=2 or not distinct:
        level=3
    else:
        level=4
    if topic=='攻防取舍':
        level=max(3,level)
    item.update(best=best,alternative=alt,trained=learned,topic=topic,level=LEVELS[level],
                unique=len(tied)==1,disagree=distinct,gap=round(margin,4))
    return item


def load_bank(path=BANK):
    return json.loads(path.read_text(encoding='utf8'))


def catalog():
    rows=load_bank()['items']
    if MID.exists():
        rows.extend(load_bank(MID)['items'])
    return rows


def mix_topics(rows):
    """输入为已打乱的题目。对连续练习分组穿插知识点，每道题只出现一次。"""
    pools={}
    for item in rows:
        pools.setdefault(item['topic'],[]).append(item)
    rng=random.SystemRandom()
    result=[]
    while pools:
        batch=[]
        topics=list(pools)
        rng.shuffle(topics)
        for topic in topics:
            pool=pools[topic]
            quota={'进张比较':4,'二步牌效':2}.get(topic,1)
            for _ in range(min(quota,len(pool))):
                batch.append(pool.pop())
            if not pool:
                del pools[topic]
        rng.shuffle(batch)
        result.extend(batch)
    return result


def _practice_mix(rows,attempted,wrong,summary):
    """每组十题。用平滑后的错题比例分配名额，题量不足时由其他题补位。"""
    if not wrong:
        return rows
    pools={topic:[] for topic in wrong}
    for i,row in enumerate(rows):
        pool=pools.get(row['topic'])
        if pool is not None and len(pool)<10:
            pool.append(i)
    weights={t:wrong[t]/(attempted[t]+4) for t in wrong}
    used=Counter()
    first=[]
    for _ in range(10):
        available=[t for t,pool in pools.items() if used[t]<len(pool)]
        if not available:
            break
        # 每多分到一题就按下一个奇数降权，避免一个大类占满首组。
        best=max(available,key=lambda t:weights[t]/(2*used[t]+1))
        first.append(pools[best][used[best]])
        used[best]+=1
    if summary is not None:
        summary.update({k:(wrong[k],attempted[k],n) for k,n in used.most_common()})
    picked=set(first)
    return [rows[i] for i in first]+[r for i,r in enumerate(rows) if i not in picked]


def recommendation_note(summary):
    if not summary:
        return '当前筛选范围内没有可匹配的弱项，随机抽取未做过的题。'
    details=['%s %d 题（已做 %d 题，待练 %d 题）'%(k,n,total,wrong)
             for k,(wrong,total,n) in list(summary.items())[:2]]
    return '按各类待练比例分配新题，样本少时降低权重。\n'+'\n'.join(details)


def select(rows,book,level='全部',topic='全部',mode='全部',*,summary=None):
    # 以局面为键，只取最近一次成绩。对弱项优先给未做过的同类题。
    history={}
    attempted,weak=Counter(),Counter()
    if summary is not None:
        summary.clear()
    if mode in ('未做题','针对弱项'):
        history=dict(book.db.execute('SELECT position,passed FROM attempts WHERE id IN '
                                     '(SELECT max(id) FROM attempts GROUP BY position)'))
    # 手牌只作初筛。相同手牌的听标、余牌、牌河可能不同，仍需核对完整局面。
    hands={json.loads(k)['hand'] for k in history}
    result=[]
    for item in rows:
        if level!='全部' and item['level']!=level or topic!='全部' and item['topic']!=topic:
            continue
        if mode=='精选基础' and not item['core'] or mode=='复演中盘' and 'state' not in item:
            continue
        if mode=='策略分歧' and not item['disagree']:
            continue
        if item['hand'] in hands:
            key=json.dumps(position(item),sort_keys=True,separators=(',',':'))
            if key in history:
                attempted[item['topic']]+=1
                if not history[key]:
                    weak[item['topic']]+=1
                continue
        result.append(item)
    random.SystemRandom().shuffle(result)
    if mode=='针对弱项':
        return _practice_mix(result,attempted,weak,summary)
    return result


def explanation(lesson,item):
    first=lesson.best
    t=lesson.risk_alternative if lesson.risk_alternative is not None else item['alternative']
    a,b=lesson.routes[first],lesson.routes[t]
    if lesson.risk_alternative is not None:
        why=lesson._defense_reason()
    elif a['distance']!=b['distance']:
        why='打%s后 %d 向听，打%s后 %d 向听。'%(name(first),a['distance'],name(t),b['distance'])
        why+=lesson.reserve_reason(t)
    elif a['ron']:
        why='可报听%s，接炮点数和未见张数都影响排序。'%tiles(a['ron'])
    elif b['reserve']>a['reserve']:
        why=lesson.reserve_reason(t)
    elif a['distance']==1 and a['speed']>b['speed']:
        why='两路均一向听，二步牌效估分 %.1f 对 %.1f。'%(a['speed'],b['speed'])
    elif a['penalty']<b['penalty']:
        why='同向听，参考路线的估计点炮风险更低。'
    else:
        extra,_,_=lesson.paired(first,t)
        why='同为 %d 向听。'%a['distance']
        if extra:
            why+='只有参考路线能进'+tiles(list(extra)[:3])+('等牌。' if len(extra)>3 else '。')
        else:
            why+='参考路线兼顾后续牌效。'
    source='复演当时' if 'state' in item else '训练策略'
    return ('参考打%s，进张上限 %d 张，打%s为 %d 张。%s  %s选%s。'%(
        name(first),a['count'],name(t),b['count'],why,source,name(item['trained'])))
