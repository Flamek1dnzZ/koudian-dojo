"""研习室的本地 SVG 牌面。"""
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

ART=Path(__file__).resolve().parent/'third_party'/'riichi-mahjong-tiles'
NAMES=tuple(f'{s}{n}' for s in ('Man','Pin','Sou') for n in range(1,10))+(
    'Ton','Nan','Shaa','Pei','Chun','Hatsu','Haku')


@lru_cache(34)
def renderer(t):
    path=ART/(NAMES[t]+'.svg')
    svg=QSvgRenderer(path.read_bytes())
    if not svg.isValid():
        raise ValueError(f'无法读取牌面 {path.name}')
    return svg


def render_tile(t,width):
    """Qt 与 Tk 共享同一绘制过程，保持原先的外框尺寸和透明圆角。"""
    svg=renderer(t)
    height=round(width*1.39)+3
    image=QImage(width,height,QImage.Format.Format_RGBA8888)
    image.fill(Qt.GlobalColor.transparent)
    p=QPainter(image)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        edge=max(1,round(width*.035))
        radius=width*.085
        p.setBrush(QColor('#54ab90'))
        p.drawRoundedRect(QRectF(0,edge,width,height-edge),radius,radius)
        p.setBrush(QColor('#fafbf9'))
        p.drawRoundedRect(QRectF(0,0,width,height-edge),radius,radius)
        # 牌面源文件的画布是 300 × 400，保留原始比例。
        margin=width*.055
        w=width-2*margin
        h=w*4/3
        svg.render(p,QRectF(margin,(height-edge-h)/2,w,h))
    finally:
        p.end()
    return image
