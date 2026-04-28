"""Privacy Mosaic — PII 감지 시 OBS 장면 전환."""
import argparse
import os
import signal
import threading
import time
from difflib import SequenceMatcher

import yaml

_LOG_PATH = os.path.join(os.path.dirname(__file__), 'main.log')
_log_file = open(_LOG_PATH, 'w', encoding='utf-8', buffering=1)

def log(msg):
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode('cp949', errors='replace').decode('cp949'))
    _log_file.write(msg + '\n')

from obswebsocket import obsws, requests as obsreqs
from capture import ScreenCapture
from detector import Detector
from ocr import OCREngine


def load_config(path: str = 'config.yaml') -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def fuzzy_match_blacklist(blacklist: list, texts: list, threshold: float = 0.75):
    matched = []
    for word in blacklist:
        if not word:
            continue
        for text in texts:
            if word in text or word.lower() in text.lower():
                matched.append(word)
                break
        else:
            if len(word) < 3:
                continue
            n = len(word)
            best = 0.0
            for text in texts:
                for i in range(len(text) - n + 1):
                    ratio = SequenceMatcher(None, word, text[i:i+n]).ratio()
                    if ratio > best:
                        best = ratio
            if best >= threshold:
                matched.append(word)
    return matched


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='config.yaml')
    parser.add_argument('--debug', action='store_true')
    args = parser.parse_args()

    cfg = load_config(args.config)
    debug = args.debug or cfg.get('debug', False)
    monitor = cfg.get('monitor', 1)
    blacklist = [w for w in cfg.get('blacklist', []) if w.strip()]

    obs_cfg = cfg.get('obs', {})
    obs_host = obs_cfg.get('host', 'localhost')
    obs_port = obs_cfg.get('port', 4455)
    obs_password = obs_cfg.get('password', '')
    scene_normal = obs_cfg.get('scene_normal', '방송')
    scene_pii = obs_cfg.get('scene_pii', '방송준비중1')
    DEBOUNCE = obs_cfg.get('debounce', 3.0)

    log(f"[INIT] 모니터={monitor} 블랙리스트={blacklist}")

    # OBS 연결
    ws = obsws(obs_host, obs_port, obs_password)
    try:
        ws.connect()
        log(f"[OBS] 연결 성공 — 일반:{scene_normal} / 차단:{scene_pii}")
    except Exception as e:
        log(f"[OBS] 연결 실패: {e}")
        return

    current_scene = scene_normal
    def set_scene(name):
        nonlocal current_scene
        if current_scene == name:
            return
        try:
            ws.call(obsreqs.SetCurrentProgramScene(sceneName=name))
            current_scene = name
            log(f"[OBS] 장면 전환 → {name}")
        except Exception as e:
            log(f"[OBS] 장면 전환 실패: {e}")

    capture = ScreenCapture(monitor_index=monitor)
    detector = Detector(
        enabled_patterns=cfg.get('patterns', {}),
        blacklist=[],
        whitelist=cfg.get('whitelist', []),
    )
    ocr = OCREngine(languages=cfg.get('ocr_languages', ['korean', 'en']), use_gpu=cfg.get('gpu', False))
    log(f"[INIT] OCR 준비 완료")

    _latest = {'lines': [], 'ocr_ms': 0, 'frame_no': 0}
    _lock = threading.Lock()
    _stop = threading.Event()

    def ocr_worker():
        thread_capture = ScreenCapture(monitor_index=monitor)
        n = 0
        while not _stop.is_set():
            t0 = time.time()
            frame = thread_capture.grab()
            lines = ocr.read(frame)
            ms = (time.time() - t0) * 1000
            n += 1
            with _lock:
                _latest['lines'] = lines
                _latest['ocr_ms'] = ms
                _latest['frame_no'] = n
        thread_capture.close()

    threading.Thread(target=ocr_worker, daemon=True).start()
    log("[INIT] OCR 백그라운드 스레드 시작. 감지 대기중...")

    running = {'v': True}
    def stop(*_):
        running['v'] = False
    signal.signal(signal.SIGINT, stop)

    last_frame = 0
    pii_until = 0.0   # PII 감지 후 DEBOUNCE초 유지
    detect_start = None

    try:
        while running['v']:
            with _lock:
                lines = list(_latest['lines'])
                ocr_ms = _latest['ocr_ms']
                frame_no = _latest['frame_no']

            if frame_no == last_frame:
                time.sleep(0.05)
                continue
            last_frame = frame_no

            texts = [text for text, _ in lines]
            pii_found = False

            # 정규식 패턴 감지
            for text, ocr_box in lines:
                matches = detector.scan(text)
                if matches:
                    pii_found = True
                    x, y, w, h = ocr_box
                    sx, sy = int(x/capture.scale), int(y/capture.scale)
                    log(f"  [패턴:{matches[0].type}] '{text[:40]}' @ ({sx}, {sy})")
                    break

            # 블랙리스트 감지
            if not pii_found and blacklist:
                for text, ocr_box in lines:
                    found = fuzzy_match_blacklist(blacklist, [text])
                    if found:
                        pii_found = True
                        x, y, w, h = ocr_box
                        scale = capture.scale
                        sx, sy = int(x/scale), int(y/scale)
                        log(f"  [블랙리스트] '{text}' @ 화면좌표 ({sx}, {sy})")
                        break

            now = time.time()
            if pii_found:
                pii_until = now + DEBOUNCE
                if detect_start is None:
                    detect_start = now
                    log(f"[감지!] PII 발견 → 장면 차단 (프레임#{frame_no}, OCR={ocr_ms:.0f}ms)")
                set_scene(scene_pii)
            elif now > pii_until:
                if detect_start is not None:
                    elapsed = now - detect_start
                    log(f"[해제] PII 사라짐 (지속 {elapsed:.1f}s) → 방송 복귀")
                    detect_start = None
                set_scene(scene_normal)

            if debug:
                status = '[감지중]' if now < pii_until else '[대기]'
                log(f"[FRAME #{frame_no}] OCR={ocr_ms:.0f}ms | 줄수={len(lines)} | {status}")

    finally:
        _stop.set()
        set_scene(scene_normal)
        ws.disconnect()
        capture.close()
        log("[EXIT] 종료")
        _log_file.close()


if __name__ == '__main__':
    main()
