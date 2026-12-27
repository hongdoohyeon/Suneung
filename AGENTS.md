# AGENTS.md — suneung-site (kicegg.com)

한국 기출(수능·평가원·학평·논술·검정고시) 아카이브 정적 사이트. **운영·빌드 모두 로컬 비종속**(2026-06-19 끊음). 운영=GitHub Pages(정적) + Cloudflare Worker(릴리즈 PDF 프록시) + GitHub Releases(PDF). 로컬 꺼도 사이트는 살아 있다.

## 빌드·갱신 (가장 중요)
- **`data/exams.json`이 단일 진실원본.** 사이트는 이걸로 렌더된다. 직접 편집하거나 `scripts/_add_*.py`로 추가.
- **로컬에서 `scripts/render-site.py`를 돌리지 마라.** OG 이미지 9,390장이 매 빌드 전수 재생성(build-data.py가 `og/` wipe)되는데, 맥/ubuntu의 libjpeg·freetype 차이로 바이트가 달라져 9,390장 churn이 난다. **렌더는 CI에 위임한다.**
- **갱신 플로**: source만 수정 → `git push origin main` → `.github/workflows/build.yml`이 ubuntu에서 `render-site.py` 실행 → 산출물(HTML·OG·sitemap·feed·split) 자동 커밋(`[skip ci]`) → `indexnow-submit.py`로 네이버 통보. Pages가 배포.
  - 트리거 source 경로: `data/exams.json`, `data/gradecuts.json`, `scripts/render-site.py`, `scripts/build-data.py`, `exam.html`, `exam-set.html`, `fonts/**`.
- **봇 커밋이 푸시되므로 다음 작업 전 반드시 `git pull`.**
- **2단계 배포(2026-10)**: Cloudflare 가 `?v=토큰` 자산을 1년(immutable) 캐시해서, 새 토큰과 새 내용이 한 번에 나가면 GitHub Pages 의 배포 직후 옛 파일이 새 토큰 주소에 붙박인다(10-06 style.css 사고 — 휴대폰 높이 조정이 라이브에 안 보임). 그래서 build.yml 은 ① 렌더 결과를 옛 토큰 그대로 커밋·푸시 → ② `scripts/wait-assets-live.py` 가 바뀐 자산이 라이브에서 저장소와 같은 내용인지 확인(+2분) → ③ `version-assets.py` 로 토큰을 바꿔 두 번째 봇 커밋. **봇 커밋이 두 개 생기는 게 정상.** 그래도 라이브가 옛 내용이면: 아무 JS 에 주석 한 줄 바꿔 푸시(토큰 재발급).
- **`build.yml` 자체를 수정한** 커밋은 GitHub가 그 push에서 트리거하지 않는다 → `gh workflow run build --repo hongdoohyeon/Suneung --ref main`으로 1회 수동 디스패치(또는 API `POST /repos/.../actions/workflows/build.yml/dispatches {"ref":"main"}`).
- 데이터만 GitHub 웹 UI에서 고쳐도 CI가 갱신한다(맥 불필요).

## 검증
- CI `validate.yml`: `validate-exams.mjs`(schema·중복·외부호스트) + `regen-exam-splits.py --check`. **github.com 외부호스트 경고는 hwp 직링크라 정상**(차단 사유 아님).
- 로컬에서 검증만: `node scripts/validate-exams.mjs && python3 scripts/regen-exam-splits.py --check`.
- **validate 가 빨간불이면 다음 작업 전에 먼저 고친다.** 2026-11-14~23 PDF 매니페스트 누락(215개)으로 열흘 내내 실패했는데, 실패 메일만 쌓이고 그 사이 들어간 오류가 가려졌다. PDF 를 올린 커밋에서 `validate-pdf-pages.py --update` 를 빠뜨리지 말 것.

