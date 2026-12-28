"""在三家均符合其报听假设的条件下，联合抽样普通牌型与七对。
输出牌型样本命中次数，不作为校准的点炮概率。
"""
import random
from collections import Counter
from koudian import can_claim_win

MELDS=[(i,i+1,i+2) for i in range(27) if i%9<7]+[(i,)*3 for i in range(34)]
PAIR=[(i,i) for i in range(34)]
WIN=[i for i in range(34) if can_claim_win(i)]
# 每个片段及可接炮的完成牌
FRAGMENTS={}
for block in MELDS+PAIR:
    for t in set(block).intersection(WIN):
        rest=list(block)
        rest.remove(t)
        FRAGMENTS.setdefault(tuple(rest),set()).add(t)
TAILS=list(FRAGMENTS)

def sample_hand(rng,stock,row,opened):
    # 对早期舍出的花色略微降权，不把同花色弃牌当作绝对安全信号。
    freq=Counter(i//9 for i in row[:6])
    for _ in range(7):
        pool=stock.copy()
        hand=[]
        seven=not opened and rng.random()<.08
        tail=rng.choice(TAILS) if not seven else (rng.choice(WIN),)
        blocks=([PAIR]*6 if seven else [MELDS]*(4-opened-(len(tail)==2))+[PAIR]*(len(tail)==2))
        if opened==4 and len(tail)==2:
            continue
        for choices in [[tail]]+blocks:
            for _ in range(14):
                b=rng.choice(choices)
                if freq[b[0]//9] and rng.random()<min(.65,.15*freq[b[0]//9]):
                    continue
                if (b[0]==b[-1] and pool[b[0]]<len(b)) or any(pool[t]<=0 for t in b):
                    continue
                for t in b:
                    pool[t]-=1
                hand.extend(b)
                break
            else:
                break
        else:
            # 面子/对子与单一待补片段构造保证听牌，不必再枚举向听。
            if len(hand)==13-3*opened and any(hand.count(t)<4 for t in FRAGMENTS[tail]):
                return hand,pool
    return None

def simulate(seen,rows,ready,opened,n=48,targets=None):
    from core import complete
    rng=random.Random(2701)
    result=[[0]*3 for _ in range(34)]
    seats=[k for k,flag in enumerate(ready) if flag is not False]
    if not seats:
        return result,0
    stock=[4-seen[i] for i in range(34)]
    targets=[i for i in WIN if (seen[i] if targets is None else i in targets)]
    valid=0
    for _ in range(n):
        pool=stock.copy()
        rng.shuffle(seats)
        hands={}
        for k in seats:
            sample=sample_hand(rng,pool,rows[k],opened[k])
            if not sample:
                break
            hands[k],pool=sample
        else:
            valid+=1
            for k,h in hands.items():
                for t in targets:
                    if complete(h+[t]):
                        result[t][k]+=1
    return result,valid
