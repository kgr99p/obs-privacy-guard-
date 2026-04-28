# Privacy Mosaic

방송 중 화면에 개인정보/민감 정보가 감지되면 **자동으로 OBS 장면을 전환**해주는 프로그램입니다.

- API 키, 지갑 주소, 전화번호, 주민번호 등 30+ 패턴 자동 감지
- 사용자 정의 키워드(블랙리스트) 추가 가능
- OBS WebSocket으로 즉시 장면 전환 → 방송에 개인정보 노출 방지
- Windows 내장 OCR 사용 (별도 AI 모델 불필요, 빠름)

## 요구사항

- Windows 10/11
- Python 3.9+
- OBS Studio (WebSocket 서버 활성화 필요)

## 설치

```bash
git clone https://github.com/your-username/privacy-mosaic
cd privacy-mosaic
pip install -r requirements.txt
```

## 설정

```bash
cp config.example.yaml config.yaml
```

`config.yaml` 열어서 아래 항목 수정:

```yaml
obs:
  password: "OBS WebSocket 비밀번호"
  scene_normal: "방송"        # 평소 장면 이름
  scene_pii: "방송준비중"      # 감지 시 전환할 장면 이름

monitor: 1    # 모니터 번호 (1=주, 2=보조)

blacklist:
  - "내닉네임"   # 화면에 뜨면 안 되는 단어
  - "mynick"
```

**OBS WebSocket 활성화:**

1. OBS Studio 상단 메뉴 → **도구** → **WebSocket 서버 설정**
2. **WebSocket 서버 활성화** 체크
3. 서버 포트: `4455` (기본값 그대로)
4. **인증 활성화** 체크 → 비밀번호 입력 (원하는 비밀번호 설정)
5. **확인** 클릭

설정한 비밀번호를 `config.yaml`의 `obs.password`에 입력:
```yaml
obs:
  host: localhost
  port: 4455
  password: "여기에입력"
```

> 비밀번호를 설정하지 않으려면 **인증 활성화** 체크 해제 후 `password: ""`로 비워두세요.

## 실행

```bash
python main.py
```

```bash
python main.py --debug    # 감지 로그 상세 출력
```

## 감지 패턴

| 카테고리 | 감지 항목 |
|---------|---------|
| API 키 | OpenAI, Google, AWS, GitHub, Slack |
| 지갑 | ETH 주소/프라이빗키, Solana 프라이빗키 |
| 인증 | JWT, PEM 키, `.env` 시크릿 |
| 한국 개인정보 | 전화번호, 주민등록번호, 사업자번호, 카드번호 |
| 링크 | Discord, Telegram, 카카오 오픈채팅, Zoom |
| 커스텀 | `config.yaml` → `blacklist`에 직접 추가 |

`config.yaml`의 `patterns` 섹션에서 항목별로 `true/false`로 켜고 끌 수 있습니다.

## 커스텀 필터링

### 키워드 블랙리스트
화면에 해당 단어가 보이면 즉시 차단합니다 (부분 매칭, 대소문자 무시):
```yaml
blacklist:
  - "홍길동"
  - "mypassword"
  - "내계좌번호"
```

### 화이트리스트
패턴에 걸려도 무시할 항목:
```yaml
whitelist:
  - "test@example.com"
```

### 고정 차단 영역
OCR 무관하게 항상 가릴 화면 영역 (픽셀 단위):
```yaml
fixed_regions:
  - {x: 0, y: 0, w: 400, h: 150}   # 좌상단
```

## OBS 스트림 딜레이 설정 (권장)

이 프로그램은 화면을 캡처 → OCR → 감지 → 장면 전환 순서로 동작합니다.
감지부터 실제 방송 차단까지 **1~2초 딜레이**가 있으므로, OBS 스트림 딜레이를 설정해두면 시청자에게 개인정보가 노출되기 전에 차단할 수 있습니다.

### OBS Studio 딜레이 설정

1. OBS Studio 상단 메뉴 → **설정**
2. 좌측 **출력** 탭 클릭
3. 출력 모드를 **고급**으로 변경
4. **스트리밍** 탭 → **스트리밍 지연 활성화** 체크
5. 지연 시간: **5초** 입력 (여유 있게 하려면 10초)
6. 확인 후 방송 시작

### 유튜브 라이브 딜레이 설정

유튜브 라이브는 자체 딜레이 옵션이 있습니다:

1. 유튜브 스튜디오 → 라이브 스트리밍 → **관제실(Stream) 모드**
2. 우측 하단 **지연 시간** 설정
   - `일반 지연` : 4~5초 (권장)
   - `저지연` : 2~3초 (최소한의 안전 마진)
   - `초저지연` : 사용 안 함 (차단 전 노출 가능성 있음)

> **요약**: OBS 딜레이 5초 + 프로그램 반응 ~1초 = 총 6초 여유. 이 시간 안에 감지 및 장면 전환이 완료됩니다.

## 주의사항

- `config.yaml`은 절대 깃헙에 올리지 마세요 (`.gitignore`에 포함되어 있습니다)
- Windows 전용입니다 (Windows OCR API 사용)
- `vtuber_safety.py`는 V2 예정 기능으로 현재 미구현입니다
