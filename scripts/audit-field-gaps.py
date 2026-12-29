#!/usr/bin/env python3
"""'다른 회차엔 다 있는데 이 시험만 빠진 칸' 찾기 — 웹페이지와 통합 DB 양쪽.

2026-12 사용자 요청: 2027 수능에만 공식 채점 통계(점수 분포)가 빠져 있었는데 아무도 몰랐다.
앞으로 이런 빈칸이 생기면 바로 보이도록, 시험마다 '갖고 있는 것' 목록을 만들고 비슷한 시험끼리 비교한다.

비교 묶음: 같은 기관(typeGroup)·종류(type)·월·학년·과목·선택과목, 학년도만 다른 시험.
판정: 학년도가 가까운 이웃 최대 4개(±3년 안) 중 2개 이상, 그리고 3/4 이상이 가진 항목을 이 시험만 없으면 '빠짐'.

보는 항목
  DB  — exams.json 파일 주소(문제지·정답·해설·듣기·대본·짝수형), 미리보기 표지, answers.json 정답,
        gradecuts.json 등급컷 행과 열(원점수·표준점수·백분위·누적비율·표점 최고점),
        공식 통계 원천(평가원 점수 분포 score-distribution*.json, 교육청 edu-official.json, LEET 등 entrance-score-dist.json),
        오답률(wrong-rates.json), 이의신청(objections.json), 해설 글(data/exam-notes/{id}.html)
  웹  — 만들어진 exam-{id}.html 의 섹션(id 속성 전부를 자동 비교 — 새 섹션도 따로 등록할 필요 없음), 해설강의 카드 유무.
        웹 결과는 CI 가 마지막으로 렌더한 페이지 기준이다(소스만 고치고 렌더 전이면 DB 쪽에서만 채워진 것으로 보인다).

쓰는 법
  python3 scripts/audit-field-gaps.py                 # 요약(회차·항목별로 묶어서)
  python3 scripts/audit-field-gaps.py --detail        # 시험 id 까지
  python3 scripts/audit-field-gaps.py --since 2025    # 학년도 2025 이후 시험만 보고
  python3 scripts/audit-field-gaps.py --json out.json # 기계용 결과
  python3 scripts/audit-field-gaps.py --fail          # 빠진 칸이 있으면 종료 코드 1 (CI 차단용으로 쓰려면)
의도적으로 비운 칸은 data/field-gap-allow.json 에 {"exam id 또는 회차키": {"항목": "사유"}} 로 적는다.
"""
import argparse
import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

LABEL = {
    'db:questionUrl': '문제지 파일', 'db:answerUrl': '정답 파일', 'db:solutionUrl': '해설 파일',
    'db:listenUrl': '듣기 음원', 'db:scriptUrl': '듣기 대본', 'db:listenChapters': '듣기 문항 구간',
    'db:questionUrlEven': '짝수형 문제지', 'db:answerUrlEven': '짝수형 정답', 'db:preview': '시험지 미리보기 표지',
    'db:answers': '정답표(answers.json)', 'db:answersComplete': '정답표 빈칸 없음',
    'db:cut': '등급컷 행', 'db:cut.rawCuts': '등급컷 원점수', 'db:cut.standardCuts': '등급컷 표준점수',
    'db:cut.standardPercentile': '등급컷 백분위', 'db:cut.cumulativePercent': '등급별 누적비율',
    'db:cut.highestStandardScore': '표준점수 최고점',
    'db:officialStats': '공식 채점 통계(점수 분포·교육청 통계)', 'db:wrongRates': '오답률',
    'db:objections': '이의신청 기록', 'db:examNote': '과목 해설 글',
    'web:lectures': '해설강의 카드',
    'web:gradeDistTitle': '웹: 등급컷 섹션', 'web:offTitle': '웹: 공식 채점 통계 섹션', 'web:distTop': '웹: 점수 분포 그래프',
    'web:wrongTitle': '웹: 오답률 섹션', 'web:objections': '웹: 이의신청 섹션', 'web:examTabObj': '웹: 이의신청 탭',
    'web:examInsight': '웹: 이 시험 한눈에', 'web:cmpTitle': '웹: 최근 회차 비교', 'web:examBodyNote': '웹: 과목 해설 글',
    'web:previewQViewer': '웹: 시험지 미리보기', 'web:examListenMount': '웹: 듣기 탭',
    'web:examTabListen': '웹: 듣기 탭', 'web:examListenTab': '웹: 듣기 탭', 'web:listening': '웹: 듣기 탭',
    'web:relTitle': '웹: 관련 시험',
}
# 앞 항목이 없으면 뒤 항목은 당연히 없다 — 보고에서 뺀다
DEPENDS = {'db:answersComplete': 'db:answers', 'web:distTop': 'web:offTitle', 'web:examTabObj': 'web:objections',
           'db:cut.rawCuts': 'db:cut', 'db:cut.standardCuts': 'db:cut', 'db:cut.standardPercentile': 'db:cut',
           'db:cut.cumulativePercent': 'db:cut', 'db:cut.highestStandardScore': 'db:cut',
           'web:examListenTab': 'db:listenUrl', 'web:examTabListen': 'db:listenUrl', 'web:listening': 'db:listenUrl',
           'db:scriptUrl': 'db:listenUrl', 'db:listenChapters': 'db:listenUrl'}
# 웹 섹션 ↔ 그 섹션을 만드는 DB 원천. 둘 다 없으면 DB 쪽 하나로, 웹만 없으면 '렌더 대기'로 표시
WEB_OF_DB = {'web:offTitle': 'db:officialStats', 'web:wrongTitle': 'db:wrongRates', 'web:objections': 'db:objections',
             'web:examBodyNote': 'db:examNote', 'web:previewQViewer': 'db:preview'}
# 웹페이지 id 가운데 비교할 가치가 없는 것(머리·꼬리, 모든 페이지에 있는 틀). 나머지 id 는 전부 자동 비교.
WEB_IGNORE = {'main', 'backLink', 'moreSheet', 'reportBtn', 'examShareBtn', 'examMain', 'examSide', 'examHead',
              'examTitle', 'examCrumb', 'examChips', 'examActions', 'examFacts', 'examSeoIntro', 'examInfo',
              'examInfoTitle', 'srcTitle', 'examSubjects', 'examSetSideLink', 'examTabMain', 'examTabLec',
              'lectures', 'examBody', 'previewQ', 'previewQMeta', 'gradeDist', 'gradeDistBody', 'gradeDistHint',
              'gradeDistStats', 'examCompare'}


def load_build_data():
    spec = importlib.util.spec_from_file_location('build_data', ROOT / 'scripts' / 'build-data.py')
    mod = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, [sys.argv[0]]
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
    return mod


def full8(v) -> bool:
    return isinstance(v, list) and len(v) >= 8 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v[:8])


def db_features(it: dict, bd, match, answers, wrong, objections) -> set:
    f = set()
    for k in ('questionUrl', 'answerUrl', 'solutionUrl', 'listenUrl', 'scriptUrl', 'listenChapters',
              'questionUrlEven', 'answerUrlEven'):
        if it.get(k):
            f.add('db:' + k)
    if it.get('questionUrl'):
        try:
            if bd.preview_image_path(it['questionUrl'], ROOT):
                f.add('db:preview')
        except Exception:
            pass
    ans = answers.get(str(it['id']))
    if ans:
        f.add('db:answers')
        if not any('?' in str(a) for a in ans):
            f.add('db:answersComplete')
    cut = match(it)
    if cut:
        f.add('db:cut')
        for k in ('rawCuts', 'standardCuts', 'standardPercentile', 'cumulativePercent'):
            if full8(cut.get(k)):
                f.add('db:cut.' + k)
        if isinstance(cut.get('highestStandardScore'), (int, float)):
            f.add('db:cut.highestStandardScore')
    for fn in ('suneung_dist_html', 'edu_official_html', 'entrance_dist_html'):
        try:
            if getattr(bd, fn)(it):
                f.add('db:officialStats')
                break
        except Exception:
            pass
    try:
        if bd.wrong_rates_for(it):
            f.add('db:wrongRates')
    except Exception:
        pass
    if it.get('typeGroup') == 'suneung' and f"{it.get('gradeYear')}|{it.get('type')}" in objections:
        f.add('db:objections')
    if (ROOT / 'data' / 'exam-notes' / f"{it['id']}.html").exists():
        f.add('db:examNote')
    return f


def web_features(it: dict) -> set | None:
    p = ROOT / f"exam-{it['id']}.html"
    if not p.exists():
        return None
    t = p.read_text(encoding='utf-8', errors='ignore')
    ids = set(re.findall(r'\bid="([A-Za-z][\w-]*)"', t))
    f = {'web:' + i for i in ids if i not in WEB_IGNORE}
    if re.search(r'id="examBody"(?![^>]*\bhidden\b)', t):
        f.add('web:examBodyNote')
    i = t.find('id="lectures"')
    if i >= 0 and 'class="lec-c' in t[i:t.find('</section>', i)]:
        f.add('web:lectures')
    return f


def group_key(it: dict):
    return (it.get('typeGroup'), it.get('type'), it.get('month'), it.get('studentGrade'),
            it.get('subject'), it.get('subSubject'))


def round_label(it: dict) -> str:
    tg, typ = it.get('typeGroup'), it.get('type')
    sg = f" 고{it['studentGrade']}" if it.get('studentGrade') else ''
    return f"{it.get('gradeYear')}학년도 {tg}/{typ} {it.get('month')}월{sg}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--detail', action='store_true')
    ap.add_argument('--since', type=int, default=0, help='이 학년도 이후 시험만 보고')
    ap.add_argument('--json')
    ap.add_argument('--fail', action='store_true')
    ap.add_argument('--no-web', action='store_true', help='웹페이지(exam-*.html)는 보지 않음')
    a = ap.parse_args()

    bd = load_build_data()
    exams = [e for e in json.loads((ROOT / 'data/exams.json').read_text(encoding='utf-8'))
             if e.get('typeGroup') not in ('reference',)]
    match = bd.build_cut_matcher(bd._load_gradecuts())
    answers = json.loads((ROOT / 'data/answers.json').read_text(encoding='utf-8'))
    wrong = json.loads((ROOT / 'data/wrong-rates.json').read_text(encoding='utf-8')).get('exams', {})
    objections = json.loads((ROOT / 'data/objections.json').read_text(encoding='utf-8')).get('exams', {})
    allow_p = ROOT / 'data/field-gap-allow.json'
    allow = json.loads(allow_p.read_text(encoding='utf-8')) if allow_p.exists() else {}

    feats = {}
    for it in exams:
        f = db_features(it, bd, match, answers, wrong, objections)
        if not a.no_web:
            w = web_features(it)
            if w is not None:
                f |= w
        feats[it['id']] = f

    groups = defaultdict(list)
    for it in exams:
        if isinstance(it.get('gradeYear'), int):
            groups[group_key(it)].append(it)

    gaps = []   # (exam, feature, have, n)
    for items in groups.values():
        for it in items:
            if it['gradeYear'] < a.since:
                continue
            nb = sorted((o for o in items if o['id'] != it['id'] and o['gradeYear'] != it['gradeYear']
                         and abs(o['gradeYear'] - it['gradeYear']) <= 3),
                        key=lambda o: (abs(o['gradeYear'] - it['gradeYear']), -o['gradeYear']))[:4]
            if len(nb) < 2:
                continue
            counts = defaultdict(int)
            for o in nb:
                for ft in feats[o['id']]:
                    counts[ft] += 1
            mine = feats[it['id']]
            for ft, c in counts.items():
                if ft in mine or c < 2 or c * 4 < len(nb) * 3:
                    continue
                rk = f"{it['gradeYear']}|{it.get('typeGroup')}|{it.get('type')}|{it.get('month')}|{it.get('studentGrade') or ''}"
                if ft in allow.get(str(it['id']), {}) or ft in allow.get(rk, {}):
                    continue
                gaps.append((it, ft, c, len(nb)))

    missing = defaultdict(set)
    for it, ft, c, n in gaps:
        missing[it['id']].add(ft)
    shown = []
    for it, ft, c, n in gaps:
        m = missing[it['id']]
        if DEPENDS.get(ft) in m:
            continue
        if ft in WEB_OF_DB and WEB_OF_DB[ft] in m:
            continue
        if ft in WEB_OF_DB:   # DB 에는 있는데 웹에만 없음 = 다음 CI 렌더 때 채워질 것
            ft = ft + '@render'
        shown.append((it, ft, c, n))
    gaps = shown
    by_round = defaultdict(lambda: defaultdict(list))
    for it, ft, c, n in gaps:
        by_round[round_label(it)][ft].append(it)
    print(f"빠진 칸 {len(gaps)}개 · 시험 {len({g[0]['id'] for g in gaps})}개 · 회차 {len(by_round)}개"
          f"{f' (학년도 {a.since} 이후)' if a.since else ''}")
    order = sorted(by_round, key=lambda r: (-int(r.split('학년도')[0]), r))
    for r in order:
        print(f"\n■ {r}")
        for ft, its in sorted(by_round[r].items(), key=lambda kv: -len(kv[1])):
            subs = ', '.join(sorted({(i.get('subSubject') or i['subject']) for i in its}))
            lab = LABEL.get(ft.split('@')[0], ft.split('@')[0]) + (' — DB 에는 있음, 렌더 후 채워짐' if ft.endswith('@render') else '')
            line = f"  - {lab}: {len(its)}과목 ({subs})"
            if a.detail:
                line += ' · id ' + ' '.join(str(i['id']) for i in sorted(its, key=lambda i: i['id']))
            print(line)
    if a.json:
        Path(a.json).write_text(json.dumps([{'id': it['id'], 'round': round_label(it), 'subject': it['subject'],
                                              'subSubject': it.get('subSubject'), 'feature': ft,
                                              'label': LABEL.get(ft.split('@')[0], ft), 'neighborsWith': c, 'neighbors': n}
                                             for it, ft, c, n in gaps], ensure_ascii=False, indent=1), encoding='utf-8')
    return 1 if (a.fail and gaps) else 0


if __name__ == '__main__':
    sys.exit(main())
