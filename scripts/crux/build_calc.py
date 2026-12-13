#!/usr/bin/env python3
"""시험 상세 '내 점수 계산기' 데이터 — 크럭스컨설팅 Crux Table(suneungcalc.com) 표로 만든다.

입력: data/raw/crux/{exams,formulas,std_scores,raw_scores,unsupported}.tsv (scripts/crux/extract.py 산출물, 원문 그대로)
      data/gradecuts.json (scripts/crux/apply_crux.py 가 source=crux-table·cruxExamKey 를 단 행)
출력: data/crux-calc/{시험키}.json — 그 시험의 과목별 계산표 (상세 페이지가 첫 입력 때 한 번 받는다)
      data/crux-calc/index.json   — 등급컷 행 id → [시험키, Crux 과목명, 선택과목] (build-data.py 가 계산기 칸을 넣을 때 씀)

계산 방식은 Crux 계산기(score-calculator.js)와 같다.
- 국어·수학 선택과목 시험: 표준점수 = parseInt(a·공통 + b·선택 + c + 0.5), 백분위·등급은 표준점수표에서 찾는다.
  공통·선택 원점수는 0~만점 정수, 1점과 (만점-1)점은 나올 수 없는 점수.
- 그 밖의 과목: 원점수표에서 바로 찾는다. 표에 없는 점수(빈 행)와 Crux 가 막는 점수(1·99, 1·49, 0.5·1·49·49.5)는 나올 수 없는 점수.
값은 원문 문자열 그대로(백분위 자릿수 유지). 숫자 아닌 값('표본부족' 등)은 싣지 않는다.
usage: python3 scripts/crux/build_calc.py [--check]
"""
from __future__ import annotations
import csv, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/crux"
OUT = ROOT / "data/crux-calc"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_crux import NAME, crux_key  # noqa: E402  같은 시험키·과목명 규칙을 쓴다

SPLIT = {"국어": (76, 24), "수학": (74, 26)}


def tsv(name):
    with open(RAW / name, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def isnum(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def coef(s: str):
    return int(s) if s.lstrip("-").isdigit() else float(s)


def build() -> tuple[dict, dict]:
    exams = {r["exam_key"]: r for r in tsv("exams.tsv")}
    unsup = {(r["exam_key"], r["subject"]) for r in tsv("unsupported.tsv")}
    out: dict = defaultdict(dict)

    formulas = defaultdict(dict)
    for r in tsv("formulas.tsv"):
        formulas[(r["exam_key"], r["subject"])][r["elective"]] = [coef(r["a_common"]), coef(r["b_elective"]), coef(r["c_const"])]
    stds = defaultdict(dict)
    for r in tsv("std_scores.tsv"):
        if isnum(r["std"]) and isnum(r["pct"]) and r["grade"].isdigit() and int(r["std"]) > 0:
            stds[(r["exam_key"], r["subject"])][r["std"]] = [r["pct"], int(r["grade"])]
    for (k, s), co in formulas.items():
        cm, em = SPLIT[s]
        out[k][s] = {"kind": "split", "commonMax": cm, "electiveMax": em, "coef": co,
                     "std": stds.get((k, s), {})}

    raws = defaultdict(dict)
    for r in tsv("raw_scores.tsv"):
        if (r["exam_key"], r["subject"]) in unsup:
            continue
        raws[(r["exam_key"], r["subject"])][r["raw"]] = r
    for (k, s), rows in raws.items():
        if s in out[k]:
            continue
        step = 0.5 if any("." in x for x in rows) else 1
        mx = max(float(x) for x in rows)
        mx = int(mx) if mx == int(mx) else mx
        excluded = ([0.5, 1, mx - 1, mx - 0.5] if step == 0.5 else [1, mx - 1])
        n = int(round(mx / step)) + 1
        table = []
        for i in range(n):
            v = mx - i * step
            key = str(int(v)) if v == int(v) else str(v)
            r = rows.get(key)
            if r is None or v in excluded or not (isnum(r["std"]) and isnum(r["pct"]) and r["grade"].isdigit()):
                table.append(None)
            else:
                table.append([int(r["std"]), r["pct"], int(r["grade"])])
        while table and table[-1] is None:   # 맨 아래 빈 행 정리(0점 표가 없는 과목)
            table.pop()
        out[k][s] = {"kind": "raw", "max": mx, "step": step, "rows": table}

    # 등급컷 행 → 계산표
    rows = json.loads((ROOT / "data/gradecuts.json").read_text(encoding="utf-8"))
    index = {}
    for c in rows:
        if c.get("source") != "crux-table":
            continue
        k = c.get("cruxExamKey") or crux_key(c)
        subj, sub = c.get("subject"), c.get("subSubject")
        if subj in ("국어", "수학"):
            cs = subj
        else:
            cs = NAME.get(sub, sub)
            if cs in ("통합사회", "통합과학") and cs not in out.get(k, {}):
                cs = {"통합사회": "사회", "통합과학": "과학"}[cs]
        t = out.get(k, {}).get(cs)
        if not t:
            continue
        el = None
        if t["kind"] == "split" and sub:
            el = NAME.get(sub, sub)
            if el not in t["coef"]:
                continue
        index[str(c["id"])] = [k, cs, el]
    # 등급컷 행이 가리키는 시험만 내보낸다
    used = {v[0] for v in index.values()}
    return {k: v for k, v in out.items() if k in used}, index


def dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"


def main() -> int:
    check = "--check" in sys.argv
    tables, index = build()
    files = {f"{k}.json": dump({"exam": k, "subjects": v}) for k, v in sorted(tables.items())}
    files["index.json"] = dump(dict(sorted(index.items(), key=lambda kv: int(kv[0]))))
    if check:
        bad = [n for n, s in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != s]
        extra = sorted(p.name for p in OUT.glob("*.json") if p.name not in files) if OUT.exists() else []
        if bad or extra:
            print(f"crux-calc 가 원본과 다름: {bad[:5]}{' …' if len(bad) > 5 else ''} 남는 파일 {extra[:5]}")
            return 1
        print(f"crux-calc OK · 시험 {len(tables)} · 등급컷 행 {len(index)}")
        return 0
    OUT.mkdir(exist_ok=True)
    for p in OUT.glob("*.json"):
        if p.name not in files:
            p.unlink()
    for n, s in files.items():
        (OUT / n).write_text(s, encoding="utf-8")
    kinds = defaultdict(int)
    for v in tables.values():
        for t in v.values():
            kinds[t["kind"]] += 1
    print(f"crux-calc: 시험 {len(tables)} · 과목표 {dict(kinds)} · 등급컷 행 {len(index)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
