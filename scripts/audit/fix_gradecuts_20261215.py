"""2026-12-15 등급컷 전수검사 후 정리 (테스트 브랜치용).

1) 1년 밀린 옛 학평 행(typeGroup=suneung, type=apr/jul/oct) 삭제 — 같은 시험의 education 행이 이미 있음.
   2023년 4월·2024년 5월·2025년 5월 고3 영어·한국사는 절대평가 education 행으로 대신 넣음.
2) 페이지와 이름이 달라 안 붙던 행 이름 맞추기 (예: 수산·해운 → 수산·해운 산업 기초).
3) 어느 페이지에도 안 붙는 중복 행 삭제. 페이지 행에 없는 값(표준점수 등)은 먼저 옮겨 담음.
4) 소규모 직탐 8등급컷 복사 오류 4건을 평가원 표준점수 도수분포로 고침.
5) 표준점수 최고점이 공식 분포 최고점과 다른 소규모 과목 행을 공식값으로 고침.
6) 2015년 3월 고2 한국사의 0으로 채워진 표준점수·백분위 삭제.
"""
import json, re, sys, importlib.util
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('bd', ROOT / 'scripts' / 'build-data.py')
bd = importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
P = ROOT / 'data' / 'gradecuts.json'
g = json.loads(P.read_text(encoding='utf-8'))
items = json.loads((ROOT / 'data' / 'exams.json').read_text(encoding='utf-8'))
dry = '--dry-run' in sys.argv
log = {}
byid = {r['id']: r for r in g}
drop = set()

# 1) 옛 학평 행
old = [r for r in g if r.get('typeGroup') == 'suneung' and r.get('type') in ('apr', 'jul', 'oct')]
drop |= {r['id'] for r in old}
nid = max(r['id'] for r in g) + 1
new_rows = []
for ey, mo, ty, gy in ((2023, 4, 'apr', 2024), (2024, 5, 'may', 2025), (2025, 5, 'may', 2026)):
    for subj, raw, fs in (('영어', [90, 80, 70, 60, 50, 40, 30, 20], 100), ('한국사', [40, 35, 30, 25, 20, 15, 10, 5], 50)):
        if any(r.get('typeGroup') == 'education' and r.get('examYear') == ey and r.get('month') == mo and r.get('subject') == subj
               and r.get('studentGrade') == 3 for r in g):
            continue
        new_rows.append({'curriculum': '2015', 'gradeYear': gy, 'examYear': ey, 'month': mo, 'typeGroup': 'education',
                         'type': ty, 'subject': subj, 'subSubject': None, 'rawCuts': raw, 'absolute': True,
                         'source': 'absolute-standard', 'fullScore': fs, 'id': nid, 'studentGrade': 3})
        nid += 1
log['옛 학평 행 삭제'] = len(old); log['절대평가 행 추가'] = len(new_rows)

# 2)·3) 이름 불일치·중복
m = bd.build_cut_matcher([r for r in g if r['id'] not in drop])
used = {}
for it in items:
    c = m(it)
    if c: used.setdefault(c['id'], it)
def nz(s):
    s = re.sub(r'[\s·]', '', s or '').replace('물리학', '물리').replace('산업기초', '').replace('법과정치', '정치와법')
    if s.endswith('Ⅰ') and not re.search(r'(물리|화학|생명과학|지구과학)Ⅰ$', s):
        s = s[:-1]
    return s
K4 = lambda r: (r.get('curriculum'), str(r.get('gradeYear')), r.get('type'), r.get('subject'))
itk = {}
for it in items:
    if it.get('typeGroup') in ('suneung', 'education'):
        itk.setdefault(K4(it), []).append(it)
FIELDS = ('standardCuts', 'rawCuts', 'highestStandardScore', 'standardPercentile', 'cumulativePercent')
renamed = merged = dup = 0
for r in g:
    if r['id'] in drop or r['id'] in used or r.get('hidden') or r.get('cruxNoExamPage'):
        continue
    cands = [it for it in itk.get(K4(r), []) if nz(it.get('subSubject')) == nz(r.get('subSubject'))
             and (r.get('typeGroup') != 'education' or r.get('studentGrade') in (None, it.get('studentGrade')))]
    if not cands:
        continue
    shown = [m(it) for it in cands]
    if all(c is None for c in shown):
        names = {it.get('subSubject') for it in cands}
        if len(names) == 1:
            r['subSubject'] = names.pop(); renamed += 1
        continue
    for c in shown:
        if c is None:
            continue
        for f in FIELDS:
            if c.get(f) is None and r.get(f) is not None:
                c[f] = r[f]; merged += 1
    drop.add(r['id']); dup += 1
log['이름 맞춤'] = renamed; log['중복 삭제'] = dup; log['중복에서 옮긴 값'] = merged

# 4) 소규모 직탐 8등급컷 (평가원 도수분포 기준)
for rid, v in ((3554, 35), (3556, 36), (1736, 35), (960, 31)):
    sc = byid[rid]['standardCuts']
    assert sc[7] in (37, 40), (rid, sc)
    sc[7] = v
log['8등급컷 수정'] = 4

# 5) 표준점수 최고점 → 공식 분포 최고점
HI = {1998: 164, 5744: 79, 5754: 82, 5759: 72, 5807: 81, 5809: 71, 5741: 96, 5751: 86, 5811: 72, 5837: 73,
      302: 88, 614: 81, 5805: 89, 5780: 89, 1449: 76, 5782: 94}
for rid, v in HI.items():
    r = byid[rid]; assert r['highestStandardScore'] > v, (rid, r['highestStandardScore'])
    r['highestStandardScore'] = v
    r['highestStandardScoreSource'] = 'official-distribution'
log['최고점 수정'] = len(HI)

# 6) 0으로 채운 표준점수
r = byid[5660]; assert r['standardCuts'] == [0] * 8
r.pop('standardCuts'); r.pop('standardPercentile', None)
log['0값 삭제'] = 1

out = [r for r in g if r['id'] not in drop] + new_rows
print(log, '행 수', len(g), '->', len(out))
if not dry:
    P.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
