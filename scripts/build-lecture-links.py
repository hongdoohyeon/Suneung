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

- 메가스터디: 회차별 해설강의 페이지(/Entinfo/.../Explain/Explain_ex.asp?seq=N). 메가스터디는 올해 회차만
  남겨 둔다(2026-12-28 확인: 고3 2027학년도 7회, 고1·2 2026년 4회씩). data/raw/lectures/megastudy.json.
  키는 '시험 선택' 목록 날짜로 정한다('추후 공개'·'9월 중순 공개'는 준비중으로 뺀다).
- EBSi: 시험·과목마다 강좌 페이지(data/raw/lectures/ebsi.json). 학평은 시험 이름의 월로 맞춘다.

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
RAW = {'대성마이맥': ROOT / 'data/raw/lectures/daesung.json', '이투스': ROOT / 'data/raw/lectures/etoos.json',
       '메가스터디': ROOT / 'data/raw/lectures/megastudy.json'}
RAW_EBSI = ROOT / 'data/raw/lectures/ebsi.json'
RAW_YT = ROOT / 'data/raw/lectures/youtube.json'
RAW_GED = ROOT / 'data/raw/lectures/ged.json'
GED_CHANNEL = 'https://www.youtube.com/@gumstart'   # 검스타트(신지원에듀) 공식 채널 — gumstart.sinjiwonedu.co.kr 가 링크
# 유튜브는 기관 공식 채널만(재업로드·개인 채널 제외). 채널마다 기관 칸 이름
YT_NAME = {'theMEGASTUDY': '메가스터디 유튜브', 'THE JONGRO': '종로학원 유튜브', '대성마이맥': '대성마이맥 유튜브', '이투스 채널': '이투스 유튜브',
           'EBSi 고교 기출의 모든 것': 'EBSi 유튜브'}
YT_TEACHER = '강사 채널 유튜브'     # 강사 본인 채널(정병훈·정석준 등 최초풀이) — 카드 아래엔 '강사 채널'로 보인다(2027-01-01)
YT_VIDEO = re.compile(r'^https://www\.youtube\.com/(watch\?v=[\w-]{11}|playlist\?list=[\w-]+)$')
YT_CHANNEL = re.compile(r'^https://www\.youtube\.com/@[\w.-]+$')
EBSI_LIST = 'https://www.ebsi.co.kr/ebs/xip/xipc/previousPaperList.ebs?targetCd=D{g}00'   # 학년별 기출문제 목록(회차 전체 보기)
EBSI_COURSE = re.compile(r'^https://www\.ebsi\.co\.kr/ebs/lms/lmsx/retrieveSbjtDtl\.ebs\?courseId=S\d+$')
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
CHECKED = '2026-12-29'

# 사이트 회차 키와 기관 시행월이 다른 회차. 2023 고3 '4월 학력평가'는 2023-05-10 에 시행됐다
# (EBSi 시리즈 목록 '2023학년도 고3 4월 학력평가' 시행 2023-05, 대성·이투스 5.10). 사이트는 2023-04-g3 로 둔다.
KEY_ALIAS = {'2023-05-g3': '2023-04-g3'}


_ROMAN = {'I': 'Ⅰ', 'II': 'Ⅱ', '1': 'Ⅰ', '2': 'Ⅱ', 'Ⅰ': 'Ⅰ', 'Ⅱ': 'Ⅱ'}
_SCI = ('물리학', '화학', '생명과학', '지구과학')
_RENAME = {'사회문화': '사회·문화', '정치와법': '정치와법', '생활과윤리': '생활과윤리', '윤리와사상': '윤리와사상',
           # 직업탐구는 사이트 표기(띄어쓰기 포함)로
           '성공적인직업생활': '성공적인 직업생활', '농업기초기술': '농업 기초 기술', '공업일반': '공업 일반',
           '상업경제': '상업 경제', '수산해운산업기초': '수산·해운 산업 기초', '수산·해운산업기초': '수산·해운 산업 기초',
           '인간발달': '인간 발달'}
AREA_ORDER = ['국어', '수학', '영어', '한국사', '통합사회', '통합과학',
              '생활과윤리', '윤리와사상', '한국지리', '세계지리', '동아시아사', '세계사', '경제', '정치와법', '법과정치', '사회·문화',
              '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '지구과학Ⅱ',
              # 검정고시
              '사회', '과학', '도덕', '실과', '기술·가정', '정보', '체육', '음악', '미술']


def norm_subject(raw: str) -> str:
    """기관 페이지 과목 이름 → 사이트 표기. 모르는 이름은 공백만 빼고 그대로."""
    s = re.sub(r'\s+', '', raw or '')
    s = re.sub(r'^(사회|과학)>', '', s)
    s = re.sub(r'\(필수과목\)$', '', s)          # EBSi '성공적인 직업 생활(필수과목)'          # 메가스터디 표기 예: 사회 > 생활과윤리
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


def subject_key(name: str) -> str:
    """과목 맞추기용 키 — 띄어쓰기를 뺀 사이트 표기."""
    return re.sub(r'\s+', '', name or '')


def page_subject_keys(it: dict) -> set:
    """상세 페이지 한 장이 받아들일 강의 과목 키."""
    return {subject_key(norm_subject(x)) for x in (it.get('subject'), it.get('subSubject')) if x}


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
                if src == '메가스터디' and name in ('사회', '과학') and not page['key'].endswith('g3'):
                    name = '통합' + name            # 고1·2 메가스터디 3월 화면은 통합사회·통합과학을 '사회'·'과학'으로 적는다
                for t in subj.get('teachers') or []:
                    if not t.get('name'):
                        continue
                    # 준비중(아직 안 올라온) 강의는 넣지 않는다 — 다시 모으면 올라온 것만 들어온다
                    items = [i['title'].strip() for i in t.get('items') or [] if i.get('title') and i.get('ready')]
                    if not items:
                        continue
                    row = {'subject': name, 'teacher': t['name'].strip(), 'items': items}
                    tu = t.get('teacher_url')
                    if tu and re.match(r'^https://www\.etoos\.com/teacher/main\.asp\?teacher_id=\d+$', tu):
                        row['teacherUrl'] = tu
                    rows.append(row)
            rows.sort(key=lambda r: subject_rank(r['subject']))     # 같은 과목 안 순서는 기관 화면 순서 그대로
            out[(src, page['key'])] = {'url': page['url'], 'rows': rows}
    return out


def load_ebsi() -> dict:
    """{key: [row]} — EBSi 는 시험·과목마다 강좌 페이지가 따로 있어 줄마다 그 주소(url)를 단다.
    강사 칸의 '[연합]'(여러 강사가 함께 맡은 강좌)은 '(연합 강좌)'로 옮긴다. 제작완료가 아니거나 강의 수가 0이면 넣지 않는다."""
    out: dict = {}
    if not RAW_EBSI.exists():
        return out
    for c in json.loads(RAW_EBSI.read_text(encoding='utf-8')).get('courses', []):
        if c.get('status') != '제작완료' or not EBSI_COURSE.match(c.get('course_url') or ''):
            continue
        m = re.match(r'(\d+)\s*/\s*(\d+)', c.get('lectures') or '')
        if not m or int(m.group(1)) == 0 or not c.get('held') or not c.get('teacher'):
            continue
        y, mo = map(int, c['held'].split('-'))
        lm = re.search(r'고\d\s*(\d{1,2})월\s*(?:학력평가|모의평가)', c.get('exam_label') or '')
        if lm:      # 학평은 시험 이름의 월로 맞춘다(2023 고3 4월 학평은 5월, 고1·2 11월 학평은 12월에 시행)
            mo = int(lm.group(1))
        names = [n.strip() for n in c.get('teachers') or [] if n and n.strip()]
        if names:   # 연합 강좌 중 강좌 페이지에서 강사 목록을 읽은 것은 모두 적는다
            t = ', '.join(names)
        else:
            t = re.sub(r'^\[연합\]\s*(.+)$', r'\1 (연합 강좌)', c['teacher'].strip())
        row = {'subject': norm_subject(c.get('subject')), 'teacher': t, 'items': [f'강의 {int(m.group(1))}개'],
               'url': c['course_url']}
        out.setdefault(key(y, mo, int(c['grade'])), []).append(row)
    for v in out.values():
        v.sort(key=lambda r: subject_rank(r['subject']))
    return out


