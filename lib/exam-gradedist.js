'use strict';
// 등급별 원점수 컷 표 렌더 — exam.html / exam-{id}.html 의 #gradeDistBody 에 주입.

import { $ } from './dom.js?v=62caed1b6348b0c95675';

// 등급별 원점수·표준점수·백분위·누적 표 — scripts/build-data.py grade_table_html() 과 같은 형식.
// 값은 .spoil-val 로 감싸 스포일러 방지 시 흐리게 표시된다.
// 입시기관 원점수 추정 종합 표시 — scripts/build-data.py academy_consensus_note() 와 같은 문구
const ACADEMY_NAMES = { ebsi: 'EBSi', megastudy: '메가스터디', etoos: '이투스', jongro: '종로학원', daesung: '대성마이맥' };
function academyConsensusNote(cut) {
  const names = (cut.rawCutSources || []).map(s => ACADEMY_NAMES[s] || s);
  let note = names.length > 1 ? `입시기관 ${names.length}곳 원점수 추정 종합(${names.join('·')})` : `${names.join('')} 원점수 추정`;
  if (['국어', '수학'].includes(cut.subject) && (cut.gradeYear || 0) >= 2022 && cut.subSubject) note += ' · 공통+선택 점수 조합에 따라 다를 수 있음';
  return note;
}

export function gradeDistTable(cut, absolute) {
  const cols = [['원점수', cut.rawCuts || [], '']];
  // 범위를 벗어난 값이 섞인 열(원천 데이터 오류)은 통째로 뺀다 — build-data.py clean_cut_series 와 동일
  for (const [key, label, unit, lo, hi] of [['standardCuts', '표준점수', '', 1, 200], ['standardPercentile', '백분위', '', 0, 100], ['cumulativePercent', '누적', '%', 0, 100]]) {
    const vals = cut[key];
    const ok = Array.isArray(vals) && vals.some(v => v != null) && vals.every(v => v == null || (typeof v === 'number' && v >= lo && v <= hi));
    if (!absolute && ok) cols.push([label, vals, unit]);
  }
  const n = Math.min(9, Math.max(...cols.map(([, v]) => v.length)));
  const rows = [];
  for (let i = 0; i < n; i++) {
    if (cols.every(([, v]) => v[i] == null)) continue;
    const tds = cols.map(([, v, unit], j) => v[i] == null ? '<td>—</td>' : `<td${j > 1 ? ' class="is-muted"' : ''}>${v[i]}${unit}</td>`).join('');
    rows.push(`<tr><td>${i + 1}</td>${tds}</tr>`);
  }
  const note = cut.rawCutBasis === 'crux_table' ? ''
    : cut.rawCutBasis === 'academy_reverse_calculated' ? '입시기관 역산값'
    : cut.rawCutBasis === 'academy_integerized_threshold' ? '입시기관 추정 정수 경계'
    : cut.rawCutBasis === 'academy_consensus_estimate' ? '공식 표준점수 컷 기준 입시기관 추정 종합'
    : cut.rawCutBasis === 'ebsi_estimate' ? '공식 표준점수 컷 기준 EBSi 원점수 추정'
    : cut.rawCutBasis === 'public_dist_verified' ? '공개 원점수 추정 · 평가원 표준점수 분포로 검증'
    : cut.rawCutBasis === 'academy_consensus' ? academyConsensusNote(cut)
    // 상대평가 원점수컷은 평가원·교육청이 내지 않는다 — 출처 표시가 없어도 EBSi·입시기관 값
    : !absolute && (cut.rawCuts || []).some(v => v != null) ? '원점수는 EBSi·입시기관 값(비공식)' : '';
  // 크럭스컨설팅 Crux Table 행은 표 아래 출처를 단다(사용 허락 조건) — build-data.py crux_detail_html 과 같은 문구
  const cruxSrc = cut.source === 'crux-table'
    ? '<p class="grade-table__src">출처: <a href="https://suneungcalc.com/" rel="noopener" target="_blank">크럭스컨설팅의 crux table</a></p>' : '';
  const cumNote = cut.source === 'crux-table' && !absolute && (cut.cumulativePercent || []).some(v => v != null) ? '누적 비율은 크럭스 자료가 아닙니다.' : '';
  // 크럭스 원점수컷 표는 출처 문장을 설명 맨 앞에 둔다 — build-data.py grade_table_html 과 같은 문구
  const legend = cut.rawCutBasis === 'crux_table' && !absolute
    ? ['등급컷은 크럭스컨설팅의 crux table 값입니다. <a href="data-policy.html">출처 기준</a>', cumNote].filter(Boolean).join(' ')
    : [[cut.fullScore ? `만점 ${cut.fullScore}점` : '', absolute ? '절대평가' : '', note, cut.source === 'crux-table' && cut.rawCutBasis !== 'crux_table' ? '표준점수·백분위는 크럭스컨설팅의 crux table' : ''].filter(Boolean).join(' · '), cumNote].filter(Boolean).join(' ');
  return `<table class="grade-table"><thead><tr><th scope="col">등급</th>${cols.map(([l]) => `<th scope="col">${l}</th>`).join('')}</tr></thead>
    <tbody${absolute ? '' : ' class="spoil-val"'}>${rows.join('')}</tbody></table><p class="grade-table__legend">${legend}</p>${cruxSrc}`;
}

