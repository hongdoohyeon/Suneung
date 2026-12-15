#!/usr/bin/env python3
"""Crux Table 에는 있는데 data/gradecuts.json 에 맞는 행이 없던 표를, 사이트에 시험지 페이지가 있는 것만 새 행으로 넣는다.

2026-12-14 apply_crux.py 는 이미 있던 행의 값만 Crux 로 바꿨다. 그때 빠진 표(131개)는 대부분
- 직업탐구(공업 일반·농업 기초 기술 등): DB 에 과목 행이 없거나 과목명 없는 행만 있음
- 고3 4·5월 학평 탐구(2023.4·2024.5·2025.5): 옛 행이 typeGroup=suneung, type=apr(5월로 기록)로 들어가 있어
  2024·2025년 5월 시험 페이지(type=may)에 붙지 않았고, 2023년 4월은 메가스터디 값이 붙어 있었음
- 고1·고2 2023년 11월, 2026년 9월 국어·수학·통합사회·통합과학 등: 행 없음
이었다.

규칙
- 시험지 페이지(exams.json 항목)의 조인 키(curriculum, gradeYear, type, subject, subSubject, studentGrade)를 그대로 써서
  새 행을 만든다 → build-data.py build_cut_matcher 가 그 페이지에 붙인다(학평은 학년 있는 행이 학년 없는 옛 행보다 먼저).
- 그 페이지에 이미 Crux 행이 붙어 있으면 건드리지 않는다. 다른 출처 행이 붙어 있으면(2023년 4월 고3 탐구)
  옛 행은 그대로 두고 학년 있는 Crux 행을 더해 Crux 값이 보이게 한다(12-14 교체와 같은 방침).
- 값 계산은 apply_crux.py 와 같다(표준점수컷·백분위·최고점, 원점수표가 있는 과목은 원점수컷).
- 시험지 페이지가 없는 표(직탐 학평 농업 기초 기술·상업 경제·인간 발달 17개)도 DB 에 넣어 둔다(2026-12-15 사용자 요청,
  나중에 그 시험 자료를 넣을 예정). 같은 시험 키의 다른 시험지 항목에서 교육과정·학년도·시행연도·월·종류·학년을 따오고
  과목명은 Crux 이름을 쓴다. cruxNoExamPage=true 로 표시. 붙을 페이지가 없어 화면엔 안 나오고, 나중에 같은 조인 키로
  시험지 항목을 넣으면 그대로 붙는다. --list 로 목록을 본다.
- 다시 돌려도 결과가 같다: 같은 조인 키의 Crux 행이 있으면 값만 다시 쓴다.
usage: python3 scripts/crux/add_missing_rows.py [--dry-run] [--list]
"""
from __future__ import annotations
import json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_crux import NAME, SAT, GRADE_TYPE, SOURCE_URL, num, tsv  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JOIN = ("curriculum", "gradeYear", "type", "subject", "subSubject", "studentGrade")


def item_key(it: dict) -> str | None:
    tg = it.get("typeGroup")
    if tg == "education" and it.get("studentGrade") in GRADE_TYPE and it.get("examYear") and it.get("month"):
        return f'{it["examYear"]}{it["month"]}{GRADE_TYPE[it["studentGrade"]]}'
    if tg == "suneung" and SAT.get(it.get("type")) == it.get("month"):
        return f'{it["gradeYear"]}{it["month"]}sat'
    return None


def crux_subject(it: dict, k: str, cuts) -> str | None:
    subj, sub = it.get("subject"), it.get("subSubject")
    if subj in ("국어", "수학"):
        return subj
    if subj in ("영어", "한국사", "제2외국어") or not sub:
        return None
    cs = NAME.get(sub, sub)
    if cs in ("통합사회", "통합과학") and (k, cs) not in cuts and (k, cs[2:]) in cuts:
        cs = cs[2:]
    return cs


def matcher(rows):
    idx6, idx_none, idx = {}, {}, {}
    for c in rows:
        if c.get("hidden"):
            continue
        k = (c.get("curriculum"), str(c.get("gradeYear")), c.get("type"), c.get("subject"), c.get("subSubject"))
        idx.setdefault(k, c)
        idx6.setdefault(k + (c.get("studentGrade"),), c)
        if c.get("studentGrade") is None:
            idx_none.setdefault(k, c)

    def match(it):
        k = (it.get("curriculum"), str(it.get("gradeYear")), it.get("type"), it.get("subject"), it.get("subSubject"))
        if it.get("typeGroup") == "education":
            return idx6.get(k + (it.get("studentGrade"),)) or idx_none.get(k)
        return idx.get(k)
    return match


