// 해설강의 찾기(lectures.html) — data/lecture-index.json(scripts/build-lecture-links.py)을 받아
// 검색어·학년·시험·연도·과목·기관으로 거른 강사 줄을 회차별로 보여 준다. 링크는 기관 페이지(새 탭).
const $ = (id) => document.getElementById(id);
const els = { tools: $('lfTools'), q: $('lfQ'), grade: $('lfGrade'), kind: $('lfKind'), year: $('lfYear'),
  subj: $('lfSubj'), src: $('lfSrc'), count: $('lfCount'), list: $('lfList'), more: $('lfMore'), note: $('lfNote') };
const PAGE = 12;            // 한 번에 그리는 회차 수 (조건이 없으면 맨 위 회차만 펼침)
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = (s) => String(s || '').toLowerCase().replace(/\s+/g, '');
const safe = (u) => (/^https:\/\//.test(u) ? u : '#');
const SUBJ_ORDER = ['국어', '수학', '영어', '한국사', '통합사회', '통합과학', '생활과윤리', '윤리와사상', '한국지리', '세계지리', '동아시아사',
  '세계사', '경제', '정치와법', '사회·문화', '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '지구과학Ⅱ'];

let rounds = [];
let shownRounds = PAGE;

const fill = (sel, values) => {
  sel.insertAdjacentHTML('beforeend', values.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join(''));
};

const read = () => {
  const p = new URLSearchParams(location.search);
  for (const k of ['q', 'grade', 'kind', 'year', 'subj', 'src']) if (p.get(k)) els[k].value = p.get(k);
};
const write = () => {
  const p = new URLSearchParams();
  for (const k of ['q', 'grade', 'kind', 'year', 'subj', 'src']) if (els[k].value) p.set(k, els[k].value);
  const qs = p.toString();
  history.replaceState(null, '', qs ? `?${qs}` : location.pathname);
};

const render = () => {
  const words = els.q.value.split(/\s+/).map(norm).filter(Boolean);
  const f = { g: els.grade.value, kind: els.kind.value, y: els.year.value, subj: els.subj.value, src: els.src.value };
  const hits = [];
  let nRows = 0;
  for (const r of rounds) {
    if ((f.g && String(r.g) !== f.g) || (f.kind && r.kind !== f.kind) || (f.y && String(r.y) !== f.y)) continue;
    const rows = [];
    for (const s of r.src) {
      if (f.src && s.s !== f.src) continue;
      for (const [subj, teacher, items, examId] of s.L) {
        if (f.subj && subj !== f.subj) continue;
        const hay = norm([teacher, subj, s.s, r.label, ...items.map((i) => i[0])].join(' '));
        if (!words.every((w) => hay.includes(w))) continue;
        rows.push({ subj, teacher, items, examId, src: s.s, url: s.u });
      }
    }
    if (rows.length) { hits.push({ r, rows }); nRows += rows.length; }
  }
  els.count.textContent = nRows ? `${hits.length}개 회차에서 강사별 강의 ${nRows.toLocaleString()}건을 찾았어요.` : '찾는 강의가 없어요. 검색어나 조건을 바꿔 보세요.';
  const filtered = words.length || Object.values(f).some(Boolean);
  els.list.innerHTML = hits.slice(0, shownRounds).map(({ r, rows }, i) => {
    const bySubj = new Map();
    rows.forEach((x) => { if (!bySubj.has(x.subj)) bySubj.set(x.subj, []); bySubj.get(x.subj).push(x); });
    const subjs = [...bySubj.keys()].sort((a, b) => (SUBJ_ORDER.indexOf(a) + 1 || 99) - (SUBJ_ORDER.indexOf(b) + 1 || 99));
    const groups = subjs.map((subj) => {
      const xs = bySubj.get(subj);
      const exam = xs.find((x) => x.examId)?.examId;
      const li = xs.map((x) => `<li class="lec-row">`
        + `<a class="lec-row__a" href="${esc(safe(x.url))}" target="_blank" rel="noopener">`
        + `<span class="lec-row__who"><b class="lec-row__name">${esc(x.teacher)}</b><span class="lec-row__src">${esc(x.src)}</span></span>`
        + `<span class="lec-row__items">${x.items.map(([t, ok]) => `<span class="lec-item${ok ? '' : ' is-wait'}">${esc(t)}${ok ? '' : '<em>준비중</em>'}</span>`).join('')}</span>`
        + `<span class="lec-ext" aria-hidden="true">↗</span></a></li>`).join('');
      return `<section class="lec-group"><h3 class="lec-group__name">${esc(subj)}<span class="lec-group__n">강사 ${xs.length}명</span>`
        + (exam ? `<a class="lf-exam" href="exam-${Number(exam)}.html">기출 보기</a>` : '')
        + `</h3><ul class="lec-rows">${li}</ul></section>`;
    }).join('');
    const open = filtered || i === 0 ? ' open' : '';
    return `<details class="lf-round card-box"${open}><summary class="lf-round__head"><span class="lf-round__name">${esc(r.label)}</span>`
      + `<span class="lf-round__meta">${subjs.length}과목 · ${rows.length}건</span></summary>`
      + `<div class="lec-groups">${groups}</div></details>`;
  }).join('');
  els.more.hidden = hits.length <= shownRounds;
};

const onChange = () => { shownRounds = PAGE; write(); render(); };

fetch('data/lecture-index.json?v=28cfd8cd57bf631b3f3f')
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
  .then((data) => {
    rounds = data.rounds || [];
    const years = [...new Set(rounds.map((r) => r.y))].sort((a, b) => b - a);
    const subjects = new Set(); const srcs = new Set();
    rounds.forEach((r) => r.src.forEach((s) => { srcs.add(s.s); s.L.forEach((l) => subjects.add(l[0])); }));
    fill(els.year, years.map(String));
    fill(els.subj, [...subjects].sort((a, b) => (SUBJ_ORDER.indexOf(a) + 1 || 99) - (SUBJ_ORDER.indexOf(b) + 1 || 99) || a.localeCompare(b, 'ko')));
    fill(els.src, [...srcs]);
    if (data.checked) els.note.textContent += ` 목록과 준비중 표시는 ${data.checked}에 기관 페이지에서 확인한 내용이에요.`;
    read();
    els.tools.hidden = false;
    els.q.addEventListener('input', onChange);
    ['grade', 'kind', 'year', 'subj', 'src'].forEach((k) => els[k].addEventListener('change', onChange));
    els.more.addEventListener('click', () => { shownRounds += PAGE; render(); });
    render();
  })
  .catch(() => { els.count.textContent = '목록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.'; });
