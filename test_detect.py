"""감지 속도 측정 테스트 — 지정 단어가 화면에 나타날 때까지 걸리는 시간 측정."""
import os
import threading
import time
from difflib import SequenceMatcher

from capture import ScreenCapture
from ocr import OCREngine

TARGET = '테스트단어'   # ← 감지할 단어로 변경하세요

def fuzzy_match(target, texts, threshold=0.7):
    """OCR 오인식 감안해 유사도 기반 매칭. 직접 포함 우선, 그 다음 퍼지."""
    # 1단계: 전체 텍스트에서 직접 포함 먼저 체크
    for text in texts:
        if target in text:
            return True, text, 1.0
    # 2단계: 퍼지 매칭
    best_ratio, best_text = 0.0, None
    n = len(target)
    for text in texts:
        for i in range(len(text) - n + 1):
            chunk = text[i:i+n]
            ratio = SequenceMatcher(None, target, chunk).ratio()
            if ratio > best_ratio:
                best_ratio, best_text = ratio, text
    if best_ratio >= threshold:
        return True, best_text, best_ratio
    return False, None, 0.0
MONITOR = 2
LOG_FILE = os.path.join(os.path.dirname(__file__), 'test_detect.log')

_log = open(LOG_FILE, 'w', encoding='utf-8', buffering=1)

def log(msg):
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode('cp949', errors='replace').decode('cp949'))
    _log.write(msg + '\n')

log(f"[TEST] 모니터={MONITOR} 타겟='{TARGET}' 스케일={ScreenCapture.__init__.__doc__ or '25%'}")
log("[TEST] OCR 로딩 중...")

capture = ScreenCapture(monitor_index=MONITOR)
ocr = OCREngine(languages=['korean', 'en'], use_gpu=False)
log(f"[TEST] 준비 완료 (스케일={capture.scale}). 화면에 '{TARGET}' 띄워주세요!\n")

# OCR 결과 공유
_latest = {'texts': [], 'ocr_ms': 0, 'frame_no': 0}
_lock = threading.Lock()
_stop = threading.Event()

def ocr_worker():
    """백그라운드에서 OCR 계속 돌림 (mss는 스레드별 인스턴스 필요)."""
    thread_capture = ScreenCapture(monitor_index=MONITOR)
    n = 0
    while not _stop.is_set():
        t0 = time.time()
        frame = thread_capture.grab()
        lines = ocr.read(frame)
        ms = (time.time() - t0) * 1000
        n += 1
        with _lock:
            _latest['texts'] = [text for text, _ in lines]
            _latest['ocr_ms'] = ms
            _latest['frame_no'] = n

threading.Thread(target=ocr_worker, daemon=True).start()

# 메인: 0.1초마다 결과 체크
detected = False
detect_time = None
start = time.time()
last_frame = 0

try:
    log("[TEST] 감지 루프 시작 (0.1초 간격 체크)...")
    while True:
        time.sleep(0.1)
        with _lock:
            texts = list(_latest['texts'])
            ocr_ms = _latest['ocr_ms']
            frame_no = _latest['frame_no']

        if frame_no == last_frame:
            continue  # 새 OCR 결과 없음
        last_frame = frame_no

        found, matched_text, ratio = fuzzy_match(TARGET, texts, threshold=0.5)
        log(f"[FRAME #{frame_no}] OCR={ocr_ms:.0f}ms | 줄수={len(texts)} | {'[감지!]' if found else '[없음]'}")
        if texts:
            log(f"  읽은 텍스트: {texts}")
        if found:
            log(f"  매칭: '{matched_text}' (유사도={ratio:.2f})")

        if found and not detected:
            detected = True
            detect_time = time.time()
            log(f"\n✅ '{TARGET}' 감지! 경과={detect_time - start:.2f}s (프레임#{frame_no})\n")

        if not found and detected:
            detected = False
            log(f"[TEST] '{TARGET}' 사라짐")

except KeyboardInterrupt:
    log(f"\n[TEST] 종료")
finally:
    _stop.set()
    capture.close()
    _log.close()