## 등급컷 원점수 갱신 (2026-11 exam-12736 '9모 수학 1컷 88' 제보 이후)
- 평가원은 원점수 컷을 내지 않는다 → 원점수는 입시기관 표 합의값. 원본 `data/raw/academy-cuts/{ebsi,megastudy,etoos,jongro,daesung}.json` → `scripts/academy-cuts/consensus.py` → `apply_consensus.py`(로컬 전용, kice_archive 공식 분포 대조).
- **공식 발표 당일에 넣는 원점수는 임시값**(`rawCutBasis: academy_consensus_estimate` — 발표 전 기관 추정 곡선 역산). 2027 9모는 이 값이 확정표보다 1~10점 낮은 채 두 달 남았다. 기관 확정표가 올라오면(보통 발표 후 1~3일) 수집기(`collect_sep2026.py`·`collect_oct2026.py` 를 본떠 회차별로) → consensus → apply 를 돌린다. apply 는 임시값을 기관 2곳 이상(또는 EBSi·메가 단독)이면 덮는다.
- CI `check_consensus_gap.py`: 기관 전원 일치 합의값이 사이트와 다르면 실패, 임시값이 시행 후 45일 넘으면 경고.
- EBSi 는 국어·수학 원점수를 내지 않는다(공식 표점만) → 국·수 선택과목은 이투스(sub14)·대성(groupNo)·메가(로그인 필요)에서.

## 새 파일 자료 추가
- PDF는 `gh release upload {tag} *.pdf`로 GitHub 릴리즈에 올린다. **자산명 ASCII만(한글 불가)**. 워커가 `discover_release_tags()`로 자동 인덱싱.
- **워커는 .hwp 거부** → hwp는 GitHub 릴리즈 직링크로 서빙(원본 그대로, 변환 금지 — 깨짐).
- 자산 URL = `{WORKER}/{tag}/{asset}?name={한글파일명}`. WORKER = `https://suneung-files.hdh061224.workers.dev`.
- 릴리즈당 1,000자산 한도.
- **화면에 나가는 파일 주소는 `https://kicegg.com/files/{tag}/{asset}`**(2026-10, 구글이 PDF 가치를 kicegg.com 에 쌓도록). Worker `kicegg-files`(`cloudflare/files-proxy`, 라우트 `kicegg.com/files/*`)가 서비스 바인딩으로 `suneung-files` 에 그대로 넘긴다(캐시 공유). **exams.json 에는 workers.dev 주소를 그대로 둔다** — 미리보기 해시·검증·분할 JSON 기준. 내보낼 때만 바꾼다: 파이썬 `build-data.py public_files()`(상세·회차 HTML, render-site 의 허브·sets·홈·feed), 브라우저 `lib/dom.js publicFileUrl`(safeUrl 안, app.js safeUrl 도). 기존 workers.dev 주소도 계속 동작. 배포: `cd cloudflare/files-proxy && npx wrangler deploy`.

## 구조·자산
- 산출물: `exam-{id}.html`(9,390 SSG)·`exam-set-*.html`·허브(`nonsul-*`/`suneung-*`/`hakpyeong-*`)·`essay.html`·`ged.html`·`sets.html`·`sitemap*.xml`·`feed.xml`·`data/exam/{id}.json`(split, exam.js가 우선 fetch).
- OG 폰트: `fonts/SUITE-Regular.ttf`(OFL 동봉 `fonts/OFL-SUITE.txt`). build-data.py `_BUNDLED_OG_FONT`(번들 우선·시스템 폴백).
- IndexNow: `scripts/indexnow-submit.py`(인자 없으면 직전 커밋 변경분, `--all`이면 사이트맵 전수 백필). 키 = repo의 `.indexnow-key`/`{key}.txt`. 엔드포인트 `https://searchadvisor.naver.com/indexnow`.
- 데이터 재현: 검정고시 = `data/sources/ged_*.json`(`_add_ged.py`가 repo 우선 읽음). 수능/학평 bulk = `~/Workspace/kice_archive/*.db`(from-scratch 재빌드 때만, **평소 불필요** — exams.json이 커밋된 원본).

