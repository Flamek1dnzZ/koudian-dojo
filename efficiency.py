"""Python adaptation of EndlessCheng/mahjong-helper, util/shanten_search.go
and util/shanten_improve.go (MIT, see third_party/mahjong-helper/LICENSE).
Limit the second expansion to one-away hands and check local point limits.
"""
from functools import lru_cache
from core import dist,complete,YAOS
from koudian import live_waits

@lru_cache(16000)
def structural(hand,d):
    if d==0:
        return tuple(i for i in range(34) if hand.count(i)<4 and complete(hand+(i,)))
    # 没有同花色邻牌的孤张无法降低向听，十三幺单独保留。
    candidates=set(hand)
    if len(hand)==13:
        candidates.update(YAOS)
    for i in hand:
        if i<27:
            candidates.update(j for j in range(i-2,i+3) if j//9==i//9)
    return tuple(i for i in sorted(candidates) if hand.count(i)<4 and dist(hand+(i,))<d)

def speed_score(first,second,total):
    if not first or not second or not total:
        return 0.
    p,q=first/total,second/total
    # 同上游 speedScore 的十项几何和差商，递推避免两个进张率相等时除零。
    term=score=0.
    for k in range(10):
        term=(1-p)*term+(1-q)**k
        score+=term
    return 100*p*q*score

def advances(hand,d,seen):
    hand=tuple(sorted(hand))
    stock=[4-seen[i] for i in range(34)]
    first={i for i in structural(hand,d) if stock[i]}
    if d!=1:
        return first,0.
    ways={}
    for draw in first:
        after=tuple(sorted(hand+(draw,)))
        stock[draw]-=1
        best=0
        for j,t in enumerate(after):
            if j and after[j-1]==t:
                continue
            left=after[:j]+after[j+1:]
            if dist(left)!=0:
                continue
            own,claim=live_waits(structural(left,0),stock)
            if claim:
                best=max(best,sum(stock[w] for w in own))
        stock[draw]+=1
        if best:
            ways[draw]=best
    weight=sum(stock[i] for i in ways)
    avg=sum(stock[i]*c for i,c in ways.items())/weight if weight else 0
    return set(ways),speed_score(weight,avg,sum(stock))
