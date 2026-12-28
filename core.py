"""34种牌，m万 p筒 s条 z东南西北中发白。"""
import re
from collections import Counter
from functools import lru_cache
from koudian import point,can_draw_win,can_claim_win,live_waits

NAMES = [n+s for s in '万筒条' for n in '一二三四五六七八九'] + list('东南西北中发白')
YAOS = {0,8,9,17,18,26,*range(27,34)}

def name(i):
    return NAMES[i]

def parse(s):
    s = ''.join(s.lower().split())
    if not re.fullmatch(r'(?:[1-9]+[mps]|[1-7]+z)*',s):
        raise ValueError('牌码格式如 789m337p3z')
    h = [9*'mpsz'.index(t)+int(n)-1 for digits,t in re.findall(r'(\d+)([mpsz])',s) for n in digits]
    if any(k>4 for k in Counter(h).values()):
        raise ValueError('同牌超过四张，请检查手牌与明牌')
    return h

def code(h):
    return ''.join(str(i%9+1)+'mpsz'[i//9] for i in h)

@lru_cache(80000)
def parts(h):
    """所有可能的 (面子,搭子,对子)，对子也能当搭子。"""
    if not h:
        return {(0,0,0)}
    i = h[0]
    result = set(parts(h[1:]))
    options = [([i,i],(0,0,1)),([i,i,i],(1,0,0))]
    if i<27:
        if i%9<8:
            options.append(([i,i+1],(0,1,0)))
        if i%9<7:
            options += [([i,i+2],(0,1,0)),([i,i+1,i+2],(1,0,0))]
    for take,(a,b,c) in options:
        left = list(h)
        for j in take:
            if j not in left:
                break
            left.remove(j)
        else:
            for m,t,p in parts(tuple(left)):
                result.add((a+m,b+t,c+p))
    return result

@lru_cache(90000)
def distance(h):
    opened = (14-len(h))//3
    best = 8
    for m,t,p in parts(h):
        m += opened
        best = min(best,8-2*m-min(4-m,t+max(0,p-1))-int(p>0))
    if not opened:
        c = Counter(h)
        best = min(best,6-sum(v//2 for v in c.values()),
                   13-len(YAOS.intersection(c))-int(any(c[i]>1 for i in YAOS)))
    return best

def dist(h):
    return distance(tuple(sorted(h)))

@lru_cache(24000)
def suit_complete(block):
    """只检查完整面子和唯一将牌，不枚举所有不完整搭子。"""
    if not block:
        return True
    t=block[0]
    if len(block)%3==2 and block[1]==t and suit_complete(block[2:]):
        return True
    if len(block)>=3 and block[2]==t and suit_complete(block[3:]):
        return True
    if t<27 and t+1 in block and t+2 in block:
        rest=list(block[1:])
        rest.remove(t+1)
        rest.remove(t+2)
        return suit_complete(tuple(rest))
    return False

def complete(hand):
    """输入为已通过张数检查的暗手，长度是 3n+2。"""
    h=sorted(hand)
    if len(h)==14:
        if all(h[k]==h[k+1] for k in range(0,14,2)) or set(h)==YAOS:
            return True
    suits=[[],[],[],[]]
    for i in h:
        suits[i//9].append(i)
    if sum(len(s)%3 for s in suits)!=2:
        return False
    return all(len(s)%3!=1 and suit_complete(tuple(s)) for s in suits)

def waits(h, groups=()):
    c = Counter(list(h)+list(groups))
    return live_waits((i for i in range(34) if c[i]<4 and can_draw_win(i) and complete(h+[i])),
                      [4-c[i] for i in range(34)])

def patterns(h, groups=()):
    c = Counter(h)
    alltiles = h+list(groups)
    labels = []
    if not groups and YAOS <= set(h):
        labels.append('十三幺')
    if not groups and all(n%2==0 for n in c.values()):
        labels.append(['七小对','豪七','双豪七','三豪七'][list(c.values()).count(4)])
    suits = {i//9 for i in alltiles}
    if suits=={3}:
        labels.append('字一色')
    elif len(suits)==1:
        labels.append('清一色')
        if not groups and not (Counter(map(int,'1112345678999'))-Counter(map(point,h))):
            labels.append('九莲宝灯')
    elif len(suits)==2 and 3 in suits:
        labels.append('混一色')
    if sorted(c.values())==[2]+[3]*((len(h)-2)//3):
        labels.append('碰碰胡')
    for base in (0,9,18):
        if set(range(base,base+9)) <= set(h):
            left=h.copy()
            for i in range(base,base+9):
                left.remove(i)
            if dist(left)==-1:
                labels.append('一条龙')
    return labels or ['普通胡']

def known_rates(h,groups=()):
    """只报告规则页明确列出的倍率，不合并独立牌型。"""
    if not h or dist(h)!=-1:
        return []
    labels=set(patterns(h,groups))
    if '豪七' in labels:
        if '清一色' in labels:
            return [('清一色豪华七对',8)]
        return [('豪华七对',4)]
    if {'清一色','七小对'}<=labels:
        return [('清一色七对',4)]
    if {'清一色','一条龙'}<=labels:
        return [('清一色一条龙',4)]
    return [(k,v) for k,v in [('十三幺',8),('清一色',2),('一条龙',2)] if k in labels]

def win_info(h,g):
    rates=known_rates(h,g)
    extra='、'.join('%s ×%d'%r for r in rates)
    return '、'.join(patterns(h,g))+('\n规则页  '+extra if extra else '')

def tiles(h):
    return ' '.join(map(name,h)) or '无'

def risk(i, rivers, ready, visible):
    # 相对惩罚项，绝非概率。只有已经报听的对手可直接接炮。
    levels=[]
    for row,on in zip(rivers,ready):
        if not can_claim_win(i) or on is False or visible[i]==4 and i>=27:
            levels.append(0)
            continue
        suit = sum(j//9==i//9 for j in row)
        levels.append(max(1,min(3, 4-visible[i]+int(suit==0)-int(suit>=3))))
    return levels

def forecast(h,seen,rivers,ready,context):
    from strategy import simulate
    opened=context.get('opened',[0,0,0])
    if len(opened)!=3 or any(type(n)!=int or not 0<=n<=4 for n in opened):
        raise ValueError('请核对三家副露组数')
    return simulate(seen,rivers,ready,opened,n=96,targets=set(h))

def kong_value(tile,seen,wall):
    """三张相同、第四张未见。只估算自己摸到第四张的机会，作为有限的排序加分。"""
    if seen[tile]!=3 or wall==0:
        return 0.
    pool=max(1,136-sum(seen.values()))
    turns=10 if wall is None else max(0,wall//4)
    # 粗估暗杠每家两倍牌点。提前结束、对手出牌与可否开杠均不确定。
    return min(6.,6*point(tile)*turns/pool)

def kong_actions(h,g,offer):
    counts=Counter(h)
    if offer:
        return [('明杠',offer[0])] if counts[offer[0]]==3 else []
    if len(h)%3==2:
        return [('暗杠' if n==4 else '补杠',t) for t,n in counts.items() if n==4 or g.count(t)==3]
    return []

def shape_route(hand,groups,seen):
    d,outs,ron,blocked,_,_=route_tiles(hand,groups,seen)
    stock={i:4-seen[i] for i in sorted(outs)}
    return dict(distance=d,ron=ron,blocked=blocked,effective=stock,count=sum(stock.values()))

def shape_quality(route):
    # 结构已听但不能有效报听，不优于有活进张的一向听。
    return (-max(route['distance'],int(bool(route['blocked']))),route['count'])

def kong_comparison(h,g,offer,seen,actions):
    """补牌前与最佳不杠路线共用可见牌池，避免把杠牌重复扣除。"""
    if offer:
        before=shape_route(h,g,seen)
    else:
        options=[]
        for t in sorted(set(h)):
            left=h.copy()
            left.remove(t)
            options.append(dict(shape_route(left,g,seen),discard=t))
        before=max(options,key=shape_quality)
    routes=[]
    for kind,t in actions:
        left=[i for i in h if i!=t]
        groups=g+[t]*(4-g.count(t))
        after=shape_route(left,groups,seen)
        ok=not after['blocked'] and shape_quality(after)>=shape_quality(before)
        routes.append(dict(kind=kind,tile=t,available=ok,before=before,after=after))
    return max(routes,key=lambda r:(r['available'],shape_quality(r['after']),point(r['tile']),r['tile']))

def kong_plan(h,g,offer,seen,wall):
    """用杠前最佳舍牌和杠后补牌前的向听、有效张数判断是否损失牌效。"""
    if wall==0:
        return None
    actions=kong_actions(h,g,offer)
    if actions:
        plan=kong_comparison(h,g,offer,seen,actions)
        kind,t,ok=plan['kind'],plan['tile'],plan['available']
        label=kind+name(t)+(' · 补牌后重算' if ok else ' · 听口受限，暂缓' if plan['after']['blocked'] else ' · 牌效下降，暂缓')
        return dict(text=label,kind=kind,tile=t,available=ok)
    if not offer:
        values=[(kong_value(t,seen,wall),t) for t,n in Counter(h).items() if n==3]
        if values:
            value,t=max(values)
            if value:
                return dict(text='留'+name(t)+'等杠',kind='等杠',tile=t,available=False)

def route_tiles(left,g,seen):
    """统一过牌与舍牌后的进张口径，另返回原评分使用的结构张数。"""
    from efficiency import advances
    d=dist(left)
    if d:
        effective,speed=advances(left,d,seen)
        ron=[]
    else:
        draw,ron=waits(left,g)
        effective,speed={j for j in draw if seen[j]<4},0.
    live=[j for j in ron if seen[j]<4]
    raw=sum(4-seen[j] for j in effective)
    blocked=''
    if not d and not live:
        blocked='接炮听口均已见四张' if ron else '无六点及以上的可用接炮口'
        effective=set()
    return d,effective,live,blocked,speed,raw

def rank(h,g,seen,rivers,ready,context=None,panel=None,projection=None,review=None):
    context=context or {}
    hits_by_tile,samples=projection or forecast(h,seen,rivers,ready,context)
    weights=context.get('weights')
    if weights:
        from training import features,dot,BASE
    candidates=[]
    for i in sorted(set(h)):
        left=h.copy()
        left.remove(i)
        d,effective,live_ron,blocked,speed,raw=route_tiles(left,g,seen)
        count=0 if blocked else raw
        danger=risk(i,rivers,ready,seen)
        if samples>=16:
            for k,hits_k in enumerate(hits_by_tile[i]):
                if danger[k]:
                    danger[k]=min(3,1+int(hits_k*32>=samples)+int(hits_k*12>=samples))
        attack=0.35*raw+speed if d==1 else raw
        penalty=sum(v*(.5 if flag is None else 5) for v,flag in zip(danger,ready))
        score=-40*d+attack-penalty
        reserve=0.
        if weights:
            x=features(h,i,rivers,ready)
            score+=max(-3,min(3,dot(weights,x)-dot(BASE,x)))
        if d==0:
            # 保留既有结构评分。未满足报听条件的自摸形不能作为有效进张展示。
            score+=30 if live_ron else -35 if raw else -70
            score+=sum(point(j)*(4-seen[j]) for j in live_ron)/10
        elif h.count(i)==3:
            reserve=kong_value(i,seen,context.get('wall'))
            score-=reserve
        info=('可报听 · 接炮 '+tiles(live_ron)+'  自摸 '+tiles(sorted(effective))) if live_ron else (
            blocked or str(d)+' 向听')
        display=['未知' if flag is None and v else '—低中高'[v] for v,flag in zip(danger,ready)]
        detail='打出 '+name(i)+'    '+info+'\n    未见进张 '+str(count)+' 张   上/对/下 '+' / '.join(display)
        if samples>=16:
            detail+='   推演 '+ '/'.join(map(str,hits_by_tile[i]))+'（共%d）'%samples
        if weights:
            detail+='  实验'
        if d:
            detail+='\n    进张牌 '+tiles(sorted(effective))
            if d==1:
                detail+='  二步牌效 %.1f'%speed
        option=dict(tile=i,ron=live_ron,distance=d,count=count)
        if review is not None:
            review[i]=dict(option,score=score,danger=tuple(display),penalty=penalty,
                           samples=samples,hits=tuple(hits_by_tile[i]),
                           blocked=blocked,speed=speed,reserve=reserve,seen=seen[i],
                           effective={t:4-seen[t] for t in sorted(effective)})
        candidates.append((score,detail,option))
    candidates.sort(key=lambda item:(-item[0],item[2]['tile']))
    if panel is not None:
        panel['choices']=[v for _,_,v in candidates[:2]]
        panel['tie']=len(candidates)>1 and candidates[0][0]==candidates[1][0]
    return [(score,detail) for score,detail,_ in candidates]

def analyse(s,panel=None,*,review=None):
    unknown=s.get('unknown_melds',0)
    if type(unknown)!=int or unknown<0 or unknown>4:
        raise ValueError('请核对未识别的碰杠组数')
    result=analyse_hand(s,panel,unknown,review)
    return ('碰杠待核 · 仅按可见手牌分析\n' if unknown else '')+result

def analyse_hand(s,panel,unknown,review=None):
    h=parse(s.get('hand',''))
    g=parse(s.get('groups',''))
    rows=[parse(x) for x in s.get('rivers',['','',''])]
    ready=s.get('ready',[False]*3)
    if len(rows)!=3 or len(ready)!=3:
        raise ValueError('需要上家、对家、下家三组信息')
    offer=parse(s.get('offer',''))
    if len(offer)>1 or any(v not in (3,4) for v in Counter(g).values()):
        raise ValueError('请核对碰杠与来牌')
    seen=Counter(parse(code(h+g+sum(rows,[])+offer)+s.get('public','')+''.join(s.get('exposed',[]))))
    # 杠在牌数核验时与碰一样占一个面子，算剩余张数时仍计四张。
    size=len(h)+(len(set(g))+unknown)*3
    if not h or size not in (13,14) or (offer and size!=13):
        raise ValueError('手牌与碰杠数量不符')
    if unknown:
        ready=[False]*3
        s=dict(s,weights=None)
    projection=None
    if panel is not None:
        panel.clear()
        panel.update(threats=[[],[],[]],choices=[])
        if not s.get('hand_only') and not unknown:
            projection=forecast(h,seen,rows,ready,s)
            hits,n=projection
            if n>=32:
                for k in range(3):
                    # 仅提示手里能打出的牌。未确认听标时，明确标为假设。
                    ranked=sorted(set(h),key=lambda i:(-hits[i][k],i))
                    panel['threats'][k]=[i for i in ranked if hits[i][k]>=2][:3]
    if unknown and (s.get('hu') or s.get('locked') or offer):
        return '请核对碰杠和游戏按钮'
    if s.get('hu') and (not s.get('locked') or (size==13 and not offer)):
        return '检测到胡牌按钮 · 请核实来牌与报听状态'
    if s.get('locked'):
        if size==14:
            if can_draw_win(h[-1]) and dist(h)==-1:
                if s.get('hu') is False:
                    return '牌型已成 · 请核实胡牌按钮'
                return '自摸 · 建议胡  |  '+win_info(h,g)+'\n过牌会放弃本次和牌'
            h=h[:-1]
        draw,ron=waits(h,g)
        if panel is not None:
            panel['waits']=draw
        if s.get('hu') and (not offer or offer[0] not in ron):
            return '胡牌按钮与牌型冲突 · 请核实'
        if offer and offer[0] in ron:
            if s.get('hu') is False:
                return '请核实胡牌按钮'
            return '建议胡 · 接炮 '+tiles(offer)+'  |  '+win_info(h+offer,g)+'\n过牌将错过本次机会'
        return '已报听 · 锁手\n接炮 '+tiles(ron)+'    自摸 '+tiles(draw)+'\n未见上限  '+'  '.join(name(i)+str(4-seen[i])+'张' for i in draw)
    plan=None if unknown else kong_plan(h,g,offer,seen,s.get('wall'))
    def note(out):
        if plan:
            if panel is not None:
                panel['kong']=plan['text']
                panel['kong_tile']=plan['tile']
                if plan['available']:
                    panel['kong_action']=plan
            out.insert(0,plan['text'])
        return '\n'.join(out)
    if offer:
        i=offer[0]
        if h.count(i)<2:
            return '过 · 不可碰'
        remain=h.copy()
        remain.remove(i)
        remain.remove(i)
        opts=rank(remain,g+[i]*3,seen,rows,ready,s,panel,projection)
        out=['碰 '+name(i)+' 后的选择']+[v for _,v in opts[:2]]
        out.append('过 · 保留原手牌，当前 '+str(dist(h))+' 向听')
        return note(out)
    if size==13:
        draw,ron=waits(h,g)
        return note(['等待摸牌  ·  '+str(dist(h))+' 向听'+('\n可报听牌型  '+tiles(ron) if ron else '')])
    decisions=panel if panel is not None else {}
    options=rank(h,g,seen,rows,ready,s,decisions,projection,review)
    if plan and plan['kind']=='等杠':
        first=decisions['choices'][0]
        if first['tile']==plan['tile'] or first['ron']:
            plan=None
    out=[label+v for label,(_,v) in zip(['首选  ','次选  '],options)]
    if dist(h)==-1:
        out.append('已成型 · 未报听，核对游戏胡牌条件')
    if plan and plan['available']:
        out.insert(0,'若不杠，以下为舍牌选择')
    return note(out)
