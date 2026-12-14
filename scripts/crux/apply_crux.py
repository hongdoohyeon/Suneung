#!/usr/bin/env python3
"""크럭스컨설팅 Crux Table(suneungcalc.com) 값으로 data/gradecuts.json 의 등급컷을 바꾼다.

입력: data/raw/crux/{exams,grade_cuts,elective_raw_cuts,unsupported}.tsv
      (scripts/crux/extract.py 가 Crux data.js 를 실행 없이 읽어 만든 표 — 값은 원문 문자열 그대로)
출력: data/gradecuts.json (Crux 로 바꾼 행에 source=crux-table, cruxExamKey, cruxFields)
      data/crux-elective-rawcuts.json (국어·수학 선택과목 행의 선택점수별 원점수 등급컷 — 상세 페이지 펼침 표)

규칙
- Crux 시험 키: <연도><월><sat|1st|2nd|3rd>. sat 연도 = 학년도, 학평 연도 = 시행연도.
- 표준점수컷 = 그 등급에 속하는 가장 낮은 표준점수, 백분위 = 그 표준점수의 백분위, 최고점 = 표의 최고 표준점수.
- 원점수컷: 원점수 표가 있는 과목은 그 등급에 속하는 가장 낮은 원점수.
  국어·수학 선택과목은 선택점수마다 컷이 달라서, 그 등급이 나올 수 있는 가장 낮은 총점을 대표값으로 싣고
  선택점수별 컷은 crux-elective-rawcuts.json 에 둔다.
- 선택과목이 정해지지 않은 국어·수학 전체 행(선택과목 시험)은 원점수컷을 바꾸지 않는다(cruxFields 에 rawCuts 없음).
- 해당 등급에 속하는 점수가 없으면(등급 공백) 그 칸은 null.
- 영어·한국사·제2외국어는 Crux data.js 에 없어 건드리지 않는다.
usage: python3 scripts/crux/apply_crux.py [--dry-run]
"""
from __future__ import annotations
import csv, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/crux"
SAT = {"june": 6, "sept": 9, "csat": 11}
GRADE_TYPE = {1: "1st", 2: "2nd", 3: "3rd"}
NAME = {"화법과작문": "화법과 작문", "언어와매체": "언어와 매체", "확률과통계": "확률과 통계", "생활과윤리": "생활과 윤리",
        "윤리와사상": "윤리와 사상", "정치와법": "정치와 법", "성공적인 직업 생활": "성공적인 직업생활",
        "수산·해운": "수산·해운 산업 기초", "물리Ⅰ": "물리학Ⅰ", "법과정치": "정치와 법"}
ELECTIVE_MAX = {"국어": 24, "수학": 26}
SOURCE_URL = "https://suneungcalc.com/"
DROP = ("rawCutSources", "rawCutAgreement", "rawCutSourceUrl", "rawCutSourceUrls", "rawCutStatus", "rawCutReason")


def tsv(name):
    with open(RAW / name, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def num(s: str):
    """원문 숫자 문자열 → int 또는 float (자릿수 그대로)."""
    return int(s) if s.lstrip("-").isdigit() else float(s)


def crux_key(c: dict) -> str | None:
    if c.get("typeGroup") == "suneung":
        m = SAT.get(c.get("type"))
        return f'{c["gradeYear"]}{m}sat' if m and c.get("month") == m else None
    if c.get("typeGroup") == "education" and c.get("studentGrade") in GRADE_TYPE and c.get("examYear"):
        return f'{c["examYear"]}{c["month"]}{GRADE_TYPE[c["studentGrade"]]}'
    return None


def main() -> int:
    dry = "--dry-run" in sys.argv
    exams = {r["exam_key"]: r for r in tsv("exams.tsv")}
    cuts = defaultdict(dict)
    for r in tsv("grade_cuts.tsv"):
        cuts[(r["exam_key"], r["subject"])][int(r["grade"])] = r
    el = defaultdict(lambda: defaultdict(dict))   # (exam, subject, elective) -> grade -> {선택점수: 총점컷}
    for r in tsv("elective_raw_cuts.tsv"):
        el[(r["exam_key"], r["subject"], r["elective"])][int(r["grade"])][int(r["elective_raw"])] = int(r["total_raw_cut"])
    unsup = {(r["exam_key"], r["subject"]) for r in tsv("unsupported.tsv")}

    path = ROOT / "data/gradecuts.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    detail, changed, skipped = {}, 0, defaultdict(int)
    for c in rows:
        k = crux_key(c)
        if not k or k not in exams:
            continue
        subj, sub = c.get("subject"), c.get("subSubject")
        if subj in ("영어", "한국사", "제2외국어"):
            continue
        if subj in ("국어", "수학"):
            cs = subj
        elif not sub:
            skipped["과목명 없음"] += 1; continue
        else:
            cs = NAME.get(sub, sub)
            if cs in ("통합사회", "통합과학") and (k, cs) not in cuts:
                cs = {"통합사회": "사회", "통합과학": "과학"}[cs] if (k, cs[2:]) in cuts else cs
        if (k, cs) in unsup or (k, cs) not in cuts:
            skipped["Crux 표 없음"] += 1; continue
        g = cuts[(k, cs)]
        elective = subj in ("국어", "수학") and exams[k]["has_electives"] == "1"
        std = [num(g[i]["std_cut"]) if i in g else None for i in range(1, 9)]
        pct = [num(g[i]["pct_at_std_cut"]) if i in g else None for i in range(1, 9)]
        fields = ["standardCuts", "standardPercentile", "highestStandardScore"]
        raw = None
        if not elective:
            raw = [num(g[i]["raw_cut"]) if i in g and g[i]["raw_cut"] != "" else None for i in range(1, 9)]
        elif sub:
            ch = NAME.get(sub, sub)
            table = el.get((k, cs, ch))
            if not table:
                skipped["선택과목 표 없음"] += 1; continue
            raw = [min(table[i].values()) if table.get(i) else None for i in range(1, 9)]
            emax = ELECTIVE_MAX[subj]
            cols = sorted({e for gr in table.values() for e in gr}, reverse=True)
            detail[str(c["id"])] = {"cruxExamKey": k, "subject": subj, "elective": ch, "electiveMax": emax,
                                   "electiveScores": cols,
                                   "cuts": [[table.get(i, {}).get(e) for e in cols] for i in range(1, 9)]}
        c["standardCuts"], c["standardPercentile"] = std, pct
        c["highestStandardScore"] = num(next(iter(g.values()))["highest_std"])
        if raw is not None:
            c["rawCuts"] = raw
            c["rawCutBasis"] = "crux_table"
            for f in DROP:
                c.pop(f, None)
            fields.insert(0, "rawCuts")
        c["source"] = "crux-table"
        c["cruxExamKey"] = k
        c["cruxFields"] = fields
        c["cruxSourceUrl"] = SOURCE_URL
        changed += 1
    print(f"Crux 로 바꾼 행 {changed} · 건너뜀 {dict(skipped)} · 선택과목 펼침 표 {len(detail)}")
    if not dry:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (ROOT / "data/crux-elective-rawcuts.json").write_text(
            json.dumps(detail, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
