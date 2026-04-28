"""투명 오버레이: 픽셀화 모자이크."""
import threading
import tkinter as tk
from typing import List, Optional, Tuple

import cv2
import numpy as np
import win32con
import win32gui
from PIL import Image, ImageTk

TRANSPARENT_KEY = 'magenta'
PIXEL_BLOCK = 12  # 픽셀화 블록 크기 (클수록 더 뭉개짐)


class Overlay:
    def __init__(self, left: int, top: int, width: int, height: int):
        self.left, self.top = left, top
        self.width, self.height = width, height
        self._boxes: List[Tuple[int, int, int, int]] = []
        self._frame: Optional[np.ndarray] = None
        self._blackout: bool = False
        self._lock = threading.Lock()
        self._root: tk.Tk = None
        self._canvas: tk.Canvas = None
        self._ready = threading.Event()
        self._photo_refs = []  # GC 방지

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(timeout=5)

    def _run(self):
        self._root = tk.Tk()
        self._root.overrideredirect(True)
        self._root.geometry(f"{self.width}x{self.height}+{self.left}+{self.top}")
        self._root.attributes('-topmost', True)
        self._root.attributes('-transparentcolor', TRANSPARENT_KEY)
        self._root.config(bg=TRANSPARENT_KEY)

        self._canvas = tk.Canvas(
            self._root, width=self.width, height=self.height,
            bg=TRANSPARENT_KEY, highlightthickness=0, bd=0,
        )
        self._canvas.pack()

        self._root.after(100, self._apply_clickthrough)
        self._ready.set()
        self._tick()
        self._root.mainloop()

    def _apply_clickthrough(self):
        hwnd = self._root.winfo_id()
        ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(
            hwnd, win32con.GWL_EXSTYLE,
            ex | win32con.WS_EX_TRANSPARENT | win32con.WS_EX_TOOLWINDOW,
        )
        self._root.after(3000, self._apply_clickthrough)

    def _pixelate(self, region: np.ndarray) -> Image.Image:
        h, w = region.shape[:2]
        bh = max(1, h // PIXEL_BLOCK)
        bw = max(1, w // PIXEL_BLOCK)
        small = cv2.resize(region, (bw, bh), interpolation=cv2.INTER_LINEAR)
        big = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
        return Image.fromarray(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))

    def _tick(self):
        with self._lock:
            boxes = list(self._boxes)
            frame = self._frame
            blackout = self._blackout

        self._canvas.delete('all')
        self._photo_refs = []

        if blackout:
            # 전체 검정 + "방송 준비중입니다" 텍스트
            self._canvas.create_rectangle(0, 0, self.width, self.height, fill='black', outline='')
            self._canvas.create_text(
                self.width // 2, self.height // 2,
                text='방송 준비중입니다', fill='white',
                font=('맑은 고딕', 48, 'bold'),
            )
        elif frame is not None:
            for (x, y, w, h) in boxes:
                x1, y1 = max(0, x), max(0, y)
                x2, y2 = min(self.width, x + w), min(self.height, y + h)
                if x2 <= x1 or y2 <= y1:
                    continue
                region = frame[y1:y2, x1:x2]
                img = self._pixelate(region)
                photo = ImageTk.PhotoImage(img)
                self._photo_refs.append(photo)
                self._canvas.create_image(x1, y1, anchor='nw', image=photo)

        self._root.after(50, self._tick)

    def update(self, boxes: List[Tuple[int, int, int, int]], frame: np.ndarray, blackout: bool = False):
        with self._lock:
            self._boxes = boxes
            self._frame = frame
            self._blackout = blackout

    def stop(self):
        if self._root:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass
