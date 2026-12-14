"""Extract Crux data.js into exact TSV tables and verify against the site's scoring logic
(reimplemented in Python from score-calculator.js / exam-config.js; no JS executed).
usage: python3 -I extract.py <data.js> <out_dir> <crux_transcribed.tsv>"""
import sys, os, csv, json
sys.path.insert(0, "/home/user/crux_parse")
from parse_data import load

DATA, OUT, TRANS = sys.argv[1:4]
d, comments = load(DATA)
SUBJ = {"국어": (76, 24), "수학": (74, 26)}
issues = []

def parse_key(k):
    t = k[-3:]; ym = k[:-3]; y = ym[:4]; m = ym[4:]
    return t, int(y), int(m)

def is_integrated(t, y, m):
    return (t == "1st" and y >= 2025 and not (y == 2025 and m == 3)) or (t == "2nd" and y >= 2026) \
        or (t == "3rd" and y >= 2027) or (t == "sat" and y >= 2028)

def has_electives(t, y, m):
    return not is_integrated(t, y, m) and t in ("3rd", "sat")

def num(x):
    try: return float(x)
    except ValueError: return None

def note_text(k, s, where, r):
    bad = [x for x in r if num(x) is None]
    if bad: issues.append(f"{k} {s} {where}: 숫자가 아닌 값 {r}")
    return not bad

def valid(v, mx, step=1, excl=()):
    return 0 <= v <= mx and abs(v / step - round(v / step)) < 1e-9 and v not in excl

def valid_part(v, mx):
    return valid(v, mx, 1, (1, mx - 1))

def to_std(coef, c, e):
    a, b, k = (float(x) for x in coef)
    return int(a * c + b * e + k + 0.5)  # JS parseInt(x+0.5) on positive finite numbers == trunc

HANDLES = []
def w(name):
    fh = open(os.path.join(OUT, name), "w", newline="", encoding="utf-8"); HANDLES.append(fh)
    return csv.writer(fh, delimiter="\t", lineterminator="\n")
f_exam = w("exams.tsv"); f_exam.writerow(["exam_key","type","crux_year","month","integrated","has_electives","subjects"])
f_raw = w("raw_scores.tsv"); f_raw.writerow(["exam_key","subject","raw","std","pct","grade"])
f_std = w("std_scores.tsv"); f_std.writerow(["exam_key","subject","std","pct","grade"])
f_coef = w("formulas.tsv"); f_coef.writerow(["exam_key","subject","elective","a_common","b_elective","c_const"])
f_cut = w("grade_cuts.tsv"); f_cut.writerow(["exam_key","subject","grade","std_cut","pct_at_std_cut","raw_cut","highest_std","basis"])
f_el = w("elective_raw_cuts.tsv"); f_el.writerow(["exam_key","subject","elective","grade","elective_raw","total_raw_cut","std_at_cut"])
f_un = w("unsupported.tsv"); f_un.writerow(["exam_key","subject","rows","note"])

