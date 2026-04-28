"""VTuber 안전 모듈 — 추후 구현 예정.

목적: VSeeFace/VTube Studio 크래시 등으로 아바타가 꺼지고 raw 웹캠 얼굴이 노출될 때
즉시 검정 박스로 가리고 알림.

구현 계획 (V2):
  1. 웹캠 또는 OBS 가상 카메라 피드 입력
  2. MediaPipe Face Detection으로 매 프레임 얼굴 탐지 (CPU 30fps 가능)
  3. 사람 얼굴 confidence > 임계값 → 즉시 전체 화면 검정 + 텔레그램 알림
  4. (옵션) 살색 픽셀 비율 폴백 체크
  5. (옵션) 사용자 아바타 vs 실사 분류기 학습
"""
raise NotImplementedError("VTuber safety module — V2에서 구현 예정")
