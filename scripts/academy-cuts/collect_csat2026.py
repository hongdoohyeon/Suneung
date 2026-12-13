#!/usr/bin/env python3
"""2027학년도 수능(2026-11-19 시행) 입시기관 확정 등급컷을 data/raw/academy-cuts/{ebsi,megastudy,etoos,jongro,daesung}.json 에 합친다.

scripts/academy-cuts/ 에 두고 로컬에서 돌린다 (collect_sep2026.py 와 같은 틀, scraper_edu 필요).
  - EBSi   irecord 202611193 (탐구·직탐 원점수. 국어·수학은 EBSi가 원점수를 내지 않음)
  - 이투스 report/exam/20261119/sub14.asp (탐구 원점수. 국어·수학 원점수 칸은 비어 있음)
  - 종로   examResult/ex20261119 (국·수·탐구 원점수, 공식 표점 역산)
  - 대성   groupNo 452 (국·수 원점수는 'A-B' 범위 — collect_daesung.parse 규칙으로 정수화)
  - 메가스터디 역대 등급컷 공개(total_rankCut, 로그인 불필요)의 2026.11.19 수능: 사회·과학 탭만 넣음.
    국어·수학은 공통 표준점수만 있고 선택과목 원점수가 없다 (풀서비스 안내: 성적 발표 후 국·수 원점수 범위 미제공). 직탐 없음.
수집 뒤: python3 scripts/academy-cuts/consensus.py && python3 scripts/academy-cuts/apply_consensus.py

2026-12-13 에 같은 값을 브라우저로 읽어 옮긴 사본: suneung-gradecuts-2027/raw/*.json (build_csat2026.py)
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import collect_oct2026 as O  # noqa: E402
import collect_sep2026 as S  # noqa: E402

O.Y, O.M = 2026, 11
S.IRECORD = "202611193"
S.ETOOS_URL = "https://www.etoos.com/report/exam/20261119/sub14.asp?Grd=3"
JONGRO_DATE = "20261119"
DAESUNG_GROUP = 452


def megastudy():
    """collect_oct2026.megastudy 와 같은 ajax. 고3 수능 회차의 사회(2)·과학(3) 탭만 읽는다."""
    base = "https://www.megastudy.net/Entinfo/total_rankCut"
    hdr = {"User-Agent": "Mozilla/5.0", "Referer": base + "/main.asp", "Content-Type": "application/x-www-form-urlencoded"}

    def post(path, body):
        req = O.urllib.request.Request(f"{base}/{path}", data=body.encode(), headers=hdr)
        return O.urllib.request.urlopen(req, timeout=30).read().decode("cp949", "replace")

    out = []
    lst = post("main_examNm_ax.asp", "grdFlg=3")
    for seq, y, mo, d, typ in O.re.findall(r"fncSelExamSeq\((\d+),'\d+',\d+\);\">\s*(\d{4})\.(\d{2})\.(\d{2})\s+(\S+)\s*<", lst):
        if (int(y), int(mo), int(d)) != (2026, 11, 19) or not typ.startswith("수능"):
            continue
        for tab, area in ((2, "사회탐구"), (3, "과학탐구")):
            h = O.html.fromstring(post("main_examRankCut_ax.asp", f"examSeq={seq}&tabNo={tab}"))
            for tb in h.xpath('//table[@class="tb_basic"]'):
                name = "".join(tb.xpath('.//th[@class="sb_th"]/text()')).strip()
                rows = [[c.text_content().strip() for c in tr.xpath("./td")] for tr in tb.xpath(".//tbody/tr")]
                by = {x[0].replace("등급", ""): x for x in rows if x}
                if not name or not by:
                    continue
                get = lambda gr, j: O.to_int(by[gr][j]) if gr in by and j < len(by[gr]) else None
                top = {"raw": get("만점", 1), "std": get("만점", 2), "pct": get("만점", 3)} if "만점" in by else None
                out.append(O.record("megastudy", 2026, 11, 3, area, name, [get(str(x), 1) for x in range(1, 9)],
                                    [get(str(x), 2) for x in range(1, 9)], [get(str(x), 3) for x in range(1, 9)],
                                    top=top, url=base + "/main.asp"))
            time.sleep(0.15)
    return out


def jongro():
    u, t = O.J.fetch(JONGRO_DATE, 3)
    return O.J.parse(t, JONGRO_DATE, 3, u)


def daesung():
    out = []
    for relm in O.D.AREA:
        t = O.D.fetch(DAESUNG_GROUP, relm)
        if t is not None:
            ex = O.D.exam_of(t)
            if ex and ex == (O.Y, O.M, 3):
                out += O.D.parse(t, relm, f"{O.D.BASE}?groupNo={DAESUNG_GROUP}&examRelm={relm}")
        time.sleep(0.15)
    return out


if __name__ == "__main__":
    e, tables = S.ebsi()
    S.merge("ebsi", e)
    S.merge("megastudy", megastudy())
    S.merge("etoos", S.etoos(tables))
    S.merge("jongro", jongro())
    S.merge("daesung", daesung())