summary = {"exams": 0, "subject_tables": 0, "raw_rows": 0, "std_rows": 0, "coef": 0, "unsupported": 0}
for k in sorted(d, key=lambda k: (parse_key(k)[0], parse_key(k)[1], parse_key(k)[2])):
    t, y, m = parse_key(k); integ = is_integrated(t, y, m); el = has_electives(t, y, m)
    f_exam.writerow([k, t, y, m, int(integ), int(el), "|".join(d[k].keys())]); summary["exams"] += 1
    for s, rows in d[k].items():
        nonempty = [r for r in rows if isinstance(r, list) and r]
        if nonempty and all(r == ["미지원"] * 3 for r in nonempty):
            f_un.writerow([k, s, len(rows), "미지원 자리표시"]); summary["unsupported"] += 1; continue
        summary["subject_tables"] += 1
        if s in SUBJ and el:
            coefs = rows[0]; std_rows = rows[1:]
            assert isinstance(coefs, dict), (k, s)
            for ch, cf in coefs.items():
                f_coef.writerow([k, s, ch, *cf]); summary["coef"] += 1
            stdmap = {}
            prev = None
            for r in std_rows:
                assert len(r) == 3, (k, s, r)
                f_std.writerow([k, s, *r]); summary["std_rows"] += 1
                if not note_text(k, s, f"표준점수행", r): continue
                sv = int(r[0]); stdmap[sv] = r
                if prev is not None:
                    if not (sv < int(prev[0])): issues.append(f"{k} {s} 표준점수 내림차순 아님 {prev[0]}->{sv}")
                    if float(r[1]) > float(prev[1]): issues.append(f"{k} {s} 백분위 역전 {prev}->{r}")
                    if int(r[2]) < int(prev[2]): issues.append(f"{k} {s} 등급 역전 {prev}->{r}")
                prev = r
            cmax, emax = SUBJ[s]
            # every attainable std must exist in the table, and every table std must be attainable
            attain = set()
            for ch, cf in coefs.items():
                for c in range(cmax + 1):
                    if not valid_part(c, cmax): continue
                    for e in range(emax + 1):
                        if not valid_part(e, emax): continue
                        sv = to_std(cf, c, e); attain.add(sv)
                        if sv not in stdmap: issues.append(f"{k} {s} {ch} 공통{c}+선택{e} -> 표준{sv} 표에 없음")
            extra = sorted(set(stdmap) - attain)
            if extra: issues.append(f"{k} {s} 어떤 조합으로도 안 나오는 표준점수 {extra}")
            hi = max(stdmap)
            for g in range(1, 9):
                cand = [sv for sv, r in stdmap.items() if int(r[2]) == g]
                if not cand: issues.append(f"{k} {s} {g}등급 표준점수 없음"); continue
                sc = min(cand)
                f_cut.writerow([k, s, g, sc, stdmap[sc][1], "", hi, "std-table"])
            for ch, cf in coefs.items():
                for e in range(emax, -1, -1):
                    if not valid_part(e, emax): continue
                    for g in range(1, 9):
                        best = None
                        for c in range(cmax + 1):
                            if not valid_part(c, cmax): continue
                            sv = to_std(cf, c, e); r = stdmap.get(sv)
                            if r and int(r[2]) <= g: best = (c + e, sv); break
                        # if common 0 already lands in a better grade than g, the cell is '-' in Crux Table
                        r0 = stdmap.get(to_std(cf, 0, e)) if valid_part(0, cmax) else None
                        better0 = r0 is not None and int(r0[2]) < g
                        if best and not (best[0] == e and better0): f_el.writerow([k, s, ch, g, e, best[0], best[1]])
        else:
            step = 0.5 if (s not in SUBJ and integ) else 1
            mx = 100 if s in SUBJ else 50
            if s in SUBJ: excl = (1, 99)
            elif integ: excl = (0.5, 1, 49, 49.5)
            else: excl = (1, 49)
            exp_len = int(mx / step) + 1
            if len(rows) != exp_len: issues.append(f"{k} {s} 행 수 {len(rows)} (예상 {exp_len})")
            byraw = {}
            for i, r in enumerate(rows):
                raw = mx - i * step
                rawtxt = f"{raw:g}"
                if r == []:
                    if valid(raw, mx, step, excl): issues.append(f"{k} {s} 원점수 {rawtxt}: 가능한 점수인데 빈 칸")
                    continue
                assert len(r) == 3, (k, s, i, r)
                if not valid(raw, mx, step, excl): issues.append(f"{k} {s} 원점수 {rawtxt}: 불가능한 점수인데 값 있음 {r}")
                f_raw.writerow([k, s, rawtxt, *r]); summary["raw_rows"] += 1
                if note_text(k, s, f"원점수 {rawtxt}", r): byraw[raw] = r
            ks = sorted(byraw, reverse=True)
            if not ks: issues.append(f"{k} {s} 숫자 행 없음"); continue
            for a, b in zip(ks, ks[1:]):
                ra, rb = byraw[a], byraw[b]
                if int(rb[0]) > int(ra[0]): issues.append(f"{k} {s} 표준 역전 {a}->{b}")
                if float(rb[1]) > float(ra[1]): issues.append(f"{k} {s} 백분위 역전 {a}->{b}")
                if int(rb[2]) < int(ra[2]): issues.append(f"{k} {s} 등급 역전 {a}->{b}")
            hi = byraw[ks[0]][0]
            for g in range(1, 9):
                cand = [rv for rv in ks if int(byraw[rv][2]) == g]
                if not cand: issues.append(f"{k} {s} {g}등급 원점수 없음"); continue
                rc = min(cand)
                f_cut.writerow([k, s, g, byraw[rc][0], byraw[rc][1], f"{rc:g}", hi, "raw-table"])

for fh in HANDLES: fh.close()
# cross-check 2027 수능 elective raw cuts with my transcription of the Crux Table image
names = {"화작": ("국어", "화법과 작문"), "언매": ("국어", "언어와 매체"), "확통": ("수학", "확률과 통계"), "미적": ("수학", "미적분"), "기하": ("수학", "기하")}
cols = {"국어": [24,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,0],
        "수학": [26,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,0]}
derived = {}
for r in csv.reader(open(os.path.join(OUT, "elective_raw_cuts.tsv"), encoding="utf-8"), delimiter="\t"):
    if r[0] == "202711sat": derived[(r[1], r[2], int(r[3]), int(r[4]))] = int(r[5])
cmp_total = cmp_same = 0; diffs = []
for line in open(TRANS, encoding="utf-8"):
    if line.startswith("#") or line.startswith("subject"): continue
    sub, g, cuts = line.rstrip("\n").split("\t")
    subj, ch = names[sub]
    for e, v in zip(cols[subj], cuts.split(",")):
        dv = derived.get((subj, ch, int(g), e))
        tv = None if v == "-" else int(v)
        if tv is None and dv is None: continue
        cmp_total += 1
        if tv == dv: cmp_same += 1
        else: diffs.append((sub, g, e, tv, dv))
summary.update(comments=comments, issues=len(issues), transcribed_cells=cmp_total, transcribed_match=cmp_same)
json.dump({"summary": summary, "issues": issues, "transcription_diffs": diffs}, open(os.path.join(OUT, "_checks.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False)); print("\n".join(issues[:60])); print("diffs", diffs[:40], len(diffs))