def main() -> int:
    dry, listing = "--dry-run" in sys.argv, "--list" in sys.argv
    exams = {r["exam_key"]: r for r in tsv("exams.tsv")}
    cuts = defaultdict(dict)
    for r in tsv("grade_cuts.tsv"):
        cuts[(r["exam_key"], r["subject"])][int(r["grade"])] = r
    unsup = {(r["exam_key"], r["subject"]) for r in tsv("unsupported.tsv")}
    full = defaultdict(float)
    for r in tsv("raw_scores.tsv"):
        if r["std"] not in ("", None):
            full[(r["exam_key"], r["subject"])] = max(full[(r["exam_key"], r["subject"])], float(r["raw"]))

    path = ROOT / "data/gradecuts.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    items = json.loads((ROOT / "data/exams.json").read_text(encoding="utf-8"))

    # 이미 Crux 행이 쓰는 표
    used = set()
    for c in rows:
        if c.get("source") == "crux-table" and c.get("cruxExamKey"):
            cs = crux_subject(c, c["cruxExamKey"], cuts)
            if cs:
                used.add((c["cruxExamKey"], cs))

    match = matcher(rows)
    by_join = {tuple(c.get(f) for f in JOIN): c for c in rows if c.get("source") == "crux-table"}
    pages = defaultdict(list)          # (crux key, subject) -> exam items
    by_exam = {}                       # crux key -> 같은 시험의 아무 시험지 항목(페이지 없는 표의 틀)
    for it in sorted(items, key=lambda x: x["id"]):
        k = item_key(it)
        if not k or k not in exams:
            continue
        if it.get("subject") == "직업탐구":
            by_exam.setdefault(k, it)
        cs = crux_subject(it, k, cuts)
        if cs and (k, cs) in cuts:
            pages[(k, cs)].append(it)

    next_id = max(c["id"] for c in rows) + 1
    added, updated, no_page = [], [], []
    todo = sorted(t for t in cuts if t not in unsup and t not in used)
    # 이번 스크립트가 이전에 넣은 행이 쓰는 표도 다시 계산한다
    todo += sorted({(c["cruxExamKey"], crux_subject(c, c["cruxExamKey"], cuts)) for c in rows
                    if c.get("cruxAddedBy") == "add_missing_rows"} - set(todo))
    for (k, cs) in todo:
        its = pages.get((k, cs), [])
        no_page_row = False
        if not its:
            no_page.append((k, cs))
            tpl = by_exam.get(k)
            if not tpl:
                continue
            its = [{**tpl, "id": None, "subject": "직업탐구", "subSubject": cs}]
            no_page_row = True
        g = cuts[(k, cs)]
        seen = set()
        for it in sorted(its, key=lambda x: x["id"] or 0):
            j = tuple(it.get(f) for f in JOIN)
            if j in seen:
                continue
            seen.add(j)
            cur = match(it)
            if cur is not None and cur.get("source") == "crux-table" and cur.get("cruxAddedBy") != "add_missing_rows":
                continue
            elective = it["subject"] in ("국어", "수학") and exams[k]["has_electives"] == "1"
            if elective:      # 선택과목 국어·수학은 apply_crux.py 몫(여기 해당 표 없음)
                continue
            raw = [num(g[i]["raw_cut"]) if i in g and g[i]["raw_cut"] != "" else None for i in range(1, 9)]
            vals = {
                "standardCuts": [num(g[i]["std_cut"]) if i in g else None for i in range(1, 9)],
                "standardPercentile": [num(g[i]["pct_at_std_cut"]) if i in g else None for i in range(1, 9)],
                "highestStandardScore": num(next(iter(g.values()))["highest_std"]),
            }
            fields = ["standardCuts", "standardPercentile", "highestStandardScore"]
            if any(v is not None for v in raw):
                vals["rawCuts"] = raw
                vals["rawCutBasis"] = "crux_table"
                fields.insert(0, "rawCuts")
            row = by_join.get(j)
            if row is None:
                row = {"curriculum": it.get("curriculum"), "gradeYear": it.get("gradeYear"), "examYear": it.get("examYear"),
                       "month": it.get("month"), "typeGroup": it.get("typeGroup"), "type": it.get("type"),
                       "subject": it.get("subject"), "subSubject": it.get("subSubject")}
                if it.get("studentGrade") is not None:
                    row["studentGrade"] = it["studentGrade"]
                row["id"] = next_id; next_id += 1
                rows.append(row); by_join[j] = row
                added.append((k, cs, it["id"], row["id"], cur.get("source") if cur else None))
            else:
                updated.append((k, cs, it["id"], row["id"]))
            fm = full.get((k, cs))
            row.update(vals)
            if fm:
                row["fullScore"] = int(fm) if fm == int(fm) else fm
            row["source"] = "crux-table"
            row["cruxExamKey"] = k
            row["cruxFields"] = fields
            row["cruxSourceUrl"] = SOURCE_URL
            row["cruxAddedBy"] = "add_missing_rows"
            if no_page_row:
                row["cruxNoExamPage"] = True
            else:
                row.pop("cruxNoExamPage", None)

    print(f"새 행 {len(added)} · 다시 쓴 행 {len(updated)} · 시험지 페이지 없는 표 {len(no_page)}(DB 에는 넣음)")
    print(f"  그중 다른 출처 컷을 대신하는 행 {sum(1 for a in added if a[4])}")
    if listing:
        for a in added:
            print("  +", *a)
        for n in no_page:
            print("  - 페이지 없음", *n)
    if not dry:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
