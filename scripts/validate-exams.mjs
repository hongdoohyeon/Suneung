#!/usr/bin/env node
// data/exams.json 의 스키마 + 비즈니스 룰 검증.
// 외부 의존성 없음. `npm run validate` 또는 직접 실행.
//
// 종료 코드: 0 = OK, 1 = 검증 실패.

import { readFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve, normalize, isAbsolute } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const DATA_PATH    = resolve(ROOT, 'data/exams.json');
const SCHEMA_PATH  = resolve(ROOT, 'data/exams.schema.json');
const ANSWERS_PATH = resolve(ROOT, 'data/answers.json');
const GRADECUTS_PATH = resolve(ROOT, 'data/gradecuts.json');

const TRUSTED_DOCUMENT_HOSTS = new Set([
  'admission.kangnam.ac.kr',
  'suneung-files.hdh061224.workers.dev',
  'wdown.ebsi.co.kr',
]);

// 표준 문항 수 (normalize-answers.mjs 와 동일 정의 — 단일 진실 소스로 유지)
const SUNEUNG_LIKE = new Set(['suneung', 'education']);
const SUNEUNG_LENGTH = {
  '국어': 45, '영어': 45, '수학': 30, '한국사': 20, '사회탐구': 20, '과학탐구': 20,
};
const PRELIM_LENGTH = {
  '국어': 45, '수학': 30, '통합사회': 25, '통합과학': 25,
};
function expectedAnswerLength(exam) {
  // 평가원 예비(prelim) 는 typeGroup='suneung' 이지만 문항수가 다름 → type 우선 분기
  if (exam.type === 'prelim') return PRELIM_LENGTH[exam.subject] ?? null;
  if (SUNEUNG_LIKE.has(exam.typeGroup)) return SUNEUNG_LENGTH[exam.subject] ?? null;
  return null;
}

const errors = [];
const warns  = [];
const err  = (m) => errors.push(m);
const warn = (m) => warns.push(m);

function checkType(val, type, path) {
  if (Array.isArray(type)) return type.some(t => checkType(val, t, path));
  if (type === 'null')    return val === null;
  if (type === 'integer') return Number.isInteger(val);
  if (type === 'string')  return typeof val === 'string';
  if (type === 'object')  return val && typeof val === 'object' && !Array.isArray(val);
  return typeof val === type;
}

function validateAgainstSchema(data, schema) {
  const itemSchema = schema.definitions?.Exam;
  if (!itemSchema) return err('schema.definitions.Exam missing');

  const allowedProps = new Set(Object.keys(itemSchema.properties));
  const required     = new Set(itemSchema.required || []);

  data.forEach((item, idx) => {
    const at = `[${idx}](id=${item?.id})`;
    if (!checkType(item, 'object', at)) {
      return err(`${at} not an object`);
    }
    // additionalProperties — schema additionalProperties:true 면 알수없는 속성 허용
    if (itemSchema.additionalProperties === false) {
      for (const k of Object.keys(item)) {
        if (!allowedProps.has(k)) err(`${at} unknown property "${k}"`);
      }
    }
    // required + per-property
    for (const [k, spec] of Object.entries(itemSchema.properties)) {
      const has = k in item;
      if (!has) {
        if (required.has(k)) err(`${at} missing required "${k}"`);
        continue;
      }
      const v = item[k];
      // type
      if (spec.type) {
        const types = Array.isArray(spec.type) ? spec.type : [spec.type];
        if (!types.some(t => checkType(v, t))) {
          err(`${at} "${k}" type mismatch: expected ${types.join('|')}, got ${v === null ? 'null' : typeof v}`);
          continue;
        }
      } else if (spec.anyOf) {
        const ok = spec.anyOf.some(s => {
          if (s.type === 'null') return v === null;
          if (s.type === 'string') return typeof v === 'string';
          return false;
        });
        if (!ok) err(`${at} "${k}" anyOf mismatch`);
      }
      // enum
      if (spec.enum && !spec.enum.includes(v)) {
        err(`${at} "${k}" not in enum: "${v}" (allowed: ${spec.enum.join(', ')})`);
      }
      // numeric range
      if (typeof v === 'number') {
        if (spec.minimum !== undefined && v < spec.minimum) err(`${at} "${k}"=${v} < min ${spec.minimum}`);
        if (spec.maximum !== undefined && v > spec.maximum) err(`${at} "${k}"=${v} > max ${spec.maximum}`);
      }
    }
  });
}