## 캐시 토큰 함정
- `archive.html`·`app.js`·`state.js`가 `config.js`·`state.js`·`data/exams.json`을 `?v=YYYYMMDDx` 토큰으로 로드(JS import도 토큰 달고 감). **데이터/탭 추가 후 토큰을 안 올리면 아카이브에 안 보인다**(CDN이 옛 버전 캐시). 세 파일의 토큰을 새 날짜로 범프.
- 아카이브 탭은 `config.js` TAB_CONFIG가 아니라 **archive.html 정적 버튼**으로 하드코딩 → 새 탭은 양쪽 다 추가.

## 프론트엔드 구조 (2026-09 개편)
- **본문 글꼴 = SUITE**(2026-10). 통째 파일(536KB) 대신 **사이트 글자 빈도순 조각** `lib/vendor/suite/subset/SUITE-{s0,h1..h5}.woff2` + 가운뎃점 한 자 `middot.woff2`(SUITE 점은 폭이 넓어 Pretendard 글리프) — `style.css` 의 `suite-subsets` 블록(unicode-range)이 페이지에 나오는 글자의 조각만 받게 한다(보통 페이지 글꼴 ~180~290KB). 다시 만들기: `python3 scripts/build-suite-subsets.py`(fonttools·brotli, 원본은 `lib/vendor/suite/SUITE-Variable-2.0.4.woff2`). 새 글자가 늘어도 안 돌리면 '나머지' 조각(h4·h5)에서 받아질 뿐 깨지지 않는다. Pretendard CSS 는 SUITE 에 없는 글자 폴백으로 계속 비동기 로드. 숫자는 Geist Mono(`lib/vendor/geist-mono`).
- **제목 굵기·자간은 `:root` 변수 4개**(`--h1-weight/--h1-track` 페이지 h1, `--h2-weight/--h2-track` 섹션·카드 제목, 2026-10 = 700/-.02em · 650/-.01em). 새 제목 규칙도 숫자 대신 이 변수로. 탭·버튼·칩 글자는 `--ui-weight`(600), 선택된 탭·헤더 메뉴는 `--ui-weight-strong`(650), 배지·태그는 `--badge-weight`(650).
- **스타일은 `style.css` 하나**(라이트/다크 토큰 · 기관 배지 `tg-{typeGroup}` · 난이도 `tier--1~5`). 학사 일정만 `style-calendar.css` 추가. 색은 반드시 토큰(`var(--…)`)으로 — 다크 모드가 깨진다.
- **`lib/site-prefs.js`** 는 모든 페이지 `<head>` 에서 동기 로드(CSP상 인라인 불가): 테마(`kicegg:theme`), 스포일러 방지(`kicegg:spoiler`, 기본 켜짐 → `html[data-spoiler="on"]` 이면 `.spoil-val` 흑백 블러), 모바일 메뉴, `.hscroll` 가장자리 흐림.
- **헤더·푸터 마크업**은 원본 페이지(index/archive/exam/exam-set/calendar/about/privacy/terms/404)와 `render-site.py`(허브·sets) 두 곳에 있다. 메뉴를 바꾸면 양쪽 다.
- **난이도 5단계** = `build-data.py compute_exam_scores()`: 같은 기관·교육과정·과목·학년 묶음 안 백분위(표본 5회 미만은 없음). 기준은 묶음 단위로 하나 — 표준점수 최고점(`gradecuts.json highestStandardScore`, 묶음 회차 80% 이상에 있을 때) → 없으면 1등급 원점수 컷, 영어는 1등급 비율. 표점 최고점 출처 = kice_archive `score_stats.max_std`(EBSi 출처 국어·수학 선택과목 행은 백분위가 잘못 들어가 있어 1등급 표점보다 낮으면 버림). 상세 SSG 와 `data/archive/cuts.json`(기출검색 표) 이 같은 값을 쓴다.
- **홈 첫 화면 미리 그리기(2026-10, 모바일 속도)**: CI 가 render-site 다음에 `scripts/prerender-home.py` 로 헤드리스 크롬(`--dump-dom`)을 돌려 index.html 의 `<!-- prerender:{meta,filter,results}:start/end -->` 구간(archive.html 에 표시)을 실제 화면으로 바꿔 끼운다. app.js 는 표 HTML 지문(`htmlSig`)이 같으면 DOM 을 갈아끼우지 않아 첫 표시(LCP)가 다시 잡히지 않는다. 검색어·필터 주소 키(`STATE_PARAMS`, site-prefs.js 에도 같은 목록)가 있으면 미리 그린 목록은 숨기고 스켈레톤. 빌드 중 GA·CF 비콘은 크롬 host-resolver 로 막는다. 표 마크업을 바꿔도 따로 할 일 없음(같은 코드가 그림).
- **첫 화면(/) = 기출검색.** `index.html` 은 빌드 산출물 — `render-site.py render_home()` 이 `archive.html` 을 복사해 index 의 검색엔진용 머리글(제목·설명·canonical·JSON-LD)만 유지한다. 예전 결과 아래 '최근 시험'·'시험 종류'·'과목별 기출'·'블로그' 블록은 2026-12 사용자 결정으로 뺐다(허브·회차·블로그로 가는 길은 머리글·푸터 링크·sets.html·사이트맵). **화면 수정은 archive.html 에서**(index.html 직접 수정 금지). archive.html canonical 도 `/`.
- **상세 본문(시험 총평)**: `data/exam-notes/{id}.html` 을 두면 SSG 가 '이 시험에 대해' 섹션에 넣는다(없으면 섹션 숨김).
- 등급계산기·정시반영은 2026-09 종료 — `gradecut.html`·`admissions.html` 은 기출검색 리다이렉트 스텁(`data/admissions/` 데이터는 보존).
- **스마트 검색**: 기출검색 입력이 자연어처럼 보이거나(“15개정 이후 고난도 수학이랑 국어”) 결과가 0건이면 `app.js maybeSmartSearch` 가 `kicegg.com/api/search?q=` 를 부른다 → `cloudflare/smart-search`(Worker, 라우트 `kicegg.com/api/*`). 규칙(`src/parse.js ruleParse`)이 먼저 풀고, 모르는 말이 남을 때만 TypeSafe JEV(`jev-latest`) 호출. 연도·학년도 계산은 규칙에서만(JEV는 숫자에 약함). 키는 Worker 비밀값 `TYPESAFE_API_KEY`(로컬은 macOS 키체인 `security find-generic-password -a kicegg -s typesafe-api-key -w`). JEV 판단 축(`JEV_QUESTIONS`): 대상·시험·영역·세부과목(`SUBSUB`, 옛 이름 묶음)·난이도·시대(`ERA`: 통합수능·A/B형·영어 절대평가·킬러 배제·코로나 등)·연대·짝홀/최근/옛날·교육과정·논술 계열·자료(듣기·대본·해설·짝수형)·정렬 — 새 축은 여기 + `toFilters` + app.js `runSmartSearch`/state.js `filtered` 에 추가. 숫자(1등급컷 N점 이하 등)는 규칙. 호출 상한 IP 12/분·전체 20/분, 결과 캐시 7일. 로컬 확인: `node cloudflare/smart-search/test.mjs "검색어"`. 배포: `cd cloudflare/smart-search && npx wrangler deploy`.
- **흐린 시험지 표지**: 상세 '시험지 펼치기' 뒤 흐린 이미지 = 그 시험지 1쪽(`previews/{sha1(쿼리 뺀 questionUrl)[:12]}.jpg`, 폭 120px). SSG(`build-data.py preview_image_path`)가 파일이 있을 때만 `#previewQViewer[data-preview]` 로 넣고, 없으면 영역 대표 이미지. 새 시험 추가 후 로컬에서 `cd scripts/material-audit && npm i && node extract.mjs` (이어받기) → previews/ 커밋.
- **자료 검수**: `scripts/material-audit/` — `extract.mjs`(PDF 1쪽 텍스트·미리보기, `--shard i/n` 병렬) → `judge.mjs`(코드: 깨진 링크·학년도·월 / JEV: 문서 종류·기관·영역·세부과목·학년) → `report.mjs`(tmp/material-audit/report.html). 로컬 전용, 산출물은 tmp/.
- **자료 오류 제보**: 상세 페이지 '자료 오류 제보' 버튼(`lib/report.js`) → `kicegg.com/api/report`(smart-search Worker `src/report.js`) → KV `REPORTS`(90일 보관, 이름·연락처·IP 저장 안 함, JEV 로 유형·스팸 점수). 읽기: `node cloudflare/smart-search/reports.mjs [--all]`. 접수 즉시 운영자 메일 알림(Cloudflare 이메일 라우팅 `send_email`, 받는 주소는 Worker 비밀값 `REPORT_TO`, 스팸 점수 0.8 초과·분당 10통 초과는 생략).
- **사이트맵 lastmod**: `render_sitemaps` 가 만들어진 상세 페이지 내용(날짜·`?v=` 제외) 해시를 `data/sitemap-lastmod.json` 에 기억해 실제로 바뀐 날만 갱신하고, 페이지 안 `article:modified_time`·`dateModified` 도 그 날짜로 맞춘다(내용이 같으면 파일도 그대로).
- **헤더 구성은 모든 페이지 동일**(메뉴 · 검색창 · 수능 D-day 칩 · 테마, 2026-10). **헤더 검색**은 실제 입력창(form, GET `./?q=`). 좁은 화면·빈 검색어면 본문 검색창으로 커서(`?focus=search`), 기출검색 화면에서 검색어가 있으면 새로고침 없이 본문 검색창에 넣어 검색(`site-prefs.js`). 정적 상세·회차 페이지(`lib/seo.js STATIC_PAGE`)는 스크립트가 제목·설명·canonical 을 덮어쓰지 않는다.
- **오답률 높은 문항(2026-10)**: 상세 '오답률 높은 문항'(`build-data.py wrong_rate_html`)·회차 '영역별 오답률 1위'(`set_wrong_html`)·meta description(`exam_facts_description`, 1등급컷·표점 최고·난이도·오답률 1위)은 `data/wrong-rates.json` 에서 나온다. 이 JSON 은 로컬 원본 `data/raw/item-analytics/ebsi-public-wrong-answer-history.json`(EBSi 역대 오답률 TOP15, 2013~2026 시행)을 `python3 scripts/build-wrong-rates.py` 로 요약한 커밋용 파일. 과목명 매칭은 `_wr_norm`. 주관식 문항은 선택률 없이 정답 숫자만(`choiceRatePct` null) — 수집기 `collect-ebsi-public-history.py` 가 2026-10-07 전엔 주관식 행(colspan)을 버려 수학이 15문항 미만이었음.
- **보도 목록**: 과목 태그 없는 시험 전체 기사는 과목 상세(39쪽 반복)에서 빼고 회차 페이지 `#news`(`set_news_html`)에 한 번만 둔다. 과목 상세엔 그 과목 기사 + 회차 링크.
- **상세 페이지 '이 시험 한눈에'**(`build-data.py exam_insight_html`): 등급컷 데이터로 만든 사실 문장(역대 순위·직전 대비·난이도·표점 최고). 숫자는 스포일러 방지 대상.
- **공식 채점 통계(2026-10 추가)**: 상세 '시·도교육청 공식 통계'(학평 2022~)는 `data/edu-official.json`, 수능·모평 '공개 점수 분포'는 `data/score-distribution.json`(2026 수능·9월) + `data/score-distribution-archive.json`(2018~2027, 14개 회차)에서 `build-data.py edu_official_html`/`suneung_dist_html` 이 만든다(광고 제외 판정도 이 섹션이 있으면 해제). 두 JSON 은 로컬 원본에서 만든 커밋용 요약 — `scripts/build-edu-official.py`(원본 `data/raw/education-office/metrics/`, `build-education-office-metrics.py` 산출물), `scripts/build-freq-dist-archive.py`(원본 `data/raw/kice/scoring-archive-normalized/`, `normalize-moe-scoring-archive.py` 산출물). 새 자료 수집: `/usr/bin/python3 scripts/collect-moe-scoring-statistics.py`(moe.go.kr 은 약한 DH 라 Homebrew Python 접속 불가), 응시원서 접수 결과는 `collect-moe-registration-results.py`. 공식 등급컷과 gradecuts 가 다르면 공식값이 우선(2026-10 학평 44건 정정). **LEET·MEET·PEET**(2026-10-11): 상세 '점수 분포'는 `data/entrance-score-dist.json`(표준점수 5점 급간, 같은 해 다른 영역 요약 포함)에서 `entrance_dist_html` 이 만든다. 원본은 kice_archive `score_data/{leet,mdeet,peet}`(시행기관 채점결과 첨부, 각 README), 재생성 `python3 scripts/build-entrance-dist.py`(로컬 전용). PEET 는 언어추론(2011·2012)만 사이트에 올림(릴리즈 `peet-v1`, typeGroup `peet`, L/MEET 탭).
- **그래프 수치 툴팁(2026-10-12)**: 인라인 SVG 그래프는 `svg[data-chart][data-tips]`(viewBox 좌표 + 제목·수치 행, 형식은 `lib/chart-tip.js` 머리말)를 달고, `lib/chart-tip.js`(exam.html·블로그 템플릿에서 defer)가 마우스 오버·탭·끌기·←/→ 키로 가장 가까운 항목의 정확한 수치·안내선·점을 띄운다(Chart.js 'index' 모드 방식, 가로 누적 막대는 `data-chart="hit"`). 만드는 곳: `build-data.py dist_svg`·`bin_svg`, `build-blog-posts.py svg()`, 9월 모평 글은 손으로 단 데이터. 스포일러로 가려진 그래프에선 안 뜬다. 새 그래프도 같은 속성만 달면 된다.
- **해설 글(2026-10, 애드센스 대응)**: 회차 해설 = `data/set-articles.json`(`set_article_html`, 회차 페이지 맨 아래 `#review`), 과목 해설 = `data/exam-notes/{id}.html`(상세 페이지 맨 아래 `#examBody`). 시험지 원문·공식 발표·기사·EBSi 오답률로 확인한 사실만. 해설이 있으면 광고 제외 판정 해제. **직업탐구 과목 상세는 noindex + 사이트맵 제외**(사용자 결정), 해설도 쓰지 않는다. ⚠️ 로컬에서 `build_static_exam_pages` 를 테스트로 돌리면 out_root 와 무관하게 repo `og/` 가 지워진다 → `git checkout -- og/`.
- **블로그**: 목록은 `data/blog-posts.json`(최신순 단일 원본) — `blog.html` 목록·사이트맵이 여기서 나온다(홈 카드는 2026-12 뺌)(`render-site.py _blog_posts`). 데이터 분석 글 3편(`blog-csat-top-scores`·`blog-csat-takers`·`blog-hakpyeong-electives`)은 `scripts/build-blog-posts.py`(python3.14, 로컬 전용·CI 안 돌림)가 데이터에서 계산해 HTML 을 만든다 — 데이터가 바뀌면 다시 돌려 커밋. 새 글은 json 에 항목 추가. 홈(`index.html`)은 산출물이므로 직접 수정하지 말 것.

