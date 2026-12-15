"""Crux 표의 '최고점'은 원점수 만점일 때의 이론상 표준점수라서, 응시자가 적어 만점자가 없는
직탐에서는 실제 최고점보다 높게 나온다. 공식 도수분포(평가원·교육청)에서 실제 최고점이 확인되는
행만 그 값으로 바꾼다. 2022 수능 생명과학Ⅱ(20번 정정)는 손대지 않는다."""
import json, sys
sys.path.insert(0, '/home/user/work/audit')
P = 'data/gradecuts.json'
FIX = {1058: 85, 1401: 94, 1450: 88,
       5854: 84, 5855: 92, 5857: 75, 5858: 77, 5859: 89, 5861: 76,
       5862: 87, 5865: 83, 5866: 86, 5868: 75, 5869: 77, 5870: 81}
rows = json.load(open(P))
n = 0
for r in rows:
    if r.get('id') in FIX and r.get('source') == 'crux-table':
        r['highestStandardScore'] = FIX[r['id']]
        r['highestStandardScoreSource'] = 'official-distribution'
        n += 1
assert n == len(FIX), n
open(P, 'w').write(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
print('최고점 수정', n)