YT_PART = [('최초풀이', r'최초\s*(?:손)?풀이'), ('총평', r'총평'), ('가형', r'가형|\(가\)'), ('나형', r'나형|\(나\)'),
           ('수학Ⅰ', r'수학\s*(?:Ⅰ|I|1)(?![IⅠl\d부])'), ('수학Ⅱ', r'수학\s*(?:Ⅱ|II|2)(?![I\d부])'), ('전문항', r'전\s*문항'), ('주요문항', r'주요\s*문항'), ('공통', r'공통'),
           ('미적분', r'미적분'), ('확률과 통계', r'확률과\s*통계|확통'), ('기하', r'기하'),
           ('언어와 매체', r'언어와\s*매체|언매'), ('화법과 작문', r'화법과\s*작문|화작'), ('독서', r'독서'), ('문학', r'문학'),
           ('듣기', r'듣기'), ('독해', r'독해'), ('1교시', r'1\s*교시'), ('2교시', r'2\s*교시'),
           ('전반부', r'전반부'), ('초반부', r'초반부'), ('중반부', r'중반부'), ('후반부', r'후반부'),
           ('객관식', r'객관식'), ('주관식', r'주관식'), ('고난도 문항', r'고난도\s*문항')]


def yt_parts(title: str) -> str:
    """영상 제목에서 다루는 부분(총평·공통·미적분·독서·21번 …)만 뽑아 '강의' 칸에 쓴다. 없으면 '해설강의'.
    제목 단어를 그대로 쓰고 새로 지어내지 않는다."""
    t = re.sub(r'^(\s*\[[^\]]*\]\s*)+', '', title)
    parts = [name for name, pat in YT_PART if re.search(pat, t)]
    parts += [re.sub(r'\s+', ' ', m.group(0)) for m in re.finditer(r'오답률\s*Top\s*\d+(?:\s*~\s*\d+)?', t)]
    # '(1, 2, 4, …, 29번)'처럼 쉼표로 늘어놓은 번호 목록의 끝 번호는 그 영상이 다루는 범위가 아니라서 뺀다
    # 단, '16~18, 19~21번'처럼 범위만 늘어놓은 목록은 통째로 쓴다
    parts += [re.sub(r'\s*,\s*', ', ', m.group(0)) for m in re.finditer(r'\d+~\d+(?:\s*,\s*\d+~\d+)+번', t)]
    parts += [m.group(0) for m in re.finditer(r'\d+(?:~\d+)?번', t) if not re.search(r'[,:]\s*$', t[:m.start()])
              and not re.search(r'\d+~\d+(?:\s*,\s*\d+~\d+)+$', t[:m.end() - 1])]
    parts += [f'{m.group(1)}부' for m in re.finditer(r'\(([1-6])\)', t)]
    parts += [f'{m.group(1)}부' for m in re.finditer(r'(?<![\d~])([1-6])\s*부(?!터)', t)]
    seen: list = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return ', '.join(seen) if seen else '해설강의'


YT_LANG = ('독일어', '프랑스어', '스페인어', '중국어', '일본어', '러시아어', '아랍어', '베트남어', '한문')


