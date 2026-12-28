"""研习室的 Pillow 牌图。优先使用本地 SVG，缺少 QtSvg 时回退到图集。"""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw

try:
    from vector_tiles import render_tile
except ImportError:
    render_tile = None


@lru_cache(1)
def faces():
    import numpy as np
    with np.load(Path(__file__).with_name('catalog.npz')) as db:
        return [Image.fromarray(db[str(i)][0][:,:,::-1].copy()) for i in range(34)]


@lru_cache(80)
def tile(i, width):
    if render_tile is not None:
        image = render_tile(i, width)
        pixels=image.constBits()
        if hasattr(pixels,'setsize'):  # PyQt6 的 sip.voidptr 默认不知道缓冲长度
            pixels.setsize(image.sizeInBytes())
        return Image.frombytes('RGBA', (width, image.height()), bytes(pixels))
    height = round(width * 1.39)
    block = Image.new('RGBA', (width, height + 3))
    pen = ImageDraw.Draw(block)
    pen.rounded_rectangle((0, 3, width - 1, height + 2), 4, fill='#54ab90')
    pen.rounded_rectangle((0, 0, width - 1, height), 4, fill='#fafafa')
    block.paste(faces()[i].resize((width - 4, height - 6), Image.Resampling.LANCZOS), (2, 3))
    return block
