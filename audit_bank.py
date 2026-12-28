"""不写入答题记录。全量检查题面与重复项，分层复算参考答案及有效进张。"""
import random
from collections import Counter,defaultdict
from core import parse,waits
from curriculum import LEVELS,signature,position,catalog,explanation
from dojo import Lesson,FIELDS


def audit(rows,per_group=3):
    groups=defaultdict(list)
    seen=set()
    for row in rows:
        state=position(row)
        assert set(state)<=set(FIELDS)
        hand=parse(state['hand'])
        key=signature(hand)
        assert key not in seen
        seen.add(key)
        assert row['level'] in LEVELS
        assert all(row[k] in hand for k in ('best','alternative','trained'))
        assert row['best']!=row['alternative']
        assert not row['core'] or (row['unique'] and row['level'] in LEVELS[:2])
        groups[row['level'],row['topic'],'state' in row,row['core']].append(row)
    rng=random.Random(1117)
    checked=0
    for pool in groups.values():
        for item in rng.sample(pool,min(per_group,len(pool))):
            q=Lesson(position(item))
            assert q.best==item['best'] and not q.correct(item['alternative'])
            assert q.correct(item['trained'])!=item['disagree']
            assert '进张' in explanation(q,item)
            s=q.state
            g=parse(s.get('groups',''))
            visible=s.get('public','')+''.join(s.get('rivers',[]))+''.join(s.get('exposed',[]))
            stock=Counter(q.hand+g+parse(visible))
            for t,r in q.routes.items():
                assert r['count']==sum(r['effective'].values())
                assert all(0<n==4-stock[i] for i,n in r['effective'].items())
                if not r['distance']:
                    left=q.hand.copy()
                    left.remove(t)
                    draw,claim=waits(left,g)
                    live=[j for j in claim if stock[j]<4]
                    assert live==r['ron']
                    assert r['effective']==({j:4-stock[j] for j in draw if stock[j]<4} if live else {})
            checked+=1
    return len(seen),checked


if __name__=='__main__':
    rows=catalog()
    print('题面总数与分层复核数',audit(rows))
    print('精选',sum(r['core'] for r in rows),'中盘',sum('state' in r for r in rows))
    print('难度',Counter(r['level'] for r in rows))
    print('类型',Counter(r['topic'] for r in rows))