- **영어 듣기(2026-10 보강)**: 음원·대본은 릴리즈 `kice-listening-v1`(평가원 게시판 suneung.re.kr + EBSi 모평·수능) / `edu-listening-v1`(EBSi 학평). 출처 = 평가원 게시판 첨부(문항별 트랙 zip은 ffmpeg로 이어 붙임) → 없으면 EBSi 기출 목록의 `goDownLoadR`(mp3)·`goDownLoadD`(대본) = `https://wdown.ebsi.co.kr/W61001/01exam` + 경로. 2005년 이전 수능·모평·학평은 어디에도 공개 음원이 없음. 대본이 .hwp 인 3회차(2005·2006·2008 수능)는 워커가 거부 → 릴리즈 직링크. **`listenChapters`** = 문항 시작 시점 `"초:라벨,…"`(문항별 트랙이 있던 회차는 실제 경계, 나머지는 `scripts/listening-chapters.py` 무음 감지, 그래도 안 잡히는 회차는 Whisper 음성 인식으로 'N번' 안내 시각을 찾아 수동 입력 — 2026-10 기준 329/329) → 상세 페이지 **'듣기' 탭**(SSG `build-data.py listening_tab_html`, 탭 전환 `lib/exam-tabs.js` `#listening`) 안의 플레이어 `lib/listen-player.js`(문항 바로가기·한 문항 반복·배속 0.8~2·이어 듣기·잠금화면 조작) + 대본 PDF 뷰어(exam.js `mountListenScript`). 사이드바엔 탭 바로가기만. 다운로드 버튼은 영어도 문제지가 맨 앞.
- **교육과정 데이터(2026-10)**: `data/curriculum/`(README 참고) — 2022·2015·2009 개정 고시 원문 단원·성취기준, 영역별 수능 시기표(`csat-subject-eras.json`), 2028 범위(`csat-2028.json`), 구 단원→2022 단원 대응표(`crosswalk-to-2022.json`). 재생성·검증은 `scripts/curriculum/`(`extract-official.py` → `make-curated.py` → `validate-curriculum.py`). exams.json 의 `curriculum` 라벨은 영역별 시기와 다르다(2021 전 영역=2015개정, 2014~16 수학·국어·영어=2007개정) — 단원 태깅은 `csat-subject-eras.json` 기준.

