// 해설강의(lectures.html) — data/lecture-index.json(scripts/build-lecture-links.py)을 받아
// 검색어·학년·시험·연도·과목·기관으로 거른 줄을 회차별 표로 보여 준다. 강사 링크는 기관 페이지(새 탭).
const $ = (id) => document.getElementById(id);
const els = { tools: $('lfTools'), q: $('lfQ'), grade: $('lfGrade'), kind: $('lfKind'), year: $('lfYear'),
  subj: $('lfSubj'), src: $('lfSrc'), list: $('lfList'), empty: $('lfEmpty'), more: $('lfMore'), note: $('lfSrcNote') };
const PAGE = 8;             // 한 번에 그리는 회차 수
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = (s) => String(s || '').toLowerCase().replace(/\s+/g, '');
const safe = (u) => (/^https:\/\//.test(u) ? u : '#');
const SUBJ_ORDER = ['국어', '수학', '영어', '한국사', '통합사회', '통합과학', '생활과윤리', '윤리와사상', '한국지리', '세계지리', '동아시아사',
  '세계사', '경제', '정치와법', '사회·문화', '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '지구과학Ⅱ',
  '사회', '과학', '도덕', '실과', '기술·가정', '정보', '체육', '음악', '미술'];
const subjRank = (s) => SUBJ_ORDER.indexOf(s) + 1 || 99;
// 유튜브 영상 주소 → 영상 id(썸네일 이미지 주소용). 그 밖의 주소는 null
const ytId = (u) => (/^https:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?(?:.*&)?v=|shorts\/|live\/)|youtu\.be\/)([A-Za-z0-9_-]{11})(?:[&?#/]|$)/.exec(u || '') || [])[1] || null;

let rounds = [];
let shown = PAGE;
const segVal = (seg) => seg.querySelector('[aria-pressed="true"]')?.dataset.v || '';
const setSeg = (seg, v) => seg.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.v || '') === v)));
const fill = (sel, values) => sel.insertAdjacentHTML('beforeend', values.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join(''));
const values = () => ({ q: els.q.value.trim(), grade: segVal(els.grade), kind: segVal(els.kind), year: els.year.value, subj: els.subj.value, src: els.src.value });

const read = () => {
  const p = new URLSearchParams(location.search);
  if (p.get('q')) els.q.value = p.get('q');
  if (p.get('grade')) setSeg(els.grade, p.get('grade'));
  if (p.get('kind')) setSeg(els.kind, p.get('kind'));
  for (const k of ['year', 'subj', 'src']) if (p.get(k)) els[k].value = p.get(k);
};
const write = () => {
  const p = new URLSearchParams();
  Object.entries(values()).forEach(([k, v]) => { if (v) p.set(k, v); });
  const qs = p.toString();
  history.replaceState(null, '', qs ? `?${qs}` : location.pathname);
};

const render = () => {
  const f = values();
  const words = f.q.split(/\s+/).map(norm).filter(Boolean);
  const hits = [];
  for (const r of rounds) {
    if ((f.grade && String(r.g) !== f.grade) || (f.kind && r.kind !== f.kind) || (f.year && String(r.y) !== f.year)) continue;
    const rows = [];
    for (const s of r.src) {
      if (f.src && s.s !== f.src) continue;
      for (const [subj, teacher, items, examId, rowUrl] of s.L) {
        if (f.subj && subj !== f.subj) continue;
        const names = items.map((i) => (Array.isArray(i) ? i[0] : i));
        const hay = norm([teacher, subj, s.s, r.label, ...names].join(' '));
        if (words.every((w) => hay.includes(w))) rows.push({ subj, teacher, items: names, examId, src: s.s, url: rowUrl || s.u });
      }
    }
    if (rows.length) hits.push({ r, rows });
  }
  els.list.innerHTML = hits.slice(0, shown).map(({ r, rows }) => {
    rows.sort((a, b) => subjRank(a.subj) - subjRank(b.subj));
    // 유튜브 영상은 썸네일 카드(이미지는 늦게 불러옴), 인강 사이트 줄은 표
    const vids = rows.filter((x) => x.src.endsWith(' 유튜브') && ytId(x.url));
    const tabs = rows.filter((x) => !vids.includes(x));
    const cards = vids.map((x) => `<a class="lec-vid" href="${esc(safe(x.url))}" target="_blank" rel="noopener">`
      + `<span class="lec-vid__thumb"><img src="https://i.ytimg.com/vi/${ytId(x.url)}/mqdefault.jpg" alt="" width="320" height="180" loading="lazy" decoding="async"></span>`
      + `<span class="lec-vid__t">${esc(x.teacher)}</span>`
      + `<span class="lec-vid__m">${esc(x.subj)} · ${x.items.map(esc).join(', ')}</span>`
      + `<span class="lec-vid__s">${esc(x.src.slice(0, -4))}</span></a>`).join('');
    const trs = tabs.map((x) => `<tr><td>${x.examId ? `<a href="exam-${Number(x.examId)}.html">${esc(x.subj)}</a>` : esc(x.subj)}</td>`
      + `<td><a href="${esc(safe(x.url))}" target="_blank" rel="noopener">${esc(x.teacher)}</a></td>`
      + `<td class="is-muted">${esc(x.src)}</td>`
      + `<td>${x.items.map(esc).join(', ')}</td></tr>`).join('');
    return `<section class="exam-section"><div class="exam-section__head"><h2>${esc(r.label)}</h2></div>`
      + '<section class="exam-card"><div class="exam-card__body">'
      + (cards && trs ? '<h3 class="lec-sub">유튜브</h3>' : '') + (cards ? `<div class="lec-vids">${cards}</div>` : '')
      + (cards && trs ? '<h3 class="lec-sub">인강 사이트</h3>' : '')
      + (trs ? '<table class="grade-table lec-table"><thead><tr>'
        + '<th scope="col">과목</th><th scope="col">강사</th><th scope="col">기관</th><th scope="col">강의</th></tr></thead>'
        + `<tbody>${trs}</tbody></table>` : '')
      + '</div></section></section>';
  }).join('');
  els.empty.hidden = hits.length > 0;
  els.more.hidden = hits.length <= shown;
};

const onChange = () => { shown = PAGE; write(); render(); };

fetch('data/lecture-index.json?v=063397a3c1185913a909')
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
  .then((data) => {
    rounds = data.rounds || [];
    const subjects = new Set(); const srcs = new Set();
    rounds.forEach((r) => r.src.forEach((s) => { srcs.add(s.s); s.L.forEach((l) => subjects.add(l[0])); }));
    fill(els.year, [...new Set(rounds.map((r) => r.y))].sort((a, b) => b - a).map(String));
    fill(els.subj, [...subjects].sort((a, b) => subjRank(a) - subjRank(b) || a.localeCompare(b, 'ko')));
    fill(els.src, [...srcs]);
    if (data.checked) els.note.textContent += ` (${data.checked} 확인)`;
    read();
    els.tools.hidden = false;
    els.q.addEventListener('input', onChange);
    [els.grade, els.kind].forEach((seg) => seg.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      setSeg(seg, b.dataset.v || '');
      onChange();
    }));
    ['year', 'subj', 'src'].forEach((k) => els[k].addEventListener('change', onChange));
    els.more.addEventListener('click', () => { shown += PAGE; render(); });
    render();
  })
  .catch(() => { els.empty.textContent = '목록을 불러오지 못했습니다.'; els.empty.hidden = false; });
