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

강사·강의 목록(2026-12-27 추가)
- data/raw/lectures/{daesung,etoos}.json: 위 회차 페이지를 브라우저로 열어 화면에 보이는
  과목·강사·강의 이름·준비중 여부를 그대로 옮긴 원본(클릭·로그인 없이). 다시 모을 땐 같은 형식으로.
- 과목 이름은 사이트 표기로 맞춘다(norm_subject: 물리학I/물리학1 → 물리학Ⅰ, 사회문화 → 사회·문화 등).
  강의 이름(총평·전문항·미적분 …)은 기관 표기 그대로 둔다.
- 링크는 강사마다 그 회차 해설강의 페이지(개별 영상 주소는 기관 페이지가 스크립트로만 연다).

출력
- data/lecture-links.json: 상세 페이지 '해설강의' 탭(build-data.py lecture_tab_html)
- data/lecture-index.json: 해설강의 찾기 페이지(lectures.html, lib/lectures-page.js)

실행: python3 scripts/build-lecture-links.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAESUNG = ROOT / 'data/raw/academy-cuts/daesung.json'
OUT = ROOT / 'data/lecture-links.json'
OUT_INDEX = ROOT / 'data/lecture-index.json'
RAW = {'대성마이맥': ROOT / 'data/raw/lectures/daesung.json', '이투스': ROOT / 'data/raw/lectures/etoos.json'}
EXAMS = ROOT / 'data/exams.json'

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


