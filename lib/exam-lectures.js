// 상세 페이지 '해설강의' 탭 — 과목·기관 세그먼트로 유튜브 카드·표 줄을 거른다.
// 마크업은 SSG(build-data.py lecture_tab_html). 스크립트가 없으면 세그먼트 없이 전부 보인다.
const panel = document.getElementById('lectures');
const table = panel?.querySelector('.lec-table');
const vids = panel?.querySelector('.lec-vids');
if (panel && (table || vids)) {
  const segs = [...panel.querySelectorAll('.lec-seg')];
  const pressed = (attr) => panel.querySelector(`[${attr}][aria-pressed="true"]`)?.getAttribute(attr) ?? '';
  const state = { subj: pressed('data-f-subj'), src: pressed('data-f-src') };
  const off = (el) => (state.subj && el.dataset.subj !== state.subj) || (state.src && el.dataset.src !== state.src);
  const run = () => {
    let nTab = 0; let nVid = 0;
    table?.querySelectorAll('tbody tr').forEach((tr) => { tr.hidden = off(tr); if (!tr.hidden) nTab += 1; });
    vids?.querySelectorAll('.lec-vid').forEach((a) => { a.hidden = off(a); if (!a.hidden) nVid += 1; });
    // 거른 뒤 비는 쪽(카드 묶음·표)은 제목째 숨긴다
    panel.querySelectorAll('[data-lec-part="vid"]').forEach((el) => { el.hidden = !nVid; });
    panel.querySelectorAll('[data-lec-part="tab"]').forEach((el) => { el.hidden = !nTab; });
    if (table) table.hidden = !nTab;
    table?.classList.toggle('is-one', !!state.subj);     // 한 과목만 보일 땐 과목 칸을 숨긴다
    vids?.classList.toggle('is-one', !!state.subj);
  };
  segs.forEach((seg) => seg.addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    const attr = b.hasAttribute('data-f-subj') ? 'data-f-subj' : 'data-f-src';
    seg.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    state[attr === 'data-f-subj' ? 'subj' : 'src'] = b.getAttribute(attr) || '';
    run();
  }));
  segs.forEach((seg) => { seg.hidden = false; });
  run();
}
