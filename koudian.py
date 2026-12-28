"""当前经典场的点数条件。全局牌号为万筒条字各自顺排。"""
def point(tile):
    return tile%9+1 if tile<27 else 10

def can_draw_win(tile):
    return point(tile)>=3

def can_claim_win(tile):
    return point(tile)>=6

def live_waits(wins,stock):
    """已通过牌型检查。扣点要求有接炮听口；可自摸的牌另外计。"""
    own=[i for i in wins if stock[i]>0 and can_draw_win(i)]
    return own,[i for i in own if can_claim_win(i)]
