'use strict';
// 시험 상세 '내 점수 계산' — build-data.py score_calc_html() 이 그린 칸에 붙는다.
// 계산표는 data/crux-calc/{시험키}.json (scripts/crux/build_calc.py, 크럭스컨설팅 Crux Table) 을 첫 입력 때 한 번 받는다.
// 계산 방식은 Crux 계산기(score-calculator.js)와 같다:
//   국어·수학 선택과목 시험  표준점수 = parseInt(a·공통 + b·선택 + c + 0.5) → 표준점수표에서 백분위·등급
//   그 밖의 과목            원점수표에서 바로 찾음 (행 번호 = (만점 - 원점수) / 점수 단위)
const DATA_VERSION = 'd00677d426c3373e23d0';
const cache = new Map();

function load(key) {
  if (!cache.has(key)) {
    cache.set(key, fetch(`data/crux-calc/${encodeURIComponent(key)}.json?v=${DATA_VERSION}`)
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .catch(err => { cache.delete(key); throw err; }));
  }
  return cache.get(key);
}

const isBlank = v => String(v ?? '').trim() === '';

// 0~max 의 step 단위 점수인지. excluded 는 문항 배점상 나올 수 없는 점수.
function validScore(v, max, step, excluded) {
  if (isBlank(v)) return false;
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 && n <= max && Number.isInteger(n / step) && !excluded.includes(n);
}

function fmtStep(n) { return Number.isInteger(n) ? String(n) : n.toFixed(1); }

function calcSplit(t, elective, common, part) {
  const { commonMax, electiveMax } = t;
  const bad = [];
  if (!validScore(common, commonMax, 1, [1, commonMax - 1])) bad.push(`공통 원점수는 0~${commonMax} 사이 정수예요(1점·${commonMax - 1}점은 나올 수 없어요)`);
  if (!validScore(part, electiveMax, 1, [1, electiveMax - 1])) bad.push(`선택 원점수는 0~${electiveMax} 사이 정수예요(1점·${electiveMax - 1}점은 나올 수 없어요)`);
  if (bad.length) return { msg: bad.join(' · ') };
  const co = t.coef?.[elective];
  if (!co) return { msg: '이 선택과목은 계산표가 없어요.' };
  const std = parseInt(co[0] * Number(common) + co[1] * Number(part) + co[2] + 0.5, 10);
  const hit = t.std?.[String(std)];
  if (!hit) return { std, msg: Object.keys(t.std || {}).length ? '이 표준점수는 Crux 표에 백분위·등급이 없어요(해당 인원이 없는 점수로 보여요).' : '이 시험은 Crux 자료에 백분위·등급이 없어요.' };
  return { std, pct: hit[0], grade: hit[1] };
}

function calcRaw(t, raw) {
  const { max, step } = t;
  const excluded = step === 0.5 ? [0.5, 1, max - 1, max - 0.5] : [1, max - 1];
  if (!validScore(raw, max, step, [])) return { msg: `원점수는 0~${max} 사이${step === 1 ? ' 정수' : `, ${step}점 단위`}로 넣어 주세요.` };
  const n = Number(raw);
  const row = excluded.includes(n) ? null : t.rows?.[Math.round((max - n) / step)];
  if (!row) return { msg: `${fmtStep(n)}점은 나올 수 없는 점수예요.` };
  return { std: row[0], pct: row[1], grade: row[2] };
}

function mount(box) {
  const form = box.querySelector('form');
  const out = name => box.querySelector(`[data-out="${name}"]`);
  const key = box.dataset.cruxExam;
  const subj = box.dataset.cruxSubject;
  let seq = 0;

  function show(res) {
    out('std').textContent = res?.std ?? '—';
    out('pct').textContent = res?.pct ?? '—';
    out('grade').textContent = res?.grade != null ? `${res.grade}등급` : '—';
    const m = out('msg');
    m.textContent = res?.msg || '';
    m.hidden = !res?.msg;
    box.classList.toggle('is-filled', res?.grade != null);
  }

  async function update() {
    const f = new FormData(form);
    const vals = box.dataset.kind === 'split' ? [f.get('common'), f.get('elective_raw')] : [f.get('raw')];
    if (vals.every(isBlank)) return show(null);
    if (vals.some(isBlank)) return show(null);   // 국·수는 두 칸 다 넣었을 때 계산
    const my = ++seq;
    let data;
    try {
      data = await load(key);
    } catch {
      if (my === seq) show({ msg: '계산표를 받지 못했어요. 잠시 뒤 다시 넣어 주세요.' });
      return;
    }
    if (my !== seq) return;
    const t = data?.subjects?.[subj];
    if (!t) return show({ msg: '이 과목은 계산표가 없어요.' });
    show(t.kind === 'split' ? calcSplit(t, f.get('elective'), vals[0], vals[1]) : calcRaw(t, vals[0]));
  }

  form.addEventListener('submit', e => { e.preventDefault(); update(); });
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  // 칸에 손이 가면 미리 받아 둔다(계산 지연 줄이기)
  form.addEventListener('focusin', () => { load(key).catch(() => {}); }, { once: true });
}

if (typeof document !== 'undefined') document.querySelectorAll('[data-score-calc]').forEach(mount);

// 브라우저 밖 검증용: scripts/crux/check_calc.mjs 가 import 해 Crux 표(선택점수별 원점수컷·등급컷)와 대조
export { calcSplit, calcRaw };