def load_youtube() -> dict:
    """{(source, key): {'url': 채널 주소, 'rows': [row]}} — 영상마다 한 줄, 줄 주소 = 영상 주소.
    과목이 하나로 정해지지 않는 영상(제목에 물리·지구과학만 있고 Ⅰ/Ⅱ 없음 등)은 넣지 않는다."""
    out: dict = {}
    if not RAW_YT.exists():
        return out
    for v in json.loads(RAW_YT.read_text(encoding='utf-8')).get('videos', []):
        src = YT_TEACHER if v.get('official') == 'teacher' else YT_NAME.get(v.get('channel'))
        if not src or v.get('official') not in ('institution', 'teacher') or not YT_VIDEO.match(v.get('url') or '') \
                or not YT_CHANNEL.match(v.get('channel_url') or '') or not re.match(r'^\d{4}-\d{2}$', v.get('held') or ''):
            continue
        subj = norm_subject(re.sub(r'\(.*$', '', v.get('subject') or ''))
        if subj not in AREA_ORDER and subj not in YT_LANG:
            continue
        y, mo = map(int, v['held'].split('-'))
        g = int(v.get('grade') or 3)
        title = yt_parts(v.get('title') or '')
        teacher = (v.get('teacher') or '').strip()
        if not teacher or (teacher == v.get('channel') and v.get('official') != 'teacher'):
            teacher = src.replace(' 유튜브', '')
        if not title:
            continue
        x = out.setdefault((src, key(y, mo, g)), {'url': v['channel_url'], 'rows': []})
        if any(r['subject'] == subj and r['teacher'] == teacher and r['items'] == [title] for r in x['rows']) \
                and title != '해설강의':
            continue      # 같은 강사가 같은 부분을 다시 올린 영상은 한 줄만
        x['rows'].append({'subject': subj, 'teacher': teacher, 'items': [title], 'url': v['url']})
    for x in out.values():
        sort_parts(x['rows'])
    return out


def sort_parts(rows: list) -> None:
    """과목 순서 → 같은 과목 안에선 강사가 처음 나온 순서 → 같은 강사의 1부·2부는 번호 순."""
    first: dict = {}
    for i, r in enumerate(rows):
        first.setdefault((r['subject'], r['teacher']), i)
    def part(r):
        m = re.search(r'(\d)부', ' '.join(r['items']))
        return int(m.group(1)) if m else 0
    rows.sort(key=lambda r: (subject_rank(r['subject']), first[(r['subject'], r['teacher'])], part(r)))


def ged_key(year: int, rnd: int, curriculum: str) -> str:
    return f'{year}-ged{rnd}-{curriculum}'


def load_ged() -> dict:
    """검정고시: 검스타트 공식 유튜브의 회차별 기출 해설 영상만(문항 하나짜리 쇼츠·유료 EBS 패키지·로그인 필요 자료 제외)."""
    out: dict = {}
    if not RAW_GED.exists():
        return out
    for v in json.loads(RAW_GED.read_text(encoding='utf-8')).get('items', []):
        if v.get('source') != '검스타트 유튜브' or v.get('kind') or v.get('free') != 'yes' or not v.get('subject') \
                or not YT_VIDEO.match(v.get('url') or '') or v.get('curriculum') not in ('초졸', '중졸', '고졸') \
                or not v.get('year') or v.get('round') not in (1, 2):
            continue
        row = {'subject': norm_subject(v['subject']), 'teacher': (v.get('teacher') or '').strip() or '검스타트',
               'items': [yt_parts(v.get('title') or '')], 'url': v['url']}
        out.setdefault(ged_key(int(v['year']), int(v['round']), v['curriculum']), []).append(row)
    for rows in out.values():
        sort_parts(rows)
    return out


