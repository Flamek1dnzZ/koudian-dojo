"""两个练习窗口共用的扣点入门课与专项选题。"""
from dataclasses import dataclass
import json

from curriculum import LEVELS,explanation,position,select
from dojo import question


@dataclass(frozen=True)
class Chapter:
    title:str
    track:str
    heading:str
    groups:tuple
    caption:str
    lines:tuple
    quiz:str
    options:tuple
    correct:int
    explain:str

    def feedback(self,index):
        return ('答对了。' if index==self.correct else '再想想。')+self.explain


CHAPTERS=(
    Chapter('认识牌型','牌效','先认出四组牌和一对将',
            ('123m','456p','789s','555z','88m'),'顺子　·　顺子　·　顺子　·　刻子　·　将牌',
            ('万、筒、条各有 1 到 9，另有东南西北中发白。每种牌各 4 张。',
             '同花色连续三张叫顺子，三张相同叫刻子。常规胡牌要凑四组牌和一对将。',
             '未碰杠时，手里 13 张，摸到第 14 张后选一张打出。向听数越小越接近听牌，能推进牌形的牌叫进张。'),
            '图里哪一组是将牌？',('一二三万','两张八万','三张红中'),1,
            '八万有两张，正好作将。三张红中已经是一组刻子。'),
    Chapter('扣点报听','听口','能凑成牌型，还要看胡哪一张',
            ('234m','234p','789s','77m','45s'),'四五条等三条或六条，假设两种牌都还有未见张',
            ('看胡的那张牌。数牌按牌面计点，字牌 10 点。自摸至少 3 点，胡别人打出的牌叫接炮，至少 6 点。',
             '只差一张能胡叫听牌。练习要求至少有一种还没见完的接炮口才算能报听。只等二条和五条时不能报听。',
             '报听后练习按锁手处理，不能随意换牌。能自摸的牌和能接炮的牌可能不同。'),
            '这副牌报听后，别人打出哪张条子可以接炮？',('只有三条','三条和六条','只有六条'),2,
            '三条只有 3 点，能自摸。六条达到 6 点，既能自摸也能接炮。'),
    Chapter('碰与杠','留杠','先看第四张，再决定留不留',
            ('555m','5m'),'左侧是手中的暗刻，右侧是假设出现的第四张五万',
            ('手里有一对，别人打出同牌时可以考虑碰。碰后要舍一张，过牌则保留原来的手牌。',
             '自己凑齐四张可考虑暗杠。碰后再摸到第四张可考虑补杠。手握三张接别人打的第四张是明杠。',
             '杠算一组，杠后要补牌。是否开杠还要看听口、余牌和牌桌允许的操作。'),
            '如果第四张五万已经躺在弃牌区，还能靠自己摸五万开杠吗？',('不能','一定能','看剩余牌数'),0,
            '同牌总共只有四张。手里三张、弃牌区一张，已没有第五张可摸。'),
    Chapter('攻防判断','攻防','有人报听时，先判断能否点炮',
            ('4p','6m','1z'),'依次是四筒、六万和东风，假设对手已报听',
            ('别人用你打出的牌胡牌，叫点炮。已听标记说明对手已经报听，具体等什么仍要推测。',
             '先排查达到 6 点的牌，再看三家的弃牌和碰杠。出现过的牌依然可能点炮。',
             '进张上限包含对手可能拿着的牌。风险提示只是估计，别把它当成对手的真实手牌。'),
            '只看普通接炮的点数门槛，哪一张不足 6 点？',('东风','四筒','六万'),1,
            '四筒只有 4 点。六万和东风都够点，但是否能胡还取决于对方的听口。'),
    Chapter('特殊牌型','特殊牌型','七对、十三幺和倍数怎么认',
            ('19m','19p','19s','1234567z','9m'),'十三幺示例　各门一九、七种字牌，再重复其中一种',
            ('七小对由七对组成，四张相同可算两对。清一色只用一种数牌，一条龙要有同门的 123、456、789。',
             '规则页列出清一色和一条龙各 2 倍。豪华七对、清一色七对、清一色一条龙各 4 倍。',
             '十三幺和清一色豪华七对各 8 倍。练习不叠乘倍数，九莲宝灯单独奖励尚未确认。'),
            '图里的十三幺用哪一张牌作将？',('九万','一筒','白板'),0,
            '九万出现两次。十三幺也能用其余十二种幺九牌或字牌中的任一种作将。'),
)


@dataclass(frozen=True)
class Track:
    title:str
    topics:tuple
    prompt:str
    examples:tuple


