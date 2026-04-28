"""Windows 내장 OCR 래퍼 (EasyOCR 대비 ~10x 빠름)."""
from typing import List, Tuple
import asyncio
import numpy as np
from PIL import Image
import winocr

BBox = Tuple[int, int, int, int]


class OCREngine:
    def __init__(self, languages=('korean', 'en'), use_gpu: bool = False):
        # Windows OCR 언어 코드
        lang_map = {'korean': 'ko', 'ko': 'ko', 'en': 'en-US', 'english': 'en-US'}
        self.lang = lang_map.get(languages[0] if languages else 'ko', 'ko')

    def read(self, image: np.ndarray) -> List[Tuple[str, BBox]]:
        pil_img = Image.fromarray(image)
        result = winocr.recognize_pil_sync(pil_img, self.lang)
        out: List[Tuple[str, BBox]] = []
        if not result or not result.get('lines'):
            return out
        for line in result['lines']:
            for word in line.get('words', []):
                b = word.get('bounding_rect', {})
                x = int(b.get('x', 0))
                y = int(b.get('y', 0))
                w = int(b.get('width', 0))
                h = int(b.get('height', 0))
                out.append((word.get('text', ''), (x, y, w, h)))
        return out
