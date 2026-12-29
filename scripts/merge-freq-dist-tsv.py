#!/usr/bin/env python3
"""공식 표준점수 도수분포를 손으로 옮긴 TSV → data/score-distribution-archive.json 에 합친다.

입력: data/raw/kice/freq-dist-tsv/{csat,june,sept}_{학년도}/{과목}.tsv  (SOURCE.md 에 출처)
  한 줄 = 표준점수, 남자, 여자, 계, 누적(계). 마지막 줄 TOTAL 남자합 여자합 계합.
검산(하나라도 틀리면 그 회차 전체를 넣지 않고 실패): 남+여=계, 누적, 합계.
같은 (학년도, 종류, 과목, 선택과목) 항목이 이미 있으면 바꾼다(여러 번 돌려도 결과 같음).
build-freq-dist-archive.py 가 끝날 때도 이 스크립트를 부른다(로컬 원본에 없는 회차를 잃지 않도록).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/raw/kice/freq-dist-tsv"
OUT = ROOT / "data/score-distribution-archive.json"
MONTH = {"csat": 11, "june": 6, "sept": 9}
SOCIAL = {"생활과윤리", "윤리와사상", "한국지리", "세계지리", "동아시아사", "세계사", "경제", "정치와법", "사회·문화"}
SCIENCE = {"물리학Ⅰ", "화학Ⅰ", "생명과학Ⅰ", "지구과학Ⅰ", "물리학Ⅱ", "화학Ⅱ", "생명과학Ⅱ", "지구과학Ⅱ"}
VOC = {"성공적인직업생활", "농업기초기술", "공업일반", "상업경제", "수산·해운산업기초", "인간발달"}


def classify(name: str):
    n = re.sub(r"\s+", "", name).replace("II", "Ⅱ").replace("I", "Ⅰ")
    if n in ("국어", "수학"):
        return n, None
    if n in SOCIAL:
        return "사회탐구", n
    if n in SCIENCE:
        return "과학탐구", n
    if n in VOC:
        return "직업탐구", n
    raise ValueError(f"모르는 과목: {name}")


def read_tsv(path: Path) -> dict:
    dist, cum, tm, tf, total = {}, 0, 0, 0, None
    prev = None
    for ln, line in enumerate(path.read_text(encoding="utf-8").strip().splitlines(), 1):
        c = line.split("\t")
        if c[0] == "TOTAL":
            total = list(map(int, c[1:4]))
            continue
        s, m, f, t, cu = map(int, c)
        if prev is not None and s >= prev:
            raise ValueError(f"{path.name}:{ln} 점수 순서")
        if m + f != t:
            raise ValueError(f"{path.name}:{ln} 남+여≠계")
        cum += t
        if cum != cu:
            raise ValueError(f"{path.name}:{ln} 누적 불일치 {cum}≠{cu}")
        prev, tm, tf = s, tm + m, tf + f
        dist[str(s)] = {"male": m, "female": f}
    if total != [tm, tf, cum]:
        raise ValueError(f"{path.name}: 합계 불일치 {total}≠{[tm, tf, cum]}")
    return dist


def main() -> int:
    rows = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    added = 0
    for d in sorted(p for p in SRC.iterdir() if p.is_dir()) if SRC.exists() else []:
        m = re.match(r"(csat|june|sept)_(\d{4})$", d.name)
        if not m:
            continue
        typ, gy = m.group(1), int(m.group(2))
        new = []
        for t in sorted(d.glob("*.tsv")):
            subj, sub = classify(t.stem)
            new.append({"gradeYear": gy, "examYear": gy - 1, "month": MONTH[typ], "type": typ,
                        "subject": subj, "subSubject": sub, "distribution": read_tsv(t)})
        key = lambda r: (r.get("gradeYear"), r.get("type"), r.get("subject"), r.get("subSubject"))
        at = {key(r): i for i, r in enumerate(rows)}
        for r in new:   # 있던 항목은 그 자리에서 바꾸고, 없던 항목은 뒤에 붙인다(기존 순서 유지)
            if key(r) in at:
                rows[at[key(r)]] = r
            else:
                rows.append(r)
        added += len(new)
        print(f"{d.name}: {len(new)}개 과목")
    OUT.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{added}건 합침 → {OUT.relative_to(ROOT)} (전체 {len(rows)}건)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
