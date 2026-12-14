#!/usr/bin/env python3
"""수능·평가원 모의평가(6월·9월·수능)의 선택과목 없는 국어/수학 묶음 행을 사이트에서 숨긴다.

2022학년도부터 국어·수학은 선택과목별 행(화작·언매·확통·미적분·기하)이 같은 시험의
표준점수컷을 모두 담고 있고, 묶음 행에는 원점수컷이 없어 내용이 겹친다.
행은 지우지 않고 hidden=true 만 단다(블로그 그림 등 내부 계산은 그대로 읽는다).
build-data.py 의 컷 매칭과 render-site.py 의 data/gradecut 분할은 hidden 행을 건너뛴다.
다시 돌려도 결과가 같다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "gradecuts.json"
REASON = "선택과목 행과 겹치는 국어/수학 묶음 행(원점수컷 없음)"


def is_bundle(c: dict) -> bool:
    return (c.get("typeGroup") == "suneung" and c.get("type") in ("june", "sept", "csat")
            and c.get("subject") in ("국어", "수학") and not c.get("subSubject")
            and (c.get("gradeYear") or 0) >= 2022)


def main() -> int:
    rows = json.loads(PATH.read_text(encoding="utf-8"))
    n = 0
    for c in rows:
        if is_bundle(c):
            c["hidden"] = True
            c["hiddenReason"] = REASON
            n += 1
    PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"숨긴 묶음 행 {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