## PDF 쪽수 규칙 (2026-11 확통 짝수형 3쪽 누락 제보 이후)
- 문제지 PDF는 **짝수 쪽**이어야 한다(홀수 쪽 = 쪽 누락·합본·뒤에 붙은 OMR 답안지/'확인사항'만 있는 쪽 의심). 홀수형·짝수형 쪽수는 같아야 한다.
- 검증: `python3 scripts/validate-pdf-pages.py` (CI `validate.yml`). 매니페스트 `data/pdf-pages.json`.
- **PDF 주소를 새로 올리거나 바꿨다면** `python3 scripts/validate-pdf-pages.py --update` 로 쪽수·sha256 을 재서 같이 커밋한다. (CI 도 2026-11-25 부터 `--update` 로 돌아 빠진 PDF 를 직접 재고 검사하지만, 매니페스트를 커밋해 둬야 매번 내려받지 않는다.)

## 같은 파일 중복 규칙 (2026-11 exam-14371 경기대 제보 이후)
- 2026-10 논술 보강이 "아카이브에 없는 학년도만" 넣으면서 **라벨(학교·학년도·유형)로만 중복을 걸러** 이미 '본논술'로 잘못 붙어 있던 같은 파일을 또 넣었다(경기대 2025 예시문항 = 10185·10186 과 14370·14371). 광운대 2018 은 인문(오후) 칸에 오전 파일, 자연(오전) 칸에 인문(오후) 파일이 들어가 있었다.
- 규칙: 같은 내용(sha256)의 문제지가 여러 항목에 걸리면 CI 실패(`validate-pdf-pages.py` 규칙 4). 공용 문제지처럼 맞는 경우만 `data/pdf-dup-allow.json` 에 **사유와 함께** 등록. `정리 대기:` 묶음은 실제 중복이라 합칠 대상(새로 추가 금지).
- 새 자료를 넣기 전에 **파일 내용으로** 기존 항목과 대조한다. 릴리즈 자산은 `gh api repos/hongdoohyeon/Suneung/releases/tags/{태그} --jq '.assets[]|[.name,.digest]'` 로 sha256 을 바로 얻는다(내려받기 불필요).
- 중복 항목을 지울 땐 `data/exam-redirects.json` 에 옛 id → 남은 id(또는 허브 페이지 파일명)를 넣는다.
- 원본이 원래 홀수면 `data/pdf-pages-allow.json` 에 **사유와 함께** 올린다. 원본 대조가 끝나지 않은 것은 `pdf-pages-review.json`(경고만, 새로 추가 금지).
- 합본 분리·쪽 제거는 평가원 원본에서 하고 `kice-fix-v*` 릴리즈에 올린다(자산명 ASCII). 선택과목이 있는 시험은 공통+선택과목만 담은 파일이어야 한다.
