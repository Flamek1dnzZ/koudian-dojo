import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import tile_images
from core import parse


class TileArtTests(unittest.TestCase):
    def test_all_faces_render_without_recognition_samples(self):
        tile_images.tile.cache_clear()
        with patch.object(tile_images,'faces',side_effect=AssertionError('读取了识别样本')):
            for w in (17,109,256):
                pictures=set()
                for t in range(34):
                    tile=tile_images.tile(t,w)
                    self.assertEqual(tile.size,(w,round(1.39*w)+3))
                    self.assertEqual(tile.mode,'RGBA')
                    self.assertLess(tile.convert('L').getextrema()[0],100)
                    pictures.add(tile.tobytes())
                self.assertEqual(len(pictures),34)

    def test_local_vectors_and_dragons(self):
        from vector_tiles import ART,NAMES
        self.assertEqual([NAMES[t] for t in parse('1m1p1s1234567z')],
                         ['Man1','Pin1','Sou1','Ton','Nan','Shaa','Pei','Chun','Hatsu','Haku'])
        for name in NAMES:
            svg=ElementTree.parse(ART/(name+'.svg'))
            for el in svg.iter():
                self.assertIn(el.tag.split('}')[-1],{'svg','g','path','use','rect','circle','ellipse'})
                for key,value in el.attrib.items():
                    if key.endswith('href'):
                        self.assertTrue(value.startswith('#'))
        for t,channel in zip(parse('567z'),[0,1,2]):
            pixels=tile_images.tile(t,100).crop((8,8,92,130)).getdata()
            self.assertGreater(sum(p[channel]>max(p[i] for i in range(3) if i!=channel)+28 for p in pixels),200)
