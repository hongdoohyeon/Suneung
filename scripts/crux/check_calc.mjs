#!/usr/bin/env node
// 내 점수 계산기(lib/score-calc.js)를 Crux 표와 대조한다 — 브라우저 없이.
//  1) 국어·수학 선택과목: data/raw/crux/elective_raw_cuts.tsv 의 선택점수별 총 원점수컷마다
//     컷 점수에서 그 등급(이상)이 나오고, 한 점이라도 낮은 공통점수에서는 그 등급이 안 나오는지, 컷의 표준점수가 같은지.
//  2) 그 밖의 과목: grade_cuts.tsv 의 원점수컷·표준점수컷에서 같은 등급·표준점수가 나오는지, 바로 아래 가능한 점수는 더 낮은 등급인지.
//  3) data/crux-calc/index.json 의 모든 등급컷 행이 계산표를 가리키는지.
// usage: node scripts/crux/check_calc.mjs
import { readFileSync } from 'node:fs';
import { calcSplit, calcRaw } from '../../lib/score-calc.js';

const root = new URL('../../', import.meta.url);
const read = p => readFileSync(new URL(p, root), 'utf8');
const tsv = p => { const [h, ...rows] = read(p).trim().split('\n').map(l => l.split('\t')); return rows.map(r => Object.fromEntries(h.map((k, i) => [k, r[i]]))); };
const tables = new Map();
const table = key => { if (!tables.has(key)) { try { tables.set(key, JSON.parse(read(`data/crux-calc/${key}.json`))); } catch { tables.set(key, null); } } return tables.get(key); };

let ok = 0; const bad = [];
const fail = (...a) => { if (bad.length < 30) bad.push(a.join(' ')); else bad.length++; };

// 1) 선택과목
for (const r of tsv('data/raw/crux/elective_raw_cuts.tsv')) {
  const t = table(r.exam_key)?.subjects?.[r.subject];
  if (!t) continue;   // DB 에 없는 시험
  const g = +r.grade, e = +r.elective_raw, cut = +r.total_raw_cut;
  const at = calcSplit(t, r.elective, cut - e, e);
  if (at.msg && at.grade == null) { fail('컷 계산 불가', r.exam_key, r.elective, e, cut, at.msg); continue; }
  // 선택점수가 낮으면 가장 낮은 총점에서 이미 더 높은 등급이 나오는 칸이 있다(예: 2026 6월 확통 선택 9점 8등급컷 = 7등급) — 그 등급 이상이면 맞음
  if (!(at.grade <= g)) fail('컷에서 등급 다름', r.exam_key, r.elective, `선택${e}`, `총${cut}`, `기대≤${g}`, `계산${at.grade}`);
  if (r.std_at_cut && String(at.std) !== r.std_at_cut) fail('컷 표준점수 다름', r.exam_key, r.elective, e, cut, r.std_at_cut, at.std);
  for (let c = cut - e - 1; c >= 0; c--) {
    if (c === 1 || c === t.commonMax - 1) continue;
    const lo = calcSplit(t, r.elective, c, e);
    if (lo.grade != null && lo.grade <= g) { fail('컷 아래에서 같은 등급', r.exam_key, r.elective, e, `공통${c}`, lo.grade, g); break; }
    break;   // 바로 아래 가능한 점수만 보면 충분(단조)
  }
  ok++;
}
const nSplit = ok;

// 2) 원점수표 과목
for (const r of tsv('data/raw/crux/grade_cuts.tsv')) {
  if (r.raw_cut === '') continue;
  const t = table(r.exam_key)?.subjects?.[r.subject];
  if (!t || t.kind !== 'raw') continue;
  const g = +r.grade, raw = +r.raw_cut;
  const at = calcRaw(t, raw);
  if (at.grade !== g || String(at.std) !== r.std_cut) { fail('원점수컷 다름', r.exam_key, r.subject, raw, `기대${g}/${r.std_cut}`, `계산${at.grade}/${at.std}`, at.msg || ''); continue; }
  for (let x = raw - t.step; x >= 0; x -= t.step) {
    const lo = calcRaw(t, x);
    if (lo.grade == null) continue;
    if (lo.grade <= g) fail('원점수컷 아래에서 같은 등급', r.exam_key, r.subject, x, lo.grade, g);
    break;
  }
  ok++;
}

// 3) 색인
const index = JSON.parse(read('data/crux-calc/index.json'));
for (const [id, [key, subj, el]] of Object.entries(index)) {
  const t = table(key)?.subjects?.[subj];
  if (!t) fail('색인 계산표 없음', id, key, subj);
  else if (el && !t.coef?.[el]) fail('색인 선택과목 없음', id, key, subj, el);
}

// 4) 입력 검사 몇 가지
const s = table('202711sat').subjects;
const expect = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) fail(name, JSON.stringify(got), '≠', JSON.stringify(want)); };
expect('수학 공통 73점 막기', calcSplit(s['수학'], '미적분', 73, 20).grade, undefined);
expect('수학 선택 25점 막기', calcSplit(s['수학'], '미적분', 60, 25).grade, undefined);
expect('탐구 49점 막기', calcRaw(s['물리학Ⅰ'], 49).grade, undefined);
expect('탐구 50점', calcRaw(s['물리학Ⅰ'], 50), { std: 69, pct: '100', grade: 1 });

console.log(`선택과목 컷 ${nSplit}칸 · 원점수 컷 ${ok - nSplit}칸 · 색인 ${Object.keys(index).length}행 확인, 문제 ${bad.length}건`);
if (bad.length) { console.log(bad.slice(0, 30).join('\n')); process.exit(1); }
