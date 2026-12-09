'use strict';
// 사이트 공통 환경설정 — <head> 에서 동기 로드 (CSP상 인라인 스크립트 불가).
//  · 테마: 시스템 설정 기본, 헤더 버튼으로 전환 → localStorage 'kicegg:theme'
//  · 스포일러 방지: 들어올 때마다 켜짐(끈 상태는 그 탭 sessionStorage 에만) → html[data-spoiler="on"] 이면 등급컷·난이도 블러
//  · 헤더 스크롤 경계선, 모바일 메뉴, 가로 스크롤 탭 가장자리 흐림
(function () {
  var root = document.documentElement;

  // 같은 첫 화면이 / · /archive.html · /index.html 세 주소로 열려 GA '페이지' 보고서가 쪼개졌다(2026-10).
  // 캐논컬(/)로 모으고 검색어·필터 쿼리는 그대로 넘긴다. 로컬 확인(127.0.0.1)·file:// 은 건드리지 않는다.
  try {
    if (/^https?:$/.test(location.protocol) && !/^(localhost|127\.0\.0\.1)$/.test(location.hostname)
        && /^\/(archive|index)\.html$/.test(location.pathname)) {
      location.replace('/' + location.search + location.hash);
      return;
    }
  } catch (e) {}

  // 글꼴 CSS(Pretendard)는 첫 화면을 막지 않게 비동기로 붙인다.
  // 처음 방문: 페이지 로드 뒤에 받는다(첫 표시가 1~2초 빨라짐). 한 번 받은 적 있으면 바로 붙여 글꼴 깜빡임을 줄인다.
  try {
    var self = document.currentScript && document.currentScript.src;
    if (self) {
      var fontHref = new URL('vendor/pretendard/pretendardvariable-dynamic-subset.css?v=eccae2f9f094242f319f', self).href;
      var addFont = function () {
        if (document.getElementById('kicegg-font')) return;
        var l = document.createElement('link');
        l.id = 'kicegg-font'; l.rel = 'stylesheet'; l.href = fontHref;
        document.head.appendChild(l);
        try { localStorage.setItem('kicegg:font', '1'); } catch (e) {}
      };
      var seen = false;
      try { seen = localStorage.getItem('kicegg:font') === '1'; } catch (e) {}
      if (seen || document.readyState === 'complete') addFont(); else addEventListener('load', addFont);
    }
  } catch (e) {}

  // 기출검색: 목록 데이터를 스크립트 모듈 로딩을 기다리지 않고 바로 요청 (app.js 가 이 요청을 이어받음)
  try {
    if (/^\/(archive\.html|index\.html)?$/.test(location.pathname)) {   // 첫 화면(/)만 — /paper/ 같은 하위 경로는 상대 주소가 어긋나 404
      var me = document.currentScript && document.currentScript.src;
      var ver = me ? (me.split('v=')[1] || '') : '';
      var tab = new URLSearchParams(location.search).get('tab') || 'senior';
      if (/^[a-z]+$/.test(tab)) {
        window.__kiceggArchive = { tab: tab, data: fetch('data/archive/' + tab + '.json?v=' + ver).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }) };
        // 1등급컷·난이도 표도 같이 요청 — 첫 그리기가 이 값을 기다려 한 번에 그리게 한다(두 번 그리면 LCP 가 늦어짐)
        window.__kiceggCuts = fetch('data/archive/cuts.json?v=' + ver).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
      }
    }
  } catch (e) {}
  // 기출검색: 화면 상태를 바꾸는 주소 키(검색어·필터·탭)가 있으면, 빌드 때 미리 그린 기본 목록을 첫 화면부터 숨긴다
  // (style.css html[data-urlstate]). 목록은 app.js STATE_PARAMS 와 같다.
  try {
    var sp = new URLSearchParams(location.search);
    if (['tab', 'q', 'search', 'typeGroup', 'type', 'gradeYear', 'subject', 'subjects', 'subSubject', 'subSubjects', 'has', 'cut', 'sort', 'tier', 'page']
      .some(function (k) { return sp.has(k); })) root.setAttribute('data-urlstate', '');
  } catch (e) {}
  // 문항 검색·시험지 만들기는 베타 — PC 왼쪽 목록과 모바일 아래 탭 모두에 딱지를 붙인다.
  // (모든 페이지가 이 스크립트를 <head> 에서 공통 로드하므로 마크업을 페이지마다 고치지 않아도 된다)
  function markBetaNav() {
    // 시험지 만들기(베타) 공개: 페이지마다 '준비 중' 링크로 박혀 있는 것을 /paper/ 로 바꾼다
    var soon = document.querySelectorAll('a[href$="soon.html#builder"]');
    for (var j = 0; j < soon.length; j++) {
      soon[j].setAttribute('href', '/paper/');
      soon[j].classList.remove('is-soon');
      var em = soon[j].querySelector('em'); if (em) em.remove();
    }
    var note = document.querySelectorAll('.more-sheet__soon');   // 더보기 시트의 '시험지 만들기 준비하고 있어요' 안내
    for (var n = 0; n < note.length; n++) note[n].remove();
    var links = document.querySelectorAll('.header-nav a[href$="items.html"], .header-nav a[href="/paper/"]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].querySelector('.nav-beta')) continue;
      var beta = document.createElement('em');
      beta.className = 'nav-beta';
      beta.textContent = '베타';
      links[i].appendChild(beta);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', markBetaNav);
  else markBetaNav();

  var THEME_KEY = 'kicegg:theme';
  var SPOILER_KEY = 'kicegg:spoiler';

  function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
  function write(key, value) { try { localStorage.setItem(key, value); } catch (e) {} }

  var mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  function currentTheme() {
    var saved = read(THEME_KEY);
    if (saved === 'dark' || saved === 'light') return saved;
    return mq && mq.matches ? 'dark' : 'light';
  }
  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#161618' : '#f4f3ee');   // style.css --bg 와 같게
    var btns = document.querySelectorAll('.theme-toggle');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-label', theme === 'dark' ? '라이트 모드로 전환' : '다크 모드로 전환');
    }
  }
  applyTheme(currentTheme());
  if (mq && mq.addEventListener) {
    mq.addEventListener('change', function () { if (!read(THEME_KEY)) applyTheme(currentTheme()); });
  }

  // 스포일러 방지는 사이트에 새로 들어올 때마다 켜진 채로 시작 — 끈 상태는 지금 탭(sessionStorage)에만 기억
  try { localStorage.removeItem(SPOILER_KEY); } catch (e) {}
  function readSession(key) { try { return sessionStorage.getItem(key); } catch (e) { return null; } }
  function spoilerOn() { return readSession(SPOILER_KEY) !== 'off'; }
  // 안내 줄 문구 — 켜짐: 원래 문구 + [결과 보기] / 꺼짐: '보여 주고 있어요' + [다시 가리기] (높이 그대로)
  function syncSpoilerNotes(on) {
    var ns = document.querySelectorAll('.spoil-note');
    for (var i = 0; i < ns.length; i++) {
      var n = ns[i], s = n.querySelector('span'), b = n.querySelector('[data-spoiler-off]');
      if (!s) continue;
      if (n.getAttribute('data-on-html') == null) {
        n.setAttribute('data-on-html', s.innerHTML);
        if (b) { n.setAttribute('data-on-btn', b.textContent); n.setAttribute('data-on-primary', b.classList.contains('btn--primary') ? '1' : ''); }
      }
      s.innerHTML = on ? n.getAttribute('data-on-html') : '<b>등급컷·표준점수·난이도</b>를 보여 주고 있어요.';
      if (b) { b.textContent = on ? n.getAttribute('data-on-btn') : '다시 가리기'; b.classList.toggle('btn--primary', on && !!n.getAttribute('data-on-primary')); }
    }
  }
  function applySpoiler(on) {
    root.setAttribute('data-spoiler', on ? 'on' : 'off');
    syncSpoilerNotes(on);
    var sw = document.querySelectorAll('[data-spoiler-toggle]');
    for (var i = 0; i < sw.length; i++) sw[i].setAttribute('aria-checked', on ? 'true' : 'false');
  }
  applySpoiler(spoilerOn());

  function setSpoiler(on) {
    try { sessionStorage.setItem(SPOILER_KEY, on ? 'on' : 'off'); } catch (e) {}
    applySpoiler(on);
    document.dispatchEvent(new CustomEvent('kicegg:spoiler', { detail: { on: on } }));
  }
  window.kiceggPrefs = { setSpoiler: setSpoiler, spoilerOn: spoilerOn };

  // ── 모션(2026-10 시안) ──────────────────────────────────
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  // 테마 — 누른 버튼 자리에서 새 색이 동그랗게 번진다(style.css html[data-vt="theme"])
  function switchTheme(next, btn) {
    if (reduced || !document.startViewTransition || !btn) { applyTheme(next); return; }
    var r = btn.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    root.style.setProperty('--vt-x', x + 'px');
    root.style.setProperty('--vt-y', y + 'px');
    root.style.setProperty('--vt-r', Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) + 'px');
    root.setAttribute('data-vt', 'theme');
    var t = document.startViewTransition(function () { applyTheme(next); });
    t.ready.catch(function () {});
    t.finished.catch(function () {}).then(function () { if (root.getAttribute('data-vt') === 'theme') root.removeAttribute('data-vt'); });
  }
  // 스포일러 방지 끄기 — 화면 위쪽 값부터 차례로 걷힌다(아래로 갈수록 늦게, 같은 줄은 왼쪽부터)
  function revealWave() {
    var els = document.querySelectorAll('.spoil-val'), h = innerHeight;
    for (var i = 0; i < els.length; i++) {
      var b = els[i].getBoundingClientRect();
      els[i].style.setProperty('--sd', b.bottom < 0 || b.top > h ? '0ms' : Math.round(Math.max(0, b.top) / h * 220) + 'ms');
    }
  }
  // 상세에서 같은 회차 다른 과목·선택과목으로 옮길 때는 페이지 전환 효과 없이 바로 — 표만 바뀌는 느낌
  var NO_VT = 'kicegg:no-vt';
  window.addEventListener('pagereveal', function (e) {
    var skip = null;
    try { skip = sessionStorage.getItem(NO_VT); sessionStorage.removeItem(NO_VT); } catch (er) {}
    if (!e.viewTransition) return;
    // 화면 회전 등으로 전환이 취소되면 브라우저가 이 약속들을 거부한다 — 처리 안 하면 콘솔·GA 에 오류로 남는다
    e.viewTransition.ready.catch(function () {});
    e.viewTransition.finished.catch(function () {});
    if (skip) e.viewTransition.skipTransition();
  });

  // 좌우로 넘기는 영역 — 가장자리 흐림(.hscroll) + 넘길 쪽에만 ‹ › 버튼
  var SCROLLERS = '.hscroll, .latest-rail';
  var ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>';
  function fade(el) {
    // 조금만 밀린 상태(첫 항목이 거의 다 보임)에서는 화살표를 띄우지 않는다 — 화살표가 첫 항목을 덮어 누르기 어려움
    var l = el.scrollLeft > 24, r = el.scrollLeft + el.clientWidth < el.scrollWidth - 24;
    if (el.classList.contains('hscroll')) { el.classList.toggle('more-l', l); el.classList.toggle('more-r', r); }
    var w = el.parentNode;
    if (w && w.classList && w.classList.contains('hscroll-wrap')) { w.classList.toggle('can-l', l); w.classList.toggle('can-r', r); }
  }
  function addArrows(el) {
    var wrap = document.createElement('div');
    wrap.className = 'hscroll-wrap';
    el.parentNode.insertBefore(wrap, el);
    wrap.appendChild(el);
    [['prev', '이전 항목 보기', -1], ['next', '다음 항목 보기', 1]].forEach(function (d) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'hscroll-btn hscroll-btn--' + d[0];
      b.setAttribute('aria-label', d[1]);
      b.tabIndex = -1;   // 키보드는 탭 이동으로 충분 — 버튼은 마우스·터치 보조
      b.innerHTML = d[2] < 0 ? ARROW : ARROW.replace('M15 6l-6 6 6 6', 'M9 6l6 6-6 6');
      b.addEventListener('click', function () { el.scrollBy({ left: d[2] * Math.max(160, el.clientWidth * 0.7), behavior: 'smooth' }); });
      wrap.appendChild(b);
    });
  }
  function initScrollers() {
    var els = document.querySelectorAll(SCROLLERS);
    for (var i = 0; i < els.length; i++) {
      (function (el) {
        if (el.dataset.fadeBound) { fade(el); return; }
        el.dataset.fadeBound = '1';
        addArrows(el);
        // 현재 항목이 화면 밖일 때만, 화살표 자리를 비워 두고 보이게 민다
        var cur = el.querySelector('[aria-current="page"], [aria-current="true"], .is-active');
        if (cur) {
          var er = el.getBoundingClientRect(), cr = cur.getBoundingClientRect();
          if (cr.right > er.right - 44) el.scrollLeft += cr.left - er.left - 52;
        }
        el.addEventListener('scroll', function () { fade(el); }, { passive: true });
        if (window.ResizeObserver) new ResizeObserver(function () { fade(el); }).observe(el);
        if (window.MutationObserver) new MutationObserver(function () { fade(el); }).observe(el, { childList: true, subtree: true });
        fade(el);
      })(els[i]);
    }
  }
  window.kiceggInitScrollers = initScrollers;

  function init() {
    applyTheme(currentTheme());
    applySpoiler(spoilerOn());

    var header = document.querySelector('.site-header');
    if (header) {
      var onScroll = function () { header.classList.toggle('is-scrolled', window.scrollY > 4); };
      window.addEventListener('scroll', onScroll, { passive: true });
      onScroll();
    }

    document.addEventListener('click', function (e) {
      var t = e.target.closest ? e.target : null;
      if (!t) return;
      var themeBtn = t.closest('.theme-toggle');
      if (themeBtn) {
        var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        write(THEME_KEY, next);
        switchTheme(next, themeBtn);
        return;
      }
      var sw = t.closest('[data-spoiler-toggle]');
      if (sw) { if (spoilerOn()) revealWave(); setSpoiler(!spoilerOn()); return; }
      var off = t.closest('[data-spoiler-off]');
      if (off) { var wasOn = spoilerOn(); if (wasOn) revealWave(); setSpoiler(!wasOn); return; }   // 꺼진 뒤엔 같은 버튼이 '다시 가리기'
      if (t.closest('.exam__subjects-row a[href]')) { try { sessionStorage.setItem(NO_VT, '1'); } catch (er) {} return; }
      // 더보기 시트 — 바깥(어두운 바탕)을 누르면 닫는다
      if (t.classList && t.classList.contains('more-sheet')) {
        t.hidden = true;
        var mb = document.querySelector('.menu-toggle[aria-controls="' + t.id + '"]');
        if (mb) mb.setAttribute('aria-expanded', 'false');
        return;
      }
      var menuBtn = t.closest('.menu-toggle');
      if (menuBtn) {
        var nav = document.getElementById(menuBtn.getAttribute('aria-controls'));
        if (!nav) return;
        var open = nav.hidden;
        nav.hidden = !open;
        menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      }
    });
    // 헤더 검색 — 검색어가 있으면 기출검색으로, 비어 있거나(좁은 화면은 돋보기만) 기출검색 화면이면 본문 검색창으로
    function focusSearch() {
      var input = document.getElementById('searchInput');
      if (!input) return false;
      input.scrollIntoView({ block: 'center' }); input.focus();
      return true;
    }
    document.addEventListener('submit', function (e) {
      var form = e.target.closest && e.target.closest('.header-search');
      if (!form) return;
      var q = (form.querySelector('input[name="q"]') || {}).value || '';
      var shown = form.querySelector('input[name="q"]') && form.querySelector('input[name="q"]').offsetParent;
      if (q.trim() && shown) {
        var body = document.getElementById('searchInput');
        if (!body) return;   // 일반 제출(?q=…)
        e.preventDefault();   // 기출검색 화면: 새로고침 없이 본문 검색창에 넣어 바로 검색
        body.value = q.trim();
        body.dispatchEvent(new Event('input', { bubbles: true }));
        form.querySelector('input[name="q"]').value = '';
        focusSearch();
        return;
      }
      e.preventDefault();
      if (!focusSearch()) location.href = form.getAttribute('action') + '?focus=search';
    });
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('.header-search--icon');
      if (a && focusSearch()) e.preventDefault();
    });

    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var btn = document.querySelector('.menu-toggle[aria-expanded="true"]');
      if (!btn) return;
      var nav = document.getElementById(btn.getAttribute('aria-controls'));
      if (nav) nav.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
      btn.focus();
    });

    // 현재 페이지 메뉴 표시
    var path = location.pathname.split('/').pop() || 'index.html';
    var links = document.querySelectorAll('.header-nav a, .side-links a');
    for (var i = 0; i < links.length; i++) {
      var href = (links[i].getAttribute('href') || '').replace(/^\//, '') || '/';   // 404 처럼 절대 경로('/calendar.html')로 단 메뉴도 같게
      if (href === path || ((path.indexOf('exam') === 0 || path === 'index.html' || path === 'archive.html') && href === '/')) links[i].setAttribute('aria-current', 'page');
    }
    initScrollers();
    // 첫 그림이 끝난 뒤부터만 스위치 손잡이가 움직인다(새 페이지에서 제자리 손잡이가 미끄러지며 깜빡이지 않게)
    requestAnimationFrame(function () { requestAnimationFrame(function () { root.classList.add('is-ready-motion'); }); });
  }
  if (document.readyState !== 'loading') init();
  else document.addEventListener('DOMContentLoaded', init);
})();