TRACKS={
    '牌效':Track('牌效进阶',('进张比较','二步牌效','向听取舍'),
                '先找向听更低的选择。同向听时，比较未见进张和下一步能留下的听口。',
                ('东风是单张，打出后两门数牌都能继续延伸。',
                 '打白会只等二条、五条，两个听口都不够 6 点。先保留能调整的牌形。',
                 '拆五万后还有七万可接炮。已经能报听时，练习不额外奖励留刻等杠。')),
    '听口':Track('扣点听口',('扣点听口',),
                '先找能成牌的张，再分清哪些能自摸、哪些能接炮。留意是否已有四张可见。',
                ('打东后等三条和六条。六条可接炮，报听后三条也能自摸。',
                 '打东后只等二条和五条，没有够 6 点的接炮口。换一条能继续调整的路线。')),
    '攻防':Track('攻防取舍',('攻防取舍',),
                '先看谁已报听。比较少多少进张，能换来多少点炮风险的下降。',('',)*6),
    '留杠':Track('留杠判断',('保留暗刻',),
                '先找三张相同的牌。第四张是否可见？离牌局结束还有几次自己摸牌的机会？',
                ('余牌 68 张，第四张五万还未见，参考打法愿意少留一些进张来保留暗刻。',
                 '同一副牌只剩 4 张余牌，摸到第四张的机会变少，拆刻能多留进张。',
                 '余牌虽多，但第四张五万已打出，保留这组暗刻没有等杠收益。')),
    '特殊牌型':Track('多对与特型',('多对取舍',),
                '先数对子和不同的幺九牌，再比较特殊牌型与普通顺刻路线的进张。',
                ('打掉五万就集齐十三种幺九和字牌。仍需按最后一张牌的点数判断能否胡。',
                 '已有六对。留七万能等七万作第七对，达到接炮门槛。',
                 '去掉北风，留下同门 1112345678999 的九莲宝灯牌形。另加奖励尚未确认。',
                 '打一万，等六条作将。筒子可以拆成 123、456、789，组成一条龙，规则页为 2 倍。',
                 '打东保留全万。七万或八万都能成清一色一条龙，规则页为 4 倍。',
                 '打东后，六条能成清一色，九条还能凑齐七对。两个接炮口分别对应 2 倍和 4 倍。',
                 '打一筒等九条。四张一万未开杠，按两对计算，九条成对后是豪华七对，规则页为 4 倍。',
                 '打一筒，等九条组成第七对。全部是条子且有四张一条，清一色豪华七对为 8 倍。')),
}

EXTRA_HANDS={
    '听口':('23477m234p45789s1z','23477m234p34789s1z'),
    '特殊牌型':('123456789p2226s1m','1234567896668m1z','3344556677889s1z',
                '111144667788m9s1p','1111446677889s1p'),
}

FOCUS={
    '牌效':(('比较向听','哪张牌能让你更快接近听牌？'),('再数进张','哪些牌能让手牌继续改善？')),
    '听口':(('先找听口','还差哪几张就能凑成牌型？'),('再查点数','还有未见的 6 点及以上接炮口吗？')),
    '攻防':(('看三家听标','谁已报听？哪张牌可能点炮？'),('比较代价','更稳妥的打法少了多少进张？')),
    '留杠':(('找第四张','同牌是否已经出现在桌面上？'),('看余牌','还有几次自己摸牌的机会？')),
    '特殊牌型':(('辨认牌形','能走七对、十三幺或清一色吗？'),('比较听口','普通牌形能留下更多听口吗？')),
}


@dataclass(frozen=True)
class Step:
    key:str
    example:int
    item:dict=None

    @property
    def state(self):
        if self.item:
            return position(self.item)
        extra=EXTRA_HANDS.get(self.key,())
        first=len(TRACKS[self.key].examples)-len(extra)
        if self.example>=first:
            return dict(hand=extra[self.example-first],ready=[False]*3)
        return question(self.key,self.example)

    @property
    def prompt(self):
        if not self.item and self.key=='攻防':
            return '两题一组，只有三家的听标变化。比较有人报听和无人报听时的选择。'
        if not self.item and self.key=='特殊牌型' and self.example>=6:
            return '本题假设暂不开杠。试把四张相同的牌当成两对，再比较不同弃牌留下的听口。'
        return TRACKS[self.key].prompt

    def feedback(self,lesson):
        if self.item:
            return explanation(lesson,self.item)
        return TRACKS[self.key].examples[self.example] or lesson.explain(lesson.best)


def course(key,rows,book=None):
    spec=TRACKS[key]
    steps=[Step(key,i) for i in range(len(spec.examples))]
    pool=[item for item in rows if item['topic'] in spec.topics]
    if book is not None:
        def attempted(step):
            k=json.dumps(step.state,sort_keys=True,separators=(',',':'))
            return book.db.execute('SELECT 1 FROM attempts WHERE position=? LIMIT 1',(k,)).fetchone()
        steps=[s for s in steps if not attempted(s)]
        pool=select(pool,book,mode='未做题')
    pool.sort(key=lambda item:LEVELS.index(item['level']))
    steps.extend(Step(key,-1,item) for item in pool)
    return steps
