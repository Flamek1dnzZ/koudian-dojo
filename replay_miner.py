"""按原有参数逐局重放训练，独立断点。只向题库发布已匹配检查点的区间。"""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from core import code
from training import ROOT,STOP,fresh,restore,run_batch

DB=ROOT/'replayed_positions.sqlite3'


class Candidate:
    def __init__(self):
        self.row=None
        self.priority=()

    def __call__(self,h,g,rivers,locked,seat,wall,pick):
        if not 5<=wall<=68 or len(h)<5 or len(set(h))<4:
            return
        # 只看此刻的报听情况、副露和牌形，不按输赢挑题。
        danger=sum(locked)
        priority=(min(2,danger),int(bool(g[seat])),int(any(h.count(t)==3 for t in h)),
                  -abs(36-wall))
        if priority<=self.priority:
            return
        others=[(seat+offset)%4 for offset in (3,2,1)]
        state=dict(hand=code(sorted(h)),groups=code(g[seat]),public=code(rivers[seat]),
                   rivers=[code(rivers[j]) for j in others],exposed=[code(g[j]) for j in others],
                   opened=[len(set(g[j])) for j in others],ready=[locked[j] for j in others],wall=wall)
        self.priority=priority
        self.row=(json.dumps(state,separators=(',',':')),pick)


def replay(path,mid,target,limit):
    with closing(sqlite3.connect(path,timeout=1)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS progress(id INTEGER PRIMARY KEY,state TEXT,verified INTEGER,target TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS spots(n INTEGER PRIMARY KEY,position TEXT,pick INTEGER)')
        todo=limit
        while True:
            with db:
                db.execute('BEGIN IMMEDIATE')
                last=db.execute('SELECT state,verified,target FROM progress WHERE id=1').fetchone()
                state,verified=(json.loads(last[0]),last[1]) if last else (fresh(),0)
                if last:
                    target=json.loads(last[2])
                n=state['games']
                if todo<=0 or n==target['games'] or STOP.exists():
                    return n,verified
                checkpoint=mid if n<mid['games']<target['games'] else target
                size=min(64,todo,checkpoint['games']-n)
                for _ in range(size):
                    if STOP.exists():
                        db.rollback()
                        return n,verified
                    sample=Candidate()
                    run_batch(state,1,observe=sample)
                    if sample.row:
                        db.execute('INSERT INTO spots VALUES (?,?,?)',(state['games'],*sample.row))
                if state['games']==checkpoint['games']:
                    if state!=checkpoint:
                        raise ValueError('复演与训练检查点不符，未发布该区间')
                    verified=state['games']
                db.execute('INSERT OR REPLACE INTO progress VALUES(1,?,?,?)',
                           (json.dumps(state),verified,json.dumps(target)))
                todo-=size


def indexed_rows(path=DB,*,after=0,limit=-1):
    with closing(sqlite3.connect(path)) as db:
        query="""SELECT n,position,pick FROM spots
                 WHERE n>? AND n<=(SELECT verified FROM progress WHERE id=1) ORDER BY n LIMIT ?"""
        for n,state,pick in db.execute(query,(after,limit)):
            yield n,json.loads(state),pick


def verified_rows(path=DB):
    for _,s,pick in indexed_rows(path):
        yield s,pick


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--games',type=int,default=2176)
    parser.add_argument('--minutes',type=float,default=12)
    args=parser.parse_args()
    mid=restore(ROOT/'policy-before-recovery-2176.json')
    target=restore()
    end=time.monotonic()+60*args.minutes
    left=args.games
    while left>0 and time.monotonic()<end and not STOP.exists():
        batch=min(left,256)
        n,verified=replay(DB,mid,target,batch)
        print('复演',n,'已核验',verified,flush=True)
        left-=batch
        if n==verified and n!=mid['games']:
            break
