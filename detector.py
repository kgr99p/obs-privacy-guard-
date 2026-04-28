"""민감정보 탐지: 정규식 + 사용자 블랙/화이트리스트."""
import re
from dataclasses import dataclass
from typing import List


@dataclass
class Match:
    start: int
    end: int
    type: str
    text: str


# ASCII-only 경계: \b 가 한글을 word char로 인식하는 문제 회피
# 매칭 토큰 양쪽에 영숫자가 붙어있으면 안 됨 (e.g. "5678입니다" 의 "입"은 통과)
_L = r'(?<![A-Za-z0-9])'   # 좌측 경계
_R = r'(?![A-Za-z0-9])'    # 우측 경계

PATTERNS = {
    # 시크릿/인증
    'openai_key': re.compile(_L + r'sk-(?:proj-)?[A-Za-z0-9_-]{10,}' + _R),
    'google_api_key': re.compile(_L + r'AIza[0-9A-Za-z_-]{35}' + _R),
    'aws_access_key': re.compile(_L + r'AKIA[0-9A-Z]{16}' + _R),
    'github_token': re.compile(_L + r'gh[pousr]_[A-Za-z0-9]{36,}' + _R),
    'slack_token': re.compile(_L + r'xox[abprs]-[0-9a-zA-Z-]{10,}' + _R),
    'eth_address': re.compile(r'0x(?!.*\.\.\.)\S+'),  # 0x로 시작, ... 축약형 제외
    'pem_private_key': re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    'jwt': re.compile(_L + r'eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+' + _R),
    'bitcoin_address': re.compile(_L + r'(?:bc1[a-z0-9]{39,59}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})' + _R),
    'solana_address': re.compile(_L + r'[1-9A-HJ-NP-Za-km-z]{32,44}' + _R),
    'solana_privkey': re.compile(_L + r'[1-9A-HJ-NP-Za-km-z]{87,88}' + _R),
    'env_secret': re.compile(r'(?:PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|ACCESS_KEY)\s*=\s*\S+', re.IGNORECASE),
    'db_connection': re.compile(r'(?:mysql|postgres(?:ql)?|mongodb(?:\+srv)?|redis)://\S+'),
    # 제너릭 API 키: 대소문자+숫자 혼합 16자 이상 (URL 제외)
    'generic_api_key': re.compile(r'(?<![\w/:.])(?=[A-Za-z0-9_-]{16,})(?=[^a-z]*[a-z])(?=[^A-Z]*[A-Z])(?=[^0-9]*[0-9])[A-Za-z0-9_-]{16,}(?![\w/])'),

    # 한국 개인정보
    'phone_kr': re.compile(_L + r'(?:01[016789]|0[2-9]\d?)[-\s.]?\d{3,4}[-\s.]?\d{4}' + _R),
    'rrn': re.compile(_L + r'\d{6}[-\s]?[1-4]\d{6}' + _R),
    'business_no': re.compile(_L + r'\d{3}-\d{2}-\d{5}' + _R),
    'card_number': re.compile(_L + r'\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}' + _R),

    # 링크
    'discord_invite': re.compile(r'discord\.(?:gg|com/invite)/[A-Za-z0-9-]+', re.IGNORECASE),
    'telegram_link': re.compile(r'(?<!\w)t\.me/[A-Za-z0-9_+]+', re.IGNORECASE),
    'kakao_openchat': re.compile(r'open\.kakao\.com/o/[A-Za-z0-9]+', re.IGNORECASE),
    'zoom_meeting': re.compile(r'zoom\.us/j/\d+', re.IGNORECASE),

    # 기타
    'email': re.compile(_L + r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' + _R),
    'ipv4': re.compile(_L + r'(?:\d{1,3}\.){3}\d{1,3}' + _R),
}


class Detector:
    def __init__(self, enabled_patterns: dict, blacklist: List[str], whitelist: List[str]):
        self.active = {name: pat for name, pat in PATTERNS.items() if enabled_patterns.get(name, False)}
        self.blacklist = [w for w in blacklist if w.strip()]
        self.whitelist = set(w.lower() for w in whitelist)

    _url_re = re.compile(r'https?://\S+')

    def scan(self, text: str) -> List[Match]:
        if not text:
            return []
        # URL은 패턴 검사에서 제외
        text = self._url_re.sub('', text)
        if not text.strip():
            return []
        results: List[Match] = []
        for name, pattern in self.active.items():
            for m in pattern.finditer(text):
                if m.group(0).lower() in self.whitelist:
                    continue
                results.append(Match(m.start(), m.end(), name, m.group(0)))
        for word in self.blacklist:
            if not word:
                continue
            lw = word.lower()
            tl = text.lower()
            i = 0
            while True:
                idx = tl.find(lw, i)
                if idx == -1:
                    break
                results.append(Match(idx, idx + len(word), 'blacklist', word))
                i = idx + len(word)
        return results
