"""分块扫描所有训练起手，精算候选并原子发布，原始训练文件只读。"""
import argparse
import json
import os
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from curriculum import BANK,MID,assess,deal,signature,LEVELS,load_bank
from core import parse
from training import restore


def shortlist(n):
    selected=[]
    seen=set()
    for index in range(n):
        h=deal(index)
        c=Counter(h)
        if max(c.values())>3 or sum(t>=27 and v==1 for t,v in c.items())>1:
            continue
        # 多个无搭孤张使首选容易大面积同分。先做结构初筛，再精算完整参考分。
        loose=sum(v==1 and (t>=27 or not any(k in c for k in range(max(t//9*9,t-2),min(t//9*9+9,t+3)) if k!=t))
                  for t,v in c.items())
        if loose>2:
            continue
        key=signature(h)
        if key in seen:
            continue
        seen.add(key)
        selected.append(index)
    # 均匀交错早晚期训练编号，避免只取开头一段。
    import random
    random.Random(3773).shuffle(selected)
    return selected


def block(args):
    ids,w=args
    items=[]
    for i in ids:
        row=assess(deal(i),w)
        if row:
            items.append(row)
    return items


def publish(items,state,scanned,total,path):
    pool=[r for r in items if r['unique'] and r['level'] in LEVELS[:2]]
    pool.sort(key=lambda r:(r['level'], -r['gap']))
    featured={r['hand'] for r in pool[:1000]}
    data=dict(version=1,games=state['games'],checked=scanned,candidates=total,
              featured=len(featured),items=[dict(r,core=r['hand'] in featured) for r in items])
    tmp=path.with_suffix('.part')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    os.replace(tmp,path)


def build(target,workers,path=BANK):
    start=time.time()
    s=restore()
    if s['games']<1:
        raise ValueError('训练存档为空')
    ids=shortlist(s['games'])
    print('初筛',s['games'],len(ids),round(time.time()-start,1),flush=True)
    items=[]
    chunk=32
    scanned=0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for offset in range(0,len(ids),chunk*workers):
            group=ids[offset:offset+chunk*workers]
            jobs=[(group[k:k+chunk],s['weights']) for k in range(0,len(group),chunk)]
            for batch in ex.map(block,jobs):
                items.extend(batch)
            scanned+=len(group)
            if offset==0 or scanned//(chunk*workers)%5==0:
                print('精算',scanned,len(items),Counter(r['level'] for r in items),round(time.time()-start,1),flush=True)
            if len(items)>=target and sum(r['unique'] and r['level'] in LEVELS[:2] for r in items)>=1000:
                break
    publish(items,s,scanned,len(ids),path)
    print('完成',scanned,len(items),Counter(r['level'] for r in items),round(time.time()-start,1))


def mid_case(pair):
    state,pick=pair
    return assess(parse(state['hand']),None,state=state,played=pick)


def build_mid(workers,limit):
    from replay_miner import indexed_rows
    seen={signature(parse(r['hand'])) for r in load_bank()['items']}
    prior=load_bank(MID) if MID.exists() else {}
    through=prior.get('through',0)
    rows=[]
    if through:
        for item in prior['items']:
            key=signature(parse(item['hand']))
            if key not in seen:
                rows.append(item)
                seen.add(key)
    cases=[]
    last=through
    for n,s,pick in indexed_rows(after=through,limit=limit):
        last=n
        key=signature(parse(s['hand']))
        if key not in seen:
            seen.add(key)
            cases.append((s,pick))
    if last==through:
        print('没有新核验的中盘记录')
        return
    if cases:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            rows.extend(dict(item,core=False) for item in ex.map(mid_case,cases,chunksize=16) if item)
    if not rows:
        raise ValueError('没有符合筛选标准的中盘题')
    tmp=MID.with_suffix('.part')
    checked=len(cases)+(prior.get('checked',0) if through else 0)
    tmp.write_text(json.dumps(dict(version=1,checked=checked,through=last,items=rows),
                              ensure_ascii=False,separators=(',',':')),encoding='utf8')
    os.replace(tmp,MID)
    print('复演中盘',len(cases),len(rows),Counter(i['topic'] for i in rows))


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--workers',type=int,default=6)
    arg.add_argument('--target',type=int,default=0,help='起手筛题目标，0 表示精算全部候选')
    arg.add_argument('--mid',action='store_true')
    arg.add_argument('--limit',type=int,default=6000,help='本轮最多检查的复演记录数')
    args=arg.parse_args()
    if args.mid:
        build_mid(args.workers,args.limit)
    else:
        build(args.target or float('inf'),args.workers)