// 등급 분포 카드 본문 렌더 — 등급컷 표만.
// 반환값: 등급컷이 있어 표를 렌더했으면 cut 객체, 없으면 null.
export function renderGradeDist(exam, allCuts) {
  const body = $('gradeDistBody');
  const hint = $('gradeDistHint');

  const matchBase = c =>
    c.curriculum === exam.curriculum &&
    String(c.gradeYear) === String(exam.gradeYear) &&
    c.type === exam.type &&
    c.subject === exam.subject &&
    (c.subSubject ?? null) === (exam.subSubject ?? null);
  // 학평(education)은 고1/고2/고3 컷이 다르므로 학년(studentGrade) 정확매칭을 우선하고,
  // 학년별 컷이 없으면 학년무관(studentGrade=null) 컷만 폴백한다 — 다른 학년 컷으로는
  // 폴백하지 않는다(타학년 등급컷을 자기 컷처럼 오노출하는 것 방지). 수능 등은 5요소 매칭.
  const cut = exam.typeGroup === 'education'
    ? (allCuts.find(c => matchBase(c) && (c.studentGrade ?? null) === (exam.studentGrade ?? null))
       || allCuts.find(c => matchBase(c) && (c.studentGrade ?? null) === null))
    : allCuts.find(matchBase);
  const hasRaw = cut && Array.isArray(cut.rawCuts) && cut.rawCuts.some(v => v != null);
  if (!hasRaw) {
    const officialRawUnavailable = cut?.rawCutStatus === 'official_raw_unavailable';
    if (hint) hint.textContent = officialRawUnavailable ? '공식 원점수 컷이 없어요' : '확인 중';
    body.innerHTML = officialRawUnavailable
      ? `<p class="exam-card__sub">선택과목 점수 조정 때문에 하나로 정해진 원점수 컷이 없어서 추정값은 싣지 않았어요.</p>`
      : `<p class="exam-card__sub">이 시험은 아직 등급컷을 확인하지 못했어요.</p>`;
    return null;
  }

  const reverseCalculated = cut.rawCutBasis === 'academy_reverse_calculated';
  const integerizedThreshold = cut.rawCutBasis === 'academy_integerized_threshold';
  const consensus = cut.rawCutBasis === 'academy_consensus_estimate';
  const ebsiEstimate = cut.rawCutBasis === 'ebsi_estimate';
  const distVerified = cut.rawCutBasis === 'public_dist_verified';
  const academyConsensus = cut.rawCutBasis === 'academy_consensus';
  const crux = cut.rawCutBasis === 'crux_table';
  // 1등급 컷 값은 스포일러라 머리글 힌트에는 쓰지 않는다
  if (hint) hint.textContent = crux ? '' : reverseCalculated ? '입시기관 역산값' : integerizedThreshold ? '추정 경계' : consensus ? '입시기관 추정' : ebsiEstimate ? 'EBSi 추정' : distVerified ? '추정 · 분포 검증' : academyConsensus ? '입시기관 추정' : cut.absolute ? '' : '비공식';
  if (body.querySelector('.grade-table')) return cut;   // SSG 표 유지
  body.innerHTML = gradeDistTable(cut, !!cut.absolute);
  return cut;
}
