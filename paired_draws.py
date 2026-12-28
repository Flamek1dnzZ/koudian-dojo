"""何切答后短程推演。两个分支共享假设摸牌，只读取作答时的已知信息。"""
import random
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from core import parse, shape_quality, shape_route


@dataclass(frozen=True)
class Branch:
    hand: tuple
    route: dict
    discard: Optional[int]
    won: bool=False

    @property
    def locked(self):
        return bool(self.route['ron']) and not self.won


class PairedDraws:
    def __init__(self,lesson,a,b):
        if a==b or any(type(t)!=int or t not in lesson.routes for t in (a,b)):
            raise ValueError('请对比手中两种不同的舍牌')
        self.discards=(a,b)
        s=lesson.state
        wall=s.get('wall')
        self.limit=3 if wall is None else min(3,max(0,wall//4))
        self.groups=parse(s.get('groups',''))
        public=s.get('public','')+''.join(s.get('rivers',[]))+''.join(s.get('exposed',[]))
        self.visible=Counter(lesson.hand+self.groups+parse(public))
        initial=[]
        for t in self.discards:
            hand=lesson.hand.copy()
            hand.remove(t)
            initial.append(Branch(tuple(sorted(hand)),shape_route(hand,self.groups,self.visible),t))
        self._history=[(None,tuple(initial))]

    @property
    def branches(self):
        return self._history[-1][1]

    @property
    def draws(self):
        return tuple(t for t,_ in self._history[1:])

    @property
    def stock(self):
        used=Counter(self.draws)
        return tuple(4-self.visible[t]-used[t] for t in range(34))

    @property
    def done(self):
        return len(self.draws)>=self.limit or all(b.won for b in self.branches) or not any(self.stock)

    def _advance(self,branch,tile,seen):
        if branch.won:
            return branch
        if branch.locked:
            # 只有此前报听，才允许本次自摸。未命中时摸切且不换原听形。
            if tile in branch.route['effective']:
                return Branch(branch.hand+(tile,),branch.route,None,True)
            return Branch(branch.hand,branch.route,tile)
        hand=list(branch.hand)+[tile]
        candidates=[]
        for discard in sorted(set(hand)):
            left=hand.copy()
            left.remove(discard)
            route=shape_route(left,self.groups,seen)
            candidates.append(Branch(tuple(sorted(left)),route,discard))
        # 不使用下一张或对手的私有信息。牌效相同时优先摸切。
        return max(candidates,key=lambda b:(shape_quality(b.route),b.discard==tile))

    def draw(self,tile):
        if self.done or type(tile)!=int or tile not in range(34) or not self.stock[tile]:
            raise ValueError('当前不能再摸这张牌')
        # 弃牌只是从暗手移到牌河，仍属于已知牌。两路同摸只扣一次。
        seen=self.visible+Counter(self.draws+(tile,))
        pair=tuple(self._advance(branch,tile,seen) for branch in self.branches)
        self._history.append((tile,pair))

    def random_draw(self,rng=None):
        if self.done:
            raise ValueError('已结束本次推演')
        rng=rng or random.SystemRandom()
        self.draw(rng.choices(range(34),weights=self.stock)[0])

    def undo(self):
        if self.draws:
            self._history.pop()

    def reset(self):
        del self._history[1:]
