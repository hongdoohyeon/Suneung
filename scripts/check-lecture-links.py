#!/usr/bin/env python3
"""해설강의 링크 확인 — data/lecture-links.json 의 회차 페이지·강좌 페이지 주소가 아직 열리는지 본다.

HTML 만 받는다(이미지·스크립트·광고는 받지 않음). 기관 사이트에 직접 닿는 곳(맥·CI 등)에서 돌린다.
  python3 scripts/check-lecture-links.py            # 전부
  python3 scripts/check-lecture-links.py --source EBSi --limit 20
실패(HTTP 오류·연결 실패·기관 메인으로 돌려보냄)는 줄마다 출력하고, 하나라도 있으면 종료 코드 1.
기관이 강의를 새로 올렸는지(준비중 → 공개)는 이 스크립트가 아니라 다시 모아서 본다: scripts/lectures/COLLECT.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/lecture-links.json'
UA = 'Mozilla/5.0 (compatible; kicegg-linkcheck/1.0)'


def urls(source: str | None) -> list[tuple[str, str, str]]:
    """(기관, 회차 키, 주소) — 회차 페이지와 줄마다 단 강좌 주소, 중복 없이."""
    seen, out = set(), []
    for k, links in json.loads(DATA.read_text(encoding='utf-8'))['rounds'].items():
        for x in links:
            if source and x['source'] != source:
                continue
            for u in [x['url']] + [r['url'] for r in x.get('lectures') or [] if r.get('url')]:
                if u not in seen:
                    seen.add(u)
                    out.append((x['source'], k, u))
    return out


def check(url: str, timeout: float) -> str | None:
    """문제가 없으면 None, 있으면 한 줄 사유."""
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            final = r.geturl()
            r.read(200_000)
    except urllib.error.HTTPError as e:
        return f'HTTP {e.code}'
    except Exception as e:      # 연결 실패·시간 초과
        return f'{type(e).__name__}: {e}'
    a, b = urlparse(url), urlparse(final)
    if a.netloc != b.netloc or (b.path in ('', '/') and a.path not in ('', '/')):
        return f'다른 주소로 이동: {final}'     # 예: 옛 강의 페이지가 기관 메인으로 돌아감
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--source')
    ap.add_argument('--limit', type=int)
    ap.add_argument('--timeout', type=float, default=20)
    ap.add_argument('--sleep', type=float, default=1.0, help='요청 사이 쉬는 초(기관 서버 부담 줄이기)')
    a = ap.parse_args()
    todo = urls(a.source)[: a.limit] if a.limit else urls(a.source)
    bad = 0
    for i, (src, k, u) in enumerate(todo, 1):
        why = check(u, a.timeout)
        if why:
            bad += 1
            print(f'[실패] {src} {k} {u} — {why}')
        if i < len(todo):
            time.sleep(a.sleep)
    print(f'확인 {len(todo)}개, 실패 {bad}개')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