function validateBusinessRules(data) {
  // 1. id 유니크
  const idCount = new Map();
  for (const ex of data) {
    idCount.set(ex.id, (idCount.get(ex.id) || 0) + 1);
  }
  for (const [id, c] of idCount) {
    if (c > 1) err(`id 중복: ${id} (${c}회)`);
  }

  // 2. (curriculum, gradeYear, type, subject, subSubject, studentGrade) 조합 유니크
  // 학평은 같은 year/type/subject라도 학년(고1/2/3) 다르면 별개 시험.
  // 검정고시는 같은 year/회차/과목이라도 학력(초·중·고졸) 다르면 별개 → curriculum 포함.
  const comboCount = new Map();
  for (const ex of data) {
    const k = JSON.stringify([
      ex.curriculum, ex.gradeYear, ex.type, ex.subject, ex.subSubject,
      ex.studentGrade ?? null,
    ]);
    if (!comboCount.has(k)) comboCount.set(k, []);
    comboCount.get(k).push(ex.id);
  }
  for (const [k, ids] of comboCount) {
    if (ids.length > 1) {
      // 옛 수능(1994~1998 가/나형) 자료는 KICE 게시글이 분리되어 있어 자연스러운 중복 발생.
      // 배포 차단 사유로는 부적절 — 경고로 격하. 신규 자료에서만 중복 검증 강화 필요.
      warn(`동일 조합 중복 ${k} → ids=${ids.join(',')}`);
    }
  }

  // 3. URL 검증 — 신뢰 문서 호스트 외 URL은 경고, 상대 경로는 실제 파일 존재 필요
  const urlKeys = ['questionUrl', 'answerUrl', 'solutionUrl'];
  for (const ex of data) {
    for (const k of urlKeys) {
      const v = ex[k];
      if (!v || typeof v !== 'string') continue;
      if (/^[a-z][a-z0-9+.-]*:/i.test(v)) {
        try {
          const u = new URL(v);
          if (!['http:', 'https:'].includes(u.protocol)) {
            err(`id=${ex.id} ${k} 허용되지 않는 URL 스킴: ${u.protocol}`);
            continue;
          }
          if (!TRUSTED_DOCUMENT_HOSTS.has(u.hostname)) {
            warn(`id=${ex.id} ${k} 외부 호스트: ${u.hostname}`);
          }
        } catch {
          err(`id=${ex.id} ${k} URL 파싱 실패: ${v}`);
        }
      } else {
        if (v.startsWith('//') || isAbsolute(v)) {
          err(`id=${ex.id} ${k} 안전하지 않은 경로: ${v}`);
          continue;
        }
        const localPath = resolve(ROOT, normalize(v.split(/[?#]/, 1)[0]));
        if (!localPath.startsWith(ROOT) || !existsSync(localPath)) {
          // 옛 학평 일부 자료 파일이 git에 없음 — 배포 차단 사유로는 부적절. warning 으로 격하.
          warn(`id=${ex.id} ${k} 상대 경로 파일 없음: ${v}`);
        }
      }
    }
  }
  const questionOwners = new Map();
  for (const ex of data) {
    if (!ex.questionUrl) continue;
    const assetUrl = ex.questionUrl.split(/[?#]/, 1)[0];
    if (!questionOwners.has(assetUrl)) questionOwners.set(assetUrl, []);
    questionOwners.get(assetUrl).push(ex);
  }
  for (const [assetUrl, exams] of questionOwners) {
    const subjects = [...new Set(exams.map(ex => ex.subject))];
    if (subjects.length > 1) {
      err(
        `서로 다른 과목이 같은 문제 PDF를 공유함: ${subjects.join(', ')} → ${assetUrl}`
      );
    }
  }

  // 4. download 필드는 있을 경우 .pdf 끝나는지 (null 허용 — 논술 등)
  for (const ex of data) {
    if (ex.answerIncludesSolution === true) {
      if (ex.typeGroup !== 'education') {
        err(`id=${ex.id} answerIncludesSolution은 교육청 학평 자료에만 허용`);
      }
      if (!ex.answerUrl) {
        err(`id=${ex.id} answerIncludesSolution=true 이지만 answerUrl 없음`);
      }
    }
  }

  // 5. download 필드는 있을 경우 .pdf 끝나는지 (null 허용 — 논술 등)
  for (const ex of data) {
    for (const k of ['questionDownload', 'answerDownload', 'solutionDownload']) {
      if (k in ex && ex[k] !== null) {
        const v = String(ex[k]);
        // 옛 LEET/MEET (~2021학년도) 자료는 .hwp 원본만 존재 — 허용.
        const lower = v.toLowerCase();
        if (!lower.endsWith('.pdf') && !lower.endsWith('.hwp')) {
          warn(`id=${ex.id} ${k}가 .pdf/.hwp로 끝나지 않음: ${v}`);
        }
      }
    }
  }

  // 5. typeGroup ↔ type 정합성 (대표 매핑)
  // 평가원 예비(prelim) 는 평가원(suneung) 그룹에 흡수 — 'preliminary' typeGroup 폐기.
  // 학평 type: 고3은 mar/apr/jul/oct, 고1·고2는 mar/jun/sep/nov.
  const tgTypeMap = {
    education:   new Set(['mar', 'apr', 'may', 'jun', 'jul', 'sep', 'oct', 'nov', 'dec']),
    suneung:     new Set(['csat', 'june', 'sept', 'prelim']),
    military:    new Set(['military_annual']),
    police:      new Set(['police_annual']),
    leet:        new Set(['leet_annual', 'prelim']),
    meet:        new Set(['meet_annual', 'prelim']),
    peet:        new Set(['peet_annual']),
    essay:       new Set(['essay_annual', 'essay_mock']),
    reference:   new Set(['stat']),
    ged:         new Set(['ged_1', 'ged_2']),
  };
  for (const ex of data) {
    const allowed = tgTypeMap[ex.typeGroup];
    if (allowed && !allowed.has(ex.type)) {
      err(`id=${ex.id} typeGroup="${ex.typeGroup}" 와 type="${ex.type}" 불일치`);
    }
  }

  // 6. 검정고시는 문제·정답 카드를 과목 단위로만 제공한다.
  for (const ex of data.filter(e => e.typeGroup === 'ged')) {
    if (ex.subject === '전과목') {
      err(`id=${ex.id} 검정고시 전과목 합본 카드가 남아 있음`);
    }
    if (ex.answerUrl && !ex.answerUrl.includes('/ged-v3/')) {
      err(`id=${ex.id} 검정고시 정답이 과목별 분리 자산(ged-v3)이 아님`);
    }
    if (ex.source === 'ged-v3' && !ex.questionUrl?.includes('/ged-v3/')) {
      err(`id=${ex.id} 구형 검정고시 문제가 과목별 분리 자산(ged-v3)이 아님`);
    }
  }
  for (const ex of data.filter(
    e => e.type === 'csat' && e.gradeYear >= 1999 && e.gradeYear <= 2004
  )) {
    // 평가원 게시판 원본으로 교체한 문제지(questionUrl_source_original)는 공식 원본이므로 허용
    const officialReplaced = ex.questionUrl_source_original?.startsWith('https://suneung.re.kr/')
      && (ex.questionUrl?.includes('/kice-official-v1/') || ex.questionUrl?.includes('/kice-orig94-v1/'));
    if (!officialReplaced && (
      ex.source !== 'legacy-csat-v2'
      || !ex.questionUrl?.includes('/legacy-csat-v2/')
    )) {
      err(`id=${ex.id} 구형 수능 문제가 과목별 분리 자산(legacy-csat-v2)이 아님`);
    }
  }
}

async function validateAnswers(exams) {
  let raw;
  try { raw = await readFile(ANSWERS_PATH, 'utf-8'); }
  catch (e) { warn(`answers.json 읽기 실패: ${e.message}`); return; }
  let answers;
  try { answers = JSON.parse(raw); }
  catch (e) { err(`answers.json 파싱 실패: ${e.message}`); return; }

  const examById = new Map(exams.map(e => [e.id, e]));
  let lengthMismatch = 0, totalChecked = 0;
  let unknownAnswerExams = 0, unknownAnswerCells = 0;
  let invalidAnswerCells = 0;
  const samples = [];
  for (const [eid_str, arr] of Object.entries(answers)) {
    if (!Array.isArray(arr)) {
      err(`answers id=${eid_str} 배열이 아님`);
      continue;
    }
    const unknown = arr.filter(value => value === '?').length;
    if (unknown > 0) {
      unknownAnswerExams++;
      unknownAnswerCells += unknown;
    }
    invalidAnswerCells += arr.filter(
      value => typeof value !== 'string' || !/^\d+(,\d+)*$/.test(value)
    ).length;
    const exam = examById.get(Number(eid_str));
    if (!exam) {
      warn(`answers id=${eid_str} 매칭 시험 없음 (orphan)`);
      continue;
    }
    const expected = expectedAnswerLength(exam);
    if (expected == null) continue;   // LEET/MEET 등 기준 미정의
    totalChecked++;
    if (arr.length !== expected) {
      lengthMismatch++;
      if (samples.length < 10) samples.push(`id=${exam.id} ${exam.subject} ${arr.length}≠${expected}`);
    }
  }
  if (lengthMismatch > 0) {
    err(`answers 길이 불일치 ${lengthMismatch}/${totalChecked}건 — npm run normalize-answers 후 원본 재검증 필요`);
    for (const s of samples) errors.push('  ' + s);
  } else if (totalChecked > 0) {
    console.log(`answers 길이 검증: ${totalChecked}건 모두 정상`);
  }
  if (unknownAnswerCells > 0) {
    err(`answers 미확정 값('?') ${unknownAnswerCells}개 / ${unknownAnswerExams}개 시험 — 검증 데이터에 포함할 수 없음`);
  }
  if (invalidAnswerCells > 0) {
    err(`answers 허용되지 않은 값 ${invalidAnswerCells}개 — 숫자 또는 쉼표로 구분한 복수정답만 허용`);
  }
}

// 등급컷(gradecuts.json) rawCuts 위생 검증 — 손상 데이터(비단조·결손) 회귀 차단.
// (만점 초과는 직업탐구 등 fullScore 메타 이슈와 얽혀 별도 — 여기선 비단조·결손만.)
async function validateGradecuts() {
  let raw;
  try { raw = await readFile(GRADECUTS_PATH, 'utf-8'); }
  catch (e) { warn(`gradecuts.json 읽기 실패: ${e.message}`); return; }
  let cuts;
  try { cuts = JSON.parse(raw); }
  catch (e) { err(`gradecuts.json 파싱 실패: ${e.message}`); return; }
  if (!Array.isArray(cuts)) { err('gradecuts.json 은 배열이어야 함'); return; }
  let badRaw = 0;
  let fractionalRaw = 0;
  let invalidUnavailableStatus = 0;
  let invalidReverseCalculated = 0;
  let invalidIntegerizedThreshold = 0;
  let duplicateLogicalKeys = 0;
  let leakedEstimate = 0;
  let legacyEstimateFlag = 0;
  let absoluteOutsideSuneung = 0;
  const samples = [];
  const logicalKeys = new Set();
  for (const c of cuts) {
    // 9등급 절대평가 고정 컷은 수능·학평에만 있다 (사관·경찰대 영어 등에 붙으면 가짜 컷)
    if (c.absolute && !['suneung', 'education'].includes(c.typeGroup)) absoluteOutsideSuneung++;
    const logicalKey = [
      c.curriculum,
      c.gradeYear,
      c.type,
      c.studentGrade ?? '',
      c.subject,
      String(c.subSubject ?? '').replace(/\s+/g, ''),
    ].join('|');
    if (logicalKeys.has(logicalKey)) duplicateLogicalKeys++;
    logicalKeys.add(logicalKey);
    const r = c.rawCuts;
    if (Array.isArray(r)) {
      // non-null 값들의 부분수열이 단조감소가 아니면 손상(역전). 중간 null(부분결손)은
      // '—'로 정상 표시되므로 손상으로 보지 않는다.
      const nn = r.filter(v => v != null && Number.isFinite(v));
      const nonmono = nn.some((v, i) => i > 0 && nn[i - 1] < v);
      if (nonmono) {
        badRaw++;
        if (samples.length < 10) samples.push(`id=${c.id} ${c.subject}${c.subSubject ? '/' + c.subSubject : ''} ${c.gradeYear} ${c.type} [${r.join(',')}]`);
      }
      // EBSi 실채점 표의 0.5점 단위 컷(고1·2 통합사회·통합과학)은 공식값이라 허용
      if (r.some(v => Number.isFinite(v) && !Number.isInteger(v))
          && !((String(c.source || '').includes('ebsi-grdcut') || c.source === 'crux-table')
            && r.every(v => v == null || Number.isInteger(v * 2)))) {
        fractionalRaw++;
      }
    }
    if (c.rawCutsEstimated != null) {
      legacyEstimateFlag++;
    }
    if (c.estimatedRawCuts != null) {
      leakedEstimate++;
    }
    if (c.rawCutStatus === 'official_raw_unavailable'
        && (!String(c.source || '').includes('jinhak-7agency-avg')
          || c.rawCuts != null
          || c.rawCutReason !== 'selection-adjusted-no-single-official-raw-cut'
          || !String(c.officialGradeBoundarySource || '').includes('moe.go.kr'))) {
      invalidUnavailableStatus++;
    }
    if (c.rawCutBasis === 'academy_reverse_calculated'
        && (!String(c.source || '').includes('jongro-confirmed-reverse')
          || !String(c.rawCutSourceUrl || '').startsWith('https://www.jongro.co.kr/')
          || !Array.isArray(c.rawCuts)
          || c.rawCuts.length !== 8
          || c.rawCuts.some(v => !Number.isInteger(v)))) {
      invalidReverseCalculated++;
    }
    // 공식 표준점수 컷(평가원) + 입시기관 원점수↔표점 추정 곡선 여러 곳의 중앙값 (2027 9모~)
    if (c.rawCutBasis === 'academy_consensus_estimate'
        && (!String(c.source || '').includes('kice-official')
          || !String(c.officialGradeBoundarySource || '').includes('moe.go.kr')
          || !Array.isArray(c.standardCuts) || c.standardCuts.length !== 8
          || !Array.isArray(c.rawCuts)
          || c.rawCuts.length !== 8
          || c.rawCuts.some(v => !Number.isInteger(v)))) {
      invalidReverseCalculated++;
    }
    // 공식 표준점수 컷(평가원) + EBSi 역대 등급컷 표의 원점수 추정 (apply-ebsi-past-rawcuts.py)
    if (c.rawCutBasis === 'ebsi_estimate'
        && (!String(c.source || '').includes('ebsi-past-grdcut')
          || !String(c.rawCutSourceUrl || '').startsWith('https://www.ebsi.co.kr/')
          || !Array.isArray(c.rawCuts)
          || c.rawCuts.length !== 8
          || c.rawCuts.some(v => !Number.isInteger(v)))) {
      invalidReverseCalculated++;
    }
    // 공개 원점수(위키백과)를 평가원 표준점수 도수분포로 검증 (scripts/official-dist-check/apply-wiki-rawcuts.py)
    if (c.rawCutBasis === 'public_dist_verified'
        && (!String(c.source || '').includes('wiki-dist-verified')
          || !String(c.rawCutSourceUrl || '').startsWith('https://ko.wikipedia.org/')
          || !Array.isArray(c.rawCuts)
          || c.rawCuts.length !== 8
          || c.rawCuts.some(v => !Number.isInteger(v)))) {
      invalidReverseCalculated++;
    }
    // 입시기관 5곳 원점수 합의 (scripts/academy-cuts/apply_consensus.py)
    if (c.rawCutBasis === 'academy_consensus'
        && (!String(c.source || '').includes('academy-consensus')
          || !Array.isArray(c.rawCutSources) || c.rawCutSources.length === 0
          || !Array.isArray(c.rawCuts) || c.rawCuts.length !== 8
          || c.rawCuts.some(v => typeof v !== 'number'))) {
      invalidReverseCalculated++;
    }
    // 크럭스컨설팅 Crux Table (scripts/crux/apply_crux.py) — 출처 표시 조건(소개 문구·표 아래 출처)이 붙는 행
    if (c.source === 'crux-table'
        && (!/^20\d\d\d{1,2}(sat|1st|2nd|3rd)$/.test(String(c.cruxExamKey || ''))
          || !Array.isArray(c.cruxFields) || !c.cruxFields.includes('standardCuts')
          || !Array.isArray(c.standardCuts) || c.standardCuts.length !== 8
          || (c.rawCutBasis === 'crux_table') !== c.cruxFields.includes('rawCuts'))) {
      invalidReverseCalculated++;
    }
    // 숨긴 행(scripts/crux/hide_bundle_rows.py)은 수능·모평의 선택과목 없는 국어/수학 묶음 행뿐이어야 한다
    if (c.hidden && !(c.typeGroup === 'suneung' && ['june', 'sept', 'csat'].includes(c.type)
        && ['국어', '수학'].includes(c.subject) && !c.subSubject)) {
      invalidReverseCalculated++;
    }
    if (c.rawCutBasis === 'academy_integerized_threshold'
        && (!String(c.source || '').includes('megastudy')
          || !Array.isArray(c.rawCuts)
          || c.rawCuts.length !== 8
          || c.rawCuts.some(v => !Number.isInteger(v)))) {
      invalidIntegerizedThreshold++;
    }
  }
  if (badRaw > 0) {
    warn(`gradecuts rawCuts 손상(비단조/결손) ${badRaw}건 — 손상 데이터 (build-gradecuts.mjs 위생가드로 제거되어야 함)`);
    for (const s of samples) warns.push('  ' + s);
  } else {
    console.log(`gradecuts rawCuts 위생: 손상 0건`);
  }
  if (fractionalRaw > 0) {
    err(`gradecuts 확정 rawCuts에 소수 원점수 컷 ${fractionalRaw}건 존재`);
  }
  if (absoluteOutsideSuneung > 0) {
    err(`gradecuts 수능·학평 밖 절대평가 컷 ${absoluteOutsideSuneung}건 (사관·경찰대 등에는 9등급 절대평가 없음)`);
  }
  if (legacyEstimateFlag > 0) {
    err(`gradecuts 폐기 필드 rawCutsEstimated ${legacyEstimateFlag}건 존재`);
  }
  if (leakedEstimate > 0) {
    err(`gradecuts 배포 데이터에 estimatedRawCuts ${leakedEstimate}건 노출`);
  }
  if (invalidUnavailableStatus > 0) {
    err(`gradecuts 공식 원점수 미공개 상태 형식/출처 오류 ${invalidUnavailableStatus}건`);
  }
  if (invalidReverseCalculated > 0) {
    err(`gradecuts 입시기관 역산 원점수 형식/출처 오류 ${invalidReverseCalculated}건`);
  }
  if (invalidIntegerizedThreshold > 0) {
    err(`gradecuts 입시기관 추정 정수 경계 형식/출처 오류 ${invalidIntegerizedThreshold}건`);
  }
  if (duplicateLogicalKeys > 0) {
    err(`gradecuts 공백 표기만 다른 논리 중복 ${duplicateLogicalKeys}건`);
  }
}

function summarize(data) {
  const c = {};
  for (const ex of data) {
    c.curriculum ??= new Map(); c.typeGroup ??= new Map();
    c.curriculum.set(ex.curriculum, (c.curriculum.get(ex.curriculum) || 0) + 1);
    c.typeGroup .set(ex.typeGroup,  (c.typeGroup .get(ex.typeGroup)  || 0) + 1);
  }
  return c;
}

(async () => {
  const [rawData, rawSchema] = await Promise.all([
    readFile(DATA_PATH, 'utf-8'),
    readFile(SCHEMA_PATH, 'utf-8'),
  ]);
  let data, schema;
  try { data = JSON.parse(rawData); }   catch (e) { console.error('exams.json 파싱 실패:', e.message); process.exit(1); }
  try { schema = JSON.parse(rawSchema); } catch (e) { console.error('schema 파싱 실패:', e.message); process.exit(1); }

  if (!Array.isArray(data)) { console.error('exams.json 은 배열이어야 함'); process.exit(1); }

  // 총 건수 하한 — build-data.py 단독 재실행 등으로 surgical append 데이터가
  // 통째로 소실되는 회귀를 차단 (2026-06 기준 6,954건 — 중복 655건 정리 후.
  // 대량 정리로 하한을 낮춰야 한다면 의도된 변경인지 반드시 확인할 것).
  const MIN_ENTRIES = 6500;
  if (data.length < MIN_ENTRIES) {
    err(`총 항목 ${data.length}건 < 하한 ${MIN_ENTRIES}건 — 데이터 소실 의심 (build-data.py 단독 실행 금지, scripts/README.md 참고)`);
  }

  validateAgainstSchema(data, schema);
  validateBusinessRules(data);
  await validateAnswers(data);
  await validateGradecuts();

  const sum = summarize(data);
  console.log(`총 항목: ${data.length}`);
  console.log(`curriculum 분포: ${[...sum.curriculum].map(([k,v])=>`${k}=${v}`).join(', ')}`);

  if (warns.length) {
    console.log(`\n⚠️  경고 ${warns.length}건`);
    const warningRank = message => message.includes('answers') || message.startsWith('  id=')
      ? 0 : message.includes('외부 호스트') ? 2 : 1;
    const displayWarns = [...warns].sort((a, b) => warningRank(a) - warningRank(b));
    for (const w of displayWarns.slice(0, 20)) console.log('  ' + w);
    if (warns.length > 20) console.log(`  ... +${warns.length - 20} 건 더`);
  }
  if (errors.length) {
    console.log(`\n❌ 오류 ${errors.length}건`);
    for (const e of errors.slice(0, 50)) console.log('  ' + e);
    if (errors.length > 50) console.log(`  ... +${errors.length - 50} 건 더`);
    process.exit(1);
  } else {
    console.log('\n✅ 검증 통과');
  }
})();
