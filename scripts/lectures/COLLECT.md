# 해설강의 다시 모으기

기관 페이지는 스크립트로 그려져 단순 HTML 요청으로는 강사 목록이 안 보인다. 브라우저로 열어 화면에 보이는 그대로 옮긴다(로그인·클릭 재생 없이).
모은 원본은 `data/raw/lectures/{daesung,etoos,ebsi,megastudy}.json`, 다음 `python3 scripts/build-lecture-links.py` 로 `data/lecture-links.json`·`data/lecture-index.json` 을 만든다.
준비중 강의는 넣지 않으므로, 기관이 올린 뒤 다시 모으면 그때 들어온다. 링크만 확인할 땐 `python3 scripts/check-lecture-links.py`.

## 대성마이맥·이투스 (회차 페이지 하나에 강사 목록)
- 주소: `data/lecture-links.json` 의 각 회차 `url` (대성 `HmockAnalysisExamCommentary.ds?groupNo=N&gtab=1`, 이투스 `report/exam/YYYYMMDD/sub6.asp?Grd=3`)
- 원본 형식(pages 한 항목): `{key, url, status: ok|empty|error, page_title, subjects: [{subject, group, teachers: [{name, teacher_url?, items: [{title, ready}]}]}]}`
  - 대성: 과목 제목(h3) 아래 강사 이름, 강의 줄마다 `PLAY` 버튼이면 ready true, `준비중` 이면 false
  - 이투스: 영역(h2) 아래(사회·과학·제2외는 과목 문단) 강사 링크(teacher_id), '총평'과 강의 줄, `준비중` 표시면 false
- 새 회차: 대성 groupNo 는 `data/raw/academy-cuts/daesung.json` 에서, 이투스 시행일은 `scripts/build-lecture-links.py ETOOS_DATES` 에 추가.

## EBSi (시험·과목마다 강좌 페이지)
- '학/모평 해설강의' 시리즈 페이지: `https://www.ebsi.co.kr/ebs/pot/potg/retrieveSeriesSubjectList.ebs?seriesGrpId=PKG_0410&seriesId=PRO_2027` — 시험 선택 상자를 바꿔 가며 읽는다. 학년은 상단 예비 고2·고1 전환.
- 강좌마다: 제목 `[2027학년도 대학수학능력시험 해설] 국어`, 주소 `.../retrieveSbjtDtl.ebs?courseId=S…`, 강사(`[연합]최서희` 형식), `강의 수 6/6`, 상태(`제작완료`)
- 원본 형식(courses 한 항목): `{title, course_url, grade, exam_label, held: "YYYY-MM", subject, teacher, lectures, status, found_on}`
- 학평 '2026학년도 고3 10월 학력평가' 의 학년도는 시행 연도, 수능·모평 '2027학년도' 는 수능 학년도(시행 연도 + 1).
- 연합 강좌(`[연합]이름`)는 강좌 페이지 강사 목록을 읽었으면 `teachers: [이름, …]` 를 더 적는다. 있으면 모두 보이고, 없으면 `이름 (연합 강좌)`.
- 2023 고3 '4월 학력평가'(5월 시행)·고1·2 '11월 학력평가'(12월 시행)처럼 시행월과 이름 월이 다르면 이름의 월로 회차를 맞춘다.

## 메가스터디 (회차 페이지 하나에 강사 목록, 올해 회차만)
- 고3: 풀서비스 `Exam_main.asp?seq=N` 위 메뉴의 '해설강의' → `/Entinfo/2027_jungsi/exam/exam_common_new/Explain/Explain_ex.asp?seq=N` (수능은 `2027_jiwon`)
- 고1·2: `/Entinfo/exam/2026/exam_common_new/Explain/Explain_ex.asp?seq=N&grade=1|2`
- 형식은 대성·이투스와 같다(pages, key 는 시험 선택 목록 날짜). 링크 글자가 '추후 공개'·'○월 중순 공개' 로 시작하면 ready false.
- 지난해 회차 페이지는 메가스터디가 내려 둔다(2026학년도 주소는 입시정보 첫 화면으로 돌아감). 새 학년도에 다시 모으면 그 해 것만 남는다 — 지난 원본은 지우지 말고 둔다.