_ROMAN = {'I': 'Ⅰ', 'II': 'Ⅱ', '1': 'Ⅰ', '2': 'Ⅱ', 'Ⅰ': 'Ⅰ', 'Ⅱ': 'Ⅱ'}
_SCI = ('물리학', '화학', '생명과학', '지구과학')
_RENAME = {'사회문화': '사회·문화', '정치와법': '정치와법', '생활과윤리': '생활과윤리', '윤리와사상': '윤리와사상'}
AREA_ORDER = ['국어', '수학', '영어', '한국사', '통합사회', '통합과학',
              '생활과윤리', '윤리와사상', '한국지리', '세계지리', '동아시아사', '세계사', '경제', '정치와법', '사회·문화',
              '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '지구과학Ⅱ']


def norm_subject(raw: str) -> str:
    """기관 페이지 과목 이름 → 사이트 표기. 모르는 이름은 공백만 빼고 그대로."""
    s = re.sub(r'\s+', '', raw or '')
    for sci in _SCI:
        m = re.fullmatch(sci + r'(I|II|1|2|Ⅰ|Ⅱ)', s)
        if m:
            return sci + _ROMAN[m.group(1)]
    if s in _RENAME:
        return _RENAME[s]
    m = re.fullmatch(r'(독일어|프랑스어|스페인어|중국어|일본어|러시아어|아랍어|베트남어|한문)(1|Ⅰ|I)?', s)
    if m:
        return m.group(1)
    return s


def subject_rank(s: str) -> int:
    return AREA_ORDER.index(s) if s in AREA_ORDER else len(AREA_ORDER)


def page_subject_keys(it: dict) -> set:
    """상세 페이지 한 장이 받아들일 강의 과목 이름(사이트 표기)."""
    return {norm_subject(x) for x in (it.get('subject'), it.get('subSubject')) if x}


def load_lectures() -> dict:
    """{(source, key): [ {subject, teacher, teacherUrl?, items:[[title, ready]]} ]}"""
    out: dict = {}
    for src, path in RAW.items():
        if not path.exists():
            continue
        for page in json.loads(path.read_text(encoding='utf-8')).get('pages', []):
            if page.get('status') != 'ok':
                continue
            rows = []
            for subj in page.get('subjects') or []:
                name = norm_subject(subj.get('subject'))
                for t in subj.get('teachers') or []:
                    if not t.get('name'):
                        continue
                    row = {'subject': name, 'teacher': t['name'].strip(),
                           'items': [[i['title'].strip(), bool(i.get('ready'))] for i in t.get('items') or [] if i.get('title')]}
                    tu = t.get('teacher_url')
                    if tu and re.match(r'^https://www\.etoos\.com/teacher/main\.asp\?teacher_id=\d+$', tu):
                        row['teacherUrl'] = tu
                    rows.append(row)
            rows.sort(key=lambda r: subject_rank(r['subject']))     # 같은 과목 안 순서는 기관 화면 순서 그대로
            out[(src, page['key'])] = {'url': page['url'], 'rows': rows}
    return out


def round_label(it: dict) -> str:
    t, gy, ey, m = it.get('type'), it.get('gradeYear'), it.get('examYear'), it.get('month')
    if it.get('typeGroup') == 'suneung':
        return {'csat': f'{gy}학년도 수능', 'june': f'{gy}학년도 6월 모평', 'sept': f'{gy}학년도 9월 모평'}.get(t, '')
    return f'{ey}년 {m}월 고{it.get("studentGrade")} 학평'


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
    lectures = load_lectures()
    n_rows = 0
    for k, v in rounds.items():
        v.sort(key=lambda x: order.get(x['source'], 9))
        for x in v:
            got = lectures.get((x['source'], k))
            if got and got['url'] == x['url'] and got['rows']:      # 같은 주소를 연 기록만 붙인다
                x['lectures'] = got['rows']
                n_rows += len(got['rows'])
    out = {
        '_meta': {
            'description': '상세 페이지 해설강의 탭(회차 단위). 키 = 시행연도-월-g학년. lectures = 그 회차 페이지에 보인 과목·강사·강의.',
            'checked': CHECKED,
            'build': 'python3 scripts/build-lecture-links.py',
            'note': '링크만 건다(영상·이미지 가져오지 않음). 준비중 표시는 확인한 날 기준.',
        },
        'rounds': dict(sorted(rounds.items())),
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    n_links = sum(len(v) for v in rounds.values())
    print(f'+ {OUT.relative_to(ROOT)}: 회차 {len(rounds)}개, 링크 {n_links}개, 강사 줄 {n_rows}개')

    # 해설강의 찾기 페이지용: 회차 이름·사이트 상세 페이지 id 를 붙인 목록
    exams = json.loads(EXAMS.read_text(encoding='utf-8'))
    exams = exams if isinstance(exams, list) else exams.get('items', [])
    by_round: dict = {}
    for it in exams:
        tg = it.get('typeGroup')
        if tg == 'suneung' and it.get('type') in ('csat', 'june', 'sept'):
            g = 3
        elif tg == 'education' and it.get('studentGrade'):
            g = it['studentGrade']
        else:
            continue
        try:
            k = key(int(it['examYear']), int(it['month']), int(g))
        except (KeyError, TypeError, ValueError):
            continue
        by_round.setdefault(k, []).append(it)
    idx = []
    for k, v in sorted(rounds.items(), reverse=True):
        its = sorted(by_round.get(k, []), key=lambda i: (i.get('subSubject') is not None, i['id']))
        if not its:
            continue
        exam_of: dict = {}
        for it in its:
            for name in page_subject_keys(it):
                exam_of.setdefault(name, it['id'])
        y, m, g = re.match(r'(\d+)-(\d+)-g(\d)', k).groups()
        kind = {'csat': '수능', 'june': '모평', 'sept': '모평'}.get(its[0].get('type'), '학평') \
            if its[0].get('typeGroup') == 'suneung' else '학평'
        srcs = []
        for x in v:
            rows = [[r['subject'], r['teacher'], r['items'], exam_of.get(r['subject'])] for r in x.get('lectures', [])]
            srcs.append({'s': x['source'], 'u': x['url'], 'L': rows})
        idx.append({'k': k, 'label': round_label(its[0]), 'y': int(y), 'm': int(m), 'g': int(g), 'kind': kind, 'src': srcs})
    OUT_INDEX.write_text(json.dumps({'checked': CHECKED, 'rounds': idx}, ensure_ascii=False, separators=(',', ':')) + '\n',
                         encoding='utf-8')
    print(f'+ {OUT_INDEX.relative_to(ROOT)}: 회차 {len(idx)}개, {OUT_INDEX.stat().st_size // 1024}KB')

if __name__ == '__main__':
    main()
