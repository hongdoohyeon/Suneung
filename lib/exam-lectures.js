// 상세 페이지 '해설강의' 탭 — 검색창과 과목·기관 칩으로 강사 줄을 거른다.
// 마크업은 SSG(build-data.py lecture_tab_html). 스크립트가 없으면 칩 없이 전부 보인다.
const panel = document.getElementById('lectures');
const tools = panel?.querySelector('.lec-tools');
if (panel && tools) {
  const rows = [...panel.querySelectorAll('.lec-row')];
  const groups = [...panel.querySelectorAll('.lec-group')];
  const empty = panel.querySelector('.lec-empty');
  const input = tools.querySelector('.lec-q');
  const pressed = (attr) => tools.querySelector(`[${attr}][aria-pressed="true"]`)?.getAttribute(attr) ?? '';
  const state = { subj: pressed('data-f-subj'), src: pressed('data-f-src'), q: '' };
  const norm = (s) => String(s || '').toLowerCase().replace(/\s+/g, '');
  const run = () => {
    const words = state.q.split(/\s+/).map(norm).filter(Boolean);
    let shown = 0;
    groups.forEach((g) => {
      const subjOk = !state.subj || g.dataset.subj === state.subj;
      let n = 0;
      g.querySelectorAll('.lec-row').forEach((r) => {
        const hay = norm(r.dataset.q);
        const ok = subjOk && (!state.src || r.dataset.src === state.src) && words.every((w) => hay.includes(w));
        r.hidden = !ok;
        if (ok) n++;
      });
      g.hidden = n === 0;
      shown += n;
    });
    if (empty) empty.hidden = shown > 0 || rows.length === 0;
  };
  tools.addEventListener('click', (e) => {
    const b = e.target.closest('.lec-chip');
    if (!b) return;
    const attr = b.hasAttribute('data-f-subj') ? 'data-f-subj' : 'data-f-src';
    tools.querySelectorAll(`[${attr}]`).forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    state[attr === 'data-f-subj' ? 'subj' : 'src'] = b.getAttribute(attr) || '';
    run();
  });
  input?.addEventListener('input', () => { state.q = input.value; run(); });
  tools.hidden = false;
  run();
}
