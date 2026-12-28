"""用同一份只读权重同时做固定牌序与独立牌序对照。"""
from training import restore, BASE, game, evaluate

def held_out(weights,groups=100):
    net=wins=losses=baseline=base_wins=base_losses=0
    for block in range(groups):
        seed=-200001-block
        b,_,bw,bl=game(seed,BASE)
        for seat in range(4):
            a,_,w,l=game(seed,weights,False,seat)
            net+=a[seat]
            wins+=int(w==seat)
            losses+=int(l==seat)
            baseline+=b[seat]
            base_wins+=int(bw==seat)
            base_losses+=int(bl==seat)
    return dict(rounds=groups*4,delta=net-baseline,wins=wins,deal_ins=losses,
                base_wins=base_wins,base_deal_ins=base_losses)

def audit():
    s=restore()
    w=tuple(s['weights'])
    return dict(games=s['games'],weights=w,fixed=evaluate(w,400),held_out=held_out(w))

if __name__=='__main__':
    print(audit())