def round_label(it: dict) -> str:
    t, gy, ey, m = it.get('type'), it.get('gradeYear'), it.get('examYear'), it.get('month')
    if it.get('typeGroup') == 'ged':
        return f'{it.get("examYear")}년 제{str(it.get("type"))[-1]}회 {it.get("curriculum")} 검정고시'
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

    for k, rows in load_ebsi().items():
        rounds.setdefault(k, []).append({'source': 'EBSi', 'url': EBSI_LIST.format(g=k[-1]), 'lectures': rows})

    mega = json.loads(RAW['메가스터디'].read_text(encoding='utf-8')) if RAW['메가스터디'].exists() else {'pages': []}
    for page in mega['pages']:
        if page.get('status') == 'ok':
            rounds.setdefault(page['key'], []).append({'source': '메가스터디', 'url': page['url']})

    for (src, k), x in sorted(load_youtube().items()):
        rounds.setdefault(k, []).append({'source': src, 'url': x['url'], 'lectures': x['rows']})

    for k, rows in load_ged().items():
        rounds.setdefault(k, []).append({'source': '검스타트 유튜브', 'url': GED_CHANNEL, 'lectures': rows})

    # 같은 기관이면 공식 유튜브를 인강 사이트보다 먼저(사용자 요청 2026-12-29: 유튜브가 보기 편함)
    order = {'EBSi 유튜브': -1, 'EBSi': 0, '메가스터디 유튜브': 1, '메가스터디': 2, '대성마이맥 유튜브': 3, '대성마이맥': 4,
             '이투스 유튜브': 5, '이투스': 6, '종로학원 유튜브': 7, '검스타트 유튜브': 8, YT_TEACHER: 9}
    lectures = load_lectures()
    n_rows = 0
    for k, v in rounds.items():
        v.sort(key=lambda x: order.get(x['source'], 10))
        for x in v:
            if x['source'] == 'EBSi' or x['source'].endswith(' 유튜브'):
                n_rows += len(x['lectures'])
                continue
            got = lectures.get((x['source'], k))
            if got and got['url'] == x['url'] and got['rows']:      # 같은 주소를 연 기록만 붙인다
                x['lectures'] = got['rows']
                n_rows += len(got['rows'])
    for a, b in KEY_ALIAS.items():
        if a in rounds:
            rounds.setdefault(b, [])
            have = {x['source'] for x in rounds[b]}
            rounds[b] += [x for x in rounds.pop(a) if x['source'] not in have]
            rounds[b].sort(key=lambda x: order.get(x['source'], 9))
    out = {
        '_meta': {
            'description': '상세 페이지 해설강의 탭(회차 단위). 키 = 시행연도-월-g학년. lectures = 그 회차 페이지에 보인 과목·강사·강의.',
            'checked': CHECKED,
            'build': 'python3 scripts/build-lecture-links.py',
            'note': '링크만 건다(영상·이미지 가져오지 않음). 확인한 날 올라와 있던 강의만 넣는다(준비중 제외).',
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
        elif tg == 'ged' and it.get('type') in ('ged_1', 'ged_2') and it.get('curriculum'):
            by_round.setdefault(ged_key(int(it['examYear']), int(it['type'][-1]), it['curriculum']), []).append(it)
            continue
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
        if its[0].get('typeGroup') == 'ged':
            y, m, g, kind = its[0]['examYear'], its[0]['month'], 0, '검정고시'
        else:
            y, m, g = re.match(r'(\d+)-(\d+)-g(\d)', k).groups()
            kind = {'csat': '수능', 'june': '모평', 'sept': '모평'}.get(its[0].get('type'), '학평') \
                if its[0].get('typeGroup') == 'suneung' else '학평'
        srcs = []
        for x in v:
            rows = [[r['subject'], r['teacher'], r['items'], exam_of.get(subject_key(r['subject'])), r.get('url')]
                    for r in x.get('lectures', [])]
            srcs.append({'s': x['source'], 'u': x['url'], 'L': rows})
        idx.append({'k': k, 'label': round_label(its[0]), 'y': int(y), 'm': int(m), 'g': int(g), 'kind': kind, 'src': srcs})
    OUT_INDEX.write_text(json.dumps({'checked': CHECKED, 'rounds': idx}, ensure_ascii=False, separators=(',', ':')) + '\n',
                         encoding='utf-8')
    print(f'+ {OUT_INDEX.relative_to(ROOT)}: 회차 {len(idx)}개, {OUT_INDEX.stat().st_size // 1024}KB')

if __name__ == '__main__':
    main()
