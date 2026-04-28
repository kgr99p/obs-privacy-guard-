"""화면 캡처: mss로 모니터별 스크린샷."""
import cv2
import mss
import numpy as np

OCR_SCALE = 1.0  # OCR용 스케일 (1.0=원본해상도, 느리지만 정확)


class ScreenCapture:
    def __init__(self, monitor_index: int = 1):
        self.monitor_index = monitor_index
        self._sct = mss.mss()
        if monitor_index >= len(self._sct.monitors):
            raise ValueError(f"모니터 {monitor_index} 없음 (감지된 수: {len(self._sct.monitors) - 1})")
        self.monitor = self._sct.monitors[monitor_index]
        self.width = self.monitor['width']
        self.height = self.monitor['height']
        self.left = self.monitor['left']
        self.top = self.monitor['top']
        self.scale = OCR_SCALE

    def grab(self) -> np.ndarray:
        """OCR용 축소 + 전처리 이미지 (대비/선명도 강화)."""
        img = self.grab_original()
        if self.scale != 1.0:
            w = int(self.width * self.scale)
            h = int(self.height * self.scale)
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_LINEAR)
        return img

    def grab_original(self) -> np.ndarray:
        """원본 해상도 이미지 (오버레이 픽셀화용)."""
        img = np.array(self._sct.grab(self.monitor))
        return img[:, :, :3][:, :, ::-1].copy()

    def close(self):
        self._sct.close()
