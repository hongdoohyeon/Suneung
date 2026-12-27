#!/usr/bin/env python3
"""무료 해설강의 링크 표(data/lecture-links.json)를 만든다.

상세 페이지 '받기' 카드 아래에 회차(시험 한 번) 단위로 입시기관의 해설강의 페이지
링크만 건다. 영상·썸네일·로고는 가져오지 않는다(링크만).

출처
- 대성마이맥: 시험마다 groupNo 가 있는 해설강의 페이지
  (/hmockTest/HmockAnalysisExamCommentary.ds?groupNo=N&gtab=1).
  groupNo 는 등급컷 수집기가 대성마이맥에서 받아 둔 data/raw/academy-cuts/daesung.json
  의 url 에서 읽는다(학년별로 다르다). 새로 지어내지 않는다.
- 이투스: 시행일 주소 (/report/exam/YYYYMMDD/sub6.asp?Grd=3). 고3(수능·모평·고3 학평)만.
  시행일은 이투스 풀서비스 '시험 선택' 목록에서 2026-12-27 확인한 값(아래 ETOOS_DATES).
  고1·2 는 같은 주소에 Grd=1 을 넣어도 고3 화면이 떠서 넣지 않는다.

매칭 키 = (시행연도 examYear, 월 month, 학년). 수능·모평(typeGroup suneung)은 학년 3.
사이트 회차와 월이 다르면(예: 2023 고3 'apr' vs 기관 5월) 링크를 만들지 않는다.

실행: python3 scripts/build-lecture-links.py   (출력은 커밋용 data/lecture-links.json)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAESUNG = ROOT / 'data/raw/academy-cuts/daesung.json'
OUT = ROOT / 'data/lecture-links.json'

DAESUNG_URL = 'https://www.mimacstudy.com/hmockTest/HmockAnalysisExamCommentary.ds?groupNo={g}&gtab=1'
ETOOS_URL = 'https://www.etoos.com/report/exam/{d}/sub6.asp?Grd=3'

# 이투스 고3 풀서비스 '시험 선택' 목록 (2026-12-27 이투스 페이지에서 확인) — {시행연도: {월: 'MMDD'}}
ETOOS_DATES = {
    2023: {3: '0323', 5: '0510', 6: '0601', 7: '0711', 9: '0906', 10: '1012', 11: '1116'},
    2024: {3: '0328', 5: '0508', 6: '0604', 7: '0711', 9: '0904', 10: '1015', 11: '1114'},
    2025: {3: '0326', 5: '0508', 6: '0604', 7: '0710', 9: '0903', 10: '1014', 11: '1113'},
    2026: {3: '0324', 5: '0507', 6: '0604', 7: '0708', 9: '0902', 10: '1020', 11: '1119'},
}
CHECKED = '2026-12-27'


def key(year: int, month: int, grade: int) -> str:
    return f'{year}-{month:02d}-g{grade}'


def main() -> None:
    rounds: dict[str, list[dict]] = {}

    groups: dict[str, set[str]] = {}
    for row in json.loads(DAESUNG.read_text(encoding='utf-8')):
        m = re.search(r'groupNo=(\d+)', row.get('url') or '')
        if not m or not row.get('studentGrade'):
            continue
        groups.setdefault(key(row['examYear'], row['month'], row['studentGrade']), set()).add(m.group(1))
    for k, gs in groups.items():
        if len(gs) != 1:        # 한 회차에 groupNo 가 둘 이상이면 어느 쪽인지 모르므로 넣지 않는다
            print(f'[skip] 대성 {k}: groupNo 여러 개 {sorted(gs)}')
            continue
        rounds.setdefault(k, []).append({'source': '대성마이맥', 'url': DAESUNG_URL.format(g=next(iter(gs)))})

    for year, months in ETOOS_DATES.items():
        for month, mmdd in months.items():
            rounds.setdefault(key(year, month, 3), []).append(
                {'source': '이투스', 'url': ETOOS_URL.format(d=f'{year}{mmdd}')})

    order = {'대성마이맥': 0, '이투스': 1}
    for v in rounds.values():
        v.sort(key=lambda x: order.get(x['source'], 9))
    out = {
        '_meta': {
            'description': '상세 페이지 받기 카드 아래 무료 해설강의 링크(회차 단위). 키 = 시행연도-월-g학년.',
            'checked': CHECKED,
            'build': 'python3 scripts/build-lecture-links.py',
            'note': '링크만 건다(영상·이미지 가져오지 않음). 과목별로 강의가 없거나 준비중인 회차가 있다.',
        },
        'rounds': dict(sorted(rounds.items())),
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    n_links = sum(len(v) for v in rounds.values())
    print(f'+ {OUT.relative_to(ROOT)}: 회차 {len(rounds)}개, 링크 {n_links}개')


if __name__ == '__main__':
    main()
