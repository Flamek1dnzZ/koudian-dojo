"""本地四人自我对弈。REINFORCE 更新弃牌策略，其他动作使用固定规则。"""
import argparse
import json
import math
import os
import random
import time
from collections import Counter
from pathlib import Path
from core import dist, point, waits, known_rates

ROOT=Path(__file__).resolve().parent
MODEL=ROOT/'policy.json'
STATUS=ROOT/'training_status.json'
STOP=ROOT/'pause.flag'
BASE=[-3.6,-1.4,-.8,-.4,.45,.6,-1.6]

def features(hand,t,rows,ready):
    left=hand.copy()
    left.remove(t)
    near=lambda n: sum(1 for k in left if k<27 and t<27 and k//9==t//9 and abs(k-t)==n)
    visible=sum(r.count(t) for r in rows)
    threat=sum((1 if flag else .25 if flag is None else 0)*
               (1.2 if not any(j//9==t//9 for j in r) else .8)
               for r,flag in zip(rows,ready)) if point(t)>=6 else 0
    return [dist(left),min(2,left.count(t)),near(1),near(2),visible/3,
            int(t>=27 or point(t) in (1,9)),threat*(1-visible/4)]

def dot(w,x):
    return sum(a*b for a,b in zip(w,x))

def choose(hand,rows,ready,w,rng,learn):
    options=sorted(set(hand))
    xs=[features(hand,t,rows,ready) for t in options]
    scores=[dot(w,x) for x in xs]
    best=max(scores)
    if not learn:
        return options[scores.index(best)],None
    p=[math.exp(v-best) for v in scores]
    idx=rng.choices(range(len(xs)),p)[0]
    gradient=[v-dot(p,col)/sum(p) for v,col in zip(xs[idx],zip(*xs))]
    return options[idx],gradient

def game(seed,weights,learn=False,seat=None):
    return next(practice(seed,weights,learn,seat,human=False))

def practice(seed,weights=BASE,learn=False,seat=None,*,human=True,observe=None):
    """对弈和训练使用同一组规则。练习模式只在本家可弃牌时交还控制权。"""
    from core import code
    deck=list(range(34))*4
    random.Random(('eval:' if seed < 0 else 'train:')+str(seed)).shuffle(deck)
    rng=random.Random(seed+7103)
    hands=[[deck.pop() for _ in range(13)] for _ in range(4)]
    groups=[[] for _ in hands]
    rivers=[[] for _ in hands]
    locked=[False]*4
    scores=[0]*4
    trace=[]
    turn=seed%4
    draw=True
    winner=loser=None

    def pay(i,payers,value):
        for j in payers:
            scores[j]-=value
            scores[i]+=value

    def win(i,t,source=None):
        nonlocal winner,loser
        winner,loser=i,source
        total=hands[i]+([t] if source is not None else [])
        rate=max([v for _,v in known_rates(total,groups[i])] or [1])
        unit=point(t)*rate
        if source is None or locked[source]:
            pay(i,[j for j in range(4) if j!=i],unit*(2 if source is None else 1))
        else:
            pay(i,[source],unit*3)

    while deck or not draw:
        h=hands[turn]
        assert len(h)+3*len(set(groups[turn]))==(13 if draw else 14)
        if draw:
            t=deck.pop()
            h.append(t)
            if locked[turn] and point(t)>=3 and dist(h)==-1:
                win(turn,t)
                break
        others=[(turn+k)%4 for k in (1,2,3)]
        if locked[turn]:
            discard=h.pop()
        else:
            quad=next((i for i,n in Counter(h).items() if n==4),None)
            if quad is not None and deck:
                h[:]=[i for i in h if i!=quad]
                groups[turn].extend([quad]*4)
                pay(turn,others,2*point(quad))
                draw=True
                continue
            w=weights if seat is None or seat==turn else BASE
            if human and turn==0:
                seats=(3,2,1)
                display=sorted(h[:-1])+h[-1:] if draw else sorted(h)
                discard=yield dict(scene='牌桌',hand=code(display),groups=code(groups[0]),
                                   public=code(rivers[0]),rivers=[code(rivers[j]) for j in seats],
                                   exposed=[code(groups[j]) for j in seats],
                                   opened=[len(set(groups[j])) for j in seats],
                                   ready=[locked[j] for j in seats],wall=len(deck))
                if discard not in h:
                    raise ValueError('请选择手中的牌')
                grad=None
            else:
                discard,grad=choose(h,[rivers[j] for j in others],[locked[j] for j in others],w,rng,learn)
                if observe is not None:
                    # 只给复演器当前决策者的暗手和桌面信息，拷贝后不可影响训练。
                    observe(tuple(h),tuple(map(tuple,groups)),tuple(map(tuple,rivers)),
                            tuple(locked),turn,len(deck),discard)
            if learn:
                trace.append((turn,grad))
            h.remove(discard)
            claims=waits(h,groups[turn])[1] if dist(h)==0 else []
            if human and claims:
                # 对练与答题共用可见余量口径。弃出的这一张也已知，不能当作未来听口。
                # 保留后台训练与历史基线的原始报听条件，避免改变已有对照牌序。
                seen=Counter(h+[discard]+sum(groups,[])+sum(rivers,[]))
                claims=[t for t in claims if seen[t]<4]
            if claims:
                locked[turn]=True
                # 报听扣牌不进公开牌河，不供碰胡
                turn=others[0]
                draw=True
                continue
        if point(discard)>=6:
            for j in others:
                if locked[j] and dist(hands[j]+[discard])==-1:
                    win(j,discard,turn)
                    break
        if winner is not None:
            break
        draw=True
        for j in others:
            if locked[j] or not deck or hands[j].count(discard)<2:
                continue
            rest=hands[j].copy()
            rest.remove(discard)
            rest.remove(discard)
            if dist(rest)<dist(hands[j]):
                hands[j]=rest
                groups[j].extend([discard]*3)
                turn=j
                draw=False
                break
        else:
            rivers[turn].append(discard)
            turn=others[0]
    assert sum(scores)==0
    yield scores,trace,winner,loser

def fresh():
    return dict(version=1,games=0,weights=BASE.copy(),wins=0,draws=0,updates=0)

def restore(path=MODEL):
    if not path.exists():
        return fresh()
    s=json.loads(path.read_text(encoding='utf8'))
    if s['version']!=1 or len(s['weights'])!=len(BASE) or not all(map(math.isfinite,s['weights'])):
        raise ValueError('策略文件无效')
    return s

def save(path,state):
    temp=path.with_suffix('.tmp')
    data=json.dumps(state,ensure_ascii=False,allow_nan=False,indent=2)
    # Windows 读者若未共享删除权，持有句柄时原子替换会报 WinError 5。
    for attempt in range(7):
        try:
            temp.write_text(data,encoding='utf8')
            os.replace(temp,path)
            return
        except PermissionError:
            if attempt==6:
                raise
            time.sleep(.02*2**attempt)

def publish_status(snapshot,path=STATUS):
    try:
        save(path,snapshot)
        return True
    except OSError as error:
        # 进度显示可延后到下个批次，权重保存仍必须成功。
        print('训练状态写入失败，将在下批次重试',error,flush=True)
        return False

def run_batch(state,n,*,observe=None):
    w=state['weights']
    for _ in range(n):
        if observe is None:
            result,trace,winner,_=game(state['games'],w,True)
        else:
            result,trace,winner,_=next(practice(state['games'],w,True,human=False,observe=observe))
        state['games']+=1
        state['wins']+=int(winner is not None)
        state['draws']+=int(winner is None)
        step=.018/math.sqrt(1+state['games']/1000)
        # 终局净分为回报，按各座位自己的行动逆序折扣
        reward=[max(-2,min(2,r/30)) for r in result]
        delta=[0.]*len(w)
        for player,grad in reversed(trace):
            for k,v in enumerate(grad):
                delta[k]+=reward[player]*v
            reward[player]*=.97
        for k,x in enumerate(delta):
            w[k]=max(BASE[k]-1.5,min(BASE[k]+1.5,w[k]+step*x/4))
        state['updates']+=int(any(delta))
    return state

def evaluate(w,n=12):
    net=baseline=wins=losses=0
    base_wins=base_deal_ins=0
    for i in range(n):
        seat=i%4
        seed=-100001-i//4
        # 同一牌序的四次轮座使用完全相同的基线对局。
        if seat==0:
            b,_,base_winner,base_loser=game(seed,BASE,False)
        a,_,winner,loser=game(seed,w,False,seat)
        net+=a[seat]
        baseline+=b[seat]
        wins+=int(winner==seat)
        losses+=int(loser==seat)
        base_wins+=int(base_winner==seat)
        base_deal_ins+=int(base_loser==seat)
    return dict(rounds=n,net=net,base=baseline,delta=net-baseline,wins=wins,deal_ins=losses,
                base_wins=base_wins,base_deal_ins=base_deal_ins)

def main():
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument('--loop',action='store_true')
    parser.add_argument('--stop',action='store_true')
    parser.add_argument('--recover',action='store_true',help='仅在确认异常退出且无暂停标记时从检查点恢复')
    parser.add_argument('--games',type=int,default=8)
    args=parser.parse_args()
    if args.stop:
        STOP.touch()
        return
    with (ROOT/'training.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            print('已有训练在运行')
            return
        if args.recover:
            if STOP.exists() or not STATUS.is_file() or not MODEL.is_file():
                print('跳过恢复：已暂停或缺少状态与检查点')
                return
            prior=json.loads(STATUS.read_text(encoding='utf8'))
            if prior.get('mode')!='检查失败':
                print('跳过恢复：未确认异常退出')
                return
        else:
            STOP.unlink(missing_ok=True)
        state=restore(MODEL)
        if args.recover and (not state['games'] or state['games']!=prior.get('games') or STOP.exists()):
            print('跳过恢复：检查点局数不符或已暂停')
            return
        report={}
        def status(mode):
            publish_status(dict(pid=os.getpid(),mode=mode,games=state['games'],updated=time.time(),evaluation=report),STATUS)
        status('运行中')
        try:
            while not STOP.exists():
                run_batch(state,args.games)
                save(MODEL,state)
                if not args.loop or not report or state['games']-report['at']>=100:
                    report=dict(at=state['games'],**evaluate(state['weights']))
                    print(report,flush=True)
                status('运行中')
                if not args.loop:
                    break
                time.sleep(2)
        except KeyboardInterrupt:
            pass
        except Exception as error:
            report['error']=str(error)
            status('检查失败')
            raise
        status('已停止')

if __name__=='__main__':
    main()
