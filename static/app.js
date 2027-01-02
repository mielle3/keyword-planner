"use strict";
/* 키워드 플래너 화면 동작 */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const api = async (path, body) => {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok && j.error) throw new Error(j.error);
  return j;
};

let STATE = null, RESULT = null, SAVED = [], CURRENT_TOPIC = null, SORT = { key: "score", dir: -1 }, POLL = null, ITEMS = {};
let ANALYZE = null, SAVED_FILTER = "전체", PREEMPT = null;

/* ---------- 표시 형식 ---------- */
function fmtN(n) {
  if (n == null) return null;
  if (n >= 100000000) return (n / 100000000).toFixed(1).replace(/\.0$/, "") + "억";
  if (n >= 10000) return (n / 10000).toFixed(n >= 100000 ? 0 : 1).replace(/\.0$/, "") + "만";
  return n.toLocaleString("ko-KR");
}
function fmtTime(iso) {
  const d = new Date(iso);
  return d.toLocaleString("ko-KR", { timeZone: "Asia/Seoul", month: "long", day: "numeric", weekday: "short", hour: "2-digit", minute: "2-digit" });
}
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 1800);
}
async function copy(text, label = "복사했어요") {
  try { await navigator.clipboard.writeText(text); }
  catch { const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
  toast(label);
}
function demandText(it) {
  const m = it.metrics || {};
  if (m.volume != null) return { v: fmtN(m.volume), sub: "월 검색" };
  return { v: Math.round(it.parts?.demand ?? it.ac_index), sub: "수요 지수(추정)", est: true };
}
function siteMark(it) { return it.site_fit ? `<span class="site-mark" title="${esc(STATE?.site?.name || "내 사이트")} 연계 · ${esc(it.site_fit)}">${esc(STATE?.site?.name || "내 사이트")}</span>` : ""; }
function siteBadge(it) { return it.site_fit ? `<span class="site-badge" title="내 사이트 서비스(${esc(it.site_fit)})와 연결되는 키워드">${esc(STATE?.site?.name || "내 사이트")} 연계</span>` : ""; }
function urgPill(u) { return u ? `<span class="pill urg-${esc(u)}">${esc(u === "상시" ? "언제든" : u)}</span>` : ""; }

/* ---------- 탭 ---------- */
/* ---------- 뒤로·앞으로 가기: 화면 상태를 브라우저 기록에 쌓음 ---------- */
const navNow = () => ({ tab: document.body.dataset.tab || "today", view: typeof VIEW === "undefined" ? "front" : VIEW,
  topic: CURRENT_TOPIC, ns: typeof NEWS_SEC === "undefined" ? "전체" : NEWS_SEC });
function navPush(patch) {
  const next = { ...navNow(), ...patch };
  delete next.drawer; delete next.dialog;
  Object.assign(next, patch);
  if (!patch.drawer && !patch.dialog) hideDrawer();  // 다른 화면으로 가면 열린 기획안은 닫기
  history.pushState(next, "", "#" + next.tab);
}
function showTab(name, push = true) {
  if (name === "drafts" && typeof markDockSeen === "function") setTimeout(() => { markDockSeen(); renderDock(); }, 0);
  if (push && document.body.dataset.tab && document.body.dataset.tab !== name) navPush({ tab: name });
  document.body.dataset.tab = name;
  $$(".tabs [data-tab]").forEach(b => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  $$(".view").forEach(v => v.hidden = v.id !== "view-" + name);
  if (name === "saved") renderSaved();
  if (name === "settings") renderSettings();
  if (name === "preempt") renderPreempt();
  if (name === "news") { if (!NEWS) loadNews(); else renderNews(); }
  if (name === "analyze") { if (!EG) loadEvergreen(); else renderEvergreen(); }
  if (name === "drafts") loadDrafts();
  window.scrollTo({ top: 0 });
}
$$(".tabs [data-tab]").forEach(b => b.addEventListener("click", () => showTab(b.dataset.tab)));

/* ---------- 상태 ---------- */
async function loadState() {
  STATE = await api("/api/state");
  renderLevel();
  renderTodayShell();
  if (STATE.auto_topics) setTimeout(() => toast("‘공연·여행 (떠나셈 맞춤)’ 주제로 시작했어요 · ‘내 주제’에서 바꿀 수 있어요"), 600);
}
function renderLevel() {
  if ($("#appVer") && !$("#appVer").classList.contains("has-upd")) $("#appVer").textContent = STATE.version ? "v" + STATE.version.slice(5) : "";
  if ($("#verNow")) $("#verNow").textContent = STATE.version ? "지금 v" + STATE.version.slice(5) : "";
  const lv = STATE.level;
  const names = { 1: "기본 분석", 2: "검색량 분석", 3: "정밀 분석" };
  $("#levelBadge").innerHTML = `<button class="level-pill" id="levelPill" title="설정에서 키를 넣으면 분석 단계가 올라갑니다">
    <span class="level-dots">${[1, 2, 3].map(i => `<i class="${i <= lv ? "on" : ""}"></i>`).join("")}</span><span class="lp-lv">${lv}단계</span><span class="lp-text"> · ${names[lv]}</span></button>`;
  $("#levelPill").onclick = () => showTab("settings");
  $("#levelPill").title = `설정에서 키를 넣으면 분석 단계가 올라갑니다 · 버전 ${STATE.version || ""}`;
}

/* ---------- 오늘의 추천: 셸 ---------- */
function renderTodayShell() {
  const has = STATE.topics.length > 0;
  $("#onboarding").hidden = has;
  $("#todayMain").hidden = !has;
  if (!has) { renderOnboarding(); return; }
  const tlist = STATE.topics.join(" · ") + (STATE.include_issues ? " · 오늘의 이슈 · 분야별 뉴스(사회·문화·경제·국제 등)" : "");
  $("#myTopics").innerHTML = `<button class="topic-btn" id="editTopics" title="${esc(tlist)} · 눌러서 바꾸기">
    <span class="tb-k">내 주제</span><b>${STATE.topics.length}개</b><span class="tb-v">${esc(tlist)}</span><span class="tb-edit">변경</span></button>`;
  $("#editTopics").onclick = openTopicDialog;
  const est = { "빠름": "1분", "보통": "2분", "정밀": "4분" };
  $("#runEst").textContent = `${STATE.scale} · ~${est[STATE.scale] || "1분"}`;
  $("#scaleSeg").innerHTML = STATE.scales.map(s => `<button role="radio" aria-checked="${s === STATE.scale}" data-s="${s}" title="예상 소요 약 ${est[s]} (추정)">${s}<small>~${est[s]}</small></button>`).join("");
  $$("#scaleSeg button").forEach(b => b.onclick = async () => { STATE = await api("/api/prefs", { scale: b.dataset.s }); renderTodayShell(); });
  $("#mineInput").value = (STATE.my_keywords || []).join("\n");
  $("#mineCount").textContent = STATE.my_keywords?.length || "";
}

function topicPickerHTML(selected) {
  const ex = STATE.topic_examples || {};
  const presets = `<div class="presets"><span class="presets-label">추천 묶음 · 누르면 한 번에 골라져요</span>${(STATE.topic_presets || []).map((p, i) =>
    `<button type="button" class="preset" data-preset="${i}"><b>${esc(p.name)}</b><span>${p.topics.map(esc).join(" · ")}</span></button>`).join("")}</div>`;
  const groups = Object.entries(STATE.topics_catalog).map(([g, ts]) => `
    <section class="tg">
      <header class="tg-head"><h3>${esc(g)}</h3><span class="tg-count"></span><button type="button" class="tg-all">모두 선택</button></header>
      <div class="tiles">${ts.map(t => `<button type="button" class="tile" aria-pressed="${selected.includes(t)}" data-topic="${esc(t)}">
        <span class="tile-name">${esc(t)}</span><span class="tile-ex">${(ex[t] || []).map(esc).join(" · ")}</span><span class="tile-check" aria-hidden="true"></span></button>`).join("")}</div>
    </section>`).join("");
  return presets + `<div class="tg-grid">${groups}</div>`;
}
function bindPicker(root, onChange) {
  const sync = () => {
    $$(".tg", root).forEach(g => {
      const n = $$(".tile[aria-pressed=true]", g).length, all = $$(".tile", g).length;
      $(".tg-count", g).textContent = n ? `${n}개 선택` : "";
      $(".tg-all", g).textContent = n === all ? "모두 해제" : "모두 선택";
    });
    $$(".preset", root).forEach(b => {
      const want = STATE.topic_presets[+b.dataset.preset].topics;
      const on = new Set(pickedIn(root));
      b.classList.toggle("on", want.length === on.size && want.every(x => on.has(x)));
    });
    onChange();
  };
  $$(".tile", root).forEach(c => c.onclick = () => { c.setAttribute("aria-pressed", String(c.getAttribute("aria-pressed") !== "true")); sync(); });
  $$(".tg-all", root).forEach(b => b.onclick = () => {
    const tiles = $$(".tile", b.closest(".tg")), on = tiles.every(x => x.getAttribute("aria-pressed") === "true");
    tiles.forEach(x => x.setAttribute("aria-pressed", String(!on))); sync();
  });
  $$(".preset", root).forEach(b => b.onclick = () => {
    const want = STATE.topic_presets[+b.dataset.preset].topics;
    $$(".tile", root).forEach(x => x.setAttribute("aria-pressed", String(want.includes(x.dataset.topic)))); sync();
  });
  sync();
}
const pickedIn = root => $$(".tile[aria-pressed=true]", root).map(c => c.dataset.topic);

function renderOnboarding() {
  const el = $("#onboarding");
  el.innerHTML = `<div class="card onboard">
    <div class="onboard-head">
      <div class="eyebrow">시작하기 · 1분이면 끝나요</div>
      <h1>어떤 블로그를 운영하세요?</h1>
      <p class="muted">네이버 블로그 공식 주제 중 내 블로그 분야를 골라 주세요. 매일 이 주제 안에서 쓸 만한 키워드를 찾아 순위와 글 기획안으로 정리해 드려요.</p>
    </div>
    <div class="topic-picker" id="obPicker">${topicPickerHTML([])}</div>
    <div class="onboard-foot">
      <span class="muted" id="obCount">주제를 골라 주세요 (권장 3~6개)</span>
      <button class="btn primary lg" id="obStart" disabled>이 주제로 시작하기</button>
    </div></div>`;
  const upd = () => { const n = pickedIn($("#obPicker")).length; $("#obCount").textContent = n ? `${n}개 선택` : "주제를 골라 주세요 (권장 3~6개)"; $("#obStart").disabled = !n; };
  bindPicker($("#obPicker"), upd);
  $("#obStart").onclick = async () => {
    STATE = await api("/api/prefs", { topics: pickedIn($("#obPicker")) });
    renderTodayShell(); showEmptyOrResult(); toast("주제를 저장했어요");
  };
}
function openDialog(d) {
  if (d.open) return;
  d.showModal();
  navPush({ dialog: d.id });
  if (!d.dataset.navBound) {
    d.dataset.navBound = "1";
    d.addEventListener("close", () => { if (history.state?.dialog === d.id) history.back(); });
  }
}
function openTopicDialog() {
  const d = $("#topicDialog");
  $("#topicPicker").innerHTML = topicPickerHTML(STATE.topics);
  const upd = () => $("#pickCount").textContent = `${pickedIn($("#topicPicker")).length}개 선택`;
  bindPicker($("#topicPicker"), upd);
  $("#pickNone").onclick = () => { $$("#topicPicker .tile").forEach(c => c.setAttribute("aria-pressed", "false")); bindPicker($("#topicPicker"), upd); };
  openDialog(d);
}
$("#topicForm").addEventListener("submit", async e => {
  const btn = e.submitter;
  if (!btn || btn.value !== "save") return;
  const ts = pickedIn($("#topicPicker"));
  if (!ts.length) { e.preventDefault(); toast("주제를 하나 이상 골라 주세요"); return; }
  STATE = await api("/api/prefs", { topics: ts });
  renderTodayShell(); toast("주제를 바꿨어요. 오늘 추천 받기를 누르면 반영돼요");
});

$("#mineSave").onclick = async () => {
  const kws = $("#mineInput").value.split(/[\n,]+/).map(s => s.trim()).filter(Boolean);
  STATE = await api("/api/prefs", { my_keywords: kws }); renderTodayShell(); $("#mineDialog").close(); toast(kws.length ? `유입 검색어 ${kws.length}개를 저장했어요` : "비웠어요");
};
$("#mineClear").onclick = () => { $("#mineInput").value = ""; };
$("#mineBtn").onclick = () => openDialog($("#mineDialog"));

/* ---------- 기록 ---------- */
async function loadHistory(selectId) {
  const list = await api("/api/history");
  const sel = $("#history");
  sel.innerHTML = list.length ? list.map(h => `<option value="${h.id}">${esc(fmtTime(h.generated_at))} · ${h.count}개</option>`).join("") : `<option value="">아직 기록 없음</option>`;
  sel.disabled = !list.length;
  if (list.length) {
    sel.value = selectId || list[0].id; await showResult(sel.value);
    // 처음 열었을 때 마지막 분석이 3시간보다 오래됐으면: 최신 이슈를 먼저 띄우고 새 분석을 자동으로 시작
    if (!selectId && !loadHistory._auto && STATE?.topics?.length) {
      loadHistory._auto = true;
      const ageH = (Date.now() - new Date(list[0].generated_at).getTime()) / 36e5;
      if (ageH > 3) {
        refreshHotNow();
        const st = await api("/api/status");
        if (!st.running) { await api("/api/generate", {}); toast(`${fmtTime(list[0].generated_at)} 분석이라 오래됐어요 · 최신 뉴스로 새로 분석하고 있어요`); }
        watch();
      }
    }
  }
  else {
    showEmptyOrResult();
    // 기록이 하나도 없으면 첫 추천을 바로 시작 (빈 화면 대신 진행 표시 → 1면)
    if (STATE?.topics?.length && !loadHistory._auto) {
      loadHistory._auto = true;
      const st = await api("/api/status");
      if (!st.running) { await api("/api/generate", {}); }
      watch();
    }
  }
}
$("#history").onchange = e => showResult(e.target.value);
function showEmptyOrResult() { $("#emptyResult").hidden = !!RESULT; $("#result").hidden = !RESULT; }

/* ---------- 실행 ---------- */
$("#runBtn").onclick = async () => {
  const r = await api("/api/generate", {});
  if (!r.started) toast("이미 분석 중이에요");
  watch();
};
function watch() {
  $("#runBtn").disabled = true; $("#progress").hidden = false; $("#emptyResult").hidden = true;
  clearInterval(POLL);
  const tick = async () => {
    const s = await api("/api/status");
    $("#pStage").textContent = s.stage || "준비 중";
    $("#pPct").textContent = s.pct || 0;
    $("#pBar").style.width = (s.pct || 0) + "%";
    const steps = $$("#pSteps li");
    steps.forEach((li, i) => {
      const at = +li.dataset.at, next = steps[i + 1] ? +steps[i + 1].dataset.at : 101;
      li.className = s.pct >= next ? "done" : s.pct >= at ? "now" : "";
    });
    $("#pLog").textContent = (s.log || []).join("\n");
    if (!s.running) {
      clearInterval(POLL); $("#runBtn").disabled = false;
      if (s.error) { $("#progress").hidden = true; toast(s.error); showEmptyOrResult(); return; }
      if (s.result_id) {
        await loadHistory(s.result_id); STATE = await api("/api/state"); renderLevel();
        setTimeout(() => $("#progress").hidden = true, 600);
        toast("오늘의 추천이 준비됐어요");
      }
    }
  };
  tick(); POLL = setInterval(tick, 1200);
}

/* ---------- 결과 ---------- */
/* 최신 이슈만 먼저: 새 분석이 끝나기 전에도 오늘의 이슈 칸은 지금 뉴스로 */
async function refreshHotNow() {
  try {
    const d = await api("/api/hot?refresh=1");
    if (!d.hot_issues?.length) return;
    $("#issues").innerHTML = d.hot_issues.slice(0, 8).map(h => `<button class="issue-item" data-analyze="${esc(h.keyword)}"><b>${h.section ? `<i class="iss-sec">${esc(h.section)}</i>` : ""}${esc(h.keyword)}</b><span>${esc(h.summary || h.source)}</span></button>`).join("");
    const head = document.querySelector("#issueBlock .col-head h2");
    if (head) head.innerHTML = `오늘의 이슈 <small class="live-tag">${esc(fmtTime(d.fetched_at).split(" ").slice(-2).join(" "))} 기준</small>`;
  } catch {}
}
async function showResult(id) {
  if (!id) return;
  RESULT = await api("/api/history/" + id);
  ITEMS = {};
  RESULT.topics.forEach(t => t.items.forEach(it => ITEMS[it.id] = it));
  if (!CURRENT_TOPIC || (CURRENT_TOPIC !== "전체" && !RESULT.topics.some(t => t.name === CURRENT_TOPIC))) CURRENT_TOPIC = "전체";
  renderResult(); showEmptyOrResult();
}
let VIEW = "front";
function setView(v) {
  VIEW = v;
  // 표(전체 순위)는 분야별의 한 단계 안쪽이라, 표를 볼 때도 '분야별'에 불을 켬
  $$("#viewSeg button").forEach(b => b.setAttribute("aria-checked", String(b.dataset.view === v || (v === "table" && b.dataset.view === "fields"))));
  $("#viewFront").hidden = v !== "front"; $("#viewTable").hidden = v !== "table";
  $("#viewFields").hidden = v !== "fields";
  if (v === "fields") renderFields();
}
/* 분야별: 분야마다 카드 한 장 (상위 3개) */
const FIELD_ICON = t => /고단가 중점/.test(t) ? "💰" : /생활 제도/.test(t) ? "🗓" : /오늘의 이슈/.test(t) ? "🔥" : / 뉴스$/.test(t) ? "📰" : /여행/.test(t) ? "✈" : /맛집|요리/.test(t) ? "🍽" : /공연|음악|영화|드라마|방송|스타/.test(t) ? "🎤" : /경제|비즈니스/.test(t) ? "💰" : /건강/.test(t) ? "🩺" : /IT/.test(t) ? "💻" : /육아|교육/.test(t) ? "🎒" : "📌";
function renderFields() {
  if (!RESULT) return;
  const groups = [["지금 챙길 것", t => /고단가 중점|생활 제도|오늘의 이슈/.test(t)], ["내 주제", t => !/고단가 중점| 뉴스$|생활 제도|오늘의 이슈|분야별 뉴스|내 유입/.test(t)], ["분야별 뉴스", t => / 뉴스$|분야별 뉴스/.test(t)], ["내 유입 검색어", t => /내 유입/.test(t)]];
  $("#viewFields").innerHTML = `<p class="fv-intro">분야마다 지금 쓰기 좋은 글 3개씩입니다. 카드의 글감을 누르면 기획안, <b>표로 보기</b>를 누르면 그 분야 전체 순위가 열려요.</p>` +
    groups.map(([g, f]) => {
      const ts = RESULT.topics.filter(t => f(t.name) && t.items.length);
      if (!ts.length) return "";
      return `<section class="fv-group"><h3 class="fv-gtitle">${esc(g)}<small>${ts.length}개 분야</small></h3><div class="fv-grid">${ts.map(t => {
        // 같은 씨앗(브루노마스 내한/내한공연처럼)에서 나온 비슷한 글감은 하나만: 카드마다 서로 다른 주제 3개
        const seen = new Set(), top = [];
        for (const it of [...t.items].sort((a, b) => b.score - a.score)) {
          const key = (it.seed || it.keyword).replace(/\s/g, "").slice(0, 6);
          if (seen.has(key)) continue;
          seen.add(key); top.push(it);
          if (top.length === 3) break;
        }
        return `<article class="fv-card"><header><span class="fv-ico" aria-hidden="true">${FIELD_ICON(t.name)}</span><b>${esc(t.name)}</b><small>${t.items.length}개</small></header>
          <ol>${top.map(it => `<li><button data-open="${it.id}"><span class="fv-kw">${esc(it.keyword)}</span>${it.urgency && it.urgency !== "상시" ? `<em class="urg-${esc(it.urgency)}">${esc(it.urgency)}</em>` : ""}<i>${Math.round(it.score)}</i></button></li>`).join("")}</ol>
          <button class="fv-more" data-fieldtable="${esc(t.name)}">표로 보기 →</button></article>`;
      }).join("")}</div></section>`;
    }).join("");
}
$$("#viewSeg button").forEach(b => b.onclick = () => { if (b.dataset.view !== VIEW) navPush({ view: b.dataset.view }); setView(b.dataset.view); });
$("#toAll").onclick = () => { navPush({ view: "table", topic: "전체" }); CURRENT_TOPIC = "전체"; renderResult(); setView("table"); };
document.addEventListener("click", e => {
  const ft = e.target.closest("[data-fieldtable]");
  if (ft) { navPush({ view: "table", topic: ft.dataset.fieldtable }); CURRENT_TOPIC = ft.dataset.fieldtable; renderResult(); setView("table"); }
});
function renderResult() {
  const R = RESULT, d = new Date(R.generated_at);
  $("#tbDate").textContent = d.toLocaleDateString("ko-KR", { timeZone: "Asia/Seoul", month: "long", day: "numeric", weekday: "long" })
    + " · " + d.toLocaleTimeString("ko-KR", { timeZone: "Asia/Seoul", hour: "2-digit", minute: "2-digit" }) + " 편집";
  $("#rMeta").textContent = `후보 ${R.stats.candidates.toLocaleString()}개 중 ${R.stats.items.toLocaleString()}개 분석 · 기회 점수 순`;
  $("#rSources").innerHTML = Object.entries(R.sources).map(([k, v]) => `<span class="src ${v.ok ? "" : v.missing ? "off" : "err"}" title="${esc(v.note)}"><i></i>${esc(k)}</span>`).join("");
  const missing = Object.values(R.sources).some(v => v.missing);
  const n = $("#estimateNotice");
  n.hidden = !missing;
  {  // 무엇이 빠졌는지, 키는 이미 넣었는지(그러면 다시 받기만 하면 됨) 구체적으로
    const K = (STATE && STATE.keys) || {}, S = R.sources || {};
    const needAd = S["월간 검색수"]?.missing, needHub = S["블로그 발행량"]?.missing || S["검색어 트렌드"]?.missing;
    const lack = [needAd && !K.searchad ? "네이버 검색광고 키(월간 검색수)" : "", needHub && !K.naver ? "NAVER API HUB 키(블로그 발행량·검색 추이)" : ""].filter(Boolean);
    const rerun = (needAd && K.searchad) || (needHub && K.naver);
    n.innerHTML = lack.length
      ? `<span>지금 순위 일부는 <b>추정치</b>예요. 빠진 키: ${lack.join(", ")}. 둘 다 무료예요.${rerun ? " 새로 넣은 키는 <b>오늘 추천 받기</b>를 다시 누르면 반영돼요." : ""}</span><button class="link-btn" data-goto="settings">키 넣기</button>`
      : `<span>키가 들어왔어요. 이 결과는 키를 넣기 전에 만든 거라 추정치예요. <b>오늘 추천 받기</b>를 다시 누르면 실제 숫자로 바뀌어요.</span>`;
  }
  const top = R.top.map(id => ITEMS[id]).filter(Boolean);
  $("#leadCol").innerHTML = top.slice(0, 3).map((it, i) => leadHTML(it, i + 1)).join("");   // 1~3순위를 작은 카드 3장으로
  $("#rankList").innerHTML = top.slice(3).map((it, i) => rankRowHTML(it, i + 4)).join("");
  $("#issueBlock").hidden = !R.hot_issues.length;
  $("#issues").innerHTML = R.hot_issues.slice(0, 8).map((h, i) => `<button class="issue-item" ${h.section && h.section !== "실시간" ? `data-issueplan="${i}" title="이 기사로 블로그 기획안 만들기"` : `data-analyze="${esc(h.keyword)}"`}><b>${h.section ? `<i class="iss-sec">${esc(h.section)}</i>` : ""}${esc(h.keyword)}</b><span>${esc(h.summary || h.source)}</span></button>`).join("");
  renderPreMini();
  const allCount = R.topics.reduce((a, t) => a + t.items.length, 0);
  $("#topicTabs").innerHTML = `<button role="tab" aria-selected="${CURRENT_TOPIC === "전체"}" data-topic="전체">전체<small>${allCount}</small></button>`
    + R.topics.map(t => `<button role="tab" class="${isNewsTopic(t.name) ? "tt-news" : ""}" aria-selected="${t.name === CURRENT_TOPIC}" data-topic="${esc(t.name)}">${esc(isNewsTopic(t.name) ? t.name.replace(/ 뉴스$/, "") : t.name)}<small>${t.items.length}</small></button>`).join("");
  renderTable();
  setView(VIEW);
}
function rankRowHTML(it, no) {
  const m = it.metrics || {}, dmd = demandText(it);
  const figs = [`${dmd.est ? "수요" : "월 검색"} <b>${esc(dmd.v)}</b>`];
  if (m.blog_total != null) figs.push(`글 <b>${fmtN(m.blog_total)}</b>`);
  if (m.growth != null) figs.push(`추이 <b class="${m.growth >= 0 ? "growth-up" : "growth-down"}">${m.growth >= 0 ? "+" : ""}${Math.round(m.growth)}%</b>`);
  return `<li><button class="rank-row" data-open="${it.id}" style="animation-delay:${no * 25}ms">
    <span class="rr-no">${String(no).padStart(2, "0")}</span>
    <span class="rr-main"><span class="rr-kw">${esc(it.keyword)}</span>
      <span class="rr-sub"><em>${esc(it.topic)}</em>${siteMark(it)}${it.urgency && it.urgency !== "상시" ? `<em class="urg-${esc(it.urgency)}">${esc(it.urgency)}</em>` : ""}${figs.map(f => `<span>${f}</span>`).join("")}</span></span>
    <span class="rr-score">${Math.round(it.score)}</span>
  </button></li>`;
}
function renderPreMini() {
  const box = $("#preMini");
  const items = (PREEMPT?.items || []).filter(i => i.preempt_label === "지금 선점").slice(0, 3);
  if (!items.length) {
    box.innerHTML = `<p class="muted pm-empty">콘서트 예매·개봉·출시처럼 곧 검색이 몰릴 주제를 먼저 찾아 드려요.</p><button class="btn sm" data-goto="preempt">미리 쓸 글감 찾기</button>`;
    return;
  }
  box.innerHTML = items.map(it => `<button class="pm-item" data-open="${it.id}"><span class="pm-kw">${esc(it.keyword)}</span><span class="pm-sub">선점 ${Math.round(it.preempt)} · ${esc(it.timing.split(".")[0])}</span></button>`).join("");
}
document.addEventListener("click", e => {
  const g = e.target.closest("[data-goto]");
  if (g) { e.preventDefault(); showTab(g.dataset.goto); }
});
function figuresHTML(it, opts = {}) {
  const m = it.metrics || {}, dmd = demandText(it);
  const f = [];
  f.push(`<div class="score-fig"><dt>기회 점수</dt><dd>${Math.round(it.score)}</dd></div>`);
  f.push(`<div><dt>${dmd.est ? "수요 지수 (추정)" : "월 검색"}</dt><dd>${esc(dmd.v)}</dd></div>`);
  f.push(`<div><dt>블로그 글</dt><dd class="${m.blog_total == null ? "na" : ""}">${m.blog_total == null ? "키 필요" : fmtN(m.blog_total)}</dd></div>`);
  if (opts.full || m.recent7 != null) f.push(`<div><dt>7일 새 글</dt><dd class="${m.recent7 == null ? "na" : ""}">${m.recent7 == null ? "키 필요" : m.recent7_capped ? "100+" : m.recent7}</dd></div>`);
  if (opts.full || m.growth != null) f.push(`<div><dt>검색 추이</dt><dd class="${m.growth == null ? "na" : m.growth >= 0 ? "up" : "down"}">${m.growth == null ? "키 필요" : (m.growth >= 0 ? "+" : "") + Math.round(m.growth) + "%"}</dd></div>`);
  if (it.preempt != null) f.push(`<div><dt>선점 지수</dt><dd>${Math.round(it.preempt)}</dd></div>`);
  return `<dl class="figures">${f.join("")}</dl>`;
}
function metaHTML(it) {
  return `<div class="top-meta"><span class="pill topic">${esc(it.topic)}</span>${urgPill(it.urgency)}<span class="grade ${it.grade}">기회 ${it.grade}</span></div>`;
}
function leadHTML(it, rank = 1) {
  if (!it) return "";
  return `<button class="lead lead-compact" data-open="${it.id}">
    <div class="lead-top">${metaHTML(it)}<span class="lead-no">오늘의 ${rank}순위</span></div>
    <h3 class="lead-kw">${esc(it.keyword)}${siteBadge(it)}</h3>
    <p class="lead-deck">${esc(it.brief.one_line)}</p>
    <p class="lead-title"><small>추천 제목</small>${esc(it.brief.titles[0])}</p>
    <div class="lead-why"><small>왜 지금</small><p>${esc(it.brief.why.split(/(?<=[.!?])\s+/).slice(0, 2).join(" "))}</p></div>
    <div class="lead-outline"><small>소제목 미리보기</small><ol>${it.brief.outline.slice(1, -1).slice(0, 4).map(o => `<li>${esc(o)}</li>`).join("")}</ol></div>
    <div class="lead-tags">${it.brief.tags.slice(0, 7).map(esc).join(" ")}</div>
    ${figuresHTML(it)}
    <span class="lead-actions"><span class="lead-cta">기획안 펼치기 →</span><span class="lead-write" role="button" tabindex="0" data-write="${it.id}">AI 초안 쓰기 ✍</span></span>
  </button>`;
}
function statsLine(it) {
  const m = it.metrics || {}, d = demandText(it), out = [];
  out.push(`${d.sub} <b>${esc(d.v)}</b>`);
  if (m.blog_total != null) out.push(`블로그 글 <b>${fmtN(m.blog_total)}</b>`);
  if (m.recent7 != null) out.push(`7일 새 글 <b>${m.recent7_capped ? "100+" : m.recent7}</b>`);
  if (m.growth != null) out.push(`검색 추이 <b class="${m.growth >= 0 ? "growth-up" : "growth-down"}">${m.growth >= 0 ? "+" : ""}${Math.round(m.growth)}%</b>`);
  if (m.kin_total != null) out.push(`지식iN <b>${fmtN(m.kin_total)}</b>`);
  return out.map(s => `<span>${s}</span>`).join("");
}
const COLS = [
  { key: "no", label: "#", cls: "c-no" },
  { key: "keyword", label: "키워드 · 한 줄 기획", cls: "c-kw", sort: true },
  { key: "score", label: "기회 점수", sort: true },
  { key: "demand", label: "검색 수요", cls: "c-n", sort: true },
  { key: "blog", label: "블로그 글", cls: "c-n", sort: true },
  { key: "recent", label: "7일 새 글", cls: "c-n", sort: true },
  { key: "growth", label: "검색 추이", cls: "c-n", sort: true },
  { key: "urgency", label: "시기", sort: true },
  { key: "save", label: "", cls: "c-no" },
];
const sortVal = (it, k) => {
  const m = it.metrics || {};
  return { keyword: it.keyword, score: it.score, demand: m.volume ?? (it.parts?.demand ?? 0) / 1000, blog: m.blog_total ?? -1,
    recent: m.recent7 ?? -1, growth: m.growth ?? -999, urgency: { "오늘": 0, "이번주": 1, "이번달": 2, "상시": 3 }[it.urgency] ?? 4 }[k];
};
function tableHTML(items, opts = {}) {
  const q = (opts.search || "").trim().toLowerCase();
  let rows = items.filter(it => !q || it.keyword.toLowerCase().includes(q));
  const ranked = [...items].sort((a, b) => b.score - a.score).map(it => it.id);
  rows.sort((a, b) => { const x = sortVal(a, SORT.key), y = sortVal(b, SORT.key); return (x > y ? 1 : x < y ? -1 : 0) * SORT.dir; });
  const savedSet = new Set(SAVED.map(s => s.item.keyword));
  const head = `<thead><tr>${COLS.map(c => `<th class="${c.cls || ""} ${SORT.key === c.key ? "sorted" : ""}" ${c.sort ? `data-sort="${c.key}"` : ""}>${c.label}${c.sort ? `<span class="arrow">${SORT.key === c.key ? (SORT.dir < 0 ? "↓" : "↑") : "↕"}</span>` : ""}</th>`).join("")}</tr></thead>`;
  const body = rows.length ? rows.map(it => {
    const m = it.metrics || {}, d = demandText(it);
    return `<tr data-open="${it.id}">
      <td class="c-no">${ranked.indexOf(it.id) + 1}</td>
      <td class="c-kw"><div class="kw">${esc(it.keyword)}${siteMark(it)}</div><div class="line">${opts.showTopic ? `<b class="line-topic">${esc(it.topic)}</b> · ` : ""}${esc(it.brief.one_line)}</div></td>
      <td><div class="scorebar"><b>${Math.round(it.score)}</b><div class="track"><div class="fill ${it.grade}" style="width:${it.score}%"></div></div></div></td>
      <td class="c-n">${d.est ? `<span class="est" title="키가 없어 자동완성 기반으로 추정한 지수">${d.v} 추정</span>` : `<b>${d.v}</b>`}</td>
      <td class="c-n">${m.blog_total != null ? fmtN(m.blog_total) : `<span class="est">—</span>`}</td>
      <td class="c-n">${m.recent7 != null ? (m.recent7_capped ? "100+" : m.recent7) : `<span class="est">—</span>`}</td>
      <td class="c-n">${m.growth != null ? `<span class="${m.growth >= 0 ? "growth-up" : "growth-down"}">${m.growth >= 0 ? "+" : ""}${Math.round(m.growth)}%</span>` : `<span class="est">—</span>`}</td>
      <td>${urgPill(it.urgency)}</td>
      <td class="c-no"><button class="star ${savedSet.has(it.keyword) ? "on" : ""}" data-star="${it.id}" aria-label="저장">★</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="${COLS.length}" class="empty-row">검색 결과가 없어요</td></tr>`;
  return head + `<tbody>${body}</tbody>`;
}
function renderTable() {
  if (CURRENT_TOPIC === "전체") {
    const all = RESULT.topics.flatMap(t => t.items);
    $("#rankTable").innerHTML = tableHTML(all, { search: $("#tableSearch").value, showTopic: true });
    return;
  }
  const t = RESULT.topics.find(t => t.name === CURRENT_TOPIC);
  $("#rankTable").innerHTML = t ? tableHTML(t.items, { search: $("#tableSearch").value }) : "";
}
$("#tableSearch").addEventListener("input", renderTable);
$("#csvBtn").onclick = () => {
  const rows = [["주제", "순위", "키워드", "기회점수", "등급", "월간검색수", "수요지수(추정)", "블로그글수", "7일새글", "검색추이(%)", "지식iN", "시기", "한줄기획", "추천제목1", "추천제목2", "태그"]];
  RESULT.topics.forEach(t => t.items.forEach((it, i) => {
    const m = it.metrics || {};
    rows.push([t.name, i + 1, it.keyword, it.score, it.grade, m.volume ?? "", m.volume == null ? Math.round(it.parts?.demand ?? 0) : "", m.blog_total ?? "", m.recent7 ?? "",
      m.growth ?? "", m.kin_total ?? "", it.urgency, it.brief.one_line, it.brief.titles[0], it.brief.titles[1] || "", it.brief.tags.join(" ")]);
  }));
  const csv = "﻿" + rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = `키워드추천_${RESULT.date || "결과"}.csv`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  toast("CSV 파일을 저장했어요 (엑셀에서 열 수 있어요)");
};

/* ---------- 공통 클릭 ---------- */
document.addEventListener("click", async e => {
  const star = e.target.closest("[data-star]");
  if (star) { e.stopPropagation(); await toggleSave(findItem(star.dataset.star)); return; }
  const wr = e.target.closest("[data-write]");
  if (wr) { e.preventDefault(); e.stopPropagation(); openPlan(findItem(wr.dataset.write), { from: "오늘의 추천" }); return; }
  const open = e.target.closest("[data-open]");
  if (open) { openDrawer(findItem(open.dataset.open)); return; }
  const sortTh = e.target.closest("th[data-sort]");
  if (sortTh) {
    const k = sortTh.dataset.sort; SORT = SORT.key === k ? { key: k, dir: -SORT.dir } : { key: k, dir: k === "keyword" || k === "urgency" ? 1 : -1 };
    if (sortTh.closest("#rankTable")) renderTable(); else renderAnalyze(); return;
  }
  const tab = e.target.closest("#topicTabs [data-topic]");
  if (tab) { if (tab.dataset.topic !== CURRENT_TOPIC) navPush({ topic: tab.dataset.topic }); CURRENT_TOPIC = tab.dataset.topic; $$("#topicTabs button").forEach(b => b.setAttribute("aria-selected", String(b === tab))); renderTable(); return; }
  const an = e.target.closest("[data-analyze]");
  if (an) { hideDrawer(); showTab("analyze"); $("#analyzeInput").value = an.dataset.analyze; runAnalyze(); return; }
  const cp = e.target.closest("[data-copy]");
  if (cp) { copy(cp.dataset.copy); return; }
});
function findItem(id) {
  return ITEMS[id] || PREEMPT?.items?.find(x => x.id === id) || ANALYZE?.items.find(x => x.id === id) || SAVED.find(s => s.item.id === id)?.item;
}

/* ---------- 기획안 패널 ---------- */
function planText(it) {
  const b = it.brief;
  return [`[${it.keyword}] 블로그 글 기획안`, "", `한 줄 기획: ${b.one_line}`, `왜 지금: ${b.why}`, `독자: ${b.reader}`, `담을 내용: ${b.content}`, `차별화: ${b.angle}`, "",
    ...(it.event_line ? ["행사 날짜: " + it.event_line, ""] : []),
    ...(it.timing ? ["발행 시점: " + it.timing, ""] : []),
    ...(b.site ? [`${STATE?.site?.name || "내 사이트"} 연결: ${b.site.placement}`, ...b.site.ctas.map(c => `- ${c}`), ""] : []),
    "추천 제목", ...b.titles.map(t => `- ${t}`), "", "소제목 구성", ...b.outline.map((o, i) => `${i + 1}. ${o}`), "", "도입부 예시", b.intro, "", "태그", b.tags.join(" ")].join("\n");
}
function mrow(label, val, note) {
  return `<tr><th>${label}</th>${val == null ? `<td class="na">${esc(note)}</td>` : `<td><b>${esc(val)}</b>${note ? `<span>${esc(note)}</span>` : ""}</td>`}</tr>`;
}
const DRAWER_CACHE = {};
/* 기획안을 열었는데 수치가 비어 있고 키는 있으면: 그 자리에서 다시 측정 */
const MEASURE = {};  // keyword → "busy" | {errors}
function needsMeasure(it) {
  const m = it.metrics || {}, k = STATE?.keys || {};
  return (k.searchad && m.volume == null) || (k.naver && (m.blog_total == null || m.kin_total == null));
}
function missTxt(it, key, name) {
  if (!STATE?.keys?.[key]) return `${name} 키를 넣으면 표시`;
  const st = MEASURE[it.keyword];
  if (st === "busy") return "지금 측정하는 중…";
  if (st && st.errors?.length) return "측정 실패 · 아래 이유 확인";
  if (st) return key === "searchad" ? "검색광고에 집계되지 않는 키워드예요(검색량이 매우 적음)" : "결과 없음";
  return "아직 측정 안 됨";
}
function measureNote(it) {
  const st = MEASURE[it.keyword];
  if (st === "busy") return `<p class="measure-note busy">수치가 비어 있어서(키를 넣기 전에 만든 결과이거나 그때 측정이 실패한 경우) 지금 다시 측정하고 있어요…</p>`;
  if (st && st.errors?.length) return `<p class="measure-note err">측정하지 못했어요: ${esc(st.errors.join(" · "))}<br>설정 → <b>연결 확인</b>에서 키 상태를 확인해 주세요.</p>`;
  if (!st && needsMeasure(it)) return `<p class="measure-note"><button class="btn sm" data-remeasure="${esc(it.id)}">수치 지금 측정하기</button></p>`;
  return "";
}
async function remeasure(it) {
  if (!it || MEASURE[it.keyword] === "busy") return;
  MEASURE[it.keyword] = "busy";
  if (document.querySelector("#drawer.open")) renderDrawer(it);
  try {
    const r = await api("/api/measure", { keyword: it.keyword });
    it.metrics = { ...(it.metrics || {}), ...Object.fromEntries(Object.entries(r.metrics).filter(([, v]) => v != null)) };
    if (r.top_posts?.length) it.top_posts = r.top_posts;
    MEASURE[it.keyword] = { errors: r.errors || [] };
  } catch (e) { MEASURE[it.keyword] = { errors: [e.message] }; }
  if (history.state?.drawer === it.id) renderDrawer(it);
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-remeasure]");
  if (b) remeasure(findItem(b.dataset.remeasure) || DRAWER_CACHE[b.dataset.remeasure]);
});
function openDrawer(it) {
  if (!it) return;
  if (needsMeasure(it) && !MEASURE[it.keyword]) setTimeout(() => remeasure(it), 0);
  DRAWER_CACHE[it.id] = it;
  if (history.state?.drawer) history.replaceState({ ...history.state, drawer: it.id }, "", location.hash);
  else navPush({ drawer: it.id });
  renderDrawer(it);
}
async function loadOverlap(kw) {  // 기획안: 최근 7일 같은 대상 글(내 블로그 전체 글 + 콘텐츠 장부)
  const box = $("#dOverlap"); if (!box) return;
  let d; try { d = await api("/api/overlap?kw=" + encodeURIComponent(kw)); } catch { return; }
  if ($("#dKeyword")?.textContent.replace(/\s+/g, "") !== undefined && box !== $("#dOverlap")) return;
  const row = h => `<li><span>${esc(h.date)}</span> <a href="${esc(h.url || "#")}" target="_blank" rel="noopener">${esc(h.title)}</a>${h.section && h.section !== "내 블로그" ? ` <small>${esc(h.section)}${h.state === "예정" ? " · 예정" : ""}</small>` : ""}</li>`;
  const src = `내 블로그 전체 글 ${d.blog_posts.toLocaleString()}편${d.ledger ? ` + 콘텐츠 장부 ${d.ledger}줄(자동)` : ""}과 대조`;
  box.hidden = false;
  if (!d.blog_id && !d.ledger) { box.className = "d-overlap"; box.innerHTML = `<b>같은 대상 글 확인</b><span class="muted">설정에 내 블로그 ID를 넣으면 최근 7일 같은 대상 글을 여기서 보여 줘요</span>`; return; }
  if (d.recent.length) {
    box.className = "d-overlap warn";
    box.innerHTML = `<b>최근 7일 같은 대상 글 ${d.recent.length}편 · 새 글보다 이 글에 덧붙이기를 권합니다</b><ul>${d.recent.map(row).join("")}</ul><span class="muted">${src}</span>`;
  } else {
    box.className = "d-overlap ok";
    box.innerHTML = `<b>최근 7일 같은 대상 글 없음</b>${d.older.length ? `<ul>${d.older.map(row).join("")}</ul><span class="muted">예전 글이 있으니 쓴다면 서로 링크하고 다른 각도로 · ${src}</span>` : `<span class="muted">${src}</span>`}`;
  }
}
function renderDrawer(it) {
  if (!it) return;
  setTimeout(() => loadOverlap(it.keyword), 0);
  const b = it.brief, m = it.metrics || {}, p = it.parts || {};
  const saved = SAVED.some(s => s.item.keyword === it.keyword);
  const site = STATE?.site?.name || "내 사이트";
  const sec = (label, body, copyText) => `<section class="sec"><h3>${label}${copyText != null ? `<button class="copy" data-copy="${esc(copyText)}">복사</button>` : ""}</h3><div class="sec-body">${body}</div></section>`;
  $("#drawerBody").innerHTML = `
  <header class="d-head">
    ${metaHTML(it)}
    <h2 id="dKeyword">${esc(it.keyword)}${siteBadge(it)}</h2>
    <p class="d-deck">${esc(b.one_line)}</p>
    <div class="d-overlap" id="dOverlap" hidden></div>
    <div class="d-write"><button class="btn primary" id="dDraftTop">AI 초안 쓰기 ✍</button><span class="muted">작가 지침대로 네이버 블로그 초안을 써서 초안 탭에 보관해요</span></div>

    ${figuresHTML(it)}

  </header>
  <div class="d-body">
    ${it.event_line ? sec("행사 날짜", `<div class="ev-line ${evCls(it)}">${esc(it.event_line)}</div>${it.event?.evidence?.link ? `<a class="ev-src" href="${esc(it.event.evidence.link)}" target="_blank" rel="noopener">근거 기사 열기 →</a>` : ""}`) : ""}
    ${it.timing ? sec("발행 시점", `<div class="timing-box">${esc(it.timing)}</div>${it.signals?.length ? `<div class="signals">${it.signals.filter(x => !x.includes("연계")).map(sigHTML).join("")}</div>` : ""}`) : ""}
    ${sec("기획", `<dl class="plan">
        <div class="plan-row"><dt>왜 지금</dt><dd>${esc(b.why)}</dd></div>
        <div class="plan-row"><dt>누가 읽나</dt><dd>${esc(b.reader)}</dd></div>
        <div class="plan-row"><dt>무엇을 담나</dt><dd>${esc(b.content)}</dd></div>
        <div class="plan-row"><dt>어떻게 다르게</dt><dd>${esc(b.angle)}</dd></div>
      </dl>`)}
    ${sec("추천 제목", `<div class="titles">${b.titles.map(t => `<div class="title-opt"><span>${esc(t)}</span><button class="copy" data-copy="${esc(t)}">복사</button></div>`).join("")}</div>`)}
    ${sec("소제목", `<ol class="outline">${b.outline.map(o => `<li>${esc(o)}</li>`).join("")}</ol>`, b.outline.map((o, i) => `${i + 1}. ${o}`).join("\n"))}
    ${sec("도입부", `<p class="intro">${esc(b.intro)}</p>`, b.intro)}
    ${b.site ? sec(`${esc(site)} 연결`, `<div class="site-box"><p><b>링크 위치</b> · ${esc(b.site.placement)}</p>
        ${b.site.ctas.map(c => `<div class="cta"><span>${esc(c)}</span><button class="copy" data-copy="${esc(c)}">복사</button></div>`).join("")}
        <p class="caution">${esc(b.site.caution)}</p></div>`) : ""}
    ${sec("태그", `<div class="tags">${b.tags.map(esc).join(" ")}</div>`, b.tags.join(" "))}
    ${sec("제목 검사", `<div class="checker"><input id="titleCheck" value="${esc(b.titles[0])}" aria-label="검사할 제목"></div>
      <div class="checker-head"><span id="tcLen"></span><span id="tcScore"></span></div><ul class="rules" id="tcRules"></ul>`)}
    ${sec("수치", `${measureNote(it)}<table class="metrics-table"><tbody>
        ${mrow("월간 검색수", fmtN(m.volume), m.volume != null ? `PC ${fmtN(m.volume_pc)} · 모바일 ${fmtN(m.volume_mobile)}` : missTxt(it, "searchad", "검색광고"))}
        ${mrow("블로그 글 수", fmtN(m.blog_total), m.blog_total != null ? "네이버 블로그 검색 결과" : missTxt(it, "naver", "API HUB"))}
        ${mrow("최근 7일 새 글", m.recent7 == null ? null : m.recent7_capped ? "100+" : String(m.recent7), m.recent7 != null ? "최신 글 100개 기준" : missTxt(it, "naver", "API HUB"))}
        ${mrow("검색 추이", m.growth == null ? null : (m.growth >= 0 ? "+" : "") + Math.round(m.growth) + "%", m.growth != null ? "최근 7일 vs 직전 3주" : missTxt(it, "naver", "API HUB"))}
        ${mrow("지식iN 질문", fmtN(m.kin_total), m.kin_total != null ? "궁금해하는 사람 수 참고" : missTxt(it, "naver", "API HUB"))}
        ${m.daum_total != null ? mrow("다음 블로그 글", fmtN(m.daum_total), "카카오 검색 결과") : ""}
        ${mrow("자동완성 지수", String(Math.round(it.ac_index)), `노출 ${it.ac_hits}회 · 연관어 ${it.ac_children ?? "?"}개 (추정)`)}
      </tbody></table>`)}
    ${sec("점수 근거", `<div class="parts">${[["수요", p.demand, ""], ["상승세", p.growth, ""], ["경쟁", p.competition, "comp"], ["글감 적합도", p.fit, ""]].map(([l, v, c]) =>
        `<div class="part"><span>${l}</span><div class="track"><div class="fill ${c}" style="width:${v ?? 0}%"></div></div><b>${v == null ? "—" : Math.round(v)}</b></div>`).join("")}</div>
      <ul class="notes">${it.score_notes.map(n => `<li>${esc(n)}</li>`).join("")}<li>계산식: ${esc(it.score_formula)}</li>${it.preempt_formula ? `<li>선점 지수: ${esc(it.preempt_formula)}</li>` : ""}</ul>`)}
    ${it.top_posts?.length ? sec("상위 글", `<div class="posts">${it.top_posts.map(t => `<a class="post" href="${esc(t.link)}" target="_blank" rel="noopener"><b>${esc(t.title)}</b><span>${esc(t.blogger || "")} · ${esc((t.date || "").replace(/(\d{4})(\d{2})(\d{2})/, "$1.$2.$3"))}</span></a>`).join("")}</div>`) : ""}
    ${it.src?.news_list?.length ? sec(`출발한 기사 · ${esc(it.src.section || "")}`, `<div class="posts">${it.src.news_list.slice(0, 5).map(n => `<a class="post" ${/^https?:/.test(n.link || "") ? `href="${esc(n.link)}" target="_blank" rel="noopener"` : ""}><b>${esc(n.title)}</b><span>${esc(n.source || "")}</span></a>`).join("")}</div>`) : ""}
    ${it.related?.length ? sec("연관 키워드", `<div class="rel">${it.related.map(r => `<button data-analyze="${esc(r)}" title="이 키워드 분석하기">${esc(r)}</button>`).join("")}</div>`) : ""}
  </div>
  <div class="d-foot">
    <button class="btn" data-copy="${esc(planText(it))}">기획안 전체 복사</button>
    <button class="btn ghost" id="dDislike" title="이 글감과 비슷한 키워드는 다음부터 순위를 내려요">관심 없음</button>
    <button class="btn primary" id="dDraft">AI 초안 쓰기</button>
    <button class="btn ${saved ? "" : "dark"}" id="dSave">${saved ? "저장됨 ✓" : "저장함에 담기"}</button>
  </div>`;

  $("#dSave").onclick = async () => { await toggleSave(it); openDrawer(it); };
  $("#dDraft").onclick = () => openPlan(it, { from: "기획안" });
  $("#dDraftTop").onclick = () => openPlan(it, { from: "기획안" });
  $("#dDislike").onclick = async () => { STATE = await api("/api/prefs", { dislike: it.keyword }); toast(`‘${it.keyword}’ 같은 글감은 다음 분석부터 내릴게요`); hideDrawer(); };
  const tc = $("#titleCheck"); tc.oninput = () => checkTitle(tc.value, it.keyword); checkTitle(tc.value, it.keyword);
  $("#drawer").classList.add("open"); $("#drawer").setAttribute("aria-hidden", "false"); $("#scrim").hidden = false;
  $("#drawerBody").scrollTop = 0;
  setTimeout(() => $("#dCloseFixed")?.focus({ preventScroll: true }), 50);
}
function closeDrawer() { if (history.state?.drawer) history.back(); else hideDrawer(); }
function hideDrawer() { $("#drawer").classList.remove("open"); $("#drawer").setAttribute("aria-hidden", "true"); $("#scrim").hidden = true; }
$("#scrim").onclick = closeDrawer;
$("#dCloseFixed").onclick = closeDrawer;
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#drawer").classList.contains("open")) closeDrawer(); });

/* ---------- 제목 검사 (네이버 블로그 제목 기본 규칙) ---------- */
function checkTitle(title, kw) {
  const t = title.trim(), len = [...t].length, words = kw.split(/\s+/).filter(Boolean);
  const pos = t.indexOf(kw);
  const head = [...t].slice(0, 15).join("");
  const counts = {}; t.split(/\s+/).forEach(w => { if (w.length > 1) counts[w] = (counts[w] || 0) + 1; });
  const spam = Object.entries(counts).filter(([, c]) => c >= 3).map(([w]) => w);
  const special = (t.match(/[^\p{L}\p{N}\s,.?!·()'"~:|%+-]/gu) || []).length;
  const hype = (t.match(/충격|경악|대박|무조건|100%|역대급|미쳤|레전드|클릭/g) || []);
  const rules = [
    [t.includes(kw) || words.every(w => t.includes(w)), "메인 키워드가 들어 있어요", `'${kw}'를 그대로 넣어 주세요`],
    [pos > -1 ? pos < 12 : head.includes(words[0] || ""), "키워드가 앞쪽에 있어요", "키워드를 제목 앞쪽(15자 안)으로 옮기면 검색에 유리해요"],
    [len >= 18 && len <= 40, `길이가 적당해요 (${len}자)`, len < 18 ? `조금 짧아요 (${len}자) · 18~40자를 권장해요` : `길어요 (${len}자) · 검색 결과에서 잘릴 수 있어요`],
    [!spam.length, "같은 단어를 반복하지 않았어요", `'${spam.join(", ")}'가 3번 이상 반복돼요 · 키워드 도배로 보일 수 있어요`],
    [special <= 2 && !hype.length, "특수문자·자극적 표현이 없어요", hype.length ? `'${hype.join(", ")}' 같은 자극적 표현은 빼는 게 좋아요` : "특수문자·이모지를 2개 이하로 줄여 주세요"],
  ];
  const pass = rules.filter(r => r[0]).length;
  $("#tcLen").textContent = `${len}자`;
  $("#tcScore").innerHTML = `<b style="color:${pass === 5 ? "var(--hi)" : "var(--accent)"}">${pass}/5</b> 통과`;
  $("#tcRules").innerHTML = rules.map(([ok, good, bad]) => `<li class="${ok ? "pass" : "fail"}">${ok ? esc(good) : `<span>${esc(bad)}</span>`}</li>`).join("");
}

/* ---------- 저장함 ---------- */
async function loadSaved() { SAVED = await api("/api/saved"); $("#savedCount").textContent = SAVED.length || 0; }
async function toggleSave(it) {
  if (!it) return;
  const has = SAVED.some(s => s.item.keyword === it.keyword);
  SAVED = await api("/api/saved", has ? { action: "remove", keyword: it.keyword } : { action: "add", item: it });
  $("#savedCount").textContent = SAVED.length || 0;
  toast(has ? "저장함에서 뺐어요" : "저장함에 담았어요");
  if (RESULT) renderTable();
  if (ANALYZE) renderAnalyze();
}
const STATUSES = ["쓸 예정", "작성 중", "발행 완료"];
function renderSaved() {
  $("#savedFilter").innerHTML = ["전체", ...STATUSES].map(s => `<button role="radio" aria-checked="${s === SAVED_FILTER}" data-sf="${s}">${s} <small>${s === "전체" ? SAVED.length : SAVED.filter(x => x.status === s).length}</small></button>`).join("");
  $$("#savedFilter button").forEach(b => b.onclick = () => { SAVED_FILTER = b.dataset.sf; renderSaved(); });
  const list = SAVED.filter(s => SAVED_FILTER === "전체" || s.status === SAVED_FILTER);
  if (!SAVED.length) {
    $("#savedList").innerHTML = `<div class="card empty"><h2>저장한 키워드가 없어요</h2><p class="muted">추천 목록에서 ★을 누르거나 기획안의 “저장함에 담기”를 누르면 여기에 모여요.</p></div>`;
    return;
  }
  $("#savedList").innerHTML = `<div class="saved-grid">${list.map(s => {
    const it = s.item;
    return `<article class="card saved-card">
      <div class="top-meta"><span class="pill topic">${esc(it.topic)}</span><span class="grade ${it.grade}">기회 ${it.grade} · ${Math.round(it.score)}</span></div>
      <div class="top-kw" data-open="${it.id}">${esc(it.keyword)}</div>
      <div class="saved-title">${esc(it.brief.titles[0])}</div>
      <div class="top-stats" style="margin:0">${statsLine(it)}</div>
      <div class="saved-foot">
        <select data-status="${esc(it.keyword)}" aria-label="상태">${STATUSES.map(x => `<option ${x === s.status ? "selected" : ""}>${x}</option>`).join("")}</select>
        <span class="muted" style="font-size:12.5px">${esc(fmtTime(s.saved_at))} 저장</span>
        <button class="btn sm ghost" data-unsave="${esc(it.keyword)}">빼기</button>
      </div></article>`;
  }).join("")}</div>`;
  $$("[data-status]").forEach(sel => sel.onchange = async () => { SAVED = await api("/api/saved", { action: "status", keyword: sel.dataset.status, status: sel.value }); renderSaved(); toast(`‘${sel.value}’로 바꿨어요`); });
  $$("[data-unsave]").forEach(b => b.onclick = async () => { SAVED = await api("/api/saved", { action: "remove", keyword: b.dataset.unsave }); $("#savedCount").textContent = SAVED.length || 0; renderSaved(); });
}

/* ---------- 키워드 분석 ---------- */
const RECENT_KEY = "kp-recent-analyze";
function recentList() { try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]"); } catch { return []; } }
function renderRecent() {
  const r = recentList();
  $("#analyzeRecent").innerHTML = r.length ? `<span class="muted" style="font-size:13px;align-self:center">최근</span>` + r.map(k => `<button data-analyze="${esc(k)}">${esc(k)}</button>`).join("") : "";
}
$("#analyzeForm").addEventListener("submit", e => { e.preventDefault(); runAnalyze(); });
/* 맨 위 검색창: 어느 화면에서든 키워드를 넣으면 바로 분석 */
$("#topSearch").addEventListener("submit", e => {
  e.preventDefault();
  const kw = $("#topSearchInput").value.trim();
  if (!kw) { $("#topSearchInput").focus(); return; }
  showTab("analyze"); $("#analyzeInput").value = kw; $("#topSearchInput").value = ""; runAnalyze();
});
async function runAnalyze() {
  const kw = $("#analyzeInput").value.trim();
  if (!kw) { $("#analyzeInput").focus(); return; }
  try { localStorage.setItem(RECENT_KEY, JSON.stringify([kw, ...recentList().filter(x => x !== kw)].slice(0, 8))); } catch {}
  renderRecent();
  $("#analyzeBtn").disabled = true;
  $("#analyzeResult").innerHTML = `<div class="card loading"><div class="spinner"></div><div><b>‘${esc(kw)}’ 분석 중</b><div class="muted" style="font-size:13px">연관 키워드를 모으고 수치를 재고 있어요 · 10~40초</div></div></div>`;
  try {
    ANALYZE = await api("/api/analyze", { keyword: kw });
    SORT = { key: "score", dir: -1 };
    renderAnalyze();
  } catch (err) {
    $("#analyzeResult").innerHTML = `<div class="card empty"><h2>분석하지 못했어요</h2><p class="muted">${esc(err.message)}</p></div>`;
  } finally { $("#analyzeBtn").disabled = false; }
}
function renderAnalyze() {
  if (!ANALYZE) return;
  const main = ANALYZE.items[0];
  $("#analyzeResult").innerHTML = `
    <div class="card analyze-summary" data-open="${main.id}">
      ${metaHTML(main)}
      <h2>${esc(main.keyword)}${siteBadge(main)}</h2>
      <p class="lead-deck">${esc(main.brief.one_line)}</p>
      ${figuresHTML(main)}
      <span class="lead-cta">기획안 펼치기 →</span>
    </div>
    ${recordsHTML(ANALYZE.records)}
    ${conceptsHTML(ANALYZE.concepts || [])}
    <div class="block" id="ideasBlock">${ideasHTML(IDEAS_STATE[ANALYZE.keyword])}</div>
    <div class="block"><div class="block-head"><h2>함께 찾는 키워드 순위</h2><span class="muted">${ANALYZE.items.length - 1}개 · 행을 누르면 기획안</span></div>
    <div class="table-wrap"><table class="rank" id="analyzeTable">${tableHTML(ANALYZE.items.slice(1))}</table></div></div>`;
}

/* ---------- 설정 ---------- */
const AI_NAME = { antigravity: "Gemini 자동 작성", gemini_cli: "Gemini CLI", gemini: "Gemini API", manual: "직접 붙여넣기", claude_code: "Claude 자동 작성", claude: "Claude API" };
function renderAI() {
  const ai = STATE.ai || {};
  $$("#aiProvider button").forEach(b => b.setAttribute("aria-checked", String(b.dataset.p === ai.provider)));
  $$(".ai-mode-box[data-mode]").forEach(x => { if (x.dataset.mode !== "api") x.hidden = x.dataset.mode !== ai.provider; else if (["claude", "gemini"].includes(ai.provider)) x.open = true; });
  $("#aiWeb").checked = ai.web !== false;
  $("#geminiModel").value = ai.gemini_model || "";
  $("#claudeCodePath").value = ai.claude_code_path || "";
  $("#agyPath").value = ai.agy_path || ""; $("#agyModel").value = ai.agy_model || "";
  const wp = STATE.wp || {};
  if (document.activeElement !== $("#wpSite")) $("#wpSite").value = wp.site || ""; if (document.activeElement !== $("#wpUser")) $("#wpUser").value = wp.user || "";
  $("#wpPw").placeholder = wp.has_pw ? "저장됨 · 바꾸려면 새로 입력" : "xxxx xxxx xxxx xxxx xxxx xxxx"; $("#wpStatus").value = wp.status || "publish"; $("#wpAuto").checked = wp.auto !== false;
  const st = $("#state-ai");
  const ready = { antigravity: ai.antigravity, gemini_cli: ai.gemini_cli, claude_code: true, manual: true, claude: ai.claude, gemini: ai.gemini }[ai.provider];
  const name = AI_NAME[ai.provider] || "";
  st.className = "keystate " + (ready ? "ok" : "");
  st.textContent = ai.provider === "antigravity"
    ? (ai.antigravity ? "Gemini로 자동 작성 · 준비됨" : "Antigravity 설치 필요 · 아래 안내")
    : (ready ? `${name} 사용` : `${name} · 키 필요`) + (ai.provider === "gemini" ? " · 항상 최고 버전" : "");
  if ($("#draftCount")) $("#draftCount").textContent = ai.drafts || 0;
}
let GUIDE_STYLE = "info", MEM = null;
document.addEventListener("click", e => {
  const g = e.target.closest("[data-gs]");
  if (!g) return;
  GUIDE_STYLE = g.dataset.gs;
  $$("#guideStyle [data-gs]").forEach(b => b.setAttribute("aria-checked", String(b === g)));
  if (MEM) { $("#guideText").value = ({ essay: MEM.guide_essay, deal: MEM.guide_deal }[GUIDE_STYLE] || MEM.guide); $("#guidePath").textContent = ({ essay: MEM.guide_essay_path, deal: MEM.guide_deal_path }[GUIDE_STYLE] || MEM.guide_path); }
});
async function loadMemory() {
  try {
    const d = await api("/api/memory");
    MEM = d;
    if (document.activeElement !== $("#guideText")) $("#guideText").value = ({ essay: d.guide_essay, deal: d.guide_deal }[GUIDE_STYLE] || d.guide);
    $("#memoryText").textContent = d.memory;
    $("#guidePath").textContent = ({ essay: d.guide_essay_path, deal: d.guide_deal_path }[GUIDE_STYLE] || d.guide_path); $("#memoryPath").textContent = d.memory_path;
  } catch {}
}
function renderAuto() {
  const au = STATE.auto || {}, le = STATE.learn || {};
  $("#autoStartup").checked = !!au.startup; $("#autoStartup").disabled = au.windows === false;
  $("#autoHours").value = String(au.hours ?? 4);
  $("#autoDrafts").value = String(au.drafts_per_day ?? 3);
  if ($("#morningOn")) {
    $("#morningOn").checked = au.morning !== false;
    if (document.activeElement !== $("#morningTime")) $("#morningTime").value = au.morning_time || "06:40";
    const ml = au.morning_last || {};
    const mjob = id => { const j = (ml.jobs || {})[id]; return !j ? "" : j.state === "done" ? " (다 씀)" : j.state === "cancelled" ? " (취소)" : j.state === "failed" ? ` (${j.tries >= 4 ? "못 씀" : "20분 뒤 다시"}: ${esc(j.error || "오류")})` : " (쓰는 중)"; };
    $("#morningInfo").innerHTML = au.morning_running ? "아침 글을 고르고 쓰는 중이에요…" : ml.date
      ? `최근 실행: ${esc(ml.date)} ${esc(ml.at || "")} · ${ml.picks ? (ml.picks.length ? ml.picks.map(p => `${esc(p.channel === "wp" ? "워드프레스" : "네이버")}${p.cat === "evergreen" ? " 상시" : ""} <b>${esc(p.keyword)}</b>${mjob(p.id)}`).join(" · ") : "고른 글 없음") : `상시 <b>${esc(ml.evergreen || "없음")}</b> · 오늘 <b>${esc(ml.today || "없음")}</b>`}${(ml.errors || []).length ? " · " + esc(ml.errors.join(", ")) : ""}`
      : "네이버 3편(상시 2 · 생활 정보 1)과 워드프레스 2편(상시 1 · 이슈 심층 1)을 써요. 네이버 상시 글 하나는 떠나셈 · 배우셈 · 장사하셈 · 북앤스터디 가운데 한 곳과 이어지는 글이고(글 끝 링크 하나), 나머지 네이버 글은 금리 · 세금 · 혜택 · 지원금 · 교육 · 시험의 일반 글이에요. 상시는 상식·지식 주제 목록에서, 이슈 심층은 최근 이틀 여러 언론사가 다룬 이슈 하나를 골라 다른 관점에서 깊이 써요. 글은 설정의 AI 자동 작성(Antigravity · Gemini)으로 쓰고, 이미 쓴 글·내 블로그 글·최근 7일 같은 대상은 건너뛰어요. 그 시각에 PC가 꺼져 있으면 켜진 뒤 그날 한 번 실행해요.";
  }
  if (document.activeElement !== $("#blogId")) $("#blogId").value = le.blog_id || "";
  $("#blogInfo").textContent = le.error ? le.error : le.posts != null ? `최근 글 ${le.posts}개를 읽었어요` : (le.blog_id ? "아직 안 읽음" : "");
  const d = le.dislikes || [];
  $("#dislikeChips").innerHTML = d.length ? d.map(k => `<span class="wchip">${esc(k)}<button data-undislike="${esc(k)}" aria-label="${esc(k)} 다시 보기">✕</button></span>`).join("") : `<span class="muted" style="font-size:12.5px">관심 없음으로 표시한 글감이 없어요</span>`;
}
function renderSettings() {
  renderAI(); renderAuto(); loadMemory();
  const lv = STATE.level, k = STATE.keys;
  const L = [
    [1, "기본 분석", "키 없이 바로 · 네이버 자동완성, 구글 트렌드, 시즌 캘린더로 추정 순위", true],
    [2, "검색량 분석", "+ 검색광고 키 · 실제 월간 검색수와 경쟁 정도", k.searchad],
    [3, "정밀 분석", "+ API HUB 키 · 블로그 발행량, 최근 7일 새 글, 검색어 트렌드, 지식iN", k.naver],
  ];
  $("#levels").innerHTML = L.map(([n, t, d, on]) => `<div class="level ${on ? "on" : ""}"><span class="lv">${n}단계 ${on ? "· 사용 중" : ""}</span><b>${t}</b><span>${d}</span></div>`).join("");
  $$(".keycard input[data-k]").forEach(inp => { inp.value = ""; inp.placeholder = STATE.masked[inp.dataset.k] || "붙여넣기"; });
  for (const key of ["searchad", "naver", "kakao"]) {
    const el = $("#state-" + key); el.className = "keystate" + (k[key] ? " ok" : ""); el.textContent = k[key] ? "저장됨" : "미입력";
  }
  $("#optIssues").checked = STATE.include_issues;
  if ($("#dataDir")) $("#dataDir").textContent = STATE.data_dir || "";
  renderSite();
  const u = STATE.usage || {};
  $("#usageBox").innerHTML = `<div class="eyebrow">오늘 API 사용량</div>` + [["검색 (블로그·지식iN)", u.search || 0, STATE.limits.search], ["검색어 트렌드", u.trend || 0, STATE.limits.trend], ["검색광고", u.searchad || 0, null]]
    .map(([n, v, lim]) => `<div class="usage-row"><div><span>${n}</span><span class="num">${v.toLocaleString()}${lim ? ` / ${lim.toLocaleString()}회` : "회"}</span></div>${lim ? `<div class="track"><div class="fill" style="width:${Math.min(100, v / lim * 100)}%"></div></div>` : ""}</div>`).join("");
}
$("#optIssues").onchange = async e => { STATE = await api("/api/prefs", { include_issues: e.target.checked }); toast(e.target.checked ? "오늘의 이슈를 포함해요" : "오늘의 이슈를 빼요"); };
async function saveKeys() {
  const body = {};
  $$(".keycard input[data-k]").forEach(inp => { if (inp.value.trim()) body[inp.dataset.k] = inp.value.trim(); });
  STATE = await api("/api/keys", body);
  renderLevel(); renderSettings();
  return Object.keys(body).length;
}
$("#saveKeys").onclick = async () => { const n = await saveKeys(); toast(n ? "저장했어요 · 연결 확인을 눌러 보세요" : "바뀐 내용이 없어요"); };
$("#checkKeys").onclick = async () => {
  await saveKeys();
  const b = $("#checkKeys"); b.disabled = true; b.textContent = "확인 중…";
  try {
    const r = await api("/api/keys/check", {});
    for (const [key, v] of Object.entries(r)) {
      const el = $("#state-" + key);
      if (!el) continue;
      el.className = "keystate " + (v.ok ? "ok" : STATE.keys[key] ? "bad" : "");
      el.textContent = v.message;
    }
    toast("연결 확인을 마쳤어요");
  } finally { b.disabled = false; b.textContent = "연결 확인"; }
};

/* ---------- 시작 ---------- */
(async () => {
  await loadState();
  await loadSaved();
  PREEMPT = await api("/api/preempt");
  renderRecent();
  if (STATE.topics.length) await loadHistory();
  const s = await api("/api/status");
  if (s.running) watch();
  const tab = location.hash.slice(1);
  const first = ["today", "preempt", "news", "analyze", "drafts", "saved", "settings"].includes(tab) ? tab : "today";
  if (!document.body.dataset.tab) showTab(first, false);  // 준비되는 동안 이미 누른 탭이 있으면 그 화면을 그대로 둠
  history.replaceState(navNow(), "", "#" + document.body.dataset.tab);
})();
window.addEventListener("popstate", e => {
  const tabs = ["today", "preempt", "news", "analyze", "drafts", "saved", "settings"];
  const s = e.state || { tab: tabs.includes(location.hash.slice(1)) ? location.hash.slice(1) : "today" };
  $$("dialog[open]").forEach(d => { if (d.id !== s.dialog) d.close(); });
  if (s.tab && s.tab !== document.body.dataset.tab) showTab(s.tab, false);
  if (s.tab === "today" && RESULT) {
    if (s.topic && s.topic !== CURRENT_TOPIC) {
      CURRENT_TOPIC = s.topic;
      $$("#topicTabs button").forEach(b => b.setAttribute("aria-selected", String(b.dataset.topic === s.topic)));
      renderTable();
    }
    if (s.view && s.view !== VIEW) setView(s.view);
  }
  if (s.tab === "news" && s.ns && s.ns !== NEWS_SEC) { NEWS_SEC = s.ns; renderNews(); }
  if (s.drawer) { const it = DRAWER_CACHE[s.drawer] || findItem(s.drawer); if (it) renderDrawer(it); else hideDrawer(); }
  else hideDrawer();
});

/* ---------- 선제 글감 ---------- */
function sigHTML(x) {
  const cls = /급상승|예매|상승/.test(x) ? "hot" : /연계/.test(x) ? "site" : "";
  return `<span class="sig ${cls}">${esc(x)}</span>`;
}
function renderWatch() {
  const w = STATE.watchlist || [];
  $("#watchChips").innerHTML = w.length ? w.map(k => `<span class="wchip">${esc(k)}<button data-unwatch="${esc(k)}" aria-label="${esc(k)} 빼기">✕</button></span>`).join("")
    : `<span class="muted" style="font-size:13px">아직 없어요. 좋아하는 아티스트나 챙겨 보는 행사를 넣어 보세요.</span>`;
  $$("[data-unwatch]").forEach(b => b.onclick = async () => { STATE = await api("/api/prefs", { watchlist: w.filter(x => x !== b.dataset.unwatch) }); renderWatch(); });
}
$("#watchForm").addEventListener("submit", async e => {
  e.preventDefault();
  const add = $("#watchInput").value.split(",").map(x => x.trim()).filter(Boolean);
  if (!add.length) return;
  const w = [...new Set([...(STATE.watchlist || []), ...add])].slice(0, 20);
  STATE = await api("/api/prefs", { watchlist: w }); $("#watchInput").value = ""; renderWatch(); toast("관심 키워드를 추가했어요");
});
function renderPreempt() {
  renderWatch();
  const P = PREEMPT;
  $("#preMeta").innerHTML = P?.items ? `마지막 확인 ${esc(fmtTime(P.generated_at))} · 후보 ${P.stats.candidates}개 중 ${P.stats.items}개 분석` : "아직 찾아본 적이 없어요 · 20초~1분 걸려요";
  const cal = P?.calendar || [];
  const side = `<aside class="side">
    <div class="side-sec"><h3>다가오는 날짜</h3>${cal.length ? `<ul class="cal">${cal.map(c => `<li><span class="dday">D-${c.d_day}</span><div><b>${esc(c.name)}</b><span>${esc(c.date.slice(5).replace("-", "."))} · ${esc(c.publish_by.slice(5).replace("-", "."))}까지 발행 권장</span></div></li>`).join("")}</ul>` : `<p class="muted" style="font-size:13px;margin:0">75일 안에 정해진 기념일이 없어요.</p>`}</div>
    <div class="side-sec"><h3>선제 글 쓰는 법</h3><ol class="howto">
      <li>일정이 <b>발표되기 전</b>엔 “○○ 콘서트 2026 일정 예상” 같은 글로 먼저 자리를 잡아요.</li>
      <li>발표되면 <b>같은 글을 고쳐</b> 날짜·장소·가격을 채우고 제목에 날짜를 넣어요.</li>
      <li>예매 <b>3~7일 전</b>에 예매 방법·좌석 정보를 보강하고, ${esc(STATE.site?.name || "내 사이트")} 링크를 넣어요.</li>
      <li>공식 공지에서 확인한 내용만 단정적으로 쓰고, 나머지는 “예정”으로 표시해요.</li>
    </ol></div></aside>`;
  if (!P?.items) {
    $("#preResult").innerHTML = `<div class="pre-grid"><div class="card empty" style="margin:0"><h2>미리 쓸 글감을 찾아보세요</h2><p class="muted">관심 키워드와 오늘의 급상승 검색어에서 예매·공개·출시 같은 예고 신호를 찾아, 먼저 써 둘 글을 순서대로 보여 드려요.</p></div>${side}</div>`;
    return;
  }
  const groups = [["지금 선점", "지금 쓰면 좋은 글"], ["준비해 두기", "미리 써 두면 좋은 글"], ["지켜보기", "조금 더 지켜볼 글"]];
  const list = groups.map(([lab, title]) => {
    const all = P.items.filter(i => i.preempt_label === lab);
    if (!all.length) return "";
    const open = PRE_OPEN.has(lab), arr = open ? all : all.slice(0, 10);
    return `<div class="group-title">${title}<small>${all.length}개</small></div>` + arr.map(it => `
      <button class="pre-card" data-open="${it.id}">
        <div><div class="top-meta"><span class="pill topic">${esc(it.topic)}</span><span class="pre-label ${lab.slice(0, 2)}">${esc(lab)}</span></div>
          <div class="top-kw">${esc(it.keyword)}${siteMark(it)}</div>
          <div class="pre-sub">${esc(it.brief.titles[0])}</div></div>
        <div class="prescore"><b>${Math.round(it.preempt)}</b><span>선점 지수</span></div>
        <div class="signals">${it.signals.filter(x => !x.includes("연계")).map(sigHTML).join("")}</div>
        <div class="timing">${esc(it.timing)}</div>
        ${it.event_line ? `<div class="ev-line ${evCls(it)}">${esc(it.event_line)}</div>` : ""}
        ${it.brief?.site ? `<div class="site-line"><b>${esc(STATE?.site?.name || "내 사이트")} 연결</b>${esc(it.brief.site.placement)}</div>` : ""}
      </button>`).join("") + (all.length > 10 ? `<button class="btn ghost more" data-more="${esc(lab)}">${open ? "접기" : `${all.length - 10}개 더 보기`}</button>` : "");
  }).join("");
  $("#preResult").innerHTML = `<div class="pre-grid"><div><div class="sources" style="justify-content:flex-start;max-width:none;margin-bottom:6px">${Object.entries(P.sources).map(([k, v]) => `<span class="src ${v.ok ? "" : v.missing ? "off" : "err"}" title="${esc(v.note)}"><i></i>${esc(k)}</span>`).join("")}</div>
    <div class="pre-list">${list}</div>${P.past_events?.length ? `<details class="past-ev"><summary>이미 끝난 행사라서 뺀 키워드 ${P.past_events.length}개</summary><ul>${P.past_events.map(x => `<li><b>${esc(x.keyword)}</b><span>${esc(x.line)}</span></li>`).join("")}</ul></details>` : ""}</div>${side}</div>`;
}
const evCls = it => /^일정 확인/.test(it.event_line || "") ? "ok" : /^지난/.test(it.event_line || "") ? "past" : "warn";
const PRE_OPEN = new Set();
document.addEventListener("click", e => {
  const m = e.target.closest("[data-more]");
  if (!m) return;
  const k = m.dataset.more; PRE_OPEN.has(k) ? PRE_OPEN.delete(k) : PRE_OPEN.add(k); renderPreempt();
});
$("#preBtn").onclick = async () => {
  const b = $("#preBtn"); b.disabled = true; b.textContent = "찾는 중…";
  $("#preResult").innerHTML = `<div class="card loading"><div class="spinner"></div><div><b>예고 신호를 찾는 중</b><div class="muted" style="font-size:13px">관심 키워드와 급상승 검색어에서 예매·공개·출시 검색을 확인하고 있어요 · 20초~1분</div></div></div>`;
  try { PREEMPT = await api("/api/preempt", {}); renderPreempt(); if (RESULT) renderPreMini(); toast("미리 쓸 글감을 찾았어요"); }
  catch (err) { $("#preResult").innerHTML = `<div class="card empty"><h2>찾지 못했어요</h2><p class="muted">${esc(err.message)}</p></div>`; }
  finally { b.disabled = false; b.textContent = "미리 쓸 글감 찾기"; }
};

/* ---------- 내 사이트 연계 설정 ---------- */
function renderSite() {
  const st = STATE.site || {};
  $("#siteName").value = st.name || ""; $("#siteUrl").value = st.url || "";
  $("#siteOffers").innerHTML = STATE.offer_options.map(o => `<button type="button" class="chip" aria-pressed="${(st.offers || []).includes(o)}" data-offer="${esc(o)}">${esc(o)}</button>`).join("");
  $$("#siteOffers .chip").forEach(c => c.onclick = () => c.setAttribute("aria-pressed", String(c.getAttribute("aria-pressed") !== "true")));
  $("#siteBoost").checked = STATE.site_boost;
  if (typeof renderTools === "function") renderTools();
  const el = $("#state-site"); const on = !!(st.name && st.offers?.length);
  el.className = "keystate" + (on ? " ok" : ""); el.textContent = on ? "연계 중" : "미설정";
}
$("#saveSite").onclick = async () => {
  const offers = $$("#siteOffers .chip[aria-pressed=true]").map(c => c.dataset.offer);
  const name = $("#siteName").value.trim();
  if (name && !offers.length) { toast("사이트에서 할 수 있는 것을 하나 이상 골라 주세요"); return; }
  const tools = ($("#siteTools")?.value || "").split("\n").map(l => l.split("|").map(s => s.trim())).filter(p => p[0])
    .map(([nm, url = "", kws = "", desc = ""]) => ({ name: nm, url, keywords: kws.split(/[,，]/).map(s => s.trim()).filter(Boolean), desc }));
  if (tools.some(t => !t.keywords.length)) { toast("도구마다 연결할 검색어를 하나 이상 적어 주세요 (세 번째 칸)"); return; }
  STATE = await api("/api/prefs", { site: { name, url: $("#siteUrl").value.trim(), offers }, site_boost: $("#siteBoost").checked, site_tools: tools });
  renderSite(); toast(name ? `${name} 연계를 저장했어요 · 다음 추천부터 반영돼요` : "연계를 껐어요");
};

/* ---------- 뉴스 검토 ---------- */
let NEWS = null, NEWS_SEC = "전체", NEWS_FILTER = "all";
const NEWS_KEY = "kp-news-reviewed";
const PICKS = new Set();  // 뉴스 화면에서 고른 것: "nw:기사id" · "it:제안id"
let NEWS_ALL = [], BATCH = null;  // BATCH = { list: [{key, kw, state: wait|run|ok|fail|same, error}], running }
function reviewedSet() { try { return new Set(JSON.parse(localStorage.getItem(NEWS_KEY) || "[]")); } catch { return new Set(); } }
function saveReviewed(set) { try { localStorage.setItem(NEWS_KEY, JSON.stringify([...set].slice(-3000))); } catch {} }
const newsId = r => (r.link || r.title).slice(-120);
/* ===== 연예 소식(호규상 12/22 "네이트온, 네이버 등 모든 뉴스에서 연애뉴스를 빠르게 캐치", "매 순간 못하니 오전 7시에 한 번 할 것")
   매일 07:00 플래너가 구글 뉴스 연예·네이트 연예 랭킹을 모아 법적·사생활 주제를 빼고 위키미디어에 관련 사진이 있는 소식만 남김(app.py collect_ent_news).
   '글 쓰기'를 누를 때만 연예 글 한 편을 씀. */
let ENT_NEWS_D = null;
async function loadEntNews() {
  try { ENT_NEWS_D = await api("/api/entnews"); } catch { ENT_NEWS_D = { items: [] }; }
  renderEntNews(); if (ENT_NEWS_D.running) setTimeout(loadEntNews, 4000);
}
function renderEntNews() {
  const box = $("#entNews"); if (!box || !ENT_NEWS_D) return;
  const d = ENT_NEWS_D, its = d.items || [];
  box.innerHTML = `<div class="en-head"><h2>연예 소식 <span class="muted">매일 ${esc(d.time || "07:00")} · 사진 있는 소식만</span></h2>
      <button class="btn sm" type="button" id="entNewsNow" ${d.running ? "disabled" : ""}>${d.running ? "모으는 중…" : "지금 모으기"}</button></div>
    ${(d.dropped || []).length ? `<p class="ip-warn en-drop">관련 사진을 찾지 못해 「${esc(d.dropped[0].keyword)}」 초안을 지웠어요(${esc(d.dropped[0].at)}). 아래에서 사진이 확인된 새 소식을 골라 주세요.</p>` : ""}
    <p class="muted en-meta">${d.at ? `${esc(d.at)} 기준 · 기사 ${d.seen || 0}건 중 루머·사생활·사건 ${d.skipped || 0}건 뺌` : "아직 모은 소식이 없어요"}${d.error ? ` · <span class="ip-warn">${esc(d.error)}</span>` : ""}</p>
    ${its.length ? `<ol class="en-list">${its.map((it, i) => `<li><div class="en-t"><a href="${esc(it.link)}" target="_blank" rel="noopener">${esc(it.title)}</a>
        <span class="muted">${esc(it.from)} ${it.rank}위 · ${esc(it.source || "")} · 사진 ‘${esc(it.photo_query)}’ ${it.photos}장 (<a href="${esc(it.photo_page)}" target="_blank" rel="noopener">예</a>)</span></div>
        <button class="btn dark sm" type="button" data-entwrite="${i}">글 쓰기</button></li>`).join("")}</ol>` : (d.at ? `<p class="muted">사진이 있는 연예 소식을 찾지 못했어요.</p>` : "")}`;
}
document.addEventListener("click", async e => {
  if (e.target.closest("#entNewsNow")) { try { await api("/api/entnews", {}); } catch {} ENT_NEWS_D = { ...(ENT_NEWS_D || {}), running: true }; renderEntNews(); setTimeout(loadEntNews, 3000); return; }
  const b = e.target.closest("[data-entwrite]"); if (!b || !ENT_NEWS_D) return;
  const it = ENT_NEWS_D.items[+b.dataset.entwrite]; if (!it) return;
  writeDraft({ id: "ent-" + Date.now(), keyword: it.title.replace(/\[[^\]]*\]/g, "").replace(/[‘’“”"']/g, "").trim().slice(0, 30),
    topic: "연예", style: "ent", brief: {}, metrics: {}, src: {},
    user_note: `연예 소식 하나: 「${it.title}」(${it.source || it.from}, ${it.link}). 이 소식의 공식 발표·두 곳 이상 보도로 확인되는 사실만 씁니다. '■ 사진 목록' 사진 1의 위키미디어 검색어는 '${it.photo_query}'(위키미디어 공용에 이 이름의 이용 허락 사진 ${it.photos}장 있음).` }, b);
});

async function loadNews(refresh = false) {
  $("#newsMeta").textContent = refresh ? "새로 불러오는 중…" : "분야별 헤드라인을 불러오는 중…";
  $("#newsRefresh").disabled = true;
  loadEntNews();
  try { NEWS = await api("/api/news" + (refresh ? "?refresh=1" : "")); renderNews(); }
  catch (e) { $("#newsMeta").textContent = "뉴스를 불러오지 못했어요: " + e.message; }
  finally { $("#newsRefresh").disabled = false; }
}
const isNewsTopic = n => / 뉴스$/.test(n) || n === "분야별 뉴스 이슈";
let NEWS_ROWS = [];
function newsPlansHTML() {
  if (!RESULT) return `<div class="news-plans empty"><b>이 분야 블로그 제안</b><span>오늘의 추천을 한 번 실행하면 분야별 제안이 여기 나와요.</span></div>`;
  const pool = RESULT.topics.filter(t => NEWS_SEC === "전체" ? isNewsTopic(t.name) : t.name === `${NEWS_SEC} 뉴스`)
    .flatMap(t => t.items).sort((a, b) => b.score - a.score).slice(0, 5);
  const title = NEWS_SEC === "전체" ? "뉴스에서 뽑은 블로그 제안" : `${NEWS_SEC} 분야 블로그 제안`;
  if (!pool.length) return `<div class="news-plans empty"><b>${esc(title)}</b><span>${RESULT.topics.some(t => t.name === "분야별 뉴스 이슈") ? "이전 버전 결과예요. 오늘의 추천을 다시 실행하면 분야별로 나뉘어 나와요." : "이번 분석에서는 이 분야 제안이 없었어요. 아래 기사에서 [기획안 만들기]를 눌러 보세요."}</span></div>`;
  return `<div class="news-plans"><div class="np-head"><b>${esc(title)}</b><span>${fmtTime(RESULT.generated_at)} 분석 · 누르면 기획안</span></div>
    <ol>${pool.map((it, i) => `<li><label class="nr-check" title="고르기"><input type="checkbox" data-pick="it:${esc(it.id)}" ${PICKS.has("it:" + it.id) ? "checked" : ""}><span></span></label><button data-open="${it.id}"><i>${i + 1}</i><span class="np-kw">${esc(it.keyword)}</span><span class="np-line">${esc(it.brief.titles[0])}</span><em>${Math.round(it.score)}</em></button></li>`).join("")}</ol></div>`;
}
async function newsPlan(btn) {
  const r = NEWS_ROWS[+btn.dataset.newsplan];
  if (!r) return;
  const kw = (r.terms && r.terms[0]) || r.title.replace(/\[[^\]]*\]/g, "").trim().split(/\s+/).slice(0, 2).join(" ");
  // 오늘 분석에 이미 같은 핵심어 기획안이 있으면 바로 열기
  const ready = RESULT?.topics.find(t => t.name === `${r.section} 뉴스`)?.items.find(it => it.keyword.replace(/\s/g, "") === kw.replace(/\s/g, ""));
  if (ready) { const s = reviewedSet(); s.add(newsId(r)); saveReviewed(s); openDrawer(ready); renderNews(); return; }
  btn.disabled = true; btn.classList.add("busy"); if (btn.classList.contains("nr-plan")) btn.textContent = "기획안 쓰는 중…";
  toast("이 기사로 블로그 기획안을 만들고 있어요 · 20~60초");
  try {
    ANALYZE = await api("/api/analyze", { keyword: kw, section: r.section, title: r.title, source: r.source || "", link: /^https?:/.test(r.link || "") ? r.link : "" });
    $("#analyzeInput").value = ANALYZE.keyword;
    const s = reviewedSet(); s.add(newsId(r)); saveReviewed(s);
    openDrawer(ANALYZE.items[0]);
  } catch (e) { toast("기획안을 만들지 못했어요: " + e.message); }
  finally { btn.disabled = false; btn.classList.remove("busy"); renderNews(); }
}
function renderNews() {
  if (!NEWS) return;
  const secs = NEWS.sections || {}, done = reviewedSet();
  const all = Object.entries(secs).flatMap(([k, rows]) => rows.map(r => ({ ...r, section: k })));
  NEWS_ALL = all;
  const total = all.length, seen = all.filter(r => done.has(newsId(r))).length;
  const dropped = Object.values(NEWS.dropped || {}).reduce((a, b) => a + b, 0);
  $("#newsMeta").textContent = `${fmtTime(NEWS.fetched_at)} 기준 · 정치·사건사고 기사 ${dropped}건 자동 제외`;
  $("#newsProgress").innerHTML = `<span class="np-label">검토</span><b>${seen}</b><span>/ ${total}</span><div class="np-track"><i style="width:${total ? seen / total * 100 : 0}%"></i></div>`;
  const tabs = [["전체", all]].concat(Object.entries(secs).map(([k, rows]) => [k, rows.map(r => ({ ...r, section: k }))]));
  $("#newsSections").innerHTML = tabs.map(([k, rows]) => {
    const left = rows.filter(r => !done.has(newsId(r))).length;
    return `<button role="tab" aria-selected="${k === NEWS_SEC}" data-ns="${esc(k)}"><span>${esc(k)}</span><small>${left ? `${left}개 남음` : "다 봤어요"}</small>${k !== "전체" && NEWS.dropped?.[k] ? `<em>${NEWS.dropped[k]}건 제외</em>` : ""}</button>`;
  }).join("");
  const q = $("#newsSearch").value.trim().toLowerCase();
  let rows = (tabs.find(t => t[0] === NEWS_SEC) || tabs[0])[1];
  if (NEWS_FILTER === "todo") rows = rows.filter(r => !done.has(newsId(r)));
  if (q) rows = rows.filter(r => r.title.toLowerCase().includes(q));
  $("#newsPlans").innerHTML = newsBatchHTML() + newsPlansHTML();
  NEWS_ROWS = rows;
  $("#newsList").innerHTML = rows.length ? rows.map((r, idx) => {
    const id = newsId(r), ok = done.has(id);
    return `<li class="news-row ${ok ? "done" : ""}">
      <label class="nr-check" title="고르기"><input type="checkbox" data-pick="nw:${esc(id)}" ${PICKS.has("nw:" + id) ? "checked" : ""}><span></span></label>
      <div class="nr-main">
        <div class="nr-meta"><em>${esc(r.section)}</em><span>${esc(r.source || "")}</span><span>${esc(r.pub || "")}</span></div>
        <a class="nr-title" href="${esc(r.link)}" target="_blank" rel="noopener" data-readlink="${esc(id)}">${esc(r.title)}</a>
        <div class="nr-actions"><button class="nr-plan" data-newsplan="${idx}">기획안 만들기</button>
        <div class="nr-terms">${(r.terms || []).slice(0, 3).map(t => `<button data-analyze="${esc(t)}" title="‘${esc(t)}’ 키워드 분석">${esc(t)}</button>`).join("")}</div></div>
      </div>
    </li>`;
  }).join("") : `<li class="news-empty">${NEWS_FILTER === "todo" ? "이 분야 기사는 다 검토했어요." : "기사가 없어요."}</li>`;
}
document.addEventListener("click", e => {
  const ip = e.target.closest("[data-issueplan]");
  if (ip && RESULT) {
    const h = RESULT.hot_issues[+ip.dataset.issueplan];
    NEWS_ROWS = [{ title: h.summary, section: h.section, source: h.news_source || "", terms: [h.keyword], link: h.summary }];
    ip.dataset.newsplan = "0"; newsPlan(ip); return;
  }
  const np = e.target.closest("[data-newsplan]");
  if (np) { e.preventDefault(); newsPlan(np); return; }
  const ns = e.target.closest("[data-ns]");
  if (ns) { if (ns.dataset.ns !== NEWS_SEC) navPush({ ns: ns.dataset.ns }); NEWS_SEC = ns.dataset.ns; renderNews(); $(".news-list-wrap").scrollTop = 0; return; }
  const nf = e.target.closest("[data-nf]");
  if (nf) { NEWS_FILTER = nf.dataset.nf; $$("#newsFilter button").forEach(b => b.setAttribute("aria-checked", String(b === nf))); renderNews(); return; }
  const rl = e.target.closest("[data-readlink]");
  if (rl) { const s = reviewedSet(); s.add(rl.dataset.readlink); saveReviewed(s); setTimeout(renderNews, 200); }
});
document.addEventListener("change", e => {  // 네모 = 고르기(호규상 12/1 "몇 가지를 선택한 후 기획안을 자동으로 한꺼번에") — 검토 표시는 기획안을 만들거나 기사를 열면 저절로
  const cb = e.target.closest("[data-pick]");
  if (!cb) return;
  cb.checked ? PICKS.add(cb.dataset.pick) : PICKS.delete(cb.dataset.pick);
  $("#newsBatch") ? ($("#newsBatch").outerHTML = newsBatchHTML() || `<div id="newsBatch" hidden></div>`) : renderNews();
});
/* ---------- 여러 개 골라 기획안 한꺼번에(뒤에서 차례로, 서랍 없이 → 저장함) ---------- */
function newsBatchHTML() {
  const n = PICKS.size, B = BATCH;
  if (!n && !B) return `<div id="newsBatch" hidden></div>`;
  const done = B ? B.list.filter(x => x.state === "ok" || x.state === "same").length : 0, fail = B ? B.list.filter(x => x.state === "fail") : [];
  const cur = B && B.list.find(x => x.state === "run");
  const line = B ? `<span class="nb-line">기획안 ${B.list.length}개 중 <b>${done}</b>개 완료${fail.length ? ` · 실패 ${fail.length}` : ""}${cur ? ` · 지금 ‘${esc(cur.kw)}’` : B.running ? "" : " · 저장함에 담았어요"}</span>` : "";
  return `<div id="newsBatch" class="news-batch">
    <div class="nb-row">${n ? `<span class="nb-line">선택 <b>${n}</b>개</span><button class="btn primary sm" type="button" id="nbGo"${B?.running ? " disabled" : ""}>선택한 ${n}개 기획안 만들기</button><button class="btn sm" type="button" id="nbClear">선택 해제</button>` : ""}${line}${B && !B.running ? `<button class="btn sm" type="button" data-tab-go="saved">저장함 열기</button><button class="btn sm" type="button" id="nbClose">닫기</button>` : ""}</div>
    ${fail.length ? `<ul class="nb-fail">${fail.map(x => `<li><b>${esc(x.kw)}</b><span>${esc(x.error || "")}</span><button class="btn sm" type="button" data-nbretry="${esc(x.key)}"${B.running ? " disabled" : ""}>다시</button></li>`).join("")}</ul>` : ""}
  </div>`;
}
function newsPickJob(key) {  // 고른 것 → 기획안 만들 핵심어(뉴스 기획안 하나 만들기와 같은 규칙)
  if (key.startsWith("it:")) {
    const it = RESULT?.topics.flatMap(t => t.items).find(x => x.id === key.slice(3));
    return it ? { key, kw: it.keyword, item: it } : null;
  }
  const r = NEWS_ALL.find(x => "nw:" + newsId(x) === key);
  if (!r) return null;
  const kw = (r.terms && r.terms[0]) || r.title.replace(/\[[^\]]*\]/g, "").trim().split(/\s+/).slice(0, 2).join(" ");
  return { key, kw, row: r };
}
async function newsBatchRun(keys) {
  const jobs = keys.map(newsPickJob).filter(Boolean).map(x => ({ ...x, state: "wait" }));
  if (!jobs.length) return;
  BATCH = { list: BATCH && !BATCH.running ? BATCH.list.filter(x => !keys.includes(x.key)).concat(jobs) : jobs, running: true };
  keys.forEach(k => PICKS.delete(k)); renderNews();
  for (const x of jobs) {
    x.state = "run"; renderNews();
    try {
      const same = (s) => s.replace(/\s/g, "") === x.kw.replace(/\s/g, "");
      let it = x.item || RESULT?.topics.flatMap(t => t.items).find(i => same(i.keyword)) || SAVED.find(s => same(s.item.keyword))?.item;  // 같은 핵심어가 이미 있으면 다시 만들지 않음
      if (it) x.state = "same";
      else {
        const r = x.row;
        const res = await api("/api/analyze", { keyword: x.kw, section: r.section, title: r.title, source: r.source || "", link: /^https?:/.test(r.link || "") ? r.link : "" });
        it = res.items && res.items[0];
        if (!it) throw new Error("기획안이 비어 있어요");
        x.state = "ok";
      }
      if (!SAVED.some(s => s.item.keyword === it.keyword)) { SAVED = await api("/api/saved", { action: "add", item: it }); $("#savedCount").textContent = SAVED.length || 0; }
      if (x.row) { const s = reviewedSet(); s.add(newsId(x.row)); saveReviewed(s); }  // 기획안을 만들면 검토 표시가 저절로
    } catch (e) { x.state = "fail"; x.error = e.message; }
    renderNews();
  }
  BATCH.running = false; renderNews();
  const ok = BATCH.list.filter(y => y.state === "ok" || y.state === "same").length, bad = BATCH.list.filter(y => y.state === "fail").length;
  toast(`기획안 ${ok}개를 저장함에 담았어요${bad ? ` · 실패 ${bad}개는 '다시'` : ""}`);
}
document.addEventListener("click", e => {
  if (e.target.closest("#nbGo")) { newsBatchRun([...PICKS]); return; }
  if (e.target.closest("#nbClear")) { PICKS.clear(); renderNews(); return; }
  if (e.target.closest("#nbClose")) { BATCH = null; renderNews(); return; }
  const rt = e.target.closest("[data-nbretry]");
  if (rt && BATCH && !BATCH.running) { newsBatchRun([rt.dataset.nbretry]); return; }
  const tg = e.target.closest("[data-tab-go]");
  if (tg) { showTab(tg.dataset.tabGo); }
});
$("#newsSearch").addEventListener("input", renderNews);
$("#newsRefresh").onclick = () => loadNews(true);


/* ---------- 상시 키워드 사전 ---------- */
let EG = null, EG_TOPIC = "내 주제", EG_V = null, EG_LIMIT = 60, EG_POLL = null;
const EG_ORDER = { "상시": 0, "대체로 상시": 1, "계절형": 2, "미검증": 3, "하락": 4, "검색 적음": 5 };
async function loadEvergreen() {
  try { EG = await api("/api/evergreen"); } catch (e) { $("#egMeta").textContent = "사전을 불러오지 못했어요: " + e.message; return; }
  if (EG_V == null) EG_V = EG.checked_at ? "상시" : "전체";
  renderEvergreen();
  if (EG.job?.running) pollEvergreen();
}
function egSpark(series) {
  if (!series || !series.length || !series.some(v => v > 0)) return `<span class="muted">—</span>`;
  const s = series.slice(-24), max = Math.max(...s, 1);
  const pts = s.map((v, i) => `${(i / (s.length - 1) * 80).toFixed(1)},${(19 - v / max * 17).toFixed(1)}`).join(" ");
  return `<svg class="spark" viewBox="0 0 80 20" width="80" height="20" aria-label="최근 24개월 검색 추이"><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}
function egRows() {
  const topics = EG_TOPIC === "전체" ? Object.keys(EG.topics) : EG_TOPIC === "내 주제" ? STATE.topics.filter(t => EG.topics[t]) : [EG_TOPIC];
  const q = $("#egSearch").value.trim().replace(/\s/g, "");
  const nk = k => k.replace(/\s/g, "").toLowerCase();
  let rows = topics.flatMap(t => EG.topics[t].map(k => ({ k, t, r: EG.results[nk(k)] || {}, m: (EG.meta || {})[nk(k)] || {} })));
  rows.forEach(x => x.v = x.r.verdict || "미검증");
  if (EG_V === "상시") rows = rows.filter(x => x.v === "상시" || x.v === "대체로 상시");
  else if (EG_V === "계절형") rows = rows.filter(x => x.v === "계절형");
  else if (EG_V === "고단가") rows = rows.filter(x => x.r.high_value || (x.r.cpc == null && !x.r.comp && x.m.type === "고단가"));  // 광고 데이터가 없으면 자료상 고단가 후보로
  else if (EG_V === "생활해결") rows = rows.filter(x => x.m.type === "생활해결");
  if (q) rows = rows.filter(x => x.k.replace(/\s/g, "").includes(q));
  rows.sort((a, b) => (EG_ORDER[a.v] - EG_ORDER[b.v]) || ((b.r.score ?? -1) - (a.r.score ?? -1)) || a.k.localeCompare(b.k));
  return rows;
}
function renderEvergreen() {
  if (!EG) return;
  const all = Object.values(EG.results || {});
  const cnt = v => all.filter(r => r.verdict === v).length;
  $("#egMeta").innerHTML = EG.checked_at
    ? `${EG.count}개 · ${fmtTime(EG.checked_at)} 검증 · <b class="v-ok">상시 ${cnt("상시") + cnt("대체로 상시")}</b> · <b class="v-season">계절형 ${cnt("계절형")}</b> · 하락 ${cnt("하락")} · 검색 적음 ${cnt("검색 적음")}${EG.level && !EG.level.naver ? " · <span class='v-warn'>1년 추이는 API HUB 키가 있어야 검증돼요</span>" : ""}`
    : `${EG.count}개 후보 · 아직 검증 전이에요. <b>상시성 검증하기</b>를 누르면 최근 24개월 검색 추이로 ‘정말 1년 내내 찾는지’ 판정합니다(약 3~6분).`;
  const opts = [["내 주제", STATE.topics.filter(t => EG.topics[t]).reduce((a, t) => a + EG.topics[t].length, 0)], ["전체", EG.count]]
    .concat(Object.entries(EG.topics).map(([t, ks]) => [t, ks.length]));
  $("#egTopic").innerHTML = opts.map(([t, n]) => `<option value="${esc(t)}" ${t === EG_TOPIC ? "selected" : ""}>${esc(t)} (${n})</option>`).join("");
  $$("#egVerdict button").forEach(b => b.setAttribute("aria-checked", String(b.dataset.v === EG_V)));
  const rows = egRows();
  const vcls = v => ({ "상시": "ok", "대체로 상시": "ok2", "계절형": "season", "하락": "down", "검색 적음": "low" })[v] || "none";
  const flagTag = { ymyl: ["전문 정보", "돈·건강·법 주제: 공식 자료 근거, 단정 금지"], changes: ["변경 잦음", "앱·절차가 자주 바뀜: 확인 날짜 표시"], phone: ["번호형", "검색 결과에 번호가 바로 떠 클릭이 적을 수 있음(추정)"] };
  const tags = x => (x.m.type === "고단가" ? `<i class="eg-tag hv">고단가 후보</i>` : x.m.type === "생활해결" ? `<i class="eg-tag life">생활 해결</i>` : "") +
    (x.m.flag && flagTag[x.m.flag] ? `<i class="eg-tag fl" title="${esc(flagTag[x.m.flag][1])}">${flagTag[x.m.flag][0]}</i>` : "") +
    (x.m.auto === false ? `<i class="eg-tag off" title="오늘의 추천에는 자동으로 넣지 않아요">추천 제외</i>` : "");
  const adCell = r => r.cpc != null ? `<b>${fmtN(r.cpc)}원</b>${r.high_value ? `<em class="eg-hv">고단가</em>` : ""}` : r.comp ? `<span title="네이버 검색광고 경쟁도">${esc(r.comp)}</span>${r.high_value ? `<em class="eg-hv">고단가</em>` : ""}` : "—";
  $("#egTable").innerHTML = `<thead><tr><th>키워드</th><th>분야</th><th>판정</th><th>최근 24개월</th><th class="num">월 검색수</th><th class="num">블로그 글</th><th class="num" title="모바일 광고 3위 예상 입찰가(클릭당, 네이버 검색광고). 없으면 광고 경쟁도">광고 단가</th><th class="num">점수</th></tr></thead><tbody>` +
    (rows.length ? rows.slice(0, EG_LIMIT).map(x => `<tr data-eg="${esc(x.k)}" title="${esc(x.r.reason || "누르면 이 키워드를 분석해요")}">
      <td class="c-kw"><div class="kw">${esc(x.k)}${tags(x)}</div>${x.r.reason ? `<div class="line">${esc(x.r.reason)}</div>` : ""}</td>
      <td class="eg-t">${esc(x.t)}</td>
      <td><span class="eg-v ${vcls(x.v)}">${esc(x.v)}</span></td>
      <td class="eg-sp ${vcls(x.v)}">${egSpark(x.r.series)}</td>
      <td class="num">${x.r.volume != null ? fmtN(x.r.volume) : "—"}</td>
      <td class="num">${x.r.blog_total != null ? fmtN(x.r.blog_total) : "—"}</td>
      <td class="num eg-ad">${adCell(x.r)}</td>
      <td class="num"><b>${x.r.score != null ? Math.round(x.r.score) : "—"}</b></td></tr>`).join("")
      : `<tr><td colspan="8" class="muted" style="padding:28px;text-align:center">${EG_V === "상시" && !EG.checked_at ? "검증 전이라 ‘상시’ 판정이 아직 없어요. 상시성 검증하기를 눌러 주세요." : "조건에 맞는 키워드가 없어요."}</td></tr>`) + `</tbody>`;
  $("#egMore").innerHTML = rows.length > EG_LIMIT ? `<button class="btn" id="egMoreBtn">${rows.length - EG_LIMIT}개 더 보기</button>` : "";
  const job = EG.job || {};
  $("#egCheck").disabled = !!job.running;
  $("#egCheck").textContent = job.running ? "검증 중…" : EG.checked_at ? "다시 검증하기" : "상시성 검증하기";
  $("#egProgress").hidden = !job.running;
  if (job.running) { $("#egProgress i").style.width = (job.pct || 0) + "%"; $("#egProgress span").textContent = `${job.stage} · ${job.pct || 0}%`; }
}
function pollEvergreen() {
  clearInterval(EG_POLL);
  EG_POLL = setInterval(async () => {
    const d = await api("/api/evergreen").catch(() => null);
    if (!d) return;
    EG = d; renderEvergreen();
    if (!d.job.running) { clearInterval(EG_POLL); toast(d.job.error ? "검증은 끝났지만 일부 실패: " + d.job.error : "상시성 검증을 마쳤어요 · 다음 오늘의 추천부터 반영돼요"); if (EG_V === "전체" && d.checked_at) { EG_V = "상시"; renderEvergreen(); } }
  }, 1500);
}
$("#egCheck").onclick = async () => { const d = await api("/api/evergreen/check", {}); EG.job = d.job; renderEvergreen(); pollEvergreen(); };
$("#egTopic").onchange = e => { EG_TOPIC = e.target.value; EG_LIMIT = 60; renderEvergreen(); };
$("#egSearch").addEventListener("input", () => { EG_LIMIT = 60; renderEvergreen(); });
document.addEventListener("click", e => {
  const v = e.target.closest("#egVerdict [data-v]");
  if (v) { EG_V = v.dataset.v; EG_LIMIT = 60; renderEvergreen(); return; }
  if (e.target.closest("#egMoreBtn")) { EG_LIMIT += 100; renderEvergreen(); return; }
  const row = e.target.closest("[data-eg]");
  if (row) { $("#analyzeInput").value = row.dataset.eg; window.scrollTo({ top: 0, behavior: "smooth" }); runAnalyze(); }
});


/* ---------- AI 글쓰기: 설정 ---------- */
document.addEventListener("click", async e => {
  const pb = e.target.closest("#aiProvider [data-p]");
  if (pb) { STATE = await api("/api/prefs", { ai_provider: pb.dataset.p }); renderAI(); toast(`${pb.querySelector("b").textContent} 방식으로 초안을 써요`); }
});
$("#aiWeb").onchange = async e => { STATE = await api("/api/prefs", { ai_web_check: e.target.checked }); renderAI(); };
$("#autoDrafts").onchange = async e => { STATE = await api("/api/prefs", { auto_draft_per_day: Number(e.target.value) }); renderAuto(); toast(Number(e.target.value) ? `분석이 끝날 때마다 상위 글감으로 하루 ${e.target.value}편까지 미리 써 둘게요` : "자동 초안을 껐어요"); };
$("#wpSite").onchange = async e => { STATE = await api("/api/prefs", { wp_site: e.target.value.trim() }); renderAI(); };
$("#wpUser").onchange = async e => { STATE = await api("/api/prefs", { wp_user: e.target.value.trim() }); renderAI(); };
$("#wpStatus").onchange = async e => { STATE = await api("/api/prefs", { wp_status: e.target.value }); renderAI(); };
$("#wpAuto").onchange = async e => { STATE = await api("/api/prefs", { wp_auto: e.target.checked }); renderAI(); };
$("#wpPw").onchange = async e => { const v = e.target.value.trim(); if (!v) return; STATE = await api("/api/keys", { wp_app_pw: v }); e.target.value = ""; renderAI(); $("#wpState").textContent = "비밀번호를 저장했어요 · [연결 확인]을 눌러 보세요"; };
$("#wpTest").onclick = async () => { const st = $("#wpState"); st.textContent = "확인 중…";
  try { const r = await api("/api/wp/test", {}); st.textContent = `연결됨 ✓ ${r.name}${r.can_publish ? "" : " · 이 계정은 글 발행 권한이 없어요"} · 카테고리 ${r.categories.length}개(${r.categories.slice(0, 8).join(", ")}${r.categories.length > 8 ? " …" : ""})`; }
  catch (err) { st.textContent = err.message; } };
$("#agyPath").onchange = async e => { STATE = await api("/api/prefs", { agy_path: e.target.value.trim() }); renderAI(); };
$("#agyModel").onchange = async e => { STATE = await api("/api/prefs", { agy_model: e.target.value.trim() }); renderAI(); };
$("#claudeCodePath").onchange = async e => { STATE = await api("/api/prefs", { claude_code_path: e.target.value.trim() }); renderAI(); };
$("#copyGuideOnly").onclick = async () => { const d = await api("/api/memory"); copy(d.guide_copy || d.guide); toast("작가 지침을 복사했어요 · Claude 프로젝트 지침이나 Gemini Gems에 붙여 넣으세요"); };
$("#geminiModel").onchange = async e => { STATE = await api("/api/prefs", { gemini_model: e.target.value.trim() }); renderAI(); };
$("#aiCheck").onclick = async () => {
  await saveKeys();
  const b = $("#aiCheck"); b.disabled = true; b.textContent = "확인 중…";
  try {
    const r = await api("/api/ai/check", {});
    const p = STATE.ai.provider, cur = r[p] || { ok: true, message: "붙여넣기는 확인할 것이 없어요" };
    const st = $("#state-ai"); st.className = "keystate " + (cur.ok ? "ok" : "bad");
    st.textContent = p === "antigravity" ? `Antigravity: ${r.antigravity.message}`
      : p === "claude_code" ? `Claude Code: ${r.claude_code.message}` : p === "manual" ? cur.message
      : p === "gemini" ? `Gemini API: ${r.gemini.message}` : `Claude API: ${r.claude.message}`;
  } catch (err) { toast("확인하지 못했어요: " + err.message); }
  finally { b.disabled = false; b.textContent = "AI 연결 확인"; }
};
$("#guideSave").onclick = async () => { await api("/api/memory", { guide: $("#guideText").value, style: GUIDE_STYLE }); await loadMemory(); toast(STYLE_NAME[GUIDE_STYLE] + " 지침을 저장했어요 · 다음 초안부터 반영돼요"); };
$("#guideReset").onclick = async () => {
  if (!confirm(STYLE_NAME[GUIDE_STYLE] + " 지침을 기본값으로 되돌릴까요? 고친 내용은 사라집니다.")) return;
  const d = await api("/api/memory", { reset_guide: true, style: GUIDE_STYLE }); $("#guideText").value = d.guide; await loadMemory(); toast("기본 지침으로 되돌렸어요");
};

/* ---------- AI 초안 쓰기 ---------- */
let DRAFTS = [], DRAFT = null, DRAFT_FILTER = "전체", DRAFT_MODE = "preview";
let TIDY = false; const TIDY_SEL = new Set();  // 정리하기: 여러 초안을 골라 한 번에 삭제
const DRAFT_STATUSES = ["초안", "수정 중", "발행 완료"];
async function writeDraft(it, btn) {
  const ai = STATE.ai || {};
  if (ai.provider === "manual") return openManual(it);
  if (ai.provider === "antigravity" && !ai.antigravity) {
    // 화면을 연 뒤에 설치했을 수 있으니 최신 상태를 한 번 더 확인
    try { STATE = await api("/api/state"); } catch {}
    if ((STATE.ai || {}).antigravity) return writeDraft(it, btn);
    // 이 PC에 Antigravity가 없음 (예: 회사 PC) → 설치 안내(붙여넣기 창으로 빠지지 않음)
    if (confirm("이 PC에는 Antigravity(Gemini 자동 작성)가 설치돼 있지 않아요.\n\n[확인] 지금 설치하기 (설정 화면으로 이동)")) {
      hideDrawer(); showTab("settings"); setTimeout(() => { $(".ai-card")?.scrollIntoView({ behavior: "smooth" }); $("#agyState").textContent = "← ①을 눌러 설치하세요"; }, 300);
    }  // 자동 작성 모드에서는 붙여넣기 창을 열지 않음(붙여넣기는 '직접 붙여넣기' 방식에서만 · 허브 2026-11-30)
    return;
  }
  if ((ai.provider === "claude" && !ai.claude) || (ai.provider === "gemini" && !ai.gemini) || (ai.provider === "antigravity" && !ai.antigravity)) {
    toast(ai.provider === "antigravity" ? "먼저 설정 → AI 글쓰기에서 Antigravity CLI를 설치해 주세요" : "먼저 설정 → AI 글쓰기에서 키를 넣어 주세요"); hideDrawer(); showTab("settings");
    setTimeout(() => $(".ai-card")?.scrollIntoView({ behavior: "smooth" }), 200); return;
  }
  try {
    const r = await api("/api/draft", { item: it });
    WAIT_JOBS.add(r.job); JOB_ITEMS.set(r.job, it);
    toast(r.already ? `‘${it.keyword}’은(는) 이미 쓰는 중이에요 · 끝나면 바로 열어 드릴게요` : `‘${it.keyword}’ 초안을 쓰기 시작했어요 · 다른 화면을 봐도 계속 써요`);
    DQ = r.status; renderDock(); watchDrafts();
    hideDrawer();
  } catch (err) { toast(err.message); }
}

/* ---------- 초안 작성 현황 (위 메뉴 바로 아래 노란 띠): 프로그램이 직접 쓰는 중인 글 ---------- */
let DQ = null, DQ_POLL = null, DQ_SEEN = 0, IMG_TICK = 0;
const WAIT_JOBS = new Set();
const JOB_ITEMS = new Map();  // 내가 맡긴 작업 → 글감(실패하면 같은 글감으로 다시 시도)
function renderDock() {
  let el = $("#writeDock");
  if (!el) { el = document.createElement("aside"); el.id = "writeDock"; el.className = "write-dock"; const ab = $(".appbar"); ab ? ab.after(el) : document.body.appendChild(el); }
  const q = DQ || {}, cur = q.current, wait = q.queue || [];
  const today = new Date().toISOString().slice(0, 10);
  const seen = dockSeenIds();
  const autoToday = DRAFTS.filter(d => d.auto && (d.created_at || "").slice(0, 10) === today && d.status === "초안");
  const fresh = autoToday.filter(d => !seen.includes(d.id));  // 한 번 닫거나 본 초안은 다시 알리지 않음
  if (!cur && !wait.length) {
    if (fresh.length) {
      el.hidden = false;
      el.innerHTML = `<button class="wd-x" data-dockclose aria-label="닫기">✕</button><b>새로 미리 써 둔 초안 ${fresh.length}편</b><span class="wd-sub">${fresh.map(d => esc(d.keyword)).join(" · ")}</span><button class="btn dark sm" data-dockopen="${esc(fresh[0].id)}">초안 보기 →</button>`;
    } else el.hidden = true;
    return;
  }
  const sec = cur ? Math.max(0, Math.round(Date.now() / 1000 - cur.started)) : 0;
  el.hidden = false;
  el.innerHTML = `<div class="wd-row"><span class="wd-spin" aria-hidden="true"></span><b>${cur ? `${cur.auto ? "미리 쓰는 중" : "초안 쓰는 중"}: ${esc(cur.keyword)}` : q.bg_running ? "옛 초안 그림 지시문 정리 중 · 끝나면 바로 시작" : "곧 시작"}</b></div>
    ${cur ? `<span class="wd-sub">${esc(cur.stage || "")} · ${Math.floor(sec / 60)}분 ${sec % 60}초</span>` : ""}
    ${wait.length ? `<div class="wd-wait">다음: ${wait.map(w => `<span class="wchip">${esc(w.keyword)}${w.auto ? "(자동)" : ""}<button data-dqcancel="${w.job}" aria-label="${esc(w.keyword)} 빼기">✕</button></span>`).join("")}</div>` : ""}
    <span class="wd-sub faint">${cur && /고쳐 쓰는/.test(cur.stage || "") ? "양식에서 크게 빠진 곳이 있어 한 번 더 쓰는 중 · 2~4분 더" : "Gemini(Antigravity)가 사실 확인하며 쓰는 중 · 보통 3~5분 · 다른 화면을 봐도 계속 써요"}</span>
    ${cur ? `<button class="btn sm wd-cancel" data-dqcancel="${cur.job}">취소</button>` : ""}`;
}
function dockSeenIds() { try { return JSON.parse(localStorage.getItem("dockSeenIds") || "[]"); } catch { return []; } }
function markDockSeen() {  // 지금 있는 자동 초안을 모두 '봤음'으로 (브라우저를 껐다 켜도 기억)
  try { localStorage.setItem("dockSeenIds", JSON.stringify([...new Set([...dockSeenIds(), ...DRAFTS.filter(d => d.auto).map(d => d.id)])].slice(-300))); } catch {}
}
function sessionStorageGet(k) { try { return sessionStorage.getItem(k); } catch { return null; } }
function sessionStorageSet(k, v) { try { sessionStorage.setItem(k, v); } catch {} }
async function pollDrafts() {
  try { DQ = await api("/api/draft/status"); } catch { return; }
  for (const ev of DQ.events || []) {
    if (ev.job <= DQ_SEEN && !WAIT_JOBS.has(ev.job)) continue;
    DQ_SEEN = Math.max(DQ_SEEN, ev.job);
    const mine = WAIT_JOBS.delete(ev.job);
    if (ev.quiet) { if (ev.ok && DRAFT && DRAFT.id === ev.id) { DRAFT = await api("/api/drafts/" + ev.id); renderDrafts(); } continue; }  // 그림 지시문 새 틀로(알림 없이)
    if (ev.cancelled) { if (mine || ev.auto) toast(`‘${ev.keyword}’ 초안을 취소했어요`); continue; }
    if (ev.ok) {
      toast(ev.reformat ? `‘${ev.keyword}’ ${ev.reformat} 포맷으로 다시 짰어요(되돌리기 가능)` : ev.imgframe ? `‘${ev.keyword}’ 그림 지시문을 새 그림 틀로 바꿨어요` : `‘${ev.keyword}’ 초안 완성 · Gems 양식 ${ev.check}${ev.auto ? " · 자동으로 미리 썼어요" : ""}`);
      await loadDrafts(mine ? ev.id : undefined);
      if (mine) showTab("drafts");
    } else if (mine) {
      // 실패: 붙여넣기 창 대신 이유 한 줄과 '다시 시도'만(허브 2026-11-30)
      const it = JOB_ITEMS.get(ev.job); JOB_ITEMS.delete(ev.job);
      if (it) { if (confirm(`‘${ev.keyword}’을(를) 쓰지 못했어요.\n이유: ${String(ev.error || "알 수 없음").split("\n")[0]}\n\n[확인] 다시 시도`)) writeDraft(it); }
      else alert(`‘${ev.keyword}’을(를) 쓰지 못했어요.\n이유: ${String(ev.error || "알 수 없음").split("\n")[0]}`);
    }
  }
  renderDock();
  // 바꾸는 중인 초안을 열어 두면 숨긴 뒤 작업이 끝날 때까지 계속 확인(예전엔 뒤 작업만 돌 때 확인을 멈춰 '바꾸는 중'에 머물렀음)
  const waitingImg = DRAFT && DRAFT.img_state === "pending";
  if (waitingImg && (++IMG_TICK % 5 === 0) && DRAFT_MODE !== "edit") { try { const fresh = await api("/api/drafts/" + DRAFT.id); if (DRAFT && fresh.id === DRAFT.id) { DRAFT = fresh; renderDrafts(); } } catch {} }
  if (!DQ.current && !(DQ.queue || []).length && !(waitingImg && DQ.bg) && DQ_POLL) { clearInterval(DQ_POLL); DQ_POLL = null; }
}
function watchDrafts() { if (!DQ_POLL) DQ_POLL = setInterval(pollDrafts, 3000); }
document.addEventListener("click", async e => {
  const o = e.target.closest("[data-dockopen]");
  if (o) { markDockSeen(); showTab("drafts"); await loadDrafts(o.dataset.dockopen); renderDock(); return; }
  const cx = e.target.closest("[data-dqcancel]");
  if (cx) {
    const isCur = DQ?.current && String(DQ.current.job) === cx.dataset.dqcancel;
    if (isCur && !confirm(`‘${DQ.current.keyword}’ 초안 쓰기를 멈출까요? 지금까지 쓴 내용은 저장되지 않아요.`)) return;
    cx.disabled = true; if (isCur) cx.textContent = "멈추는 중…";
    try { const r = await api("/api/draft/cancel", { job: Number(cx.dataset.dqcancel) }); if (!isCur) WAIT_JOBS.delete(Number(cx.dataset.dqcancel)); DQ = r.status; renderDock(); if (!isCur) toast("대기 목록에서 뺐어요"); } catch (err) { toast(err.message); }
    return;
  }
  if (e.target.closest("[data-dockclose]")) { markDockSeen(); renderDock(); }
});
(async () => {  // 처음 열 때: 이미 끝난 이벤트는 알림 없이 넘기고, 쓰는 중이면 현황 표시
  try {
    DQ = await api("/api/draft/status"); DQ_SEEN = Math.max(0, ...(DQ.events || []).map(e => e.job));
    DRAFTS = await api("/api/drafts"); renderDock();
    if (DQ.current || (DQ.queue || []).length) watchDrafts();
  } catch {}
})();

/* ---------- 초안 보관함 ---------- */
async function loadDrafts(openId) {
  DRAFTS = await api("/api/drafts");
  if ($("#draftCount")) $("#draftCount").textContent = DRAFTS.length || 0;
  const id = openId || DRAFT?.id || DRAFTS[0]?.id;
  if (id) DRAFT = await api("/api/drafts/" + id); else DRAFT = null;
  renderDrafts();
}
/* 표 그림(PNG): 배색 4번 밝은 판 · Noto Sans KR(굵기 Bold까지) · 맨 위 겨자 띠는 표 높이의 약 11%(프로그램이 그리는 표 그림 자체 규격 · AI 그림 틀은 6~7% · 허브 rules/IMAGE_FRAME.md e2ca4f6) */
async function tablePng(t) {  // 표 그림은 static/table_png.js 하나로 그림(naver-blog make_mobile과 같은 원천 · 허브 2026-12-01 8b09d40)
  return KPTable.png({ ...t, title: DRAFT?.title || "" });
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-tblpng]"); if (!b) return;
  try {
    const t = JSON.parse(b.dataset.tblpng);
    const blob = await tablePng(t);
    const n = [...document.querySelectorAll("[data-tblpng]")].indexOf(b) + 1;
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `표${n}_${(t.caption || "표").replace(/[\\/:*?"<>|]/g, "").slice(0, 20)}.png`;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    const dropped = KPTable.prepare(t).dropped;
    toast(`표 그림 ${n}을 내려받았어요` + (dropped.length ? ` · ‘${dropped.join("·")}’ 열은 모두 확인 필요라 그림에서 뺐어요(본문에 한 줄로)` : "") + " · 네이버 휴대폰 앱에서는 이 그림을 표 자리에 넣으세요");
  } catch (err) { toast("표 그림을 만들지 못했어요: " + err.message); }
});
function draftMd(md) {  // 간단한 마크다운 → 보기용 HTML
  const lines = (md || "").replace(/\r/g, "").split("\n"); let out = [], i = 0;
  const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  while (i < lines.length) {
    const s = lines[i].trim();
    if (s.startsWith("|") && s.endsWith("|")) {
      const rows = [], i0 = i;
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
        if (!cells.every(c => /^:?-{2,}:?$/.test(c) || !c)) rows.push(cells);
        i++;
      }
      // 표 그림(PNG) 자료: 소제목 = 표 제목, 바로 위 '(단위 …)' 줄, 바로 아래 '자료:·출처:' 줄 (naver-blog make_mobile.py와 같은 규칙)
      let k = i0 - 1; while (k >= 0 && !lines[k].trim()) k--;
      const unit = k >= 0 && /^\(단위/.test(lines[k].trim()) ? lines[k].trim() : "";
      let h = i0 - 1; while (h >= 0 && !/^##\s/.test(lines[h].trim())) h--;
      const caption = h >= 0 ? lines[h].trim().replace(/^##\s*/, "").replace(/^\d+[.)]\s*/, "").replace(/\*\*/g, "") : "";  // 띠 = 표 주제(소제목), 글 제목은 그림에 반복 안 함(호규상 12/1)
      let nx = i; while (nx < lines.length && !lines[nx].trim()) nx++;
      const source = nx < lines.length && /^(자료|출처)\s*[:：]/.test(lines[nx].trim()) ? lines[nx].trim() : "";
      const tbl = { caption, unit, source, rows: rows.map(r => r.map(c => c.replace(/\*\*/g, ""))) };
      out.push(`<div class="dv-table-bar"><button type="button" class="btn sm" data-tblpng="${esc(JSON.stringify(tbl))}">표 그림 내려받기</button></div>`);
      out.push(`<table class="dv-table">${rows.map((r, ri) => `<tr>${r.map(c => ri ? `<td>${inline(c)}</td>` : `<th>${inline(c)}</th>`).join("")}</tr>`).join("")}</table>`);
      continue;
    }
    if (s.startsWith(">")) {
      const q = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) { q.push(lines[i].trim().replace(/^>\s?/, "")); i++; }
      const warn = q.some(x => x.includes("⚠"));
      out.push(`<div class="dv-quote ${warn ? "warn" : "tip"}">${q.map(x => `<p>${inline(x)}</p>`).join("")}</div>`);
      continue;
    }
    if (/^[✔▪]/.test(s)) { out.push(`<p class="dv-chk">${inline(s)}</p>`); i++; continue; }
    if (!s) out.push("");
    else if (s.startsWith("```") || s.startsWith("~~~")) { /* 프롬프트 블록 표시 줄은 숨김 */ }
    else if (/^[-=]{3,}$/.test(s)) out.push("<hr>");
    else if (/^#{2,4}\s/.test(s)) out.push(`<h3>${inline(s.replace(/^#{2,4}\s+/, ""))}</h3>`);
    else if (/^\*\*\d{1,2}[.)]\s*[^*]{2,40}\*\*$/.test(s)) out.push(`<h3>${inline(s.replace(/^\*\*|\*\*$/g, ""))}</h3>`);
    else if (s.startsWith("# ")) out.push(`<h2>${inline(s.slice(2))}</h2>`);
    else if (s.startsWith("[📸") || s.startsWith("[🎬")) out.push(`<p class="dv-img">${esc(s)}</p>`);
    else if (/^[-*]?\s*(?:스틸|사진)\s*\d+\s*[|｜]/.test(s)) out.push(`<p class="dv-li">${esc(s).replace(/(https?:\/\/[^\s|<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>')}</p>`);
    else if (/^\[📷\s*사진\s*\d+/.test(s)) {
      const n = +s.match(/사진\s*(\d+)/)[1], v = (DRAFT && DRAFT.visit) || null, p = v && v.photos[n - 1];
      out.push(p ? `<figure class="dv-photo"><img src="/api/visit/${encodeURIComponent(v.vid)}/${esc(p.file)}" alt="사진 ${n}" loading="lazy"><figcaption>사진 ${n} · 폴더의 ${esc(p.file)}${p.note ? ` · ${esc(p.note)}` : ""}</figcaption></figure>` : `<p class="dv-img">${esc(s)}</p>`);
    }
    else if (s.startsWith("[")) out.push(`<p class="dv-mark">${esc(s)}</p>`);
    else if (s.startsWith("■")) out.push(`<p class="dv-sec">${inline(s)}</p>`);
    else if (/^[-*•]\s+/.test(s)) out.push(`<p class="dv-li">• ${inline(s.replace(/^[-*•]\s+/, ""))}</p>`);
    else out.push(`<p>${inline(s)}</p>`);
    i++;
  }
  return out.join("\n");
}
function bodyPart(md) {
  let t = md || ""; const s = t.indexOf("[본문 시작]");
  if (s >= 0) t = t.slice(s + "[본문 시작]".length);
  // 맨 위 '주제 · 세부주제' 라벨 줄·'확인 일자: …' 줄은 복사하지 않음
  { const ls = t.split("\n"); let seen = 0;
    for (let i = 0; i < ls.length && seen < 4; i++) { const x = ls[i].trim(); if (!x) continue; seen++;
      if (/^확인 (일자|시각)\s*[:：]/.test(x) || (x.length <= 30 && /^[^.!?:：#\[\]|>]+ · [^.!?:：#\[\]|>]+$/.test(x))) ls[i] = null; }
    t = ls.filter(x => x !== null).join("\n").replace(/\n{3,}/g, "\n\n"); }
  const e = t.search(/\n(?:-{3,}\s*\n+\s*)?■\s*(?:네이버 블로그|참고한|떠나셈 안내|함께 볼 곳|Gemini 이미지|사진 확인|스틸컷 목록|사진 목록|관련 기사)/);
  let b = (e >= 0 ? t.slice(0, e) : t).trim();
  // 예전 초안에도 AI 이미지 안내 한 줄을 붙여 복사
  if (!/AI로 (만든|생성)/.test(b) && /\[📸|Gemini 이미지 프롬프트/.test(md || "")) b = b.replace(/\n-{3,}\s*$/, "").trim() + "\n\n※ 본문 이미지 중 일부는 AI로 만든 이미지로, 실제 모습과 다를 수 있습니다.";
  return b;
}
/* 하단의 Gemini 이미지 프롬프트 3개를 뽑아 복사 카드로 */
function imagePrompts(md) {
  const t = md || "";
  const s = t.search(/■\s*(Gemini 이미지 프롬프트|이미지 생성 가이드)/);
  if (s < 0) return [];
  let sec = t.slice(s); const tg = sec.search(/\n(?:-{3,}\s*\n+\s*)?■\s*네이버 블로그/); if (tg > 0) sec = sec.slice(0, tg);
  let parts = sec.split(/(?=\[📸\s*이미지\s*#\d)/).slice(1);
  if (!parts.length) {  // 머리가 없으면 울타리만, 그것도 없으면 '**N.' 굵은 번호 머리로 (writer.prompt_blocks와 같은 규칙)
    const fs = [...sec.matchAll(/^\s*(?:~~~|```)[^\n]*\n([\s\S]*?)\n\s*(?:~~~|```)/gm)].map(m => m[1].trim()).filter(Boolean);
    if (fs.length) return fs.map((f, i) => ({ head: `이미지 #${i + 1}`, what: "", ko: "", prompt: f }));
    parts = sec.split(/(?=^\s*\*\*\s*\d+\s*[.)])/m).slice(1);
  }
  return parts.map(p => {
    const head = ((p.match(/\[📸\s*([^\]]+)\]/) || p.match(/^\s*\*\*\s*([^*\n]+)\*\*/) || [, ""])[1]).trim();
    const fence = p.match(/(?:~~~|```)[a-z]*\n([\s\S]*?)\n\s*(?:~~~|```)/i);
    const line = p.match(/Prompt:\s*([\s\S]*?)(?:\n\s*-\s|\n\s*\n|$)/);
    // 울타리·Prompt: 줄이 없으면 머리 아래 단락(writer.prompt_blocks와 같은 규칙 · 2026-11-30)
    const para = p.split("\n").slice(1).filter(x => x.trim() && !/^\s*(?:-\s|▶|\[📸|\*\*\s*\d)/.test(x)).join("\n");
    const what = (p.match(/-\s*담을 내용:\s*(.+)/) || p.match(/-\s*(?:대표할 내용|핵심 메시지):\s*(.+)/) || [, ""])[1].trim();
    const ko = (p.match(/-\s*(?:이미지 속 한글|카드 문구):\s*(.+)/) || [, ""])[1].trim();
    const glyph = (p.match(/-\s*그림 글자:\s*(.+)/) || [, ""])[1].trim();  // 띠·자료 줄을 선명하게 다시 쓸 때 씀(figTexts)
    const prompt = (fence ? fence[1] : line ? line[1] : para).trim();
    const cap = (p.match(/-\s*사진 설명:\s*(.+)/) || [, ""])[1].trim() || captionOf(prompt);  // 여행·맛집: 네이버 사진 설명 칸에 넣을 한 줄(그림 속에는 글자 없음 · 호규상 12/17)
    return { head, what, ko, glyph, cap, prompt };
  }).filter(x => x.prompt);
}
function visitBarHTML(d) {
  const v = d.visit, t = d.text || "", j = t.indexOf("■ 사진 확인");
  const sec = j >= 0 ? t.slice(j, (t.indexOf("■", j + 1) + 1 || t.length + 1) - 1) : "";
  const seen = [...sec.matchAll(/사진\s*(\d+)\s*[:：]\s*(.+)/g)].map(m => ({ n: +m[1], s: m[2].trim() }));
  const miss = seen.filter(x => /열어 보지 못|못 봄/.test(x.s)).length;
  const state = !seen.length ? "AI가 사진 확인 결과를 남기지 않았어요 — 사진을 직접 봤는지 알 수 없어요 (메모만 보고 썼을 수 있음)"
    : miss ? `AI가 ${seen.length}장 중 ${miss}장을 열어 보지 못했어요 — 그 사진은 메모만 보고 배치했어요` : `AI가 사진 ${seen.length}장을 모두 직접 보고 썼어요`;
  if (v.imported) return `<section class="visit-bar ok">
    <div class="vb-head"><b>가져온 이미지 ${v.photos.length}장</b><span>글 속 '사진 N' 자리 = 이미지 폴더의 N번 파일 · 네이버에서 사진 버튼으로 순서대로 넣으세요${v.photos.some(p => /^대표/.test(p.note || "")) ? " · 01번이 대표 이미지" : ""}</span><button class="btn sm dark" type="button" data-vopen="${esc(v.vid)}">이미지 폴더 열기</button></div>
  </section>`;
  const capOf = (p, i) => p.cap != null ? p.cap : (p.note || "").trim() || ((seen.find(x => x.n === i + 1) || {}).s || "").replace(/열어 보지 못함|못 봄/, "").trim();
  return `<section class="visit-bar ${!seen.length || miss ? "warn" : "ok"}">
    <div class="vb-head"><b>내 사진 ${v.photos.length}장</b><span>글 속 '사진 N' 자리 = 아래 N번 사진 · 사진마다 '복사' → 네이버 편집기의 그 자리에 붙여 넣기</span><button class="btn sm" type="button" data-vopen="${esc(v.vid)}">사진 폴더 열기</button></div>
    <details><summary>${esc(state)}</summary><ul>${seen.map(x => `<li>사진 ${x.n}: ${esc(x.s)}</li>`).join("") || "<li>확인 칸 없음</li>"}</ul></details>
    <div class="vb-mat-head"><b>테두리 넣은 사진</b><span>흰 테두리 네 면 같은 2%(폭 기준) · 자르기·꾸밈 없음 · 설명은 네이버 사진 설명 칸에</span><button class="btn sm" type="button" data-vmatall>모두 PNG 받기</button></div>
    <div class="vb-mats">${v.photos.map((p, i) => `<figure class="vb-mat" data-vmat="${i}">
      <div class="vb-mat-img"><img data-vmatimg="${i}" alt="사진 ${i + 1} 테두리 미리보기"><b class="v-no">${i + 1}</b></div>
      <input data-vcap="${i}" value="${esc(capOf(p, i))}" maxlength="60" placeholder="설명 한 줄 (비워도 됨)" aria-label="사진 ${i + 1} 설명 줄">
      <div class="vb-mat-btns"><button class="btn sm dark" type="button" data-vmatcopy="${i}">복사</button><button class="btn sm" type="button" data-vmatpng="${i}">PNG 받기</button></div>
    </figure>`).join("")}</div>
  </section>`;
}
/* 내 사진 흰 테두리(호규상 12/9 "사진은 테두리만 원칙대로 줘서 최소한의 가공만 해서 복사할 수 있도록"): 저장된 사진(방향·크기 맞춤·위치 정보 지움) 전체를 matPhoto로 — 자르기 없음 */
const VMAT = {};  // "vid/번호/설명" → canvas
async function visitMat(i) {
  const v = DRAFT && DRAFT.visit, p = v && v.photos[i]; if (!p) throw new Error("사진이 없어요");
  const cap = (($(`[data-vcap="${i}"]`) || {}).value || "").trim(), key = `${v.vid}/${i}/${cap}`;
  if (VMAT[key]) return VMAT[key];
  const img = new Image(); img.src = `/api/visit/${encodeURIComponent(v.vid)}/${encodeURIComponent(p.file)}`;
  await img.decode();
  return (VMAT[key] = (await matPhoto(img, cap)).canvas);
}
async function visitMatsPaint() {
  if (!DRAFT || !DRAFT.visit || DRAFT.visit.imported) return;
  for (const im of $$("[data-vmatimg]")) { const i = +im.dataset.vmatimg; try { im.src = (await visitMat(i)).toDataURL("image/jpeg", 0.85); } catch (e) { im.alt = "사진을 읽지 못했어요: " + e.message; } }
}
let VCAP_T = null;
document.addEventListener("input", e => {
  const x = e.target.closest("[data-vcap]"); if (!x || !DRAFT || !DRAFT.visit) return;
  DRAFT.visit.photos[+x.dataset.vcap].cap = x.value;
  clearTimeout(VCAP_T); VCAP_T = setTimeout(async () => {
    const i = +x.dataset.vcap, im = $(`[data-vmatimg="${i}"]`); try { if (im) im.src = (await visitMat(i)).toDataURL("image/jpeg", 0.85); } catch {}
    try { await api("/api/drafts/" + DRAFT.id, { action: "photo_caps", caps: DRAFT.visit.photos.map(p => p.cap != null ? p.cap : null) }); } catch {}
  }, 500);
});
const vPngName = i => `photo_${String(i + 1).padStart(2, "0")}.png`;  // 글 속 사진 번호와 같은 번호(영문 이름: 한글 이름은 일부 브라우저에서 "download"로 받아짐 — 시험에서 확인)
function savePng(cv, name) { return new Promise(ok => cv.toBlob(b => { const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); ok(); }, "image/png")); }
document.addEventListener("click", async e => {
  const c = e.target.closest("[data-vmatcopy]"), s = e.target.closest("[data-vmatpng]"), all = e.target.closest("[data-vmatall]");
  if (!c && !s && !all) return;
  try {
    if (c) { const cv = await visitMat(+c.dataset.vmatcopy), blob = await new Promise(ok => cv.toBlob(ok, "image/png")); await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]); toast(`사진 ${+c.dataset.vmatcopy + 1}을 테두리째 복사했어요 — 네이버 편집기에 붙여 넣으세요`); }
    if (s) { const i = +s.dataset.vmatpng; await savePng(await visitMat(i), vPngName(i)); }
    if (all) { const n = DRAFT.visit.photos.length; for (let i = 0; i < n; i++) { await savePng(await visitMat(i), vPngName(i)); await new Promise(r => setTimeout(r, 250)); } toast(`사진 ${n}장을 PNG로 받았어요 (photo_01.png …)`); }
  } catch (err) { toast("사진 처리 실패: " + err.message); }
});
document.addEventListener("click", async e => {  // 초안 화면 대표 그림 스타일 바꾸기: 그 초안 그림 지시문을 다시 씀
  const f = e.target.closest("[data-dvlead]"); if (!f || !DRAFT) return;
  const lead = f.dataset.dvlead; if (lead === (DRAFT.lead_style || "")) return;
  if (!confirm(`대표 그림을 '${LEAD_NAME[lead] || "자동"}'로 바꾸고 이 초안의 그림 지시문을 다시 쓸까요? (본문은 그대로, 되돌리기 가능)`)) return;
  try { const r = await api("/api/drafts/" + DRAFT.id, { action: "lead_style", lead }); WAIT_JOBS.add(r.job); DQ = r.status; renderDock(); watchDrafts(); toast("그림 지시문을 새 대표 그림으로 쓰는 중이에요"); } catch (err) { toast(err.message); }
});
document.addEventListener("click", async e => {  // 초안 화면 그림 포맷 바꾸기: 그 초안 그림 지시문만 그 포맷으로 다시 씀
  const f = e.target.closest("[data-dvimg]"); if (!f || !DRAFT) return;
  const fmt = f.dataset.dvimg, same = fmt === (DRAFT.img_format || ""), name = fmt ? IMG_NAME[fmt] : "자동";  // 같은 값을 다시 눌러도 '이 포맷으로 다시 맞추기'(호규상 12/1)
  if (!confirm(same ? `그림 지시문을 '${name}' 포맷 틀로 다시 맞출까요? (장면·그림 글자는 그대로, 본문 그대로, 되돌리기 가능)` : `그림 포맷을 '${name}'으로 바꾸고 이 초안의 그림 지시문만 다시 쓸까요? (본문은 그대로, 되돌리기 가능)`)) return;
  try { const r = await api("/api/drafts/" + DRAFT.id, { action: "img_format", fmt }); if (r.job) { WAIT_JOBS.add(r.job); DQ = r.status; renderDock(); watchDrafts(); toast("그림 지시문을 새 포맷으로 쓰는 중이에요"); } else { DRAFT = r; renderDrafts(); toast(r.reframed ? `그림 지시문을 ${r.reframed} 포맷으로 바꿨어요(되돌리기 가능)` : "그림 포맷을 바꿨어요"); } } catch (err) { toast(err.message); }
});
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-vopen]"); if (!b) return;
  try { const r = await api("/api/visit/open", { vid: b.dataset.vopen }); if (!r.opened) { copy(r.path); toast("이 PC에서는 폴더를 바로 열 수 없어 경로를 복사했어요: " + r.path); } }
  catch (err) { toast(err.message); }
});
const LEAD_NAME = { "": "자동", cover: "표지", map: "가로 일러스트 지도", course: "일러스트 코스" };
const LEAD_LATER = `<span class="seg-later" aria-disabled="true" title="대표 그림 꼴은 나중에 추가할 수 있는 자리">추후 추가</span>`;  // 대표 그림 줄 빈칸 = 나중에 꼴을 넣을 자리임을 적어 둠(호규상 12/1 "(추후) 라고 하던지 추후 추가라고 하던지 명시할 것")
function imgFmtSeg() {  // 그림 포맷 고르기(초안 화면): 자동이면 판정 결과를 함께 보여 줌
  const cur = DRAFT?.img_format || "", auto = guessImg(DRAFT?.keyword || "", DRAFT?.style || "");
  const lead = DRAFT?.lead_style || "";
  const travel = (cur || auto) === "travel", rec = travel && COURSE_RE.test(DRAFT?.text || "");  // 일러스트 코스: 여행·맛집만, 일차가 있으면 추천 표시(기본은 표지 · 허브 IMAGE_CONCEPT 8절)
  const opts = [["", `자동(${travel ? "가로 지도" : "표지"})`], ["cover", "표지"], ["map", "가로 지도"]].concat(travel || lead === "course" ? [["course", "일러스트 코스"]] : []);  // 자동 = 여행·맛집은 가로 지도(장소·동선), 그 밖은 표지(호규상 12/18)
  const leadSeg = `<div class="ip-fmt"><span>대표 그림</span><div class="seg" id="dvLead" role="radiogroup" aria-label="대표 그림">${opts.map(([k, l]) => `<button type="button" role="radio" aria-checked="${k === lead}" data-dvlead="${k}"${k === "course" && rec ? ' class="rec" title="일차가 있는 여행 글이라 추천"' : ""}>${l}</button>`).join("")}${LEAD_LATER.repeat(5 - opts.length)}</div></div>`;
  return leadSeg + `<div class="ip-fmt"><span>그림 포맷</span><div class="seg" id="dvImg" role="radiogroup" aria-label="그림 포맷">${[["", `자동(${IMG_NAME[auto]})`], ["info", "정보"], ["travel", "여행·맛집"], ["concept", "문화·컨셉"], ["pure", "그림만"]].map(([k, l]) => `<button type="button" role="radio" aria-checked="${k === cur}" data-dvimg="${k}">${l}</button>`).join("")}</div></div>`
    + `<div class="ip-fmt"><span>그림 AI</span><div class="seg" id="dvAi" role="radiogroup" aria-label="그림 AI">${[["gemini", "Gemini용", "아래 흰 띠까지 받아 플래너가 잘라 냄(워터마크 가림)"], ["gpt", "GPT용", "하단 여백 작업 이전 그대로 — 원래 비율, 흰 띠 없음"]].map(([k, l, t]) => `<button type="button" role="radio" aria-checked="${k === imgAi()}" data-dvai="${k}" title="${t}">${l}</button>`).join("")}${LEAD_LATER.repeat(3)}</div></div>`;
}
/* 그림 AI 고르기(호규상 12/2 "이미지 프롬프트가 GPT용/GEMINI용 두개의 버전으로 각각 생성되어서 내가 고를 수 있게"):
   Gemini용 = 지금 지시문(비율 한 칸 길게 + 아래 흰 띠 문장, '그림 넣기'로 잘라 냄) / GPT용 = 하단 여백 작업(12/2) 이전 그대로(원래 비율, 흰 띠 문장 없음) */
const IMG_AI = {};  // 초안마다(기본 Gemini용) — 고른 초안에서만, 다른 초안·새 초안·다시 켜면 Gemini용(허브 12/2)
function imgAi() { return DRAFT && IMG_AI[DRAFT.id] === "gpt" ? "gpt" : "gemini"; }
const GPT_RATIO = { "Tall 4:5 image (1080×1350)": "Square 1:1 image (1080×1080)", "Square 1:1 image (1080×1080)": "Wide 3:2 image (1620×1080)",
                    "Wide 3:2 image (1620×1080)": "Wide 2:1 image (2160×1080)", "Tall 2:3 image (1080×1620)": "Tall 4:5 image (1080×1350)", "Wide 4:3 image (1440×1080)": "Wide 16:9 image (1920×1080)" };
const WM_WHITE_FULL = "The bottom part of the image below all content is left completely empty plain white #FFFFFF across the full width — nothing drawn there.";
function gptPrompt(p) {  // Gemini용 지시문 → 하단 여백 작업 이전 꼴(원래 비율·흰 띠 문장 없음). 그 밖의 글자는 그대로(writer._unwhite와 같은 규칙)
  let t = String(p || ""); if (!t.includes(WM_WHITE_FULL)) return t;
  t = t.replace(/^(\s*(?:Square|Wide|Tall) \d+:\d+ image \([^)]*\))(?:: its lower (?:fifth|third|quarter|sixth) is completely empty plain white #FFFFFF across the full width with nothing drawn there, and all content sits above it|\. Layout rule: the bottom \d+% of the image height is pure white #FFFFFF across the full width with nothing drawn in it \(no background, shadow, line or object\), and everything else fits in the top \d+%(?:; anything described below as at the bottom \(a bottom strip, a conclusion bar or the source line\) sits at the bottom of that top part, directly above the white space(?:, drawn completely above it with a small gap and never cut off by it)?)?)(; no border, no white frame around the edges, no printed-photo frame\.|\.)/,
                (m, a, b) => a + (b.startsWith(";") ? ", no border, no white band, no printed-photo frame." : "."));
  t = t.replace("no border, no white frame around the edges, no printed-photo frame.", "no border, no white band, no printed-photo frame.")
       .replace(/\s*Its lower (?:fifth|third|quarter|sixth) is completely empty plain white #FFFFFF across the full width with nothing drawn there; all content sits above it\./, "")
       .replace(" " + WM_WHITE_FULL, "").replace(WM_WHITE_FULL, "").trimEnd();
  const m = t.match(/^\s*(?:Square|Wide|Tall) \d+:\d+ image \([^)]*\)/);
  return m && GPT_RATIO[m[0].trim()] ? t.replace(m[0].trim(), GPT_RATIO[m[0].trim()]) : t;
}
window.gptPrompt = gptPrompt;  // 시험에서 부름
document.addEventListener("click", e => {
  const b = e.target.closest("[data-dvai]"); if (!b || !DRAFT) return;
  IMG_AI[DRAFT.id] = b.dataset.dvai;
  renderDrafts(); toast(b.dataset.dvai === "gpt" ? "GPT용 지시문으로 바꿨어요(원래 비율, 아래 흰 띠 없음)" : "Gemini용 지시문으로 바꿨어요(아래 흰 띠 — 받은 그림을 카드에 붙여 넣으면 잘라 줘요)");
});
/* ===== 연예 글 사진(호규상 12/22 "초안을 쓰면 사진 파일도 찾아서 크롭해서 올려줘야 할 거 아냐")
   플래너(app.py ent_find_photos)가 위키미디어 공용에서 이용 허락 사진을 찾아 내려받음 → 여기서 가로 3:2(세로 사진은 4:5, 얼굴이 있는 위쪽을 남김)로 잘라
   보여 주고, '내려받기'(JPG 긴 변 1600px)·'출처 복사'. 원고의 출처 줄은 플래너가 이미 채움. 기사 사진·TV 캡처는 찾지 않음. */
const ENT_ST = {}, ENT_CROP = {};  // ENT_CROP: 원본 주소 → 잘라 낸 사진(다시 그려도 새로 자르지 않음)
function entCrop(img) {  // 가로 사진 → 3:2 가운데, 세로 사진 → 4:5 위쪽(가장자리 8% 아래부터)
  const W = img.naturalWidth, H = img.naturalHeight, land = W >= H, A = land ? 3 / 2 : 4 / 5;
  let sw = W, sh = Math.round(W / A); if (sh > H) { sh = H; sw = Math.round(H * A); }
  const sx = Math.round((W - sw) / 2), sy = land ? Math.round((H - sh) / 2) : Math.min(H - sh, Math.round(H * 0.08));
  const k = Math.min(1, 1600 / Math.max(sw, sh)), c = document.createElement("canvas"); c.width = Math.round(sw * k); c.height = Math.round(sh * k);
  const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height);
  return { canvas: c, ratio: land ? "3:2" : "4:5" };
}
window.entCrop = entCrop;  // 시험에서 부름
const ENT_PHOTO_REV = 2;  // app.py ENT_PHOTO_REV와 같게: 예전 규칙으로 찾은 사진은 보여 주지 않고 다시 찾음(12/22 롯데 엠블럼·소방서)
function entPhotosHTML(d) {
  const st = ENT_ST[d.id] || {}, stale = (d.ent_rev || 0) < ENT_PHOTO_REV && !st.photos, ps = stale ? [] : (st.photos || d.ent_photos || []);
  if (stale && !st.asked) { ENT_ST[d.id] = { ...st, asked: true, running: true }; setTimeout(() => entFind(d.id, true), 0); }
  if (!st.asked && !ps.length && !d.ent_state) { ENT_ST[d.id] = { ...st, asked: true }; setTimeout(() => entFind(d.id, false), 0); }
  if (st.running) setTimeout(() => entPoll(d.id), 1500);
  const cards = ps.map(p => p.file
    ? `<div class="ip-card ent-card" data-entn="${p.n}"><div class="ip-head"><b>🖼 사진 ${p.n}</b> <span class="muted">${esc(p.where || "")}${ENT_CROP[entSrc(d.id, p)] ? ` · ${ENT_CROP[entSrc(d.id, p)].label}` : ""}</span></div>
        ${(c => c ? `<img class="ent-img" alt="사진 ${p.n}" src="${c.url}" data-ratio="${c.ratio}" data-done="1">` : `<img class="ent-img" alt="사진 ${p.n}" data-entsrc="${esc(entSrc(d.id, p))}">`)(ENT_CROP[entSrc(d.id, p)])}
        <p class="ip-meas">${esc(p.credit)} · <a href="${esc(p.page)}" target="_blank" rel="noopener">원본·이용 조건</a></p>
        <div class="ip-btns"><button class="btn dark sm" type="button" data-entdl="${p.n}">사진 ${p.n} 내려받기</button><button class="btn sm" type="button" data-copy="${esc(p.credit)}">출처 복사</button></div></div>`
    : `<div class="ip-card ent-card"><div class="ip-head"><b>🖼 사진 ${p.n}</b></div><p class="ip-warn">${esc(p.error || "찾지 못함")} (검색어: ${esc(p.query || "")}) — 소속사·방송사 보도용 공식 사진이나 공공누리 사진을 직접 넣어 주세요. 기사 사진·TV 캡처는 쓰지 않아요.</p></div>`).join("");
  setTimeout(() => entDraw(d.id), 0);
  return `<section class="img-prompts ent-photos"><div class="ip-top"><b>사진 (AI 그림 없음 · 위키미디어 공용 이용 허락 사진)</b>
    <button class="btn sm" type="button" data-entfind="${esc(d.id)}">${st.running ? "사진 찾는 중…" : ps.length ? "사진 다시 찾기" : "사진 찾기"}</button></div>
    ${d.ent_state ? `<p class="ip-warn">${esc(d.ent_state)}</p>` : ""}${st.error ? `<p class="ip-warn">${esc(st.error)}</p>` : ""}${cards || (st.running ? `<p class="ip-wait">사진 목록의 검색어로 사진을 찾고 있어요…</p>` : "")}</section>`;
}
async function entFind(did, again) {
  try { const r = await api("/api/entphoto/" + encodeURIComponent(did), { again: !!again }); ENT_ST[did] = { ...(ENT_ST[did] || {}), asked: true, running: r.running, error: r.error }; renderDrafts(); }
  catch (e) { ENT_ST[did] = { ...(ENT_ST[did] || {}), asked: true, error: String(e.message || e) }; renderDrafts(); }
}
async function entPoll(did) {
  if (ENT_ST[did]?.polling) return; ENT_ST[did].polling = true;
  try { const r = await api("/api/entphoto/" + encodeURIComponent(did)); ENT_ST[did] = { ...ENT_ST[did], running: r.running, error: r.error, photos: r.running ? undefined : r.photos, polling: false };
    if (!r.running && r.dropped) {  // 관련 사진이 없어 초안을 지움 → 연예 소식에서 새 소식 고르기(호규상 12/22)
      toast(`관련 사진을 찾지 못해 「${r.dropped}」 초안을 지웠어요 · 연예 소식에서 새 소식을 골라 주세요`);
      DRAFTS = DRAFTS.filter(x => x.id !== did); if (DRAFT && DRAFT.id === did) DRAFT = null;
      showTab("news"); loadEntNews(); return;
    }
    if (!r.running && DRAFT && DRAFT.id === did) { try { const nd = await api("/api/drafts/" + encodeURIComponent(did)); if (nd && nd.text) { DRAFT.text = nd.text; DRAFT.ent_photos = r.photos; DRAFT.ent_rev = nd.ent_rev; DRAFT.ent_state = nd.ent_state; } } catch {} }
    renderDrafts(); } catch { ENT_ST[did].polling = false; }
}
const entSrc = (did, p) => `/api/entphoto/${encodeURIComponent(did)}/${p.file}?t=${encodeURIComponent(p.page || "")}`;
function entDraw(did) {
  document.querySelectorAll(".ent-card img[data-entsrc]").forEach(el => {
    if (el.dataset.done) return; el.dataset.done = "1"; const im = new Image();
    const key = el.dataset.entsrc;
    im.onload = () => { const r = entCrop(im); r.canvas.toBlob(bl => {
      ENT_CROP[key] = { url: URL.createObjectURL(bl), ratio: r.ratio, label: `${r.ratio} · ${r.canvas.width}×${r.canvas.height}` };
      document.querySelectorAll(".ent-card img[data-entsrc]").forEach(x => { if (x.dataset.entsrc === key) { x.src = ENT_CROP[key].url; x.dataset.ratio = r.ratio; x.closest(".ent-card").querySelector(".ip-head .muted").textContent += ` · ${ENT_CROP[key].label}`; } });
    }, "image/jpeg", 0.92); };
    im.src = key;
  });
}
document.addEventListener("click", e => {
  const f = e.target.closest("[data-entfind]"); if (f) { entFind(f.dataset.entfind, true); return; }
  const b = e.target.closest("[data-entdl]"); if (!b) return;
  const img = b.closest(".ent-card").querySelector("img.ent-img"); if (!img || !img.dataset.ratio) return toast("사진을 아직 불러오는 중이에요");
  const a = document.createElement("a"); a.href = img.src; a.download = `${(DRAFT?.keyword || "연예").replace(/[\\/:*?"<>|\s]+/g, "_")}_사진${b.dataset.entdl}.jpg`; document.body.appendChild(a); a.click(); a.remove();
});

function promptCardsHTML(md, state, wait) {
  // 옛 그림 규칙으로 쓴 지시문은 보이지 않게: 프로그램이 새 그림 틀로 알아서 다시 쓰는 중(허브 2026-11-30 · 호규상 "프레임 디자인만 교체하면 될 일")
  if (state === "pending") setTimeout(watchDrafts, 0);  // 끝날 때까지 상태 확인
  if (state === "pending") return `<section class="img-prompts">${imgFmtSeg()}<p class="ip-wait">그림 지시문을 새 그림 틀로 바꾸는 중이에요${wait ? ` · ${wait.ahead ? `앞에 ${wait.ahead}편` : "지금 쓰는 중"}${wait.minutes ? ` · 약 ${wait.minutes}분` : ""}` : ""}. 끝나면 여기에 바로 새 지시문이 보여요.</p></section>`;
  const failNote = state === "failed" ? `<p class="ip-wait">그림 지시문을 새 그림 틀로 바꾸지 못했어요. 아래 지시문은 그대로 쓸 수 있고, ‘전체 수정 → 이미지 프롬프트 전체 새로 쓰기’로 다시 쓸 수도 있어요.</p>` : "";  // 바꾸지 못해도 지시문 카드는 늘 보임(허브 12/2 호규상 "이미지 프롬프트가 안보여")
  const ps0 = imagePrompts(md);
  if (!ps0.length) return "";
  const gpt = imgAi() === "gpt", ps = gpt ? ps0.map(x => ({ ...x, prompt: gptPrompt(x.prompt) })) : ps0;
  const fmtSeg = imgFmtSeg();  // 워드프레스 글도 같은 그림 규칙·같은 고르기(호규상 12/7 "이미지 조건은 똑같잖아")
  const matOn = (DRAFT?.img_format || guessImg(DRAFT?.keyword || "", DRAFT?.style || "")) === "travel";  // 흰 테두리 다시 맞추기: 여행·맛집 포맷만(허브 05f3ee4)
  return `<section class="img-prompts"><div class="ip-head"><b>${gpt ? "GPT" : "Gemini"} 이미지 프롬프트</b><span>${gpt ? "프롬프트 복사 → ChatGPT에 붙여 넣으면 그림이 원래 비율로 만들어져요" : "① 프롬프트 복사 → Gemini에 붙여 넣기 ② 받은 그림을 그 카드에 붙여 넣기(Ctrl+V)·끌어다 놓기 → 플래너가 아래 흰 띠·워터마크를 잘라 줌 ③ PNG 받기"}</span>${gpt ? `<a class="btn sm" href="https://chatgpt.com/" target="_blank" rel="noopener">ChatGPT 열기 ↗</a>` : `<a class="btn sm" href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini 열기 ↗</a>`}</div>${failNote}${fmtSeg}

    <div class="ip-grid">${ps.map((x, i) => `<article class="ip-card"><div class="ip-no">#${i + 1}</div><h4>${esc(x.head)}</h4>${x.what ? `<p class="ip-what">${esc(x.what)}</p>` : ""}${x.ko ? `<p class="ip-ko">${esc(x.ko)}</p>` : ""}
      <pre class="ip-pre">${esc(x.prompt)}</pre>${matOn ? `<div class="ip-btns"><button class="btn dark sm" data-copy="${esc(x.prompt)}">프롬프트 복사</button><button class="btn sm" type="button" data-remat="${i}" data-cap="${esc(x.cap)}" title="Gemini가 만든 그림을 넣으면 사진만 잘라 흰 테두리(사진 폭 96%·네 면 같은 2%)를 정확히 다시 붙여요">그림 넣고 테두리 맞추기</button></div><div class="ip-remat" id="ipRemat${i}" hidden></div>` : wmTool(x, i) ? `<div class="ip-btns"><button class="btn dark sm" data-copy="${esc(x.prompt)}">프롬프트 복사</button>${wmTool(x, i)}</div><div class="ip-remat" id="ipRemat${i}" hidden></div>` : DRAFT?.style === "wp" ? `<div class="ip-btns"><button class="btn dark sm" data-copy="${esc(x.prompt)}">프롬프트 복사</button><button class="btn sm" type="button" data-wmfix="${i}" data-final="" title="받은 그림을 넣으면 이미지 목록의 파일명으로 WebP 저장">그림 넣고 WebP 저장</button></div><div class="ip-remat" id="ipRemat${i}" hidden></div>` : `<button class="btn dark sm" data-copy="${esc(x.prompt)}">프롬프트 복사</button>`}</article>`).join("")}</div></section>`;
}
const DDU_TEXT = "■ 떠나셈 안내\n떠나셈(ddunasem.com)은 전국 관광지·축제·전시·공연·맛집을 공공 자료로 모아 보여 주고, 장소마다 역사와 유래를 공식 자료 출처와 함께 싣는 여행 홈페이지입니다. 고른 장소로 여행 코스를 짜고 일정표를 인쇄할 수도 있습니다.\n- 떠나셈 홈: https://ddunasem.com\n- 명소 이야기: https://ddunasem.com/pick/\n- 여행 코스 추천: https://ddunasem.com/course/\n- 맛집 찾기: https://ddunasem.com/#outing=food";  // writer.DDU_BLOCK과 같은 글(check_wp_html이 대조) · 예전 워드프레스 초안에도 말미에 붙임
function dduPart(md) { const m = (md || "").match(/■\s*떠나셈 안내[^\n]*\n([\s\S]*?)(?=\n\s*(?:-{3,}|■)|$)/); return m ? ("■ 떠나셈 안내\n" + m[1].trim()) : ""; }  // 초안에 저장된 떠나셈 안내(국내 여행·맛집 · 허브 12/2)
function sitePart(md) { const m = (md || "").match(/■\s*함께 볼 곳[^\n]*\n([\s\S]*?)(?=\n\s*(?:-{3,}|■)|$)/); return m ? ("■ 함께 볼 곳\n" + m[1].trim()) : ""; }  // 홈페이지 관련 쪽 링크 1개(writer.add_site_link · 호규상 12/28)
function refsPart(md) { const m = (md || "").match(/■\s*참고한 공식 자료[^\n]*\n([\s\S]*?)(?=\n\s*(?:-{3,}|■)|$)/); return m ? ("■ 참고한 공식 자료\n" + m[1].trim()) : ""; }
function tagsPart(md) { const m = (md || "").match(/■\s*네이버 블로그[^\n]*\n+([^\n]+)/); return m ? m[1].trim() : ""; }
// 상식·지식·상시 주제로 쓴 아침 글은 '상시'라고 표시(호규상 2026-12-28 "상시는 상시라고 표시할 것") — 아침 글 번호 am-evergreen-…(app.py run_morning)
const LAYOUT_NAME = { total: "총정리형", steps: "따라 하기형", compare: "견주기형", case: "사례 계산형", story: "이야기형", explain: "물음 풀이형", list: "꼽아 보기형" };  // 글 짜임(writer.LAYOUTS와 같은 이름 · 호규상 12/28)
const isEgDraft = d => /^am-evergreen-/.test((d && d.item_id) || "");
function renderDrafts() {
  const counts = s => DRAFTS.filter(d => d.status === s).length;
  $("#draftFilter").innerHTML = ["전체", ...DRAFT_STATUSES].map(s => `<button role="radio" aria-checked="${s === DRAFT_FILTER}" data-df="${s}">${s} <small>${s === "전체" ? DRAFTS.length : counts(s)}</small></button>`).join("");
  const list = DRAFTS.filter(d => DRAFT_FILTER === "전체" || d.status === DRAFT_FILTER);
  if ($("#draftTidy")) $("#draftTidy").textContent = TIDY ? "정리 끝내기" : "정리하기";
  const tidyBar = TIDY ? `<div class="tidy-bar"><b>${TIDY_SEL.size}개 선택</b><button class="btn sm" type="button" id="tidyAll">${list.length && list.every(d => TIDY_SEL.has(d.id)) ? "선택 해제" : "모두 선택"}</button><button class="btn sm danger-btn" type="button" id="tidyDel" ${TIDY_SEL.size ? "" : "disabled"}>선택한 초안 삭제</button></div>` : "";
  $("#draftList").innerHTML = tidyBar + (list.length ? list.map(d => `<button class="dl-item ${TIDY ? "tidy" : ""} ${TIDY && TIDY_SEL.has(d.id) ? "sel" : ""} ${!TIDY && DRAFT && d.id === DRAFT.id ? "on" : ""}" data-did="${esc(d.id)}">${TIDY ? `<span class="dl-box" aria-hidden="true">${TIDY_SEL.has(d.id) ? "✓" : ""}</span>` : ""}
      <span class="dl-meta"><i class="dl-st s${DRAFT_STATUSES.indexOf(d.status)}">${esc(d.status)}</i>${isEgDraft(d) ? `<i class="dl-eg">상시</i>` : ""}${LAYOUT_NAME[d.layout] ? `<i class="dl-lay">${LAYOUT_NAME[d.layout]}</i>` : ""}${d.auto ? `<i class="dl-auto">자동</i>` : ""}${d.check ? `<i class="dl-chk ${d.check.ok ? "ok" : ""}">양식 ${d.check.passed}/${d.check.total}</i>` : ""}${esc(fmtTime(d.created_at))}</span>
      <b>${esc(d.title || d.keyword)}</b><span class="dl-kw">${esc(d.keyword)} · ${d.chars ? d.chars.toLocaleString() + "자" : ""}</span></button>`).join("")
    : `<div class="dl-empty">${DRAFTS.length ? "이 상태의 초안이 없어요." : "아직 초안이 없어요.<br>추천 글감의 기획안에서 <b>AI 초안 쓰기</b>를 누르면 프로그램이 작가 지침대로 써서 여기에 보관해요. 자동 분석 때 상위 글감은 미리 써 두기도 해요."}</div>`);
  if (!DRAFT) { $("#draftView").innerHTML = `<div class="dv-empty"><h2>초안을 고르세요</h2><p class="muted">왼쪽 목록에서 초안을 누르면 여기에서 보고 고칠 수 있어요.</p></div>`; return; }
  const d = DRAFT, chars = d.chars || 0, minLen = ({ visit: 1500, wp: 2500, deal: 2500, essay: 3000 })[d.style] || 4000, okLen = chars >= minLen;
  $("#draftView").innerHTML = `
    <header class="dv-head">
      <div class="dv-meta">${isEgDraft(d) ? `<i class="dl-eg">상시</i>` : ""}<span>${esc(d.keyword)}</span><span>${esc(fmtTime(d.created_at))}</span><span>${esc(AI_NAME[d.provider] || d.provider || "")} · ${esc(d.model || "")}</span>${d.style ? `<span>${STYLE_NAME[d.style] || ""} 지침</span>` : ""}${LAYOUT_NAME[d.layout] ? `<span class="dv-lay">글 짜임: ${LAYOUT_NAME[d.layout]}</span>` : ""}<span>${d.web === true ? "웹 검색으로 사실 확인" : d.web === false ? "웹 검색 없이 작성" : "참고 자료 칸에서 출처 확인"}</span>${d.seconds ? `<span>작성 ${Math.floor(d.seconds / 60)}분 ${d.seconds % 60}초${d.fixed && d.first_seconds ? ` (첫 작성 ${Math.floor(d.first_seconds / 60)}분 ${d.first_seconds % 60}초 + 고쳐 쓰기)` : ""}</span>` : ""}${d.polish ? `<span title="${esc([d.polish.ai, d.polish.note].filter(Boolean).join(" · "))}">윤문 ${d.polish.found ? `${d.polish.fixed}/${d.polish.found}문장${d.polish.rounds > 1 ? ` (${d.polish.rounds}번)` : ""}` : "고칠 곳 없음"}</span>` : ""}</div>
      <h2>${esc(d.title || d.keyword)}</h2>
      <div class="dv-stats"><b class="${okLen ? "ok" : "warn"}">본문 ${chars.toLocaleString()}자</b><span>${okLen ? `분량 기준(${minLen.toLocaleString()}자↑) 충족` : `분량 기준 ${minLen.toLocaleString()}자에 못 미쳐요`} · 확인 일자~자주 묻는 질문, 공백 포함 대략값</span>${d.auto ? `<i class="dv-auto">자동으로 미리 씀</i>` : ""}</div>
      ${d.check ? `<details class="dv-check ${d.check.ok ? "ok" : "warn"}"><summary><b>Gems 양식 검사 ${d.check.passed}/${d.check.total}</b><span>${d.check.ok ? "작가 지침의 출력 양식을 모두 지켰어요" : d.intent ? "내 생각에 맞춰 형식을 바꾼 글이라 기본 틀과 다른 항목은 ✕로 보일 수 있어요 (자동으로 되돌리지 않음)" : "아래 ✕ 항목은 편집에서 손보거나 다시 쓰기를 눌러 주세요"}${d.fixed ? " · 첫 결과에서 빠진 곳을 자동으로 고쳐 썼어요" : ""}</span></summary>
        <ul>${d.check.items.map(x => `<li class="${x.ok ? "ok" : "no"}">${x.ok ? "✓" : "✕"} ${esc(x.name)}${x.note ? ` <small>${esc(x.note)}</small>` : ""}</li>`).join("")}</ul></details>` : ""}
      <div class="dv-actions">
        <div class="dv-group">
          <div class="seg" role="radiogroup" aria-label="보기"><button role="radio" aria-checked="${DRAFT_MODE === "preview"}" data-dm="preview">미리보기</button><button role="radio" aria-checked="${DRAFT_MODE === "edit"}" data-dm="edit">편집</button></div>
          <select id="dvStatus" aria-label="상태">${DRAFT_STATUSES.map(s => `<option ${s === d.status ? "selected" : ""}>${s}</option>`).join("")}</select>
        </div>
        <div class="dv-group">
          ${d.style === "wp" ? `<button class="btn copy-main" id="dvCopyBody" title="소제목·표·목록·출처 링크·이미지 자리까지 → 워드프레스 블록 편집기 본문에 그대로 붙여 넣기">📋 워드프레스에 붙일 본문 복사</button><button class="btn" type="button" data-tonaver="${esc(d.id)}" title="이 워드프레스 초안의 글감·사실로 네이버 블로그 지침에 맞춘 새 초안을 따로 씀(이 초안은 그대로 둠)">네이버용으로 바꾸기</button>` : `<button class="btn copy-main" id="dvCopyBody" title="글자 크기·굵게·표까지 서식째 복사 → 네이버 글쓰기 화면에 그대로 붙여 넣기">📋 블로그에 붙일 본문 복사</button>`}
          <a class="btn" href="/api/drafts/${encodeURIComponent(d.id)}/docx" download="${esc((d.created_at || "").slice(0, 10) + "_" + (d.keyword || "초안").replace(/[\\/:*?"<>|]+/g, " ").slice(0, 40) + ".docx")}">docx 저장</a>
        </div>
        <div class="dv-group dv-right">
          <button class="btn dark" id="dvRevise" title="고칠 곳을 적으면 그 부분만 고쳐요">부분 수정</button>
          <details class="dv-more">
            <summary class="btn" title="글 전체를 한 번에 고치기 · 복사·되돌리기·삭제">전체 수정${d.versions ? ` <small>되돌리기 ${d.versions}</small>` : ""} ▾</summary>
            <div class="dv-menu">
              <small class="menu-head">글 전체를 한 번에 고치기</small>
              <button id="dvTone" title="구성·내용·숫자는 그대로 두고 글 전체의 말투만 지금 지침에 맞게">말투 전체를 새 지침대로</button>
              ${d.visit ? "" : `<button id="dvImgRedo" title="본문은 그대로 두고 이미지 프롬프트 전체를 지금 이미지 규칙으로">이미지 프롬프트 전체 새로 쓰기</button>`}
              <button id="dvRestyle" title="내용은 살리고 다른 글 종류의 형식으로">글 종류 바꾸기</button>
              <button id="dvRedo" title="같은 글감으로 처음부터 새로 써요 (글 기획 창이 열려요)">처음부터 다시 쓰기</button>
              <small class="menu-head">기타 (복사·되돌리기·삭제)</small>
              <button id="dvCopyBody2" class="menu-copy">📋 블로그에 붙일 본문 복사</button>
              <button id="dvCopyPlain">본문 글자만 복사 (서식 없이)</button>
              <button id="dvCopyAll">전체 복사 (기획·프롬프트 포함)</button>
              ${d.versions ? `<button id="dvUndo">되돌리기 (이전 버전 ${d.versions}개)</button>` : ""}
              <button id="dvDelete" class="danger">삭제</button>
            </div>
          </details>
        </div>
      </div>
    </header>
    <div class="dv-revise" id="dvReviseBox" hidden>
      <b>부분 수정 — 어디를 어떻게 고칠까요?</b> <small class="muted">적어 주신 부분만 고치고 나머지는 그대로 둬요 · 글 전체를 한 번에 고치려면 옆의 '전체 수정'  · 이전 내용은 되돌리기로 복구</small>
      <textarea id="dvReviseText" rows="3" placeholder="예) 소제목 2를 더 짧게, 마무리 문단을 담백하게, 대표 이미지 프롬프트를 겨울 분위기로 다시"></textarea>
      <div class="row-end"><button class="btn" type="button" id="dvReviseCancel">닫기</button><button class="btn dark" type="button" id="dvReviseGo">고치기 시작 ✍</button></div>
    </div>
    ${d.fact_check ? `<details class="dv-sources dv-facts"><summary>사실 대조: 빠진 것 ${d.fact_check.missing.length} · 생긴 것 ${d.fact_check.new.length}</summary><ul>${d.fact_check.missing.map(x => `<li>빠짐: ${esc(x)}</li>`).join("")}${d.fact_check.new.map(x => `<li>생김: ${esc(x)}</li>`).join("")}</ul></details>` : ""}
    ${d.visit ? visitBarHTML(d) : (d.style === "wp" ? wpAutoBoxHTML(d) + wpCardHTML(d.text) : "") + (d.style === "ent" ? entPhotosHTML(d) : promptCardsHTML(d.text, d.img_state, d.img_wait))}
    ${d.sources?.length ? `<details class="dv-sources"><summary>AI가 확인한 웹 자료 ${d.sources.length}개</summary><ul>${d.sources.map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a></li>`).join("")}</ul></details>` : ""}
    ${DRAFT_MODE === "edit"
      ? `<textarea id="dvText" class="dv-text" spellcheck="false">${esc(d.text)}</textarea><div class="row-end"><span class="muted" id="dvSaved"></span><button class="btn dark" id="dvSave">고친 내용 저장</button></div>`
      : `<div class="dv-body">${draftMd(d.text)}</div>`}`;
  $("#dvStatus").onchange = async e => { DRAFT = await api("/api/drafts/" + d.id, { action: "status", status: e.target.value }); DRAFTS = await api("/api/drafts"); renderDrafts(); toast(`‘${e.target.value}’로 바꿨어요`); };
  if (d.visit && !d.visit.imported) visitMatsPaint();  // 내 사진 흰 테두리 미리보기
  const cp0 = d.style === "wp" ? copyWp : copySmart;  // 워드프레스 글은 블록 편집기용 HTML로
  // 네이버 붙여넣기 전 확인(허브 COMMON_RULES 21번, 호규상 2027-01-02 "좀 글을 게재할 때 카테고리와 모든 상황을 생각해보고 글을 올려."): 걸리면 이유를 보이고 묻기
  const cp = async t => {
    if (d.style !== "wp") {
      let r = {}; try { r = await api("/api/precheck", { draft_id: d.id }); } catch (e) { r = { issues: [], error: e.message }; }
      if (r.issues?.length && !confirm("올리기 전 확인에서 걸린 것:\n\n- " + r.issues.join("\n- ") + "\n\n네이버 편집기에서 분류(카테고리)도 맞는 곳인지 봐 주세요.\n그래도 복사할까요?")) return;
      if (r.error) toast(r.error);
    }
    return cp0(t);
  };
  $("#dvCopyBody").onclick = () => cp(d.text);
  if ($("#dvCopyBody2")) $("#dvCopyBody2").onclick = () => { $(".dv-more").open = false; cp(d.text); };
  $("#dvCopyAll").onclick = () => copy(d.text);
  $("#dvCopyPlain").onclick = () => copy(bodyPart(d.text).replace(/\*\*(.+?)\*\*/g, "$1").replace(/^>\s?/gm, "") + (refsPart(d.text) ? "\n\n" + refsPart(d.text) : "") + (sitePart(d.text) ? "\n\n" + sitePart(d.text) : "") + (dduPart(d.text) ? "\n\n" + dduPart(d.text) : "") + "\n\n" + tagsPart(d.text));
  $("#dvDelete").onclick = async () => { if (!confirm("이 초안을 삭제할까요?")) return; DRAFTS = await api("/api/drafts/" + d.id, { action: "delete" }); DRAFT = null; await loadDrafts(); toast("삭제했어요"); };
  $("#dvRevise").onclick = () => { $("#dvReviseBox").hidden = false; $("#dvReviseText").focus(); };
  $("#dvReviseCancel").onclick = () => { $("#dvReviseBox").hidden = true; };
  const base = () => ({ id: "rv-" + Date.now(), keyword: d.keyword, topic: d.topic || "", style: d.style || "info", ...(d.event ? { event: true } : {}), brief: {}, metrics: {}, src: {}, target_id: d.id });
  const imgRedo = async () => {
    if (!confirm("전체 수정: 본문은 그대로 두고 이미지 프롬프트 전체를 새로 쓸까요? (이 초안을 덮어쓰고, 되돌리기 가능)")) return;
    // 자동 작성 모드: 그림 지시문 칸만 지금 그림 틀로 다시 씀(초안 전체를 다시 쓰지 않음 · 붙여넣기 창 안 뜸, 허브 2026-11-30)
    if ((STATE.ai || {}).provider !== "manual") return writeDraft({ imgframe: true, target_id: d.id, keyword: d.title || d.keyword });
    await writeDraft({ ...base(),
      revise_instruction: "본문·참고한 공식 자료·태그는 한 글자도 바꾸지 말고 그대로 두세요. '■ Gemini 이미지 프롬프트' 부분만 작가 지침의 '그림 틀'(이 글 종류의 꼴: 일상 정보·할인 A, 문화·읽을거리 G, 여행 T2 · 특별 이벤트 상품이면 '특별 이벤트 상품 그림')과 장수 규칙에 따라 전면 다시 쓰세요: 대표 1장 + 보여 줄 내용이 있는 소제목마다 1장(3~6장), 이미지마다 '전하는 핵심'(본문 문장)을 먼저 정하고, 본문의 고유 대상이 주인공이며, 그림 글자는 꼴이 정한 것만 씁니다. 내용과 상관없는 분위기 이미지는 빼세요. 본문 속 [📸 이미지 #N …] 자리 표시도 새 프롬프트와 번호·개수를 맞추세요." });
  };
  $("#dvReviseGo").onclick = async () => {
    const ins = $("#dvReviseText").value.trim();
    if (!ins) { toast("고칠 내용을 적어 주세요"); return; }
    $("#dvReviseBox").hidden = true;
    await writeDraft({ ...base(), revise_instruction: ins });
  };
  const toneFix = async () => {
    const ins = "구성·소제목·내용·숫자·날짜·출처·이미지 프롬프트는 그대로 두고, 문장의 말투만 작가 지침의 '읽는 사람'·'사람이 쓴 문장' 규칙에 맞게 고쳐 주세요: '도움이 됩니다' 같은 자기 평가와 장담하는 말, '~하세요' 명령형(→ '~해 보시길 권합니다'), 줄임말·신조어, 번역투, 하십시오체 질문.";
    if (!confirm("전체 수정: 구성·내용은 그대로 두고 글 전체의 말투를 지금 지침대로 고칠까요? (이 초안을 덮어쓰고, 되돌리기 가능)")) return;
    await writeDraft({ ...base(), revise_instruction: ins });
  };
  if ($("#dvUndo")) $("#dvUndo").onclick = async () => {
    if (!confirm("덮어쓰기 전 내용으로 되돌릴까요?")) return;
    try { DRAFT = await api("/api/drafts/" + d.id, { action: "undo" }); DRAFTS = await api("/api/drafts"); renderDrafts(); toast("이전 버전으로 되돌렸어요"); } catch (err) { toast(err.message); }
  };
  const restyle = async () => {
    const to = d.style === "info" || !d.style ? "essay" : "info";
    openFix(d.text || "", { style: to, title: d.title || d.keyword, target: d.id,
      note: "다른 형식으로 바꿔 쓰는 초안입니다. 내용과 사실은 살리고, 위에서 고른 글 종류의 지침(구성·편집 형식·이미지 규칙)대로 다시 써 주세요." });
    toast("글 종류를 고르고 '고치기 시작'을 누르세요 · 이 초안을 덮어써요");
  };
  const redo = async () => {
    const it = findItem(d.item_id) || { keyword: d.keyword, topic: d.topic, brief: {}, metrics: {}, src: {} };
    openPlan({ ...it, target_id: d.id }, { from: "초안 다시 쓰기 · 이 초안을 덮어써요" });
  };
  const menuAct = f => () => { $(".dv-more").open = false; f(); };
  $("#dvTone").onclick = menuAct(toneFix);
  if ($("#dvImgRedo")) $("#dvImgRedo").onclick = menuAct(imgRedo);
  $("#dvRestyle").onclick = menuAct(restyle);
  $("#dvRedo").onclick = menuAct(redo);
  if (DRAFT_MODE === "edit") {
    const ta = $("#dvText");
    $("#dvSave").onclick = async () => { DRAFT = await api("/api/drafts/" + d.id, { action: "save", text: ta.value }); DRAFTS = await api("/api/drafts"); $("#dvSaved").textContent = "저장했어요 " + new Date().toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" }); renderDrafts(); };
  }
}
document.addEventListener("click", async e => {
  const it = e.target.closest("[data-did]");
  if (it && TIDY) { const id = it.dataset.did; TIDY_SEL.has(id) ? TIDY_SEL.delete(id) : TIDY_SEL.add(id); renderDrafts(); return; }
  if (it) { DRAFT = await api("/api/drafts/" + it.dataset.did); renderDrafts(); $("#draftView").scrollTop = 0; return; }
  if (e.target.closest("#draftTidy")) { TIDY = !TIDY; TIDY_SEL.clear(); renderDrafts(); return; }
  if (e.target.closest("#tidyAll")) {
    const list = DRAFTS.filter(d => DRAFT_FILTER === "전체" || d.status === DRAFT_FILTER);
    if (list.every(d => TIDY_SEL.has(d.id))) TIDY_SEL.clear(); else list.forEach(d => TIDY_SEL.add(d.id));
    renderDrafts(); return;
  }
  if (e.target.closest("#tidyDel")) {
    const ids = [...TIDY_SEL]; if (!ids.length || !confirm(`초안 ${ids.length}개를 삭제할까요? 되돌릴 수 없어요.`)) return;
    for (const id of ids) { try { await api("/api/drafts/" + id, { action: "delete" }); } catch {} }
    if (DRAFT && TIDY_SEL.has(DRAFT.id)) DRAFT = null;
    TIDY_SEL.clear(); TIDY = false; await loadDrafts(); toast(`초안 ${ids.length}개를 삭제했어요`); return;
  }
  const df = e.target.closest("[data-df]");
  if (df) { DRAFT_FILTER = df.dataset.df; renderDrafts(); return; }
  const dm = e.target.closest("[data-dm]");
  if (dm) { DRAFT_MODE = dm.dataset.dm; renderDrafts(); }
});


/* ---------- 자동 업데이트: 새 분석이 끝나면 화면도 스스로 바꿈 ---------- */
setInterval(async () => {
  try {
    if (document.hidden) return;
    const st = await api("/api/status");
    pollDrafts().then(() => { if (DQ && (DQ.current || (DQ.queue || []).length)) watchDrafts(); });
    if (st.running) { if (typeof POLL !== "undefined" && !POLL) watch(); return; }
    const list = await api("/api/history");
    if (list.length && RESULT && list[0].id !== RESULT.id && new Date(list[0].generated_at) > new Date(RESULT.generated_at)) {
      await loadHistory(list[0].id);
      toast(`새 분석이 도착했어요 · ${fmtTime(list[0].generated_at)}`);
    }
  } catch {}
}, 120000);


/* ---------- 붙여넣기 방식 ---------- */
let MANUAL = null;
async function openManual(it) {
  MANUAL = { item: it, prompt: null };
  $("#manualKw").textContent = `글감: ${it.keyword}`;
  $("#mResult").value = ""; $("#mInfo").textContent = "요청문 만드는 중…";
  hideDrawer(); openDialog($("#manualDialog"));
  try {
    MANUAL.prompt = await api("/api/draft/prompt", { item: it });
    $("#mInfo").textContent = `요청문 준비됨 · 지침 포함 ${MANUAL.prompt.full.length.toLocaleString()}자`;
  } catch (e) { $("#mInfo").textContent = "요청문을 만들지 못했어요: " + e.message; }
}
$("#mCopyShort").onclick = () => { if (MANUAL?.prompt) { copy(MANUAL.prompt.short); toast("짧은 요청문을 복사했어요 · 작가 지침이 들어 있는 프로젝트/Gem에 붙여 넣으세요"); } };
$("#mCopyFull").onclick = () => { if (MANUAL?.prompt) { copy(MANUAL.prompt.full); toast("지침 포함 요청문을 복사했어요 · 새 대화에 붙여 넣으세요"); } };
$("#mSave").onclick = async () => {
  const text = $("#mResult").value.trim();
  if (!MANUAL || text.length < 200) { toast("AI가 쓴 초안 전체를 붙여 넣어 주세요"); return; }
  try {
    const rec = await api("/api/draft/import", { item: MANUAL.item, text, where: $("#mWhere").value });
    $("#manualDialog").close();
    showTab("drafts"); await loadDrafts(rec.id);
    toast("초안으로 보관했어요");
  } catch (e) { toast(e.message); }
};


/* ---------- 스스로 일하기 · 공부하기 ---------- */
$("#autoStartup").onchange = async e => {
  try { const r = await api("/api/autostart", { on: e.target.checked }); STATE = r.state; toast(r.message); }
  catch (err) { toast(err.message); e.target.checked = !e.target.checked; }
  renderAuto();
};
$("#autoHours").onchange = async e => { STATE = await api("/api/prefs", { auto_refresh_hours: Number(e.target.value) }); toast(e.target.value === "0" ? "자동 분석을 껐어요" : `${e.target.value}시간마다 스스로 분석해요`); renderAuto(); };
$("#blogId").onchange = async e => { STATE = await api("/api/prefs", { blog_id: e.target.value.trim() }); renderAuto(); };
$("#blogLoad").onclick = async () => {
  STATE = await api("/api/prefs", { blog_id: $("#blogId").value.trim() });
  const b = $("#blogLoad"); b.disabled = true; b.textContent = "읽는 중…";
  try {
    const r = await api("/api/myblog", {});
    $("#blogInfo").textContent = r.error || `최근 글 ${r.posts.length}개를 읽었어요${r.posts[0] ? ` · 최신: ${r.posts[0].title}` : ""}`;
    STATE = await api("/api/state");
  } catch (err) { $("#blogInfo").textContent = err.message; }
  finally { b.disabled = false; b.textContent = "내 글 불러오기"; }
};
document.addEventListener("click", async e => {
  const u = e.target.closest("[data-undislike]");
  if (u) { STATE = await api("/api/prefs", { undislike: u.dataset.undislike }); renderAuto(); toast("다시 추천에 넣을게요"); }
});


/* ---------- 자동 업데이트: 새 버전이 있으면 위쪽에 버튼 ---------- */
async function checkUpdate(manual, onLoad) {
  let u;
  try { u = await api("/api/update/check"); } catch (e) { if (manual) toast("새 버전을 확인하지 못했어요"); return; }
  let el = $("#updateBar");
  const av = $("#appVer");
  if (!u.available) { if (el) el.remove(); if (av) { av.classList.remove("has-upd"); av.textContent = "v" + String(u.current || "").slice(5); } if (manual) toast(u.error || `최신 버전이에요 (v${u.current})`); return; }
  if (av) { av.classList.add("has-upd"); av.textContent = "⬆ 새 버전"; }
  if (!el) { el = document.createElement("div"); el.id = "updateBar"; el.className = "update-bar"; document.body.prepend(el); }
  el.innerHTML = `<b>새 버전 v${esc(u.latest)}이 있어요</b>${u.notes ? `<span>${esc(u.notes)}</span>` : ""}<button class="btn dark sm" id="updateGo">지금 업데이트</button><button class="wd-x" id="updateLater" aria-label="나중에">✕</button>`;
  if (u.auto && u.busy) el.querySelector("b").textContent = `새 버전 v${u.latest} · 쓰던 글이 끝나면 저절로 업데이트돼요`;
  $("#updateLater").onclick = () => el.remove();
  $("#updateGo").onclick = async () => {
    if (DQ && (DQ.current || (DQ.queue || []).length) && !confirm("초안을 쓰는 중이에요. 업데이트하면 쓰던 초안은 취소돼요. 계속할까요?")) return;
    const b = $("#updateGo"); b.disabled = true; b.textContent = "받는 중…";
    try {
      await api("/api/update/apply", {});
      el.innerHTML = `<b>새 버전으로 다시 시작하는 중…</b><span>잠시 뒤 화면이 저절로 새로고침돼요. 키·초안·지침·설정은 그대로예요.</span>`;
      const old = (STATE && STATE.version) || "";
      for (let i = 0; i < 25; i++) {  // 최대 약 50초
        await new Promise(r => setTimeout(r, 2000));
        try { const v = await (await fetch("/api/version", { cache: "no-store" })).json(); if (v.version && v.version !== old) { location.reload(); return; } } catch {}
      }
      el.innerHTML = `<b>새 버전 파일은 받았어요.</b><span>다시 시작만 안 된 상태예요. 검은 창을 모두 닫고 START_windows.bat을 실행하면 새 버전으로 열려요.</span>`;
    } catch (err) { toast(err.message); b.disabled = false; b.textContent = "지금 업데이트"; }
  };
  // 화면을 새로 열면(F5) 누르지 않아도 바로 업데이트(호규상 12/30). 같은 판은 한 번만 저절로 — 다시 시작이 안 되는 PC에서 되풀이하지 않게
  let tried = ""; try { tried = sessionStorage.getItem("updTried"); } catch {}
  if (onLoad && u.auto && !u.busy && tried !== u.latest) { try { sessionStorage.setItem("updTried", u.latest); } catch {} $("#updateGo").click(); }
}
setTimeout(() => checkUpdate(false, true), 800);
if ($("#updateCheck")) $("#updateCheck").onclick = () => checkUpdate(true);
if ($("#appVer")) $("#appVer").onclick = () => checkUpdate(true);
setInterval(() => checkUpdate(false), 6 * 3600 * 1000);


/* ---------- 검색한 키워드 → 글 콘셉트 · 내 기록 · AI 아이디어 ---------- */
const IDEAS_STATE = {};
function recordsHTML(r) {
  if (!r || (!r.posts?.length && !r.drafts?.length && !r.my_keywords?.length)) return "";
  return `<div class="block rec-box"><div class="block-head"><h2>내 기록</h2><span class="muted">이 키워드와 관련해 이미 한 것 · 겹치지 않게 다음 글을 고르세요</span></div>
    ${r.posts?.length ? `<p><b>내 블로그 글</b> ${r.posts.map(p => `<a href="${esc(p.link)}" target="_blank" rel="noopener" class="wchip">${esc(p.title)}</a>`).join("")}</p>` : ""}
    ${r.drafts?.length ? `<p><b>지난 초안</b> ${r.drafts.map(d => `<button class="wchip" data-opendraft="${esc(d.id)}">${esc(d.title)} <small>${esc(d.date)}</small></button>`).join("")}</p>` : ""}
    ${r.my_keywords?.length ? `<p><b>유입·인기 검색어</b> ${r.my_keywords.map(k => `<span class="wchip">${esc(k)}</span>`).join("")}</p>` : ""}</div>`;
}
function conceptsHTML(gs) {
  if (!gs.length) return "";
  return `<div class="block"><div class="block-head"><h2>글 콘셉트</h2><span class="muted">함께 찾는 검색어를 독자 상황별로 묶었어요 · 묶음 하나가 글 한 편</span></div>
    <div class="cc-grid">${gs.map((g, i) => `<article class="cc-card"><header><b>${esc(g.name)}</b><small>${g.guess ? "기본 콘셉트 · 연관 검색어 확인 전" : `검색어 ${g.count}개${g.volume ? ` · 월 ${g.volume.toLocaleString()}회` : ""}`}</small></header>
      <p class="cc-title">${esc(g.title)}</p><p class="cc-reader">${esc(g.reader)}</p>
      <div class="cc-kws">${g.keywords.map(k => `<button class="wchip" data-open="${esc(k.id)}">${esc(k.keyword)}${k.volume ? ` <small>${k.volume.toLocaleString()}</small>` : ""}</button>`).join("")}</div>
      <button class="btn dark sm" data-concept="${i}">이 콘셉트로 초안 쓰기 ✍</button></article>`).join("")}</div></div>`;
}
function ideasHTML(st) {
  const head = `<div class="block-head"><h2>AI 글 아이디어</h2><span class="muted">검색 수치·내 블로그 글·지난 초안·유입 검색어·최근 뉴스를 검토해서 제안 · 30초~2분</span></div>`;
  if (!st) return head + `<button class="btn primary" id="ideasGo">기록 검토해서 아이디어 받기</button>`;
  if (st.running) return head + `<div class="card loading"><div class="spinner"></div><div><b>기록을 검토하고 아이디어를 만드는 중</b><div class="muted" style="font-size:13px">${st.seconds || 0}초 · 다른 화면을 봐도 계속 만들어요</div></div></div>`;
  if (st.error) return head + `<p class="muted">${esc(st.error)}</p><button class="btn" id="ideasGo">다시 시도</button>`;
  return head + `<div class="idea-list">${st.ideas.map((x, i) => `<article class="idea-card"><div class="idea-no">${x.series || i + 1}</div><div class="idea-body">
      <h3>${esc(x.title)}</h3><p>${esc(x.concept)}</p>
      <p class="muted"><b>독자</b> ${esc(x.reader)}${x.keyword ? ` · <b>검색어</b> ${esc(x.keyword)}` : ""}</p>
      ${x.must_include?.length ? `<ul>${x.must_include.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      <p class="idea-ev">근거: ${esc(x.evidence)}${x.link_to ? ` · 이어지는 내 글: ${esc(x.link_to)}` : ""}</p>
      <button class="btn dark sm" data-idea="${i}">이 아이디어로 초안 쓰기 ✍</button></div></article>`).join("")}</div>
    <button class="btn" id="ideasGo">다른 아이디어 받기</button>`;
}
function itemFor(kw) {
  const its = ANALYZE?.items || [];
  return its.find(c => norm2(c.keyword) === norm2(kw)) || its[0];
}
function norm2(s) { return (s || "").replace(/\s+/g, "").toLowerCase(); }
function withPlan(base, plan) {
  const it = JSON.parse(JSON.stringify(base));
  it.concept_plan = plan;
  it.brief = it.brief || {}; it.brief.titles = [plan.title, ...((it.brief.titles) || [])].filter(Boolean).slice(0, 3);
  return it;
}
async function pollIdeas(kw) {
  for (let i = 0; i < 100; i++) {
    let st;
    try { st = await api("/api/ideas?keyword=" + encodeURIComponent(kw)); } catch { break; }
    IDEAS_STATE[kw] = st;
    if (ANALYZE && ANALYZE.keyword === kw && $("#ideasBlock")) $("#ideasBlock").innerHTML = ideasHTML(st);
    if (!st.running) { if (st.ideas?.length) toast(`‘${kw}’ 글 아이디어 ${st.ideas.length}개를 만들었어요`); return; }
    await new Promise(r => setTimeout(r, 3000));
  }
}
document.addEventListener("click", async e => {
  if (e.target.closest("#ideasGo")) {
    const kw = ANALYZE.keyword;
    const items = ANALYZE.items.slice(0, 30).map(c => ({ keyword: c.keyword, score: c.score, metrics: { volume: c.metrics?.volume ?? null, blog_total: c.metrics?.blog_total ?? null }, id: c.id }));
    try { await api("/api/ideas", { keyword: kw, items }); IDEAS_STATE[kw] = { running: true, seconds: 0 }; $("#ideasBlock").innerHTML = ideasHTML(IDEAS_STATE[kw]); pollIdeas(kw); }
    catch (err) { toast(err.message); }
    return;
  }
  const c = e.target.closest("[data-concept]");
  if (c) {
    const g = ANALYZE.concepts[+c.dataset.concept];
    const base = (ANALYZE.items || []).find(x => x.id === g.lead_id) || ANALYZE.items[0];
    return openPlan(withPlan(base, { title: g.title, concept: g.angle, reader: g.reader, keywords: g.keywords.map(k => k.keyword) }),
                    { from: "글 콘셉트", note: `${g.title}\n${g.angle}` });
  }
  const d = e.target.closest("[data-idea]");
  if (d) {
    const x = IDEAS_STATE[ANALYZE.keyword].ideas[+d.dataset.idea];
    const base = itemFor(x.keyword);
    const it = withPlan(base, x);
    if (norm2(base.keyword) !== norm2(x.keyword)) it.keyword = x.keyword;
    return openPlan(it, { from: "AI 글 아이디어", note: [x.title, x.concept, x.must_include?.length ? "꼭 다룰 내용: " + x.must_include.join(", ") : ""].filter(Boolean).join("\n") });
  }
  const od = e.target.closest("[data-opendraft]");
  if (od) { showTab("drafts"); await loadDrafts(od.dataset.opendraft); }
});


/* ---------- 기획안의 '내 생각 반영' (메모 + 내 사이트 도구) ---------- */
function noteGet(kw) { try { return localStorage.getItem("note:" + kw) || ""; } catch { return ""; } }
function noteSet(kw, v) { try { v.trim() ? localStorage.setItem("note:" + kw, v) : localStorage.removeItem("note:" + kw); } catch {} }
function toolOptions(it) {
  const tools = STATE?.site_tools || [];
  const auto = it.tool ? tools.findIndex(t => t.name === it.tool.name) : -1;
  return `<option value="-1" ${auto < 0 ? "selected" : ""}>연결 안 함</option>` +
    tools.map((t, i) => `<option value="${i}" ${i === auto ? "selected" : ""}>${esc(t.name)}${i === auto ? " (자동 연결)" : ""}</option>`).join("");
}
function withMine(it) {
  const x = JSON.parse(JSON.stringify(it));
  const note = ($("#dNote")?.value || "").trim();
  if (note) { x.user_note = note; noteSet(it.keyword, note); }
  const sel = $("#dTool"); const tools = STATE?.site_tools || [];
  if (sel) x.tool = +sel.value >= 0 ? tools[+sel.value] : null;
  const ds = $("#dStyle [aria-checked=true]")?.dataset.ds;
  if (ds) x.style = ds;
  return x;
}
/* 설정: 내 사이트 도구 목록 (한 줄에 하나: 이름 | 주소 | 검색어1, 검색어2 | 설명) */
function toolsText() { return (STATE?.site_tools || []).map(t => [t.name, t.url, (t.keywords || []).join(", "), t.desc].join(" | ")).join("\n"); }
function renderTools() { if ($("#siteTools") && document.activeElement !== $("#siteTools")) $("#siteTools").value = toolsText(); if ($("#toolsCount")) $("#toolsCount").textContent = (STATE?.site_tools || []).length ? `${STATE.site_tools.length}개 등록` : ""; }
if ($("#saveTools")) $("#saveTools").onclick = async () => {
  const tools = $("#siteTools").value.split("\n").map(l => l.split("|").map(s => s.trim())).filter(p => p[0])
    .map(([name, url = "", kws = "", desc = ""]) => ({ name, url, keywords: kws.split(/[,，]/).map(s => s.trim()).filter(Boolean), desc }));
  if (tools.some(t => !t.keywords.length)) { toast("도구마다 연결할 검색어를 하나 이상 적어 주세요 (세 번째 칸)"); return; }
  STATE = await api("/api/prefs", { site_tools: tools }); renderTools();
  toast(tools.length ? `도구 ${tools.length}개를 저장했어요 · 다음 분석·검색부터 자동 연결돼요` : "도구 목록을 비웠어요");
};


/* ---------- '새 글' 창: 키워드 + 내 생각 → 초안 (또는 이미 쓴 글 고치기) ---------- */
let W_MODE = "new", PLAN_BASE = null;
const TRAVEL_IMG_RE = /여행|숙소|숙박|가볼만한|가볼만|가볼곳|갈만한|볼거리|핫플|명소|관광|나들이|코스|맛집|카페|식당|음식점|먹거리|빵집|베이커리|노포/;  // writer.TRAVEL_RE와 같음(띄어쓰기 지우고)
function guessImg(kw, style) { if (TRAVEL_IMG_RE.test(String(kw || "").replace(/\s+/g, ""))) return "travel"; const st = style || guessStyle(kw); return st === "culture" || CULTURE_RE.test(kw || "") ? "concept" : "info"; }  // 읽을거리 = 정보와 같은 포맷(writer.auto_img_format과 같음, 호규상 12/1 "정보/읽을거리에서는 위에 차콜 띠 그 밑에 화이트 배색의 내용")
const IMG_NAME = { info: "정보", travel: "여행·맛집", concept: "문화·컨셉", pure: "그림만" };
function wImgHint() { try { wLeadCourse(); } catch {} const kw = $("#wKeyword").value.trim(); const sel = $("#wImg [aria-checked=true]")?.dataset.wi || ""; $("#wImgHint").textContent = kw && !sel ? `자동 → ${IMG_NAME[guessImg(kw, $("#wStyle [aria-checked=true]")?.dataset.ws || "")]}` : "여행·맛집: 흰 테두리 안 사진만, 아래 칸에 짧은 설명"; }
const COURSE_RE = /\d\s*일\s*차|첫\s*째\s*날|둘\s*째\s*날|셋\s*째\s*날|\bDay\s*\d|\d\s*박\s*\d\s*일/;  // writer.COURSE_RE와 같음
function wLeadCourse() {  // 새 글 창 '일러스트 코스': 이미지 포맷이 여행·맛집(자동 판정 포함)일 때만, 일차·박/일이 보이면 '추천'
  const btn = $("#wLead [data-wl=course]"); if (!btn) return;
  const kw = $("#wKeyword").value.trim(), sel = $("#wImg [aria-checked=true]")?.dataset.wi || "";
  const travel = (sel || guessImg(kw, $("#wStyle [aria-checked=true]")?.dataset.ws || "")) === "travel";
  btn.hidden = !travel; const pad = $("#wLead [data-wlpad]"); if (pad) pad.hidden = travel;
  btn.classList.toggle("rec", travel && COURSE_RE.test(`${kw} ${$("#wConcept").value} ${$("#ixReq")?.value || ""}`));  // 추천은 모서리 표시(글자를 늘리면 칸 정렬이 밀림)
  if (!travel && btn.getAttribute("aria-checked") === "true") $$("#wLead [data-wl]").forEach(x => x.setAttribute("aria-checked", String(!(x.dataset.wl || ""))));
}
function setWImg(f) { $$("#wImg [data-wi]").forEach(x => x.setAttribute("aria-checked", String((x.dataset.wi || "") === (f || "")))); }
function setWStyle(st) { $$("#wStyle [data-ws]").forEach(x => x.setAttribute("aria-checked", String((x.dataset.ws || "") === (st || "")))); syncEventBox(); }
function syncEventBox() {  // '특별 이벤트 상품'은 할인·구매형 안의 표시(허브 COMMON_RULES 14번 ⑦)
  const deal = ($("#wStyle [aria-checked=true]")?.dataset.ws || "") === "deal";
  $("#wEventBox").hidden = !deal; if (!deal) $("#wEvent").checked = false;
}
/* 모든 글 기획의 단일 루트: 어디서 출발하든 이 창에서 키워드·글 종류·내 생각을 확인하고 쓴다 */
function openPlan(base, opts = {}) {
  PLAN_BASE = base ? JSON.parse(JSON.stringify(base)) : null;
  const kw = opts.keyword || base?.keyword || "";
  $("#wKeyword").value = kw;
  $("#wConcept").value = opts.note != null && opts.note !== "" ? opts.note : (kw ? noteGet(kw) : "");
  setWStyle(opts.style || base?.style || "");
  setWImg(opts.img_format || base?.img_format || "");
  $$("#wLead [data-wl]").forEach(x => x.setAttribute("aria-checked", String((x.dataset.wl || "") === (opts.lead_style || base?.lead_style || ""))));
  setCatExtra(""); setSeg("wCat", "wc", opts.cat || "");
  if (kw) { $("#ixReq").value = ""; IX_FILE_IDS = []; renderIndexReq(); }  // 다른 글감에서 열면 붙여 넣은 글은 비움(옛 글이 새 키워드를 덮지 않게)
  openWrite("new", opts.from);
  wImgHint();
  wStyleHint();
}
let FIX_TARGET = null;
function openFix(source, opts = {}) {
  FIX_TARGET = opts.target || null;
  $("#rwSource").value = source || ""; $("#rwNote").value = opts.note || "";
  setWStyle(opts.style || "");
  openWrite("fix", opts.title ? "초안 형식 바꾸기 · 이 초안을 덮어써요" : "");
}
function setWMode(mode, from) {
  W_MODE = mode;
  $$("#wMode [data-wm]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.wm === mode)));
  $("#wNewBox").hidden = mode !== "new"; $("#wFixBox").hidden = mode !== "fix"; $("#wVisitBox").hidden = mode !== "visit"; $("#wIndexBox").hidden = mode !== "index";
  $("#wStyleBox").hidden = mode === "visit" || mode === "index";
  $("#wPasteBox").hidden = mode !== "new";  // 붙여 넣기 칸은 맨 위: 붙여 넣기 → 프로그램이 아래 옵션을 고름 → 확인하고 쓰기
  $("#wTitle").textContent = { new: "글 기획", fix: "네이버에 올린 글 고치기", visit: "내 사진으로 글쓰기", index: "지수 글감으로 쓰기" }[mode];
  if (mode === "index") loadIndexTopics();
  $("#wSub").textContent = (from ? `출발: ${from} · ` : "") + {
    new: "다른 섹션이 만든 요청문·원고가 있으면 맨 위에 붙여 넣으세요. 키워드와 옵션은 프로그램이 골라 둡니다. 확인하고 쓰세요.",
    fix: "네이버에 이미 올린 글의 주소나 본문을 넣으면 지금 지침으로 고쳐서 초안에 보관합니다. 말투만 고치려면 고칠 방향에 '구성은 그대로, 말투만'이라고 적어 주세요. (프로그램 초안함의 글은 초안 화면의 '부분 수정·전체 수정'을 쓰세요)",
    index: "INDEX MASTER 목록(CSV)에서 글감 하나를 골라 네이버 블로그 「지수」 카테고리 글을 씁니다. 매일 오는 요청문은 '새 글 (키워드)'의 붙여 넣기 칸에 넣으세요.",
    visit: "직접 찍은 사진 몇 장(과 몇 줄 메모)을 넣으면, AI가 사진을 보며 네이버 글로 완성하고 글 속에 사진 자리(사진 1, 2 …)를 둡니다. 사진은 초안 화면에서 흰 테두리를 넣어 복사합니다." }[mode];
  $("#wGo").textContent = mode === "fix" ? "고치기 시작" : mode === "visit" ? "사진으로 초안 쓰기 ✍" : mode === "index" ? "지수 글 초안 쓰기 ✍" : "AI 초안 쓰기 ✍";
  if (mode === "visit" && !$("#vDate").value) $("#vDate").value = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
function openWrite(mode, from) {
  setWMode(mode, from);
  openDialog($("#writeDialog")); setTimeout(() => ({ new: $("#wKeyword"), fix: $("#rwSource"), visit: $("#vName"), index: $("#ixSearch") }[mode]).focus(), 50);
}
$$("#wMode [data-wm]").forEach(b => b.onclick = () => setWMode(b.dataset.wm));
// 내 사진으로 글쓰기 글 종류(호규상 12/9): 방문 후기(기본) · 여행·나들이 · 일상·체험 — writer.VISIT_KINDS와 같은 값
const V_KIND = { visit: ["가게·장소 이름", "예) 벤디스", "방문 후기"], trip: ["여행지·나들이 장소", "예) 양양 낙산사", "여행 기록"], daily: ["글감 (행사·물건·일)", "예) 김장 담그기", "체험 후기"] };
function vKind() { return ($("#vKind [aria-checked=true]") || {}).dataset?.vk || "visit"; }
$$("#vKind [data-vk]").forEach(b => b.onclick = () => {
  $$("#vKind [data-vk]").forEach(x => x.setAttribute("aria-checked", String(x === b)));
  const [lbl, ph] = V_KIND[b.dataset.vk]; $("#vNameLbl").textContent = lbl; $("#vName").placeholder = ph;
  $("#vRelated").closest("label").hidden = b.dataset.vk !== "visit";
});

/* ---------- 방문 후기: 내 사진 (화면 안에서 최소 가공: 방향 바로잡기·크기 맞춤·위치 정보 지우기·아주 살짝 보정) ---------- */
let V_PHOTOS = [];
async function visitPhoto(file, tone) {
  let bmp;
  try { bmp = await createImageBitmap(file, { imageOrientation: "from-image" }); }  // 폰 사진 방향(EXIF) 그대로 세움
  catch { throw new Error(/heic|heif/i.test(file.name + file.type) ? "아이폰 HEIC 사진은 열 수 없어요. 사진 앱에서 JPG로 내보내 주세요" : "사진으로 읽지 못했어요"); }
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));   // 블로그용: 긴 변 1,600px (네이버 본문 폭보다 넉넉)
  const W = Math.round(bmp.width * k), H = Math.round(bmp.height * k);
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(bmp, 0, 0, W, H);
  if (tone) {  // 아주 살짝: 아래·위 0.5% 밝기를 기준으로 늘린 값과 원본을 3:7로 섞음 (색감·분위기는 거의 그대로)
    const im = g.getImageData(0, 0, W, H), d = im.data, hist = new Uint32Array(256);
    for (let i = 0; i < d.length; i += 16) hist[(d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8]++;
    const tot = hist.reduce((a, b) => a + b, 0); let lo = 0, hi = 255, acc = 0;
    for (let v = 0; v < 256; v++) { acc += hist[v]; if (acc > tot * 0.005) { lo = v; break; } }
    acc = 0; for (let v = 255; v >= 0; v--) { acc += hist[v]; if (acc > tot * 0.005) { hi = v; break; } }
    if (hi - lo > 40 && (lo > 4 || hi < 251)) {
      const lut = new Uint8ClampedArray(256), s = 255 / (hi - lo);
      for (let v = 0; v < 256; v++) lut[v] = Math.round(v * 0.7 + Math.min(255, Math.max(0, (v - lo) * s)) * 0.3);
      for (let i = 0; i < d.length; i += 4) { d[i] = lut[d[i]]; d[i + 1] = lut[d[i + 1]]; d[i + 2] = lut[d[i + 2]]; }
      g.putImageData(im, 0, 0);
    }
  }
  bmp.close?.();
  return c.toDataURL("image/jpeg", 0.88);  // 다시 저장하면서 GPS 등 사진 정보(EXIF)는 남지 않음
}
async function addVisitPhotos(files) {
  const list = [...files].filter(f => /^image\//.test(f.type) || /\.(jpe?g|png|webp|heic|heif)$/i.test(f.name)).sort((a, b) => a.lastModified - b.lastModified || a.name.localeCompare(b.name));
  if (V_PHOTOS.length + list.length > 40) toast("사진은 한 글에 40장까지만 넣을게요");
  for (const f of list.slice(0, Math.max(0, 40 - V_PHOTOS.length))) {
    try { V_PHOTOS.push({ file: f, name: f.name, t: f.lastModified, url: await visitPhoto(f, $("#vTone").checked), note: "" }); }
    catch (e) { toast(`${f.name}: ${e.message}`); }
  }
  renderVisitPhotos();
}
function renderVisitPhotos() {
  $("#vCount").textContent = `${V_PHOTOS.length}장 · 번호 = 글 속 사진 번호`;
  $("#vPhotos").innerHTML = V_PHOTOS.map((p, i) => `<figure class="v-ph">
      <div class="v-img"><img src="${p.url}" alt=""><b class="v-no">${i + 1}</b></div>
      <input data-vnote="${i}" value="${esc(p.note)}" placeholder="한 줄 메모 (예: 시그니처 메뉴)">
      <div class="v-btns"><button type="button" data-vmove="${i}" data-d="-1" ${i ? "" : "disabled"} aria-label="앞으로">←</button><button type="button" data-vmove="${i}" data-d="1" ${i < V_PHOTOS.length - 1 ? "" : "disabled"} aria-label="뒤로">→</button><button type="button" data-vdel="${i}" aria-label="빼기">✕</button></div>
    </figure>`).join("");
}
if ($("#vPhotos")) {
  $("#vFiles").onchange = e => { addVisitPhotos(e.target.files); e.target.value = ""; };
  $("#vFolder").onchange = e => { const n = e.target.files.length; addVisitPhotos(e.target.files).then(() => toast(`폴더에서 사진 ${V_PHOTOS.length}장을 가져왔어요 (파일 ${n}개 중 사진만)`)); e.target.value = ""; };
  // 복사한 이미지(캡처·카톡에서 복사 등)를 방문 후기 창에서 Ctrl+V로 붙여 넣기
  document.addEventListener("paste", e => {
    if (W_MODE !== "visit" || !$("#writeDialog").open) return;
    const fs = [...(e.clipboardData?.files || [])].filter(f => /^image\//.test(f.type));
    if (!fs.length) return;
    e.preventDefault();
    addVisitPhotos(fs.map((f, i) => new File([f], f.name && f.name !== "image.png" ? f.name : `붙여넣기_${Date.now()}_${i}.png`, { type: f.type, lastModified: Date.now() + i })));
  });
  const dz = $("#vDrop");
  dz.addEventListener("dragover", e => { e.preventDefault(); dz.classList.add("over"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("over"));
  dz.addEventListener("drop", e => { e.preventDefault(); dz.classList.remove("over"); addVisitPhotos(e.dataTransfer.files); });
  $("#vPhotos").addEventListener("input", e => { const x = e.target.closest("[data-vnote]"); if (x) V_PHOTOS[+x.dataset.vnote].note = x.value; });
  $("#vPhotos").addEventListener("click", e => {
    const m = e.target.closest("[data-vmove]"), dl = e.target.closest("[data-vdel]");
    if (m) { const i = +m.dataset.vmove, k = i + +m.dataset.d; [V_PHOTOS[i], V_PHOTOS[k]] = [V_PHOTOS[k], V_PHOTOS[i]]; renderVisitPhotos(); }
    if (dl) { V_PHOTOS.splice(+dl.dataset.vdel, 1); renderVisitPhotos(); }
  });
  $("#vTone").onchange = async () => {  // 보정을 켜고 끄면 원본에서 다시 만듦
    for (const p of V_PHOTOS) { try { p.url = await visitPhoto(p.file, $("#vTone").checked); } catch {} }
    renderVisitPhotos();
  };
}
async function goVisit() {
  const name = $("#vName").value.trim(), memo = $("#vMemo").value.trim();
  const kind = vKind();
  if (!name) { toast(`${V_KIND[kind][0]}을 적어 주세요`); $("#vName").focus(); return; }
  if (!V_PHOTOS.length && memo.length < 50) { toast("사진을 넣거나, 내가 쓴 글을 조금 더 적어 주세요"); return; }
  const d = new Date(), pad = n => String(n).padStart(2, "0");
  const vid = `v${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}-${Math.random().toString(36).slice(2, 6)}`;
  const go = $("#wGo"); go.disabled = true;
  const photos = [];
  try {
    for (let i = 0; i < V_PHOTOS.length; i++) {
      go.textContent = `사진 올리는 중 ${i + 1}/${V_PHOTOS.length}`;
      const r = await api("/api/visit/photo", { vid, idx: i + 1, data: V_PHOTOS[i].url });
      photos.push({ file: r.file, note: V_PHOTOS[i].note.trim() });
    }
  } catch (e) { toast("사진 저장 실패: " + e.message); go.disabled = false; setWMode("visit"); return; }
  go.disabled = false; setWMode("visit");
  $("#writeDialog").close();
  const it = { id: "visit-" + Date.now(), keyword: `${name} ${V_KIND[kind][2]}`.slice(0, 40), topic: V_KIND[kind][2], style: "visit", brief: {}, metrics: {}, src: {},
               visit: { vid, kind, name, place: $("#vPlace").value.trim(), date: $("#vDate").value, related: kind === "visit" && $("#vRelated").checked, memo, photos } };
  if ((STATE.ai || {}).provider === "manual") {
    try { await api("/api/visit/open", { vid }); } catch {}
    toast(`붙여넣기 방식: 열린 사진 폴더의 사진 ${photos.length}장을 01번부터 순서대로 대화에 첨부해 주세요`);
  }
  await writeDraft(it);
  V_PHOTOS = []; renderVisitPhotos(); $("#vMemo").value = ""; $("#vName").value = ""; $("#vPlace").value = ""; $("#vRelated").checked = false;
}
$("#writeNew").onclick = () => openPlan(null, {});
$("#rewriteBtn").onclick = () => openFix("", {});
/* ---------- 원고 가져오기: 어디서 쓴 글·지시문이든 플래너 포맷으로 (호규상 12/1 "어디에서 어떤 글과 어떤 프롬프트를 가져오든 … 플래너의 포맷에 맞게 편집 배치 … 옵션을 선택할 수 있도록 인터페이스를 직관적으로")
   1 넣기 → 2 고르기·확인(고르기 줄 7줄 + 미리 보기, 고르면 바로 다시 계산) → 3 만들기. 미리 보기와 만들기는 서버의 같은 함수(writer.import_pipeline) · 허브 설계 19dfc7d·검토 03:34 */
let IMP_ZIP = null, IMP_PARTS = null, IMP_DOCX = null, IMP_PREV = null, IMP_OPT = null, IMP_T = 0;
const IMP_LATER = `<span class="seg-later" aria-disabled="true" title="대표 그림 꼴은 나중에 추가할 수 있는 자리">추후 추가</span>`;
function impStep(n) {
  $$("#impSteps [data-istep]").forEach(b => b.setAttribute("aria-checked", String(+b.dataset.istep === n)));
  $("#impS1").hidden = n !== 1; $("#impS2").hidden = n !== 2;
  $("#impBack").hidden = n === 1;
  $("#impGo").textContent = n === 1 ? (IMP_ZIP ? (IMP_ZIP.way === "as_is" ? "초안함에 넣기" : "AI 초안 쓰기 ✍") : "다음") : "만들기";
}
function impReset() {
  IMP_ZIP = null; IMP_PARTS = null; IMP_DOCX = null; IMP_PREV = null; IMP_OPT = null;
  $("#impPack").hidden = true; $("#impPack").innerHTML = "";
  $("#impText").disabled = false; $("#impText").hidden = false; $("#impText").rows = 12; $("#impText").value = "";
  $("#impMeta").textContent = ""; $("#impRows").innerHTML = ""; $("#impPrev").innerHTML = ""; $("#impNoAi").hidden = true;
  impStep(1);
}
$("#importBtn").onclick = () => { impReset(); openDialog($("#importDialog")); };
$$("#impSteps [data-istep]").forEach(b => b.onclick = () => { const n = +b.dataset.istep; if (n === 1) impStep(1); else if (n === 2 && IMP_PREV) impStep(2); else if (n === 3 && IMP_PREV) $("#impGo").click(); });
$("#impBack").onclick = () => impStep(1);
// 본문.txt·이미지프롬프트.txt·제목.txt·태그.txt를 따로 받음(호규상 11/30) — 이름으로, 이름이 다르면 내용으로 나눔
function txtRole(name, s) {
  if (/프롬프트|prompt/i.test(name) || /^\s*(■\s*Gemini 이미지 프롬프트|\[📸 이미지 #1\s*[:：])/.test(s)) return "prompts";
  if (/제목|title/i.test(name) || (s.trim().split("\n").length === 1 && s.trim().length <= 80)) return "title";
  if (/태그|tag/i.test(name) || /^\s*(#[^\s#]+\s*){5,}$/.test(s)) return "tags";
  return "text";
}
function impText() { return $("#impText").value.replace(/<!--[\s\S]*?-->\s*/g, "").trim(); }  // 원고 맨 위 작업 메모(<!-- -->)는 넣지 않음
function impKeyword() {  // 원고에 적힌 메인 키워드 → 제목 파일·제목 줄의 쉼표 앞 → 대표 그림 지시문의 제목 글자 → '가져온 원고'
  const text = impText(), P = IMP_PARTS || {}, title = (P.title || "").trim();
  const leadTitle = (((P.prompts || "") + "\n" + text).match(/제목\s*["“]([^"”\n]{2,40})["”]/) || [])[1] || "";
  return ((text.match(/메인 키워드\s*[:：]\s*([^\n]+)/) || [])[1] || (title || (text.match(/^#\s+(.+)$/m) || [])[1] || "").split(/[,，:：]/)[0] || leadTitle || "가져온 원고").replace(/[「」『』*]/g, "").trim().slice(0, 40);
}
function impBody(extra = {}) {
  const P = IMP_PARTS || {};
  return { ...(IMP_DOCX ? { docx: IMP_DOCX } : { text: impText() }), prompts: P.prompts || "", title: (P.title || "").trim(), tags: P.tags || "", target_id: DRAFT?.id || "", ...extra };
}
function impRow(id, label, items, cur, key) {  // 새 글 창과 같은 다섯 칸 고르기 줄(빈 자리는 빈칸, 대표 그림 줄은 '추후 추가')
  const cells = items.map(([v, l, o = {}]) => `<button type="button" role="radio" aria-checked="${v === cur}" data-${key}="${esc(v)}"${o.off ? " disabled" : ""}${o.rec ? ' class="rec" title="일차가 있는 여행 글이라 추천"' : ""}>${esc(l)}</button>`);
  while (cells.length < 5) cells.push(id === "iLead" ? IMP_LATER : `<span aria-hidden="true"></span>`);
  return `<div class="w-style"><span>${label}</span><div class="seg" id="${id}" role="radiogroup" aria-label="${label}">${cells.join("")}</div></div>`;
}
function impRender() {
  const P = IMP_PREV, o = IMP_OPT;
  if (P.prompts_only) {
    $("#impRows").innerHTML = impRow("iPrompt", "그림 지시문", [["conform", "원문 장면 살려 틀 맞추기"], ["ai", "AI가 새로 쓰기", { off: !P.ai }]], o.prompts, "ip");
    $("#impNoAi").hidden = !!P.ai;
    $("#impPrev").innerHTML = `<dl class="imp-sum"><dt>원고 꼴</dt><dd>그림 지시문만 ${P.count}개</dd><dt>넣을 곳</dt><dd>${P.target ? `열린 초안 ‘${esc(P.target.title || "")}’의 그림 지시문 칸(되돌리기 가능)` : "열린 초안이 없어 넣을 곳이 없음"}</dd></dl>`;
    $("#impGo").disabled = !P.target;
    return;
  }
  $("#impGo").disabled = false;
  const travel = o.img_format === "travel";
  $("#impRows").innerHTML = [
    impRow("iStyle", "글 종류", [["info", "서술"], ["essay", "정보"], ["deal", "할인·구매"], ["culture", "문화"], ["ent", "연예"], ["wp", "워드프레스"]], o.style, "is"),
    impRow("iCat", "카테고리", [["", "자동"], ["지수", "지수"], ["교육", "교육"], ["문화", "문화"]], o.cat, "ic"),
    impRow("iImg", "이미지 포맷", [["info", "정보"], ["travel", "여행·맛집"], ["concept", "문화·컨셉"], ["pure", "그림만"]], o.img_format, "ii"),
    impRow("iLead", "대표 그림", [["", "자동"], ["cover", "표지"], ["map", "가로 지도"]].concat(travel ? [["course", "일러스트 코스", { rec: P.auto.course }]] : []), o.lead_style, "il"),
    impRow("iBody", "본문 처리", [["reformat", "포맷 꼴로 다시 짜기", { off: !P.ai }], ["keep", "원문 유지"]], o.body, "ib"),
    impRow("iPrompt", "그림 지시문", [["conform", "원문 장면 살려 틀 맞추기", { off: !P.prompts }], ["ai", "AI가 새로 쓰기", { off: !P.ai }]], o.prompts, "ip"),
    impRow("iSpots", "그림 자리", [["auto", "소제목마다 자동"], ["keep", "원문 자리 그대로"]], o.spots, "isp"),
  ].join("");
  $("#impNoAi").hidden = !!P.ai;
  const ord = P.order.map(x => x.kind === "img" ? `<li class="o-img"><b>#${x.n}</b><span>${esc(x.n === 1 ? "대표" : x.name)}</span></li>` : `<li class="o-head"><b>##</b><span>${esc(x.name)}</span></li>`).join("");
  const fm = (a) => a.length ? `<span class="bad">${a.map(esc).join(" · ")}</span>` : "맞음";
  const facts = P.facts || [];
  $("#impPrev").innerHTML = `<div class="imp-prev-grid">
    <div><h4>순서표</h4><ol class="imp-order">${ord}</ol></div>
    <div><dl class="imp-sum">
      <dt>원고 꼴</dt><dd>${esc(P.kind)} · 소제목 ${P.heads} · 그림 자리 ${P.imgs} · 지시문 ${P.prompts}</dd>
      <dt>대표 문구</dt><dd>${P.lead.phrase ? "‘" + esc(P.lead.phrase) + "’" : "없음"}${o.prompts === "ai" || o.body === "reformat" ? " → 만든 뒤 AI가 글 제목 전체로 새로 씀" : ""}</dd>
      <dt>대표 칩</dt><dd>${P.lead.chip ? "‘" + esc(P.lead.chip) + "’" : "없음"}</dd>
      <dt>고정표 대조</dt><dd>대표 ${fm(P.formats.lead)} · 본문 ${fm(P.formats.body)}</dd>
      <dt>사실 목록</dt><dd><details><summary>숫자·고유명사 ${facts.length}개(다시 짠 뒤 대조)</summary><p>${facts.map(esc).join(" · ")}</p></details></dd>
    </dl></div></div>`;
}
async function impPreview(go) {
  const text = impText();
  if (!IMP_DOCX && text.length < 20) { toast("원고를 넣어 주세요"); return; }
  const o = IMP_OPT || {};
  try {
    const item = { keyword: impKeyword(), ...(o.style ? { style: o.style } : {}), ...(o.img_format ? { img_format: o.img_format } : {}), ...(o.lead_style ? { lead_style: o.lead_style } : {}) };
    const P = await api("/api/draft/import_preview", impBody({ item, opts: IMP_OPT ? { body: o.body, prompts: o.prompts, spots: o.spots } : {} }));
    if (!IMP_OPT) {  // 처음: 판정값을 바로 골라 둠(카테고리만 '자동' · 허브 여쭙기 ④)
      IMP_OPT = P.prompts_only ? { prompts: "conform" } : { style: P.auto.style, img_format: P.auto.img_format, lead_style: "", cat: "",
        body: P.ai ? "reformat" : "keep", prompts: P.prompts ? "conform" : (P.ai ? "ai" : "conform"), spots: "auto" };
    }
    IMP_PREV = P; impRender(); if (go) impStep(2);
  } catch (err) { toast(err.message); }
}
document.addEventListener("click", e => {  // 고르기 줄: 바꾸면 미리 보기를 바로 다시 계산
  const b = e.target.closest("#impRows [role=radio]"); if (!b || b.disabled || !IMP_OPT) return;
  const map = { is: "style", ic: "cat", ii: "img_format", il: "lead_style", ib: "body", ip: "prompts", isp: "spots" };
  const k = Object.keys(map).find(x => b.hasAttribute("data-" + x)); if (!k) return;
  IMP_OPT[map[k]] = b.getAttribute("data-" + k);
  if (k === "ii" && IMP_OPT.img_format !== "travel" && IMP_OPT.lead_style === "course") IMP_OPT.lead_style = "";
  impRender(); clearTimeout(IMP_T); IMP_T = setTimeout(() => impPreview(false), 150);
});
$("#impText").addEventListener("paste", () => setTimeout(() => { if (impText().length >= 20) impPreview(true); }, 0));  // 붙여 넣으면 바로 고르기·확인 화면
/* 파일 글자 읽기(호규상 12/2 "글 기획 가져오기에, docx, PDF 파일도 포함시킬 것"): .docx는 서버(제목·표 읽기), .pdf는 화면에서 pdf.js로 쪽마다 줄을 모아 읽음 */
let PDFJS = null;
async function pdfLib() {
  if (PDFJS) return PDFJS;
  await new Promise((ok, no) => { const s = document.createElement("script"); s.src = "/static/vendor/pdfjs/pdf.min.js"; s.onload = ok; s.onerror = () => no(new Error("PDF 읽기 도구를 불러오지 못했어요")); document.head.appendChild(s); });
  window.pdfjsLib.GlobalWorkerOptions.workerSrc = "/static/vendor/pdfjs/pdf.worker.min.js";
  return (PDFJS = window.pdfjsLib);
}
async function pdfText(file) {
  const lib = await pdfLib(), doc = await lib.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise, pages = [];
  for (let n = 1; n <= doc.numPages; n++) {
    const items = (await (await doc.getPage(n)).getTextContent()).items.filter(x => x.str && x.str.trim());
    const lines = [];  // 같은 높이(y)끼리 한 줄, 위에서 아래로
    for (const it of items) { const y = Math.round(it.transform[5]); let L = lines.find(l => Math.abs(l.y - y) <= 3); if (!L) lines.push(L = { y, parts: [] }); L.parts.push([it.transform[4], it.str, it.width || 0, Math.abs(it.transform[3]) || 10]); }
    lines.sort((a, b) => b.y - a.y);
    let prev = null; const out = [];
    for (const L of lines) {
      if (prev != null && prev - L.y > 24) out.push("");
      let line = "", end = null;  // 글자 조각 사이가 실제로 떨어져 있을 때만 띄어 씀(한글이 '정 년 연 장'처럼 갈라지지 않게)
      for (const [x, str, w, h] of L.parts.sort((a, b) => a[0] - b[0])) { if (end != null && x - end > h * 0.2 && !/\s$/.test(line) && !/^\s/.test(str)) line += " "; line += str; end = x + w; }
      out.push(line.replace(/\s+/g, " ").trim()); prev = L.y;
    }
    pages.push(out.join("\n"));
  }
  const text = pages.join("\n\n").replace(/\n{3,}/g, "\n\n").trim();
  if (text.length < 20) throw new Error("PDF에서 글자를 읽지 못했어요(스캔한 그림 PDF는 글자가 없어요)");
  return text;
}
async function fileText(f) {
  if (/\.pdf$/i.test(f.name) || f.type === "application/pdf") return pdfText(f);
  if (/\.docx$/i.test(f.name)) { const b64 = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.readAsDataURL(f); }); return (await api("/api/doc_text", { docx: b64 })).text; }
  return f.text();
}
window.fileText = fileText;  // 시험에서 부름
$("#impFile").onchange = async e => {
  const fs = [...e.target.files]; e.target.value = ""; if (!fs.length) return;
  const f = fs[0];
  if (fs.length === 1 && /\.docx$/i.test(f.name)) {  // Word 원고: 서버가 제목 스타일·표를 읽음
    impReset();
    IMP_DOCX = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.readAsDataURL(f); });
    $("#impText").value = ""; $("#impText").hidden = true; $("#impMeta").textContent = `${f.name} 불러옴`;
    return impPreview(true);
  }
  if (fs.length > 1 || !/\.zip$/i.test(f.name)) {
    impReset(); IMP_PARTS = { text: "", prompts: "", title: "", tags: "" };
    try { for (const x of fs.filter(x => !/\.zip$/i.test(x.name))) { const s = await fileText(x), r = txtRole(x.name, s); IMP_PARTS[r] += (IMP_PARTS[r] ? "\n\n" : "") + s; } }
    catch (err) { toast(err.message); return; }
    $("#impText").value = IMP_PARTS.text || IMP_PARTS.prompts;
    if (!IMP_PARTS.text) IMP_PARTS.prompts = "";
    $("#impMeta").textContent = `${fs.map(x => x.name).join(", ")} 불러옴`;
    return impPreview(true);
  }
  // 자료 묶음(zip): 원고 그대로 넣기 · AI가 자료로 글쓰기(메모·표·사진)
  const data = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); });
  let pk; try { pk = await api("/api/draft/import_zip", { mode: "inspect", data }); } catch (err) { toast(err.message); return; }
  impReset(); IMP_ZIP = { name: f.name, data, pack: pk };
  const docs = pk.docs.map(d => `<li><b>${esc(d.name)}</b> · ${esc(d.kind)} · ${d.chars.toLocaleString()}자</li>`).join("");
  const tbl = pk.tables.map(t => `<li><b>${esc(t.name)}</b> · 데이터 표 · ${t.rows}줄</li>`).join("");
  const img = pk.images.length ? `<li><b>이미지 ${pk.images.length}장</b> · ${pk.images.map(i => esc(i.name)).join(", ")}</li>` : "";
  const skip = pk.skipped.length ? `<li class="muted">읽지 못하는 파일 ${pk.skipped.length}개 · ${pk.skipped.map(esc).join(", ")}</li>` : "";
  $("#impMeta").textContent = `${f.name}`;
  $("#impPack").hidden = false;
  $("#impPack").innerHTML = `<ul class="imp-files">${docs}${tbl}${img}${skip}</ul>
    <div class="seg imp-way" role="radiogroup" aria-label="가져오는 방법">
      <button type="button" role="radio" data-way="write" aria-checked="${!pk.has_manuscript}">AI가 자료로 글쓰기</button>
      <button type="button" role="radio" data-way="as_is" aria-checked="${pk.has_manuscript}" ${pk.has_manuscript ? "" : "disabled"}>완성 원고 그대로 넣기</button>
    </div>
    <div class="imp-opts"><label><span>글 종류</span><select id="impStyle"><option value="">자동</option><option value="info">서술형</option><option value="essay">정보형</option><option value="culture">문화</option><option value="ent">연예</option><option value="deal">할인·구매형</option><option value="wp">워드프레스</option></select></label>
      <label><span>주제(키워드)</span><input id="impKw" value="${esc(pk.topic_guess || "")}" placeholder="비우면 자료에서 정함"></label></div>`;
  $("#impText").value = ""; $("#impText").rows = 3; $("#impText").placeholder = "AI에게 덧붙일 말 (선택)";
  const setWay = w => { $$("#impPack [data-way]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.way === w))); IMP_ZIP.way = w; $("#impText").hidden = w === "as_is"; impStep(1); };
  $$("#impPack [data-way]").forEach(b => b.onclick = () => { if (!b.disabled) setWay(b.dataset.way); });
  setWay(pk.has_manuscript ? "as_is" : "write");
};
$("#impGo").onclick = async () => {
  if (IMP_ZIP) {
    const way = IMP_ZIP.way, style = $("#impStyle").value, keyword = $("#impKw").value.trim(), note = $("#impText").value.trim();
    try {
      if (way === "as_is") {
        const rec = await api("/api/draft/import_zip", { mode: "as_is", data: IMP_ZIP.data, style });
        $("#importDialog").close(); impReset();
        DRAFTS = await api("/api/drafts"); DRAFT = await api("/api/drafts/" + rec.id); renderDrafts();
        toast(`‘${rec.keyword}’ 원고와 이미지 ${rec.imported_images}장을 넣었어요 · '본문 복사' 뒤 사진 자리마다 같은 번호 이미지를 넣으세요`);
      } else {
        const r = await api("/api/draft/import_zip", { mode: "write", data: IMP_ZIP.data, style, keyword, note });
        $("#importDialog").close(); impReset();
        WAIT_JOBS.add(r.job); DQ = r.status; renderDock(); watchDrafts();
        toast(`‘${r.keyword}’ 자료를 AI에게 넘겼어요 · 다 쓰면 초안함에 들어가요`);
      }
    } catch (err) { toast(err.message); }
    return;
  }
  if ($("#impS2").hidden) return impPreview(true);  // 1 넣기 → 2 고르기·확인
  const P = IMP_PREV, o = IMP_OPT; if (!P) return;
  impStep(3); $$("#impSteps [data-istep]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.istep === "3")));
  try {
    const kw = impKeyword();
    const rec = P.prompts_only
      ? await api("/api/draft/import", impBody({ prompts_only: true, opts: { prompts: o.prompts }, where: "원고 가져오기" }))
      : await api("/api/draft/import", impBody({ item: { id: "imp-" + Date.now(), keyword: kw, topic: o.cat || "가져온 원고", brief: {}, metrics: {}, src: {}, style: o.style, img_format: o.img_format !== P.auto.img_format ? o.img_format : "", lead_style: o.lead_style },  /* 판정값 그대로면 저장하지 않음(자동) — 뒤에 판정 규칙이 고쳐지면 같이 따라감 */
                                                 opts: { body: o.body, prompts: o.prompts, spots: o.spots }, where: "원고 가져오기" }));
    $("#importDialog").close();
    DRAFTS = await api("/api/drafts"); DRAFT = await api("/api/drafts/" + rec.id); renderDrafts();
    if (rec.reformat_job) { WAIT_JOBS.add(rec.reformat_job); watchDrafts(); }  // 본문을 그 글 포맷 꼴로 AI가 다시 짬
    if (rec.img_job) { WAIT_JOBS.add(rec.img_job); watchDrafts(); }  // 그림 지시문 AI가 새로 씀(진행 표시)
    const first = P.prompts_only ? `그림 지시문 ${P.count}개를 ‘${rec.title || rec.keyword}’에 넣었어요(되돌리기 가능)` : rec.reframed ? `‘${kw}’ 원고를 넣고 그림 지시문을 ${rec.reframed} 포맷 틀로 맞췄어요(되돌리기 가능)` : `‘${kw}’ 원고를 초안함에 넣었어요`;
    toast(first + (rec.reformat_job ? ` · 본문을 ${rec.reformat} 포맷으로 다시 짜는 중이에요` : rec.reformat_skipped ? " · 본문은 포맷으로 다시 짜지 않았어요(AI 필요)" : ""));
  } catch (err) { impStep(2); toast(err.message); }
};
$("#writeNew").addEventListener("click", () => { FIX_TARGET = null; });
$("#wSwitch").onclick = () => setWMode(W_MODE === "new" ? "fix" : "new");
$("#wGo").onclick = async () => {
  if (W_MODE === "visit") return goVisit();
  if (W_MODE === "index") return goIndex();
  if (W_MODE === "new") {
    const kw = $("#wKeyword").value.trim(), note = $("#wConcept").value.trim();
    if (/https?:\/\/(chatgpt\.com|chat\.openai\.com|gemini\.google\.com|g\.co\/gemini|claude\.ai)\S*/.test(note) && note.replace(/https?:\/\/\S+/g, "").trim().length < 200) {
      if (!confirm("ChatGPT·Gemini·Claude 대화 공유 링크는 AI가 열 수 없어요(로그인·화면 그리기가 필요한 페이지).\n그 페이지의 글을 복사해 '내 생각' 칸에 붙여 넣어야 내용대로 써요.\n\n그래도 링크만으로 진행할까요?")) return;
    }
    if (!kw) { toast("키워드를 적어 주세요"); $("#wKeyword").focus(); return; }
    $("#writeDialog").close();
    const st = $("#wStyle [aria-checked=true]")?.dataset.ws || "";
    noteSet(kw, note);
    let it;
    if (PLAN_BASE && norm2(PLAN_BASE.keyword) === norm2(kw)) {  // 분석된 글감에서 출발: 수치·기획을 그대로 씀
      it = PLAN_BASE; it.user_note = note; delete it.style; delete it.event; if (st) it.style = st;
    } else {  // 키워드만: 서버가 검색 데이터를 먼저 모음
      it = { id: "new-" + Date.now(), keyword: kw.slice(0, 40), topic: "내 기획", brief: {}, metrics: {}, src: {}, user_note: note, enrich: true, ...(st ? { style: st } : {}) };
      if (PLAN_BASE?.concept_plan) it.concept_plan = PLAN_BASE.concept_plan;
      if (PLAN_BASE?.target_id) it.target_id = PLAN_BASE.target_id;
    }
    if (st === "deal" && $("#wEvent").checked) it.event = true;
    const wi = $("#wImg [aria-checked=true]")?.dataset.wi || ""; it.img_format = wi || undefined;  // 이미지 포맷(호규상 11/30)
    const wl = $("#wLead [aria-checked=true]")?.dataset.wl || ""; it.lead_style = wl || undefined;  // 대표 그림 스타일(호규상 11/30)
    const wc = segVal("wCat", "wc"); if (wc) { it.topic = wc; it.cat_pick = true; }  // 카테고리(지수·교육·문화 + 원고가 적은 카테고리)
    const pp = parseIndexRequest($("#ixReq").value);
    if (pp.req) {  // 붙여 넣기 칸: 다른 섹션 요청문·원고를 최우선으로(지수면 INDEX MASTER 요청문으로)
      it.index_request = pp.req;
      if (pp.ids.length && (wc || pp.cat) === "지수") { const f0 = (IX.items || []).find(x => x.id === pp.known[0]); it.index_topic = { id: pp.ids[0], ids: pp.ids, name: f0 ? f0.name : kw }; }
    }
    PLAN_BASE = null;
    await writeDraft(it);
    $("#wKeyword").value = ""; $("#wConcept").value = ""; $("#ixReq").value = ""; IX_FILE_IDS = []; renderIndexReq();
    return;
  }
  const src = $("#rwSource").value.trim();
  if (src.length < 300) { toast("고칠 글을 300자 이상 붙여 넣어 주세요"); return; }
  const lines = src.split("\n").map(s => s.trim()).filter(s => s && !/^\[?(프로파일|URL 복사|통계|본문 기타 기능)/.test(s) && !/^https?:\/\//.test(s));
  const title = (lines.find(s => s.length >= 8 && !/^\[/.test(s)) || "기존 글").slice(0, 80);
  $("#writeDialog").close();
  const st2 = $("#wStyle [aria-checked=true]")?.dataset.ws || "";
  await writeDraft({ id: "rw-" + Date.now(), keyword: title, topic: "내 글 다듬기", brief: { titles: [title] }, metrics: {}, src: {},
                     rewrite_source: src.slice(0, 20000), user_note: $("#rwNote").value.trim(), ...(st2 ? { style: st2 } : {}), ...(FIX_TARGET ? { target_id: FIX_TARGET } : {}) });
  FIX_TARGET = null;
  $("#rwSource").value = ""; $("#rwNote").value = "";
};


/* ---------- 글 종류: 서술형(info) / 정보형(essay) — 화면 이름만 바꿈, 안쪽 이름 그대로(호규상 12/2 "이름도 바꿔 … 서술형, 정보형", 고른 답 "읽을거리형 → 정보형, 정보형 → 서술형") ---------- */
const ESSAY_RE = /영화|드라마|넷플릭스|티빙|디즈니\+|웨이브|쿠팡플레이|OTT|애니|웹툰|책|소설|에세이|도서|시집|음악|앨범|플레이리스트|노래|공연 후기|전시 후기|관람 후기|후기|리뷰|여행기|여행 코스|가볼만한|데이트|맛집|카페|브런치|일상|감성|추천작|작품|시리즈|명작/;
const INFO_RE = /신청|지원금|환급|세금|보험|대출|계산|기준|조건|방법|절차|서류|일정|마감|등급컷|과태료|요금|금리|연말정산|청약|발표|접수/;
function guessStyle(kw, topic) { if (DEAL_RE.test(kw || "")) return "deal"; if (ENT_RE.test(kw || "") || /연예/.test(topic || "")) return "ent"; if (INFO_RE.test(kw || "")) return "info"; if (CULTURE_RE.test(kw || "") || ["영화", "드라마", "방송", "공연·전시", "음악", "책", "문학·책", "만화·애니"].includes(topic || "")) return "culture"; return ESSAY_RE.test(`${kw || ""} ${topic || ""}`) ? "essay" : "info"; }
const STYLE_NAME = { info: "서술형", essay: "정보형", deal: "할인·구매형", visit: "방문 후기", culture: "문화", ent: "연예", wp: "워드프레스" };
// 연예 섹션(호규상 12/22): writer.py ENT_RE와 같은 낱말
const ENT_RE = /연예|아이돌|걸그룹|보이그룹|컴백|팬미팅|예능|시청률|소속사|데뷔|시상식|가요대전|가요대축제|연기대상|연예대상|가요제|직캠|열애|결혼 발표|입대|전역/;
const CULTURE_RE = /영화|드라마|넷플릭스|티빙|디즈니\+|웨이브|쿠팡플레이|OTT|애니메이션|웹툰|(?<![정대산방시])책(?![임정])|소설|에세이|도서|시집|음악|앨범|플레이리스트|노래|전시|공연|뮤지컬|연극|오페라|발레|콘서트|축제|문화유산|박물관|미술관|개봉|시사회|박스오피스|관객|흥행|시즌\s?\d|원작|작가|감독|배우/;
const DEAL_RE = /할인|블프|블랙프라이데이|사이버먼데이|직구|핫딜|특가|쿠폰|프로모션|캐시백|최저가|세일|타임딜|사전예약|사전 예약|얼리버드|예매 오픈|티켓 오픈|티켓팅|예매|요금제|통신사 혜택|카드 혜택|광군제|아마존|알리|테무|쿠팡 로켓|정가/;
function wStyleHintImg() { try { wImgHint(); } catch {} }
function wStyleHint() { wStyleHintImg(); const kw = $("#wKeyword").value.trim(); $("#wStyleHint").textContent = kw && ($("#wStyle [aria-checked=true]")?.dataset.ws || "") === "" ? `자동 → ${STYLE_NAME[guessStyle(kw)]}` : ""; }
$("#wKeyword").addEventListener("input", wStyleHint);
$("#wConcept").addEventListener("input", () => { try { wLeadCourse(); } catch {} });  // 내 생각에 2박 3일·일차가 보이면 일러스트 코스 추천 표시
document.addEventListener("click", e => {
  const bl = e.target.closest("[data-wl]");
  if (bl) { $$("#wLead [data-wl]").forEach(x => x.setAttribute("aria-checked", String(x === bl))); return; }
  const bc = e.target.closest("[data-wc]");
  if (bc) { setSeg("wCat", "wc", bc.dataset.wc || ""); return; }
  const bi = e.target.closest("[data-wi]");
  if (bi) { $$("#wImg [data-wi]").forEach(x => x.setAttribute("aria-checked", String(x === bi))); wImgHint(); return; }
  const b = e.target.closest("[data-ws]");
  if (b) { $$("#wStyle [data-ws]").forEach(x => x.setAttribute("aria-checked", String(x === b))); wStyleHint(); syncEventBox(); }
  const d = e.target.closest("[data-ds]");
  if (d) { $$("#dStyle [data-ds]").forEach(x => x.setAttribute("aria-checked", String(x === d))); }
});


/* ---------- 집·회사 같이 쓰기 (데이터 폴더) ---------- */
function renderSync() {
  const s = STATE?.sync; if (!s || !$("#syncState")) return;
  $("#syncState").textContent = s.missing ? `· 공유 폴더(${s.missing})를 찾지 못해 이 PC 폴더로 켰어요. 구글 드라이브가 켜졌는지 보고 프로그램을 다시 시작해 주세요`
    : s.local ? "· 지금은 이 PC 전용 폴더를 써요" : `· 공유 폴더 사용 중: ${s.data_dir}`;
  $("#syncGDrive").disabled = !s.gdrive;
  $("#syncGDrive").title = s.gdrive ? `${s.gdrive}\\KeywordPlanner_data` : "이 PC에서 구글 드라이브를 찾지 못했어요 (Google Drive 데스크톱 설치·로그인 필요)";
  $("#syncReset").hidden = s.local;
  let bar = $("#otherPcBar");
  if (s.others?.length) {
    if (!bar) { bar = document.createElement("div"); bar.id = "otherPcBar"; bar.className = "other-pc"; document.body.appendChild(bar); }
    // 예전엔 늘 "그 PC에서만 돌아요"라고 써서 이 PC가 맡고 있어도 다른 PC가 맡는 것처럼 보였음(호규상 12/17 "둘 중에 뭐가 우선인데?") → 실제로 맡은 PC 이름을 씀
    const nm = h => h === s.host ? `이 PC(${h})` : h;
    const job = !s.lead_ai || s.lead_ai === s.lead ? `자동 분석·아침 글 담당: ${nm(s.lead)}` : `자동 분석 담당: ${nm(s.lead)} · 아침 글·자동 초안 담당: ${nm(s.lead_ai)}`;
    bar.textContent = `다른 PC(${s.others.join(", ")})도 켜져 있어요 · 두 PC 모두 그대로 쓰면 돼요 · ${job}`;
  } else if (bar) bar.remove();
}
async function syncGo(body) {
  if (!confirm("데이터 폴더를 바꾸고 프로그램을 다시 시작할까요?\n(이미 그 폴더에 데이터가 있으면 그 데이터로 이어서 씁니다)")) return;
  try {
    const r = await api("/api/datadir", body);
    toast(r.message + " · 다시 시작하는 중…");
    const old = STATE.version;
    for (let i = 0; i < 25; i++) { await new Promise(r => setTimeout(r, 2000)); try { const v = await (await fetch("/api/version", { cache: "no-store" })).json(); if (v.version) { if (i > 1) { location.reload(); return; } } } catch {} }
    toast("다시 시작이 늦어지면 검은 창을 닫고 START_windows.bat을 실행해 주세요");
  } catch (err) { toast(err.message); }
}
if ($("#syncGDrive")) {
  $("#syncGDrive").onclick = () => syncGo({ gdrive: true });
  $("#syncCustom").onclick = () => { const p = $("#syncPath").value.trim(); if (!p) { toast("폴더 경로를 적어 주세요"); return; } syncGo({ path: p }); };
  $("#syncReset").onclick = () => syncGo({ reset: true });
}
setInterval(() => { try { renderSync(); } catch {} }, 3000);

document.addEventListener("click", e => {
  const m = document.querySelector(".dv-more[open]");
  if (m && (!m.contains(e.target) || e.target.closest(".dv-menu button"))) m.removeAttribute("open");
});


/* ---------- 스마트에디터용 서식 복사: 본문 16 · 소제목 19 파란 굵게 · 참고 자료 13 · 표 · 박스 ---------- */
// 떠나셈 안내를 붙일 글인지: 본문 아무 곳이 아니라 '글이 무엇에 관한 것인지'(메인 키워드·제목·추천 제목·글감·분야)로만 판단
// (예전엔 본문 앞부분에 '여행'이 한 번만 나와도 붙어서, 명품 브랜드 글(여행 가방 이야기)에도 들어갔음)
const DDU_RE = /국내\s?여행|여행지|여행 코스|여행코스|가볼만한|가볼 곳|명소|관광지|맛집|추천\s?코스|데이트\s?코스|나들이|드라이브|당일치기|1박\s?2일|숙소|펜션|글램핑|캠핑장|축제|핫플|야경|단풍|벚꽃|해수욕장|둘레길|트레킹|산책길|여행/;
const DDU_ABROAD_RE = /해외|세계\s?여행|일본|도쿄|오사카|후쿠오카|교토|대만|타이베이|중국|홍콩|마카오|베트남|다낭|나트랑|태국|방콕|푸켓|필리핀|세부|괌|사이판|하와이|미국|뉴욕|유럽|파리|런던|로마|스페인|호주|싱가포르|발리|몽골/;
function isTravelPost(md) {
  const t = String(md || "");
  const me = (typeof DRAFT !== "undefined" && DRAFT && DRAFT.text === md) ? DRAFT.item_id || "" : "";
  if (sitePart(t) || /^am-(?:evergreen|life)-naver-/.test(me)) return false;   // 홈페이지 링크는 하루 1편에만 1개(writer.is_ddu_post와 같음)
  const kw = (t.match(/메인 키워드\s*[:：]\s*([^\n]+)/) || [])[1] || "";
  const title = (t.match(/^#\s+(.+)$/m) || [])[1] || "";
  const titles = ((t.match(/추천 제목[^\n]*\n((?:\s*\d\.[^\n]*\n?){1,3})/) || [])[1] || "");
  const cur = (typeof DRAFT !== "undefined" && DRAFT && DRAFT.text === md) ? `${DRAFT.keyword || ""} ${DRAFT.topic || ""}` : "";
  const about = `${kw} ${title} ${titles} ${cur}`;
  if (!DDU_RE.test(about)) return false;
  if (DDU_ABROAD_RE.test(`${kw} ${title} ${cur}`)) return false;   // 해외여행 글은 국내 여행 사이트 안내를 붙이지 않음
  return true;
}
function smartHtml(md) {
  const body = bodyPart(md), refs = refsPart(md), tags = tagsPart(md);
  const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, "$1");  // 본문 복사에서는 굵게를 쓰지 않음 (소제목만 굵게)
  const FS = (STATE && STATE.editor_fs) || { body: 16, heading: 19, small: 13 };
  // 스마트에디터 ONE이 자기 글에서 쓰는 모양(se-fs-fs크기 클래스)을 같이 넣어야 붙여 넣을 때 글자 크기가 살아남음
  // 글꼴은 네이버 웹폰트 이름(se-nanummaruburi)을 그대로 적어야 함: 네이버 글을 복사하면 이 이름이 들어가고, 에디터는 이 이름을 보고 마루부리로 되돌림
  // (예전처럼 'NanumMaruBuri'로 적거나 비워 두면 표 안 글자가 기본 글꼴로 바뀜)
  const P = (html, size = FS.body, extra = "") => `<p class="se-text-paragraph se-text-paragraph-align-" style="margin:0;line-height:1.9;font-size:${size}px"><span class="se-fs-fs${size} se-ff-nanummaruburi" style="font-size:${size}px;${/font-weight/.test(extra) ? "" : "font-weight:normal;"}${/(^|;)\s*color:/.test(extra) ? "" : "color:#000000;"}${extra}">${html}</span></p>`;
  const NV_HR = `<div class="se-component se-horizontalLine se-l-line1"><div class="se-component-content"><div class="se-section se-section-horizontalLine se-l-line1 se-section-align-"><div class="se-module se-module-horizontalLine"><hr class="se-hr" style="border:0;border-top:1px solid #d5d5d5;margin:28px 0"></div></div></div></div>`;
  const lines = body.replace(/\r/g, "").replace(/([^\n]*\S[^\n]*)\n(\*\*Q[.．])/g, "$1\n\n$2").replace(/(^|\n)((?:[✔▪✅❌•①-⑩]|[-*] )[^\n]*)\n(?=(?:[✔▪✅❌•①-⑩]|[-*] ))/g, "$1$2\n\n").replace(/(^|\n)((?:[✔▪✅❌•①-⑩]|[-*] )[^\n]*)\n(?=(?:[✔▪✅❌•①-⑩]|[-*] ))/g, "$1$2\n\n").replace(/(^|\n)(\d{1,2}\. [^\n]*)\n\s*\n(?=\d{1,2}\. )/g, "$1$2\n").replace(/(^|\n)(\d{1,2}\. [^\n]*)\n\s*\n(?=\d{1,2}\. )/g, "$1$2\n").split("\n"); const out = []; let i = 0;
  while (i < lines.length) {
    const s = lines[i].trim();
    if (s.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) { const c = lines[i].trim().replace(/^\||\|$/g, "").split("|").map(x => x.trim()); if (!c.every(x => /^:?-{2,}:?$/.test(x) || !x)) rows.push(c); i++; }
      // 표 글자는 13 (내 블로그 표와 같게) · 스마트에디터 표 모양(se-table/se-cell + se-fs-fs13)으로
      // 열 너비: 표마다 칸 내용 길이를 보고 자동으로 (첫 칸=항목 이름은 줄바꿈 없이 한 줄에 들어가게)
      const ncol = Math.max(...rows.map(r => r.length));
      const tlen = c => [...String(c || "").replace(/\*\*/g, "")].reduce((n, ch) => n + (/[\u3131-\uD79D《》（）]/.test(ch) ? 1 : 0.55), 0);
      const need = [...Array(ncol)].map((_, ci) => Math.max(...rows.map(r => tlen(r[ci]))));
      // 짧은 칸(항목 이름·순위·저자 등)은 한 줄에 들어가는 너비를 먼저 주고, 긴 설명 칸이 남은 너비를 나눠 가짐
      const CAP = (740 - 24 * ncol) / 13;  // 네이버 본문 폭에서 13 크기 글자가 들어가는 칸 수(대략)
      const shortC = need.map(n => n <= 16), base = need.map((n, ci) => shortC[ci] ? n + 1 : 0);
      const used = base.reduce((a, b) => a + b, 0), longs = need.map((n, ci) => shortC[ci] ? 0 : n);
      const longSum = longs.reduce((a, b) => a + b, 0);
      let chars = longSum ? base.map((b, ci) => shortC[ci] ? b : Math.max(8, (CAP - used) * longs[ci] / longSum)) : base.map(b => b + (CAP - used) / ncol);
      if (chars.some(x => x <= 0) || !isFinite(chars[0])) chars = need.map(n => Math.max(n, 3));
      const px = chars.map(c => c * 13 + 24), tot = px.reduce((a, b) => a + b, 0);
      const pcts = px.map(p => p / tot * 100);
      const cell = (c, head, ci) => `<td class="se-cell" colspan="1" rowspan="1" style="width:${pcts[ci].toFixed(2)}%;border-bottom:1px solid #ddd;padding:10px 12px;${head ? "background-color:#F2F2F2;" : ""}"><div class="se-module se-module-text">${P(inl(c), 13)}</div></td>`;  // 표 칸도 본문과 같은 P()로
      out.push(`<div class="se-component se-table se-l-default"><div class="se-component-content"><div class="se-section se-section-table se-l-default" style="width:100%"><div class="se-table-container"><table class="se-table-content" style="border-collapse:collapse;width:100%;table-layout:fixed;border-top:2px solid #333;font-size:13px"><tbody>${rows.map((r, ri) => `<tr class="se-tr">${r.map((c, ci) => cell(c, ri === 0, ci)).join("")}</tr>`).join("")}</tbody></table></div></div></div></div>`);
      continue;
    }
    if (s.startsWith(">")) {
      const q = []; while (i < lines.length && lines[i].trim().startsWith(">")) { q.push(lines[i].trim().replace(/^>\s?/, "")); i++; }
      // 💡·⚠️ 박스는 <blockquote>로 감싸지 않고 본문과 같은 문단으로 넣음(인용구는 사용자가 스마트에디터에서 바꿈 · 작가 지침).
      // <blockquote>가 끼면 네이버가 붙여 넣을 때 그 앞뒤 글 상자를 하나로 합치며 크기·색·줄간격을 모두 지움 → 표가 없는 섹션(04·05 등)은 소제목까지 19가 빠져 작아졌음
      // (호규상 12/3 "정보형 소제목 02·05가 항상 작다" · 발행 글 4편 실측: 박스 든 글 상자 18개 중 17개 서식 없음, 박스 없는 29개는 모두 유지)
      out.push(...q.map(x => x ? P(inl(x)) : P("<br>")));
      continue;
    }
    if (!s) out.push(P("<br>"));
    else if (/^```|^~~~/.test(s)) {}
    else if (/^[-=]{3,}$/.test(s)) { while (/<br><\/span><\/p>$/.test(out[out.length - 1] || "")) out.pop(); out.push(NV_HR); }
    else if (/^#{2,4}\s/.test(s) || /^\*\*\d{1,2}[.)]\s*[^*]{2,40}\*\*$/.test(s)) {
      // 소제목: 번호는 진한 파랑 두 자리(02) + 제목은 먹색 굵게 + 아래 가는 구분선 (글자로 만들어 붙여 넣어도 남음)
      // AI가 ###·**4. 제목**처럼 써도 모두 같은 19 소제목으로
      const ht = s.replace(/^#{2,4}\s+/, "").replace(/^\*\*|\*\*$/g, "").trim();
      const hm = ht.match(/^(\d{1,2})[.)]\s*(.*)$/);
      const isBr = x => /<br><\/span><\/p>$/.test(x || "");
      if (hm && !/se-horizontalLine/.test(out[out.length - 1] || "") && !/se-horizontalLine/.test(out[out.length - 2] || "")) {
        while (isBr(out[out.length - 1])) out.pop();  // 구분선 바로 위 빈 줄 없앰
        out.push(NV_HR);  // 번호 섹션 시작 전 네이버 구분선
      }
      const head = hm ? `<span class="se-fs-fs${FS.heading}" style="color:#184f84;font-size:${FS.heading}px;font-weight:bold">${String(hm[1]).padStart(2, "0")}</span><span class="se-fs-fs${FS.heading}" style="font-size:${FS.heading}px;font-weight:bold">&nbsp;&nbsp;${inl(hm[2])}</span>` : inl(ht);
      out.push(P(head, FS.heading, "font-weight:bold;color:#1d2433"));
      out.push(P("─".repeat(28), 13, "color:#c9d3df;letter-spacing:-1px"));
    }
    else if (s.startsWith("[📸")) out.push(P(esc(s), 13, "color:#999"));
    else if (/^\[🖼\s*사진\s*\d+/.test(s)) out.push(P(`🖼 사진 ${s.match(/사진\s*(\d+)/)[1]} 넣는 자리 (사진 목록 ${s.match(/사진\s*(\d+)/)[1]}번 · 출처 줄과 함께)`, 13, "color:#999"));
    else if (/^\[🎬\s*스틸\s*\d+/.test(s)) out.push(P(`🎬 스틸 ${s.match(/스틸\s*(\d+)/)[1]} 넣는 자리 (목록 ${s.match(/스틸\s*(\d+)/)[1]}번)`, 13, "color:#999"));
    else if (/^\[📷\s*사진\s*\d+/.test(s)) { const n = +s.match(/사진\s*(\d+)/)[1], ph = DRAFT && DRAFT.visit && DRAFT.visit.photos[n - 1];
      out.push(P(`📷 사진 ${n} 넣는 자리 (폴더의 ${ph ? ph.file : String(n).padStart(2, "0") + ".jpg"}${ph && /^대표/.test(ph.note || "") ? " · 대표 이미지" : ""})`, 13, "color:#999")); }
    else if (/^\*\*Q[.．]/.test(s)) out.push(P(inl(s), FS.body, "font-weight:bold;color:#184f84"));  // 질문 줄은 목록과 같은 진한 파랑, 답은 본문 색
    else if (/^\d{1,2}\.\s/.test(s)) {  // "1. …" 줄(목차 등): 네이버가 붙여 넣을 때 자동 번호 목록으로 바꾸며 바로 다음 소제목(01) 크기를 잃는 것을 막으려고 "01  …" 모양으로
      const m = s.match(/^(\d{1,2})\.\s+(.*)$/);
      out.push(P(`${String(m[1]).padStart(2, "0")}&nbsp;&nbsp;${inl(m[2])}`, FS.body, "color:#184f84"));
    }
    else if (/^(?:[✔▪✅❌•①-⑩]|[-*] )/.test(s)) out.push(P(inl(s), FS.body, "color:#184f84"));  // 목록(✔·▪·①·✅·❌·-)은 모두 같은 진한 파랑
    else out.push(P(inl(s)));
    i++;
  }
  // 참고한 공식 자료: 본문과 다른 칸이라 위·아래에 가는 구분선
  var RULE = () => P("─".repeat(28), 13, "color:#c9d3df;letter-spacing:-1px");
  if (refs) out.push(P("<br>"), RULE(), ...refs.split("\n").map((l, k) => P(inl(l), FS.small, k === 0 ? "font-weight:bold" : "")), RULE());
  if (sitePart(md)) {  // 홈페이지 관련 쪽 링크 1개
    if (!/─{10,}/.test(out[out.length - 1] || "")) out.push(RULE());
    sitePart(md).split("\n").forEach((l, k) => { const m = l.match(/^- (.+?):\s*(https?:\/\/\S+)$/);
      out.push(m ? P(`<a href="${esc(encodeURI(m[2]))}" style="color:#184f84">${esc(m[1])}</a> <span style="color:#666">${esc(m[2])}</span>`) : k ? P(esc(l)) : P(esc(l.replace("■ ", "")), FS.body, "font-weight:bold;color:#1d2433")); });
  }
  // 여행·국내 나들이 글이면: 참고 자료 아래 구분선 + 내 홈페이지(떠나셈) 소개 한두 줄 + 링크 (설정 → 내 홈페이지 연계 값 사용)
  if (dduPart(md) || isTravelPost(md)) {  // 초안에 저장된 떠나셈 안내가 있으면 그 글로(두 번 붙지 않게), 없으면 예전처럼 붙임
    const st = (STATE && STATE.site) || {};
    const name = "떠나셈", url = "https://ddunasem.com", host = "ddunasem.com";
    if (!/─{10,}/.test(out[out.length - 1] || "")) out.push(RULE());   // 참고 자료 아래 구분선이 이미 있으면 한 번만
    out.push(P(`${esc(name)} 안내`, FS.body, "font-weight:bold;color:#1d2433"));
    // 소개·주소는 ddunasem 세션이 저장소 기준으로 확인해 준 내용 (2026-11-27)
    out.push(P(esc("떠나셈(ddunasem.com)은 전국 관광지·축제·전시·공연·맛집을 공공 자료로 모아 보여 주고, 장소마다 역사와 유래를 공식 자료 출처와 함께 싣는 여행 홈페이지입니다. 고른 장소로 여행 코스를 짜고 일정표를 인쇄할 수도 있습니다.")));
    const link = (u, t) => P(`<a href="${esc(u)}" style="color:#184f84">${esc(t)}</a> <span style="color:#666">${esc(u)}</span>`);
    out.push(link(url, "떠나셈 홈"), link("https://ddunasem.com/pick/", "명소 이야기"), link("https://ddunasem.com/course/", "여행 코스 추천"),
             link("https://ddunasem.com/#outing=food", "맛집 찾기"));   // 홈의 '맛집·식당' 카드 주소 (2026-11-29 실제 접속해 맛집 목록이 열리는 것 확인)
  }
  if (tags) out.push(P("<br>"), P(esc(tags), 15));
  // 연속된 문단은 스마트에디터 글 상자(se-component se-text) 하나로 묶음
  const html = []; let buf = [];
  const flush = () => { if (buf.length) html.push(`<div class="se-component se-text se-l-default"><div class="se-component-content"><div class="se-section se-section-text se-l-default"><div class="se-module se-module-text">${buf.join("")}</div></div></div></div>`); buf = []; };
  for (const x of out) { if (x.startsWith("<p ")) buf.push(x); else { flush(); html.push(x); } }
  flush();
  return `<div class="se-main-container">${html.join("")}</div>`;
}
async function copySmart(md) {
  const html = smartHtml(md);
  const plain = bodyPart(md).replace(/\*\*(.+?)\*\*/g, "$1").replace(/^>\s?/gm, "") + (refsPart(md) ? "\n\n" + refsPart(md) : "") + (sitePart(md) ? "\n\n" + sitePart(md) : "") + (dduPart(md) ? "\n\n" + dduPart(md) : "") + "\n\n" + tagsPart(md);
  // 복사 경로를 기록: A = 클립보드 API(만든 HTML 그대로), B = 대체 경로(브라우저가 서식을 다시 적음 → 결과가 다를 수 있음)
  let path = "A", ok = true;
  try {
    await navigator.clipboard.write([new ClipboardItem({ "text/html": new Blob([html], { type: "text/html" }), "text/plain": new Blob([plain], { type: "text/plain" }) })]);
  } catch {
    path = "B";
    const box = document.createElement("div"); box.contentEditable = "true"; box.style.cssText = "position:fixed;left:-9999px;top:0;color:#000"; box.innerHTML = html; document.body.appendChild(box);
    const r = document.createRange(); r.selectNodeContents(box); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    try { ok = document.execCommand("copy"); } catch { ok = false; } sel.removeAllRanges(); box.remove();
  }
  window.LAST_COPY = { path, html, at: new Date().toLocaleTimeString("ko-KR") };
  if (!ok) { toast("복사하지 못했어요 · 다시 눌러 주세요"); return; }
  toast(path === "A" ? "서식째 복사했어요 (경로 A) · 스마트에디터 본문에 붙여 넣으세요" : "복사했어요 (경로 B: 대체 방식이라 서식이 다르게 들어갈 수 있어요)");
}

/* ---------- 워드프레스(booknstudy.com) 글: 붙여 넣으면 바로 발행할 수 있게 (호규상 12/7 "내가 편집을 안해도 되도록 편집의 묘를 살려줄 것") ----------
   본문 = 블록 편집기가 그대로 블록으로 바꾸는 HTML(소제목 h2·h3, 표+자료 설명, 목록, 굵게, 출처 링크, 소제목 아래 이미지 자리)
   글 정보(제목·슬러그·요약문·카테고리·태그·대표 이미지)는 칸마다 따로 복사 */
function wpField(md, name) { const m = String(md || "").match(new RegExp("(?:^|\\n)■\\s*" + name + "[^:：\\n]*[:：]\\s*([^\\n]+)")); return m ? m[1].trim() : ""; }
function wpSection(md, name) { const t = String(md || ""), i = t.lastIndexOf("■ " + name); if (i < 0) return ""; const j = t.indexOf("■", i + 1); return t.slice(i, j > 0 ? j : t.length).split("\n").slice(1).join("\n").trim(); }
function wpInfo(md) {
  const t = String(md || "");
  const title = ((t.match(/추천 제목[^\n]*\n+\s*1\.\s*([^\n]+)/) || [])[1] || "").trim();
  const tags = (wpSection(t, "태그").match(/#[^\s#]+/g) || []).map(x => x.slice(1));
  const imgs = wpSection(t, "이미지 목록").split("\n").map(l => l.match(/^\s*\d+\.\s*(대표|본문)\s*\|(.+)$/)).filter(Boolean).map(m => {
    const f = k => ((m[2].match(new RegExp(k + "\\s*[:：]\\s*([^|]+)")) || [])[1] || "").trim();
    return { kind: m[1], file: f("파일명"), alt: f("alt"), where: f("위치") };
  });
  const rel = wpSection(t, "관련 글").split("\n").map(l => l.replace(/^\s*[-▪•]\s*/, "").trim()).filter(Boolean).map(l => {
    const u = (l.match(/https?:\/\/\S+/) || [])[0] || ""; return { title: l.replace(u, "").replace(/\s*[:–-]\s*(\(주소 확인 필요\))?\s*$/, "").trim(), url: u };
  });
  return { title, slug: wpField(t, "슬러그"), summary: wpField(t, "요약문"), cat: wpField(t, "카테고리").replace(/\s*\(카테고리 확인 필요\)/, ""),
           catUnsure: /카테고리 확인 필요/.test(wpField(t, "카테고리")), tags, imgs, rel,
           refs: wpSection(t, "참고한").split("\n").map(l => l.replace(/^\s*[-▪•]\s*/, "").trim()).filter(l => l && !/^\(/.test(l)) };
}
function wpBody(md) {  // [본문 시작] ~ 첫 '---' 또는 '■' 앞
  let t = String(md || ""); const s = t.indexOf("[본문 시작]"); if (s >= 0) t = t.slice(s + 7);
  const e = t.search(/\n\s*(?:-{3,}\s*\n|■)/); return (e >= 0 ? t.slice(0, e) : t).trim();
}
/* 워드프레스 글 포맷(호규상 2026-12-08 "2안 고고" — 정한 뒤 바꾸지 않음). 맨 위만 파격, 나머지는 같은 방식.
   맨 위: 짙은 남색 #16233B 띠 안에 '요약'(작은 하늘색 #9FB3D1 굵게) + 원고 '요약문'(흰 21px) — 요약문이 없으면 띠 없음
   본문(요즘IT 참고, 12/8 실측 16px·줄 간격 1.875·짙은 회색): 글자 17px #313131 · 줄 간격 1.85 · 문단 아래 30px / 소제목 검정 #111111 굵게 H3 24px(위 72px) · H4 19px(위 40px)
   굵게는 굵게만(색·형광펜 없음) / 표는 블록 기본(칸에 직접 style을 넣으면 워드프레스가 '잘못된 블록'으로 봄), '자료' 줄은 회색 글자 / 색·간격은 블록마다 직접(테마가 바뀌어도 같게) */
const WPF = { navy: "#16233B", label: "#9FB3D1", ink: "#313131", head: "#111111", sub: "#767676" };
function wpHtml(md, media) {  // media: {파일명: {id, url}} — 자동 올리기에서 올린 그림으로 이미지 블록을 채움(없으면 빈 칸)  // 워드프레스 블록 표기(<!-- wp:… -->)로: 블록 편집기가 변환 없이 그대로 블록으로 받음(표 설명·정렬·빈 이미지 블록까지 유지)
  const C = WPF, info = wpInfo(md), L = wpBody(md).replace(/\r/g, "").split("\n");
  const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  const blk = (name, attrs, inner) => `<!-- wp:${name}${attrs ? " " + JSON.stringify(attrs) : ""} -->\n${inner}\n<!-- /wp:${name} -->`;
  const SP = (t, b) => ({ margin: { top: t, bottom: b } });
  const GRAY = x => `<mark style="background-color:rgba(0,0,0,0);color:${C.sub}" class="has-inline-color">${x}</mark>`;
  const P = (x, small) => small
    ? blk("paragraph", { style: { typography: { fontSize: "14px", lineHeight: "1.6" }, color: { text: C.sub }, spacing: SP("0", "8px") } }, `<p class="has-text-color" style="color:${C.sub};margin-top:0;margin-bottom:8px;font-size:14px;line-height:1.6">${x}</p>`)
    : blk("paragraph", { style: { typography: { fontSize: "17px", lineHeight: "1.85" }, color: { text: C.ink }, spacing: SP("0", "30px") } }, `<p class="has-text-color" style="color:${C.ink};margin-top:0;margin-bottom:30px;font-size:17px;line-height:1.85">${x}</p>`);
  const H = (x, lv) => { const t = lv + 1, fs = t === 3 ? "24px" : "19px", mt = t === 3 ? "72px" : "40px", mb = t === 3 ? "20px" : "12px";  // 소제목 ## → H3, ### → H4(호규상 12/7 "소제목 크기 : H3")
    return blk("heading", { level: t, style: { color: { text: C.head }, typography: { fontSize: fs, fontWeight: "700", lineHeight: "1.45" }, spacing: SP(mt, mb) } },
      `<h${t} class="wp-block-heading has-text-color" style="color:${C.head};margin-top:${mt};margin-bottom:${mb};font-size:${fs};font-weight:700;line-height:1.45">${esc(x)}</h${t}>`); };
  const LIST = (items, ol) => blk("list", Object.assign(ol ? { ordered: true } : {}, { style: { typography: { fontSize: "17px", lineHeight: "1.85" }, color: { text: C.ink }, spacing: SP("0", "30px") } }),
    `<${ol ? "ol" : "ul"} class="wp-block-list has-text-color" style="color:${C.ink};margin-top:0;margin-bottom:30px;font-size:17px;line-height:1.85">${items.map(x => `<!-- wp:list-item -->\n<li>${x}</li>\n<!-- /wp:list-item -->`).join("")}</${ol ? "ol" : "ul"}>`);
  const IMG = x => { const m = media && media[x.file];
    return m ? blk("image", { id: m.id, sizeSlug: "large", linkDestination: "none" }, `<figure class="wp-block-image size-large"><img src="${esc(m.url)}" alt="${esc(x.alt)}" class="wp-image-${m.id}"/></figure>`)
      : blk("image", null, `<figure class="wp-block-image"><img alt="${esc(x.alt)}"/></figure>`); };  // 빈 이미지 블록 = 편집기에서 그 자리에 '업로드' 칸
  const TOP = sum => blk("group", { style: { color: { background: C.navy, text: "#FFFFFF" }, spacing: { padding: { top: "36px", bottom: "36px", left: "36px", right: "36px" }, margin: { top: "0", bottom: "40px" } } } },
    `<div class="wp-block-group has-text-color has-background" style="color:#FFFFFF;background-color:${C.navy};margin-top:0;margin-bottom:40px;padding-top:36px;padding-right:36px;padding-bottom:36px;padding-left:36px">`
    + blk("paragraph", { style: { typography: { fontSize: "14px", fontWeight: "700", letterSpacing: "0.08em" }, color: { text: C.label }, spacing: SP("0", "12px") } }, `<p class="has-text-color" style="color:${C.label};margin-top:0;margin-bottom:12px;font-size:14px;font-weight:700;letter-spacing:0.08em">요약</p>`)
    + "\n\n" + blk("paragraph", { style: { typography: { fontSize: "21px", lineHeight: "1.6" }, spacing: SP("0", "0") } }, `<p style="margin-top:0;margin-bottom:0;font-size:21px;line-height:1.6">${esc(sum)}</p>`) + `</div>`);
  const out = [], imgAt = {};
  if (info.summary) out.push(TOP(info.summary));  // 맨 위만 파격: 남색 띠 요약(호규상 12/8 "맨 위 부분만 파격을 주고 그 이후는 같은 방식으로", "2안 고고")
  info.imgs.filter(x => x.kind === "본문").forEach(x => { const k = x.where.replace(/\s*아래\s*$/, "").trim(); (imgAt[k] = imgAt[k] || []).push(x); });
  let pendingImg = null, i = 0;
  const flushImg = () => { if (pendingImg) { out.push(...pendingImg.map(IMG)); pendingImg = null; } };
  const isLi = (x, ol) => ol ? /^\d{1,2}[.)]\s/.test(x) : /^(?:[-*•▪]\s|▪)/.test(x);
  while (i < L.length) {
    const s = L[i].trim();
    if (!s) { i++; continue; }
    if (/^#{2,3}\s/.test(s)) {
      flushImg();
      const lv = s.startsWith("###") ? 3 : 2, h = s.replace(/^#{2,3}\s+/, "").replace(/\*\*/g, "").trim();
      out.push(H(h, lv));
      const key = Object.keys(imgAt).find(k => k && (k === h || h.includes(k) || k.includes(h)));
      if (key) { pendingImg = imgAt[key]; delete imgAt[key]; }
      i++; continue;
    }
    if (s.startsWith("|")) {
      const rows = []; let align = [];
      while (i < L.length && L[i].trim().startsWith("|")) { const c = L[i].trim().replace(/^\||\|$/g, "").split("|").map(x => x.trim());
        if (c.every(x => /^:?-{2,}:?$/.test(x))) align = c.map(x => /^:-+:$/.test(x) ? "center" : /-:$/.test(x) ? "right" : ""); else rows.push(c); i++; }
      let j = i; while (j < L.length && !L[j].trim()) j++;
      const cap = j < L.length && /^\(?\s*자료\s*[:：]/.test(L[j].trim()) ? (i = j + 1, L[j].trim()) : "";
      const cell = (c, k, tag) => `<${tag}${align[k] ? ` class="has-text-align-${align[k]}" data-align="${align[k]}"` : ""}>${inl(c)}</${tag}>`;
      out.push(blk("table", { hasFixedLayout: false }, `<figure class="wp-block-table"><table><thead><tr>${(rows[0] || []).map((c, k) => cell(c, k, "th")).join("")}</tr></thead><tbody>${rows.slice(1).map(r => `<tr>${r.map((c, k) => cell(c, k, "td")).join("")}</tr>`).join("")}</tbody></table>${cap ? `<figcaption class="wp-element-caption">${GRAY(inl(cap))}</figcaption>` : ""}</figure>`));
      continue;
    }
    if (isLi(s, true) || isLi(s, false)) {
      const ol = isLi(s, true), items = [];
      while (i < L.length) { const x = L[i].trim();
        if (!x) { let j = i + 1; while (j < L.length && !L[j].trim()) j++; if (j < L.length && isLi(L[j].trim(), ol)) { i = j; continue; } break; }
        if (isLi(x, ol)) { items.push(inl(x.replace(ol ? /^\d{1,2}[.)]\s+/ : /^(?:[-*•▪]\s*|▪\s*)/, ""))); i++; } else break; }
      out.push(LIST(items, ol));
      continue;
    }
    out.push(P(inl(s), /^\(\s*단위\s*[:：]/.test(s)));
    i++;
    flushImg();  // 이미지는 소제목 아래 첫 문단(그 소제목의 답) 바로 다음
  }
  flushImg();
  Object.values(imgAt).flat().forEach(x => out.push(IMG(x)));  // 위치를 못 찾은 이미지는 끝에 모아 둠
  const rel = info.rel.filter(r => r.url);
  if (rel.length) out.push(H("함께 보면 좋은 글", 2), LIST(rel.map(r => `<a href="${esc(r.url)}">${esc(r.title)}</a>`)));
  if (info.refs.length) out.push(H("참고 자료", 2), LIST(info.refs.map(l => { const u = (l.match(/https?:\/\/[^\s)]+/) || [])[0];
    const lab = esc(l.replace(u || "", "").replace(/\s*[:–-]\s*$/, "").trim()); return u ? `<a href="${esc(u)}" target="_blank" rel="noreferrer noopener">${lab}</a>` : lab; })));
  const ddu = (dduPart(md) || DDU_TEXT).split("\n").slice(1).map(l => l.trim()).filter(Boolean);  // 떠나셈 안내: 워드프레스는 모든 글 말미(호규상 2026-12-22 "워드프레스 글에도 항상 말미에 떠나셈 간접홍보를 할 것")
  if (ddu.length) {
    const intro = ddu.filter(l => !/^[-▪•]/.test(l)), links = ddu.filter(l => /^[-▪•]/.test(l)).map(l => l.replace(/^[-▪•]\s*/, ""));
    out.push(H("떠나셈 안내", 2), ...intro.map(l => P(inl(l))), LIST(links.map(l => { const u = (l.match(/https?:\/\/\S+/) || [])[0], lab = esc(l.replace(u || "", "").replace(/\s*[:：]\s*$/, "").trim());
      return u ? `<a href="${esc(u)}" target="_blank" rel="noreferrer noopener">${lab}</a>` : lab; })));
  }
  return out.join("\n\n");
}
async function copyWp(md) {
  const html = wpHtml(md);
  let ok = true;
  // 글자(text/plain)로만 복사: 브라우저가 HTML 복사본에서 <!-- wp: --> 표기를 지울 수 있고, 블록 편집기는 HTML이 있으면 HTML만 봄
  try { await navigator.clipboard.writeText(html); }
  catch { const ta = document.createElement("textarea"); ta.value = html; ta.style.cssText = "position:fixed;left:-9999px;top:0"; document.body.appendChild(ta); ta.select();
    try { ok = document.execCommand("copy"); } catch { ok = false; } ta.remove(); }
  toast(ok ? "워드프레스 본문을 복사했어요 · 블록 편집기 본문 첫 줄에 붙여 넣으면 소제목·표·목록·이미지 자리 블록으로 들어가요" : "복사하지 못했어요 · 다시 눌러 주세요");
}
function wpCardHTML(md) {
  const w = wpInfo(md), row = (k, v, warn = "") => `<div class="wp-row"><b>${k}</b><span>${esc(v || "(없음)")}${warn ? ` <em class="wp-warn">${esc(warn)}</em>` : ""}</span>${v ? `<button class="btn sm" type="button" data-wpcopy="${esc(v)}">복사</button>` : "<i></i>"}</div>`;
  const cover = w.imgs.find(x => x.kind === "대표");
  return `<section class="wp-card"><h3>워드프레스 글 정보 <small class="muted">칸마다 복사해 오른쪽 설정 칸에 붙여 넣기 · 본문의 빈 이미지 칸에 올린 뒤 alt를 대체 텍스트 칸에</small></h3>
    ${row("제목", w.title)}${row("슬러그", w.slug)}${row("요약문", w.summary, w.summary ? `${[...w.summary].length}자` : "")}
    ${row("카테고리", w.cat, w.catUnsure ? "사이트에 있는 이름인지 확인 필요" : "")}${row("태그", w.tags.join(", "))}
    ${cover ? row("대표 이미지", cover.file, "맨 위 대표") + row("대표 alt", cover.alt) : ""}
    ${w.imgs.filter(x => x.kind === "본문").map((x, k) => row(`본문 이미지 ${k + 1}`, x.file, x.where) + row(`본문 ${k + 1} alt`, x.alt)).join("")}
    ${w.rel.some(r => !r.url) ? `<p class="wp-warn">관련 글 주소를 사이트에서 찾지 못해 본문에 넣지 않았어요: ${esc(w.rel.filter(r => !r.url).map(r => r.title).join(" · "))}</p>` : ""}
  </section>`;
}
document.addEventListener("click", e => { const b = e.target.closest("[data-wpcopy]"); if (b) copy(b.dataset.wpcopy); });

/* ---------- 워드프레스 자동 올리기(호규상 12/15 "글과 그림을 자동으로 제작해야지", "생성된 걸 자동등재 하라고", "플래너에서 워드프래스에 지정 카테고리에 태그와 함께 저장", "처음부터 공개 발행")
   ① 그림 지시문마다 Antigravity로 그림(서버) ② 카드에 붙여 넣을 때와 같은 다듬기(wmCropLead → wpImgBlob: 흰 띠 자르기·WebP·파일명)
   ③ 사이트에 그림 올리기(alt 포함) ④ 본문(wpHtml, 이미지 칸을 올린 그림으로) + 제목·슬러그·요약문·카테고리(사이트에 있는 이름만)·태그·대표 이미지로 글 올리기 */
const WPRUN = {};  // 초안 id → {stage, error, done}
function wpRunSay(did, o) { WPRUN[did] = { ...(WPRUN[did] || {}), ...o }; const box = document.getElementById("wpAutoBox"); if (box && DRAFT && DRAFT.id === did) box.outerHTML = wpAutoBoxHTML(DRAFT); }
function wpAutoBoxHTML(d) {
  const w = STATE.wp || {}, r = WPRUN[d.id] || {}, p = d.wp_post;
  const ready = w.site && w.user && w.has_pw;
  const line = p ? `<b>${p.status === "publish" ? "발행됨" : "임시글로 저장됨"}</b> · ${esc(fmtTime(p.at))}${p.link ? ` · <a href="${esc(p.link)}" target="_blank" rel="noopener">글 열기 ↗</a>` : ""}${p.already ? " · 같은 글이 이미 있어 다시 올리지 않음" : ""}${(p.cat_missing || []).length ? ` <em class="wp-warn">카테고리 '${esc(p.cat_missing.join(", "))}'가 사이트에 없어 미분류로 올라감</em>` : ""}`
    : r.stage ? esc(r.stage) : r.error ? `<em class="wp-warn">${esc(r.error)}</em>` : ready ? "아직 올리지 않았어요" : "설정 → AI 글쓰기 → 워드프레스 자동 올리기에 사이트·사용자 이름·애플리케이션 비밀번호를 넣어 주세요";
  return `<div class="wp-auto" id="wpAutoBox"><b>워드프레스 자동 올리기</b><span class="muted">${line}</span>${ready && !p && !r.stage ? `<button class="btn dark sm" type="button" data-wpauto="${esc(d.id)}">그림 만들고 올리기</button>` : ""}</div>`;
}
const blobUrl = b => new Promise((ok, no) => { const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = no; f.readAsDataURL(b); });
const loadImg = src => new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = () => no(new Error("그림을 열지 못했어요")); im.src = src; });
// 그림이 다 될 때까지 기다림. Antigravity 그림 한도(429)에 걸리면 서버가 풀리는 시각에 이어서 만들므로 그때까지 기다림(추가 요금 없음 · 호규상 12/16)
async function genimgWait(did, g, say) {
  while (g.running || g.wait_until) {
    const t = g.wait_until ? new Date(g.wait_until * 1000) : null;
    if (t) wpRunSay(did, { stage: `Antigravity 그림 한도에 걸려 ${t.getHours()}:${String(t.getMinutes()).padStart(2, "0")}에 이어서 만들어요 · ${Object.keys(g.files).length}/${g.total}장 완료` });
    else if (say) wpRunSay(did, { stage: `그림 만드는 중 ${Object.keys(g.files).length}/${g.total} · ${g.seconds}초` });
    await new Promise(r => setTimeout(r, t ? 30000 : 4000));
    g = await api("/api/genimg/" + did);
  }
  return g;
}
async function wpAutoRun(did) {
  if (WPRUN[did]?.stage) return;
  try {
    let d = await api("/api/drafts/" + did);
    if (d.wp_post) return;
    // 올리기 전 확인(허브 COMMON_RULES 21번): 분류·연재·겹침·되풀이·AI 말투 중 하나라도 걸리면 그림을 만들기 전에 멈추고 이유를 보임
    wpRunSay(did, { stage: "올리기 전 확인 중(분류·연재·겹침)", error: "" });
    { const i0 = wpInfo(d.text), pc = await api("/api/precheck", { draft_id: did, wp: true, title: i0.title || d.title || d.keyword, cat: i0.cat });
      if (pc.error) throw new Error(pc.error);
      if (pc.issues?.length) throw new Error("올리기 전 확인에서 걸려 멈췄어요 · " + pc.issues.join(" / ")); }
    const ps = imagePrompts(d.text);
    // 그림 카드에 직접 넣어 이미 사이트에 올린 그림(wp_media)은 다시 만들거나 올리지 않음(서버 genimg도 그 번호를 건너뜀)
    const had = {}; for (const [n, m] of Object.entries(d.wp_media || {})) if (m && Number.isInteger(m.i)) had[m.i] = { ...m, name: n };
    const need = ps.map((_, i) => i).filter(i => !had[i]);
    wpRunSay(did, { stage: `그림 만드는 중 0/${need.length}`, error: "" });
    let g = need.length ? await api("/api/genimg/" + did, {}) : { files: {}, total: 0 };
    g = await genimgWait(did, g, true);
    if (need.some(i => !g.files[i])) throw new Error("그림을 다 만들지 못했어요" + (g.error ? ": " + g.error : ""));
    // 손으로 붙여 넣을 때와 같은 다듬기를 거쳐 워터마크가 보이지 않는 그림만 올림(호규상 12/15 "잘라서 붙여서 올릴 때 처럼 안보이는 방식으로 처리하는 프로세스를 거쳐서")
    // 여행·맛집 = 흰 테두리 다시 맞추기(사진만 잘라 매트를 새로 그림), 그 밖 = 맨 아래 흰 띠(워터마크 자리)를 통째로 잘라 냄.
    // 흰 띠를 안 그렸거나 얇아 워터마크 자리가 남으면 그 그림만 다시 만들고(2번까지), 그래도 남으면 글을 올리지 않고 멈춤.
    const matOn = (d.img_format || guessImg(d.keyword || "", d.style || "")) === "travel";
    const shape = async (i) => {
      const img = await loadImg(`/api/genimg/${encodeURIComponent(did)}/${g.files[i]}?t=${Date.now()}`);
      if (matOn) return { r: await rematImage(img, captionOf(ps[i].prompt)), clean: true };
      const fin = wmFinal(ps[i].prompt);
      if (!fin) throw new Error(`그림 #${i + 1} 지시문에 맨 아래 흰 띠 문장이 없어 워터마크를 자를 수 없어요 · 초안 '전체 수정 → 이미지 프롬프트 전체 새로 쓰기' 뒤 다시 눌러 주세요`);
      const texts = figTexts(ps[i].glyph); await figFonts(texts);
      const r = wmCropLead(img, fin, i === 0, { texts });
      return { r, clean: r.wmOk && !r.busy };
    };
    const shaped = [];  // 모든 그림을 먼저 다듬어 확인한 뒤에 올림(중간에 멈추면 사이트 미디어에 반쪽만 남지 않게)
    for (let i = 0; i < ps.length; i++) {
      if (had[i]) { shaped.push(null); continue; }
      wpRunSay(did, { stage: `그림 다듬는 중 ${i + 1}/${ps.length}` });
      let s = await shape(i);
      for (let k = 0; !s.clean && k < 2; k++) {
        wpRunSay(did, { stage: `그림 #${i + 1} 워터마크 자리가 남아 다시 만드는 중(${k + 1}/2)` });
        g = await genimgWait(did, await api("/api/genimg/" + did, { redo_one: i }), false);
        if (!g.files[i]) throw new Error(`그림 #${i + 1}을 다시 만들지 못했어요` + (g.error ? ": " + g.error : ""));
        s = await shape(i);
      }
      if (!s.clean) throw new Error(`그림 #${i + 1}의 워터마크 자리를 자르지 못해 글을 올리지 않았어요(흰 띠 ${s.r.src?.band ?? 0}px) · 다시 누르면 그 그림을 새로 만들어 봐요`);
      shaped.push(s.r);
    }
    const media = {}; let featured = 0;
    for (let i = 0; i < ps.length; i++) {
      if (had[i]) { const it = wpInfo(d.text).imgs[i] || {}; media[it.file || had[i].name] = had[i]; if ((it.kind ? it.kind === "대표" : i === 0) && !featured) featured = had[i].id; continue; }
      wpRunSay(did, { stage: `그림 올리는 중 ${i + 1}/${ps.length}` });
      const { blob, name, lead, it } = await wpImgBlob(d.text, i, shaped[i]);
      const up = await api("/api/wp/media", { data: await blobUrl(blob), name, alt: it.alt || "" });
      media[it.file || name] = up; if (lead && !featured) featured = up.id;
    }
    wpRunSay(did, { stage: "글 올리는 중" });
    const info = wpInfo(d.text);
    await api("/api/wp/post", { draft_id: did, title: info.title || d.title || d.keyword, content: wpHtml(d.text, media), slug: info.slug, excerpt: info.summary, cat: info.cat, tags: info.tags, featured });
    WPRUN[did] = {};
    d = await api("/api/drafts/" + did); if (DRAFT && DRAFT.id === did) DRAFT = d;
    DRAFTS = await api("/api/drafts");
    wpRunSay(did, {}); toast(`‘${d.title || d.keyword}’ 워드프레스에 ${d.wp_post?.status === "publish" ? "발행" : "저장"}했어요`);
  } catch (err) { WPRUN[did] = { error: "올리지 못했어요: " + err.message, tries: (WPRUN[did]?.tries || 0) + 1 }; wpRunSay(did, {}); }
}
document.addEventListener("click", e => { const b = e.target.closest("[data-wpauto]"); if (b) wpAutoRun(b.dataset.wpauto); });
// 워드프레스 초안 → 네이버 블로그 초안(새 초안으로 따로, 원래 초안은 그대로 · 호규상 12/15 "워드프레스용으로 제작된 글을 다시 네이버 블로그용으로 전환하는 옵션")
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-tonaver]"); if (!b) return;
  const d = DRAFT && DRAFT.id === b.dataset.tonaver ? DRAFT : await api("/api/drafts/" + b.dataset.tonaver);
  const kw = d.keyword || d.title || "워드프레스 글";
  await writeDraft({ id: "tn-" + Date.now(), keyword: kw, topic: d.topic || "", brief: { titles: [wpInfo(d.text).title || d.title || kw] }, metrics: {}, src: {},
                     rewrite_source: String(d.text || "").slice(0, 20000), from_wp: d.id, style: guessStyle(kw, d.topic || ""), img_format: d.img_format || "" }, b);
});
// 자동: 비밀번호를 넣은 뒤 새로 쓴 워드프레스 초안(24시간 안)을 차례로 — 집·회사 둘 다 켜져 있으면 AI 맡은 PC 한 대만, 같은 슬러그 글이 사이트에 있으면 서버가 다시 올리지 않음
let WP_TICKING = false;
async function wpAutoTick() {
  const w = STATE.wp || {};
  if (WP_TICKING || !w.auto || !w.has_pw || !w.lead || !w.since) return;
  WP_TICKING = true;
  try {
    const list = await api("/api/drafts"), now = Date.now();
    for (const d of list) {
      // 그림 카드로 손수 올리는 중인 초안(wp_media 있음)은 자동이 건드리지 않음 — 다 모이면 그 카드가 바로 발행함
      if (d.style !== "wp" || d.wp_post || d.wp_media || d.img_state === "pending" || (WPRUN[d.id]?.tries || 0) >= 2) continue;
      const t = Date.parse(d.created_at || ""); if (!(t >= Date.parse(w.since)) || now - t > 864e5) continue;
      await wpAutoRun(d.id);
    }
  } catch {} finally { WP_TICKING = false; }
}
setInterval(wpAutoTick, 90000);

/* ---------- 내 문체 학습 ---------- */
async function loadVoice() {
  try {
    const v = await api("/api/voice");
    if (document.activeElement !== $("#voiceProfile")) $("#voiceProfile").value = v.profile || "";
    $("#voiceState").className = "keystate" + (v.profile ? " ok" : "");
    $("#voiceState").textContent = v.job.running ? `학습 중… ${v.job.seconds}초` : v.job.error ? v.job.error : v.profile ? "적용 중" : "아직 없음";
    return v;
  } catch {}
}
// 통합 허브 콘텐츠 장부: 불러오면 추천 점수에서 겹치는 주제를 거름
async function loadLedgerMeta() {
  try { const d = await api("/api/ledger");
    $("#ledgerMeta").textContent = d.public ? `허브 장부 ${d.public}줄을 자동으로 받아 겹침을 봐요${d.n ? ` · 직접 불러온 ${d.n}줄도 함께` : ""} · 7일 안 같은 대상은 추천에서 크게 낮춰요`
      : d.n ? `${d.n}줄 · 가장 최근 ${d.latest} · ${fmtTime(d.imported_at)} 불러옴 · 7일 안 같은 대상은 추천에서 크게 낮춰요`
      : `허브 장부를 받지 못했어요${d.public_error ? `(${d.public_error})` : ""} · 인터넷 연결을 확인하거나 ledger.csv를 직접 불러오세요`; } catch {}
}
if ($("#ledgerFile")) {
  loadLedgerMeta();
  $("#ledgerFile").onchange = async e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    try { const d = await api("/api/ledger/import", { csv: await f.text() }); await loadLedgerMeta(); toast(`콘텐츠 장부 ${d.n}줄을 불러왔어요 · 다음 추천부터 반영돼요`); }
    catch (err) { toast(err.message); } };
}
if ($("#voiceLoad")) {
  $("#voiceLoad").onclick = async () => {
    const b = $("#voiceLoad"); b.disabled = true; b.textContent = "불러오는 중…";
    try {
      if ($("#blogId").value.trim() !== (STATE.learn?.blog_id || "")) STATE = await api("/api/prefs", { blog_id: $("#blogId").value.trim() });
      const r = await api("/api/myblog", {});
      const posts = (r.posts || []).slice(0, 20);
      $("#voiceList").innerHTML = posts.length ? posts.map((p, i) => `<label class="voice-item"><input type="checkbox" value="${esc(p.link)}" ${i < 5 ? "checked" : ""}><span>${esc(p.title)}</span><small>${esc(p.date || "")}</small></label>`).join("")
        : `<p class="muted" style="font-size:13px">${esc(r.error || "글을 찾지 못했어요. 블로그 ID를 확인해 주세요.")}</p>`;
    } catch (err) { toast(err.message); }
    finally { b.disabled = false; b.textContent = "내 글 불러오기"; }
  };
  $("#voiceLearn").onclick = async () => {
    const urls = [...$$("#voiceList input:checked").map(x => x.value), ...$("#voiceUrls").value.split("\n").map(s => s.trim()).filter(s => /blog\.naver\.com/.test(s))];
    if (urls.length < 2) { toast("반응이 좋았던 내 글을 2편 이상 골라 주세요"); return; }
    try {
      await api("/api/voice", { learn: true, urls });
      toast(`글 ${urls.length}편을 읽고 문체를 학습하는 중이에요 (1~3분)`);
      for (let k = 0; k < 120; k++) { await new Promise(r => setTimeout(r, 3000)); const v = await loadVoice(); if (v && !v.job.running) { toast(v.job.error || "문체 학습이 끝났어요 · 다음 초안부터 내 문체로 써요"); break; } }
    } catch (err) { toast(err.message); }
  };
  $("#voiceSave").onclick = async () => { await api("/api/voice", { profile: $("#voiceProfile").value }); await loadVoice(); toast("문체 프로필을 저장했어요"); };
  $("#voiceClear").onclick = async () => { if (!confirm("학습한 문체를 지울까요?")) return; await api("/api/voice", { profile: "" }); await loadVoice(); toast("지웠어요 · 작가 지침의 문체로 써요"); };
}
document.addEventListener("click", e => { if (e.target.closest('[data-tab="settings"]')) setTimeout(loadVoice, 100); });

/* ---------- 이미 쓴 글 고치기: 블로그 글 주소만 넣어도 읽어 옴 ---------- */
if ($("#rwSource")) $("#rwSource").addEventListener("blur", async () => {
  const v = $("#rwSource").value.trim();
  if (/^https?:\/\/\S+$/.test(v) && !/^https?:\/\/(m\.)?blog\.naver\.com\//.test(v)) { toast("네이버 블로그 주소만 자동으로 읽어요. ChatGPT 공유 링크 같은 다른 주소는 AI가 열 수 없으니, 그 페이지의 글을 복사해 붙여 넣어 주세요"); return; }
  if (!/^https?:\/\/(m\.)?blog\.naver\.com\/\S+$/.test(v)) return;
  toast("블로그 글을 읽어 오는 중…");
  try { const p = await api("/api/naver/post", { url: v }); $("#rwSource").value = `${p.title}\n\n${p.text}`; toast(`‘${p.title.slice(0, 20)}’ 글을 읽어 왔어요 (${p.stats.chars.toLocaleString()}자)`); }
  catch (err) { toast(err.message); }
});


/* ---------- Antigravity 설치·로그인 버튼 ---------- */
if ($("#agyInstall")) {
  const st = t => { $("#agyState").textContent = t; };
  $("#agyInstall").onclick = async () => {
    const b = $("#agyInstall"); b.disabled = true; st("설치 중… (1~3분, 이 화면을 닫지 마세요)");
    try {
      await api("/api/agy/install", {});
      for (let i = 0; i < 300; i++) {
        await new Promise(r => setTimeout(r, 2000));
        const s = await api("/api/agy/install");
        if (!s.running) {
          if (s.ok) { st("설치 완료 ✓ 이제 ② 구글 로그인 창 열기를 누르세요"); STATE = await api("/api/state"); $("#aiCheck")?.click(); }
          else { st("설치하지 못했어요"); alert("설치하지 못했어요.\n\n" + (s.log || "") + "\n\n회사 보안 정책으로 막혔을 수 있어요. 그럴 때는 위에서 '직접 붙여넣기'를 고르세요."); }
          break;
        }
      }
    } catch (e) { st(e.message); }
    finally { b.disabled = false; }
  };
  if ($("#agyImgTest")) $("#agyImgTest").onclick = async () => {
    const b = $("#agyImgTest"), s2 = t => { $("#agyImgState").textContent = t; }, out = $("#agyImgOut");
    b.disabled = true; out.hidden = true; s2("시험 중… (1~5분, 이 화면을 닫지 마세요)");
    try {
      await api("/api/agy/imagetest", {});
      for (let i = 0; i < 400; i++) {
        await new Promise(r => setTimeout(r, 3000));
        const j = await api("/api/agy/imagetest");
        if (j.running) { s2(`시험 중… ${j.seconds}초`); continue; }
        if (j.error) { s2("시험하지 못했어요: " + j.error); break; }
        const r = j.result || {};
        if (r.ok) {
          s2(`성공 ✓ ${r.seconds}초 만에 그림 파일을 만들었어요${r.elsewhere ? " (시험 폴더가 아니라 Antigravity 작업 폴더에 저장됨)" : ""} · 이 화면을 캡처해 Claude에게 보내 주세요`);
          out.innerHTML = `<img alt="시험 그림" style="max-width:240px;border:1px solid var(--line,#ddd)"><p class="muted" style="font-size:12px"></p>`;
          out.querySelector("img").src = r.preview || ""; out.querySelector("p").textContent = r.files.join(", ") + (r.reply ? "\nAntigravity 답: " + r.reply : "");
        } else {
          s2("그림 파일이 만들어지지 않았어요 · 아래 답을 캡처해 Claude에게 보내 주세요");
          out.innerHTML = `<pre style="white-space:pre-wrap;font-size:12px;max-height:220px;overflow:auto"></pre>`;
          out.querySelector("pre").textContent = "Antigravity 답: " + (r.reply || "(없음)") + (r.error ? "\n\n오류: " + r.error : "");
        }
        out.hidden = false; break;
      }
    } catch (e) { s2(e.message); }
    finally { b.disabled = false; }
  };
  $("#agyLogin").onclick = async () => {
    try { await api("/api/agy/login", {}); st("검은 창이 열렸어요 · 구글 로그인을 마친 뒤 그 창을 닫고 [AI 연결 확인]을 누르세요"); }
    catch (e) { st(e.message); }
  };
}


/* ---------- 오늘의 글 계획 ---------- */
let PLAN_TEXT = "";
function planShow(md) {
  PLAN_TEXT = md || "";
  $("#planOut").innerHTML = PLAN_TEXT ? draftMd(PLAN_TEXT.replace(/^#{3,}\s+/gm, "## ")) : `<p class="muted">아직 만든 계획이 없어요.</p>`;
  $("#planWrite").disabled = !PLAN_TEXT;
}
function planPick(md) {  // 계획에서 메인 키워드·주제·포맷·추천 제목 뽑기
  const g = re => ((md.match(re) || [])[1] || "").replace(/\*\*/g, "").trim();
  const kw = g(/메인 키워드\s*[:：]\s*([^\n/]+)/) || g(/주제\s*[:：]\s*([^\n]+)/);
  const fmt = g(/포맷\s*[:：]\s*\[?\s*(\d)/);
  const star = g(/^[-*]\s*★\s*([^\n]+)/m) || g(/([^\n]*★[^\n]*)/);
  return { kw: kw.replace(/[()（）]/g, "").slice(0, 40), style: { "1": "info", "2": "essay", "3": "deal" }[fmt] || "", title: star.replace("★", "").trim() };
}
async function planLoad() {
  try {
    const s = await api("/api/plan");
    if (document.activeElement !== $("#planGuide")) $("#planGuide").value = s.guide || "";
    $("#planState").textContent = s.running ? `만드는 중… ${s.seconds}초` : s.error ? s.error : s.at ? `${s.at} 만든 계획` : "";
    if (!s.running && s.text && s.text !== PLAN_TEXT) planShow(s.text);
    return s;
  } catch (e) { $("#planState").textContent = e.message; }
}
if ($("#planBtn")) {
  $("#planBtn").onclick = async () => { openDialog($("#planDialog")); await planLoad(); };
  $("#planRun").onclick = async () => {
    try { await api("/api/plan", {}); } catch (e) { $("#planState").textContent = e.message; return; }
    $("#planRun").disabled = true;
    for (let i = 0; i < 450; i++) {
      await new Promise(r => setTimeout(r, 2000));
      const s = await planLoad(); if (!s || !s.running) break;
    }
    $("#planRun").disabled = false;
  };
  $("#planCopy").onclick = async () => { const r = await api("/api/plan", { prompt: true }); copy(r.prompt); toast("요청문을 복사했어요 · Gemini에 붙여 넣고, 답변은 아래 '붙여넣기 방식' 칸에 넣으세요"); };
  $("#planPasteGo").onclick = () => { const t = $("#planPaste").value.trim(); if (t) planShow(t); };
  $("#planGuideSave").onclick = async () => { await api("/api/plan", { guide: $("#planGuide").value }); toast("계획 지침을 저장했어요"); };
  $("#planGuideReset").onclick = async () => { if (!confirm("기본 계획 지침으로 되돌릴까요?")) return; const r = await api("/api/plan", { guide: "" }); $("#planGuide").value = r.guide; toast("기본 지침으로 되돌렸어요"); };
  $("#planWrite").onclick = () => {
    const p = planPick(PLAN_TEXT);
    $("#planDialog").close();
    openPlan(null, { keyword: p.kw, style: p.style, from: "오늘의 글 계획",
      note: (p.title ? `제목: ${p.title}\n` : "") + "아래 '오늘의 글 계획'의 주제·목차·핵심 데이터(출처·기준일)를 따라 쓰세요. (미확인) 수치는 공식 출처로 다시 확인하고, 확인 못 하면 쓰지 마세요.\n\n" + PLAN_TEXT.slice(0, 6000) });
  };
}


/* ---------- 매일 아침 글 5편(네이버 3: 상시 2·생활 정보 + 워드프레스 2: 상시·이슈 심층, 호규상 12/9·12/20·12/28) ---------- */
if ($("#morningOn")) {
  $("#morningOn").onchange = async e => { STATE = await api("/api/prefs", { morning_drafts: e.target.checked }); renderAuto(); toast(e.target.checked ? `매일 ${$("#morningTime").value}에 상시 3 · 생활 정보 1 · 이슈 심층 1편을 써 둘게요` : "아침 글 쓰기를 껐어요"); };
  $("#morningTime").onchange = async e => { STATE = await api("/api/prefs", { morning_time: e.target.value }); renderAuto(); toast(`매일 ${e.target.value}에 써 둘게요`); };
  $("#morningRun").onclick = async () => {
    try { await api("/api/morning/run", {}); toast("아침 글 5편을 고르는 중이에요 · 초안은 순서대로 써서 초안 탭에 넣어요(네이버 3 + 워드프레스 2)"); }
    catch (e) { toast(e.message); }
    setTimeout(async () => { STATE = await api("/api/state"); renderAuto(); }, 4000);
  };
}

/* 진행 알림 띠 위치: 위 메뉴 높이만큼 아래에 */
function setAppbarH() { const h = $(".appbar")?.getBoundingClientRect().height || 64; document.documentElement.style.setProperty("--appbar-h", Math.round(h) + "px"); }
setAppbarH(); addEventListener("resize", setAppbarH);

// 더보기 메뉴: 열 때 화면에 남은 높이만큼만 (낮은 화면에서 아래로 잘리지 않게, 넘치면 메뉴 안에서 스크롤)
document.addEventListener("toggle", e => {
  const d = e.target; if (!d.classList || !d.classList.contains("dv-more") || !d.open) return;
  const m = d.querySelector(".dv-menu"); if (!m) return;
  m.style.maxHeight = ""; const top = m.getBoundingClientRect().top;
  m.style.maxHeight = Math.max(160, Math.floor(innerHeight - top - 12)) + "px";
}, true);

/* ---------- 지수 글감 (INDEX MASTER → 네이버 블로그 「지수」 카테고리) ---------- */
let IX = { items: [], imported_at: "" }, IX_SEL = null;
async function loadIndexTopics() {
  try { IX = await api("/api/index/topics"); } catch { IX = { items: [], imported_at: "" }; }
  const cats = [...new Set(IX.items.map(x => x.cat).filter(Boolean))];
  const cur = $("#ixCat").value;
  $("#ixCat").innerHTML = `<option value="">전체 분류</option>` + cats.map(c => `<option ${c === cur ? "selected" : ""}>${esc(c)}</option>`).join("");
  renderIndexTopics();
}
function renderIndexTopics() {
  const q = $("#ixSearch").value.trim().toLowerCase(), cat = $("#ixCat").value, fresh = $("#ixFresh").checked;
  const all = IX.items || [];
  const list = all.filter(x => (!cat || x.cat === cat) && (!fresh || (!x.posted && !x.drafted))
    && (!q || `${x.name} ${x.name_en} ${x.org} ${x.hook} ${x.summary} ${x.tags}`.toLowerCase().includes(q)));
  const left = all.filter(x => !x.posted && !x.drafted).length;
  $("#ixMeta").textContent = all.length ? `${all.length}개 중 안 쓴 글감 ${left}개 · ${fmtTime(IX.imported_at)} 불러옴` : "아직 불러온 목록이 없어요 — INDEX MASTER가 보낸 index_master.csv를 불러오세요";
  $("#ixList").innerHTML = list.slice(0, 200).map(x => `<button type="button" class="ix-row${IX_SEL && IX_SEL.id === x.id ? " on" : ""}" data-ix="${esc(x.id)}">
      <b>${esc(x.name)}</b><span class="ix-org">${esc(x.org || "")}</span><span class="ix-cat">${esc(x.cat || "")}</span>
      <span class="ix-hook">${esc(x.hook || x.summary || "")}</span>${x.posted ? `<i class="ix-tag">발행 ${esc(x.posted)}</i>` : x.drafted ? `<i class="ix-tag">초안 있음</i>` : ""}</button>`).join("")
    || `<p class="muted" style="padding:12px">${all.length ? "조건에 맞는 글감이 없어요" : "목록을 불러오면 여기에 글감이 나와요"}</p>`;
  const s = IX_SEL;
  $("#ixPick").hidden = !s;
  if (s) $("#ixPick").innerHTML = `<b>${esc(s.name)}</b>${s.name_en ? ` <small>${esc(s.name_en)}</small>` : ""}<p>${esc(s.summary || "")}</p>
    <p class="muted">발표: ${esc(s.org || "확인 필요")} · 주기: ${esc(s.cycle || "확인 필요")} · 신뢰도: ${esc(s.conf || "-")}${s.url ? ` · <a href="${esc(s.url)}" target="_blank" rel="noopener">원본 링크</a>` : ""}</p>
    ${s.hook ? `<p>글의 각도: ${esc(s.hook)}</p>` : ""}`;
}
if ($("#wIndexBox")) {
  $("#ixSearch").addEventListener("input", renderIndexTopics);
  $("#ixCat").onchange = renderIndexTopics; $("#ixFresh").onchange = renderIndexTopics;
  $("#ixList").addEventListener("click", e => { const b = e.target.closest("[data-ix]"); if (!b) return; IX_SEL = IX.items.find(x => x.id === b.dataset.ix) || null; renderIndexTopics(); });
  $("#ixFile").onchange = async e => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    try { IX = await api("/api/index/import", { csv: await f.text() }); IX_SEL = null; await loadIndexTopics(); toast(`INDEX MASTER 글감 ${IX.items.length}개를 불러왔어요`); }
    catch (err) { toast(err.message); }
  };
}
// 붙여 넣기 칸(새 글 창 하나 · 호규상 11/30 "다른 섹션에서 블로그용 글을 작성하면 … 초안 쓰기에 갖다 붙이면 몇 가지 필수적인 옵션을 내가 선택하게 하고 바로 거기서 글을 작성")
// INDEX MASTER 파일 전체를 넣어도 A칸(첫 코드 블록)만 요청문으로 씀, 글감 ID는 파일 전체에서 찾음. 원고면 그대로.
let IX_FILE_IDS = [], PASTE_AUTO = {};  // PASTE_AUTO: 프로그램이 마지막으로 골라 둔 값(사용자가 바꾼 칸은 다시 덮지 않음)
function parseIndexRequest(raw) {
  raw = (raw || "").replace(/\r/g, "");
  const a = raw.includes("## A.") ? raw.split("## A.")[1].split(/\n## [B-Z]\./)[0] : raw;
  const fence = raw.includes("## A.") ? a.match(/```[^\n]*\n([\s\S]*?)```/) : null;
  const req = (fence ? fence[1] : a).trim();
  const line = rx => ((req.match(rx) || [])[1] || "").trim();
  const head = (req.match(/^#\s+(.+)$/m) || [])[1] || "";
  const first = (req.split("\n").map(s => s.trim()).find(s => s && s.length <= 60 && !/^[\[■#※\-|>`]/.test(s)) || "");
  const kw0 = line(/\[메인 키워드\]\s*([^\n]+)/) || line(/메인 키워드\s*[:：]\s*([^\n]+)/) || line(/(?:^|\n)\s*(?:키워드|검색어)\s*[:：]\s*([^\n]+)/);
  const title = (line(/(?:^|\n)\s*제목\s*[:：]\s*([^\n]+)/) || head.trim() || first).replace(/[「」『』*]/g, "").trim();
  const kw = (kw0 || title.split(/[,，:：]|\s[—–-]\s/)[0]).replace(/[「」『』*]/g, "").trim();  // 원고 제목이면 쉼표·쌍점 앞까지(검색어 길이)
  const kind = line(/\[글 종류\]\s*([^\n]+)/) || line(/(?:^|\n)\s*글 종류\s*[:：]\s*([^\n]+)/);
  // 원고 머리의 발행 메모에 적힌 카테고리(「교육」 카테고리·「혜택」·「알뜰 딜」 코너 — naver blog 원고 꼴)
  const named = ((raw.match(/(?:발행[^\n]*?|카테고리\s*[:：]?\s*)「([^」\n]{1,8})」/) || [])[1] || "").trim();
  const dealMark = /쇼핑\s?커넥트|대가성|알뜰 딜/.test(raw.slice(0, 3000));
  const style = /연예/.test(kind) ? "ent" : /문화/.test(kind) ? "culture" : /읽을거리/.test(kind) ? "essay" : /할인|구매/.test(kind) ? "deal" : /서술|정보/.test(kind) ? "info"
    : dealMark ? "deal" : /혜택|교육|지수|금리|대출|세금/.test(named) ? "info" : /연예/.test(named) ? "ent" : /문화/.test(named) ? "culture" : guessStyle(kw);
  const ids = [...new Set([...IX_FILE_IDS, ...(raw.match(/\b[A-Z]{2,5}-\d{3}\b/g) || [])])];
  const known = ids.filter(id => (IX.items || []).some(x => x.id === id));
  const isIndex = !!ids.length || /INDEX MASTER|「지수」|\[확인된 데이터/.test(raw);
  const cat = isIndex ? "지수" : named || (/대학|입시|수능|학원|학교|교육|등급컷|모의고사/.test(kw) ? "교육" : style === "culture" ? "문화" : style === "ent" ? "연예" : "");
  const lead = /가로\s*(일러스트\s*)?지도|일러스트\s*지도|illustrated (travel )?map/i.test(raw) ? "map" : "";
  return { req, kw, title, kind, style, ids, known, isIndex, cat, img: guessImg(kw, style), lead, data: /\[확인된 데이터/.test(req) };
}
const STYLE_KO = { info: "서술형", essay: "정보형", culture: "문화", ent: "연예", deal: "할인·구매형", wp: "워드프레스" };
const LEAD_KO = { "": "표지(기본)", map: "가로 지도" };
const segVal = (id, key) => $(`#${id} [aria-checked=true]`)?.dataset[key] || "";
// 카테고리 줄 다섯째 칸: 원고가 적은 카테고리가 지수·교육·문화 밖이면(예: 혜택·알뜰 딜) 그 이름으로 버튼을 만듦(격자는 5칸 그대로)
function setCatExtra(name) {
  const seg = $("#wCat"); if (!seg) return;
  const fixed = ["", "지수", "교육", "문화"], slot = seg.children[4];
  const want = name && !fixed.includes(name) ? name : "";
  if (!want) { if (slot && slot.tagName === "BUTTON" && slot.getAttribute("aria-checked") !== "true") slot.outerHTML = `<span aria-hidden="true"></span>`; return; }
  const btn = `<button type="button" role="radio" aria-checked="false" data-wc="${esc(want)}">${esc(want)}</button>`;
  if (slot) slot.outerHTML = btn; else seg.insertAdjacentHTML("beforeend", btn);
}
function setSeg(id, key, v) { $$(`#${id} [data-${key}]`).forEach(x => x.setAttribute("aria-checked", String((x.dataset[key] || "") === (v || "")))); }
function renderIndexReq() {
  const p = parseIndexRequest($("#ixReq").value), box = $("#ixReqSum");
  box.hidden = !p.req;
  if (!p.req) { IX_FILE_IDS = []; PASTE_AUTO = {}; return; }
  // 프로그램이 골라 둠 — 사용자가 이미 바꾼 칸(지난번 자동값과 다른 칸)은 건드리지 않음
  const cur = { kw: $("#wKeyword").value.trim(), ws: segVal("wStyle", "ws"), wi: segVal("wImg", "wi"), wl: segVal("wLead", "wl"), wc: segVal("wCat", "wc") };
  const want = { kw: p.kw.slice(0, 40), ws: p.style, wi: p.img === "travel" ? "travel" : "", wl: p.lead, wc: p.cat };
  setCatExtra(p.cat);
  const free = k => !cur[k] || cur[k] === PASTE_AUTO[k] || (k !== "kw" && PASTE_AUTO[k] === undefined && cur[k] === "");
  if (free("kw") && want.kw) $("#wKeyword").value = want.kw;
  if (free("ws")) setWStyle(want.ws);
  if (free("wi")) setWImg(want.wi);
  if (free("wl")) setSeg("wLead", "wl", want.wl);
  if (free("wc")) setSeg("wCat", "wc", want.wc);
  PASTE_AUTO = want;
  try { wImgHint(); wStyleHint(); } catch {}
  box.innerHTML = `<b>${esc(p.kw || "키워드를 찾지 못했어요 — 아래 키워드 칸에 적어 주세요")}</b>
    <p class="muted">프로그램이 고름: 글 종류 ${esc(STYLE_KO[p.style] || "자동")}${p.kind ? ` (${esc(p.kind)})` : ""} · 카테고리 ${esc(p.cat || "자동")} · 그림 포맷 ${esc(want.wi ? IMG_NAME[want.wi] : `자동(${IMG_NAME[p.img] || "정보"})`)} · 대표 그림 ${esc(LEAD_KO[p.lead])} — 다르면 아래 버튼으로 바꾸고 「AI 초안 쓰기」</p>
    <p class="muted">${p.isIndex ? "INDEX MASTER 요청문" : "다른 섹션 요청문·원고"} · ${p.req.length.toLocaleString()}자${p.data ? " · 확인된 데이터 표 있음" : ""}${p.ids.length ? ` · 글감 ${p.ids.map(id => esc(id) + (p.known.includes(id) ? "" : "(목록에 없음)")).join(", ")}` : ""}</p>`;
}
if ($("#ixReqBox")) {
  $("#ixReq").addEventListener("input", renderIndexReq);
  $("#ixReqFile").onchange = async e => { const fs = [...e.target.files]; e.target.value = ""; if (!fs.length) return;
    const parts = []; try { for (const f of fs) { const s = await fileText(f); parts.push(s.includes("## A.") ? parseIndexRequest(s).req : s); } } catch (err) { toast(err.message); return; }  // 본문.txt + 이미지프롬프트.txt 등 여러 개는 이어 붙임
    const raw = parts.join("\n\n"); IX_FILE_IDS = [...new Set(raw.match(/\b[A-Z]{2,5}-\d{3}\b/g) || [])];
    $("#ixReq").value = raw; $("#ixReqMeta").textContent = `${fs.map(f => f.name).join(", ")}에서 가져왔어요`; renderIndexReq(); };
}
async function goIndex() {
  const s = IX_SEL;
  if (!s) { toast("글감을 하나 골라 주세요"); return; }
  $("#writeDialog").close();
  await writeDraft({ id: "ix-" + Date.now(), keyword: s.name.slice(0, 40), topic: "지수", style: "info", brief: {}, metrics: {}, src: {}, enrich: true,
                     index_topic: { id: s.id, name: s.name, name_en: s.name_en, cat: s.cat, sub: s.sub, org: s.org, scope: s.scope, cycle: s.cycle, summary: s.summary, url: s.url, conf: s.conf, hook: s.hook } });
  IX_SEL = null;
}

/* ===== 흰 테두리 다시 맞추기(여행·맛집, 호규상 12/1 "아래 텍스트가 … 정중앙이 아니라 바깥 테두리쪽에 더 붙어 있다" · 허브 05f3ee4)
   Gemini 그림에서 사진(흰 바탕이 아닌 영역)만 잘라 새 캔버스에 붙인다: 사진 폭 약 96%, 위·좌·우 흰 여백 같게 약 2%(폭 기준·3% 넘지 않게), 아래 약 8%(폭 기준·10% 넘지 않게),
   설명 줄은 Noto Sans KR Regular 차콜 작은 글자로 아래 흰 띠 좌우·위아래 정가운데(픽셀로 잰 글자 윗끝·아랫끝 기준), 사진 네 변에만 아주 얇은 그림자(매트 바깥 그림자 없음 · 허브 e6f0f56), 선 없음. */
const MAT = { photo: 0.96, side: 0.02, bottom: 0.02, ink: "#2B2B2B" };  // 2026-12-17 호규상 "차라리 그냥 텍스트 넣지 말고 네 면 두께 똑같이 하고 하단에 그냥 이미지 설명을 따로 넣을게"(대표도 같이 "OK") → 네 면 같은 2%, 그림 속 설명 줄 없음(설명은 네이버 사진 설명 칸) · 옛:  // 사진 폭 96%·위좌우 2%·아래 8%(2026-12-17 호규상 "좌, 우, 상 테두리는 너무 두꺼워" → 위좌우를 얇고 균일하게 2%(3% 넘지 않게), 아래만 설명 줄 때문에 8%(10% 넘지 않게) · 12/1 "아래만 8%로"는 그대로, 허브 d95ac9c)
function captionOf(prompt) { const m = String(prompt || "").match(/caption\s*['‘]([^'‘’]+)['’]/i); return m ? m[1].trim() : ""; }
function findPhoto(img) {  // 흰 바탕이 아닌 가장 큰 덩어리(사진)의 상자: 행·열마다 흰색 아닌 점의 비율로 이어진 가장 긴 구간
  const W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, W, H).data;
  const off = (i) => { const r = d[i], gg = d[i + 1], b = d[i + 2], mn = Math.min(r, gg, b), mx = Math.max(r, gg, b); return mn < 236 || mx - mn > 16; };
  const run = (arr, th) => { let best = [0, -1], s = -1; for (let k = 0; k <= arr.length; k++) { if (k < arr.length && arr[k] > th) { if (s < 0) s = k; } else if (s >= 0) { if (k - 1 - s > best[1] - best[0]) best = [s, k - 1]; s = -1; } } return best; };
  const rows = new Float32Array(H); for (let y = 0; y < H; y++) { let n = 0; for (let x = 0; x < W; x++) n += off((y * W + x) * 4); rows[y] = n / W; }
  // 0.3: 밝은 하늘·흰 제목 글자가 있는 줄은 흰색 아닌 점이 절반에 못 미쳐 사진이 두 토막으로 끊겼음(12/8 국립중앙박물관 대표: 위 314px 잘림). 흰 매트·바깥 회색 바탕 줄은 0.01 안팎
  let [y0, y1] = run(rows, 0.3);
  const cols = new Float32Array(W); for (let x = 0; x < W; x++) { let n = 0; for (let y = y0; y <= y1; y++) n += off((y * W + x) * 4); cols[x] = n / Math.max(1, y1 - y0 + 1); }
  let [x0, x1] = run(cols, 0.3);
  const rowPts = (y) => { const a = []; for (let x = x0; x <= x1; x += 2) a.push((y * W + x) * 4); return a; };
  const colPts = (x) => { const a = []; for (let y = y0; y <= y1; y += 2) a.push((y * W + x) * 4); return a; };
  // 사진 바탕이 흰색에 가까운 그림(지도 육지 247·246·242 등)은 위 '흰색 아닌 점' 판정에서 흰 매트로 잘못 빠져, 색이 있는 일부(바다)만 사진으로 남았음
  // (호규상 12/17 속초 위치 개념도 "왜 위 아래로 잘리는거야? … 서울만 나오면 되는거야?" — 2000×2000 지도가 875×1816 바다 띠로 잘림)
  // → 찾은 상자를 바깥으로 넓혀, 순백 매트(250 이상 · 97% 넘게)가 나오는 줄에서 멈춤. 사진 둘레 그림자·흰 카드(3겹)도 순백 매트에서 멈춤
  const pure = (pts) => { let n = 0; for (const i of pts) if (Math.min(d[i], d[i + 1], d[i + 2]) >= 250) n++; return n / pts.length >= 0.97; };
  const b0 = [y0, y1, x0, x1];
  for (let grow = true; grow;) {
    grow = false;
    while (y0 > 0 && !pure(rowPts(y0 - 1))) { y0--; grow = true; }
    while (y1 < H - 1 && !pure(rowPts(y1 + 1))) { y1++; grow = true; }
    while (x0 > 0 && !pure(colPts(x0 - 1))) { x0--; grow = true; }
    while (x1 < W - 1 && !pure(colPts(x1 + 1))) { x1++; grow = true; }
  }
  // 몇 줄만 넓어진 변은 사진이 아니라 사진 둘레 옅은 그림자 → 그 변은 처음 찾은 자리로 되돌림(그림자는 아래에서 깎음). 사진 내용이면 폭의 1.5%보다 훨씬 넓게 이어짐
  const small = Math.round(W * 0.015), grew = [b0[0] - y0 > small, y1 - b0[1] > small, b0[2] - x0 > small, x1 - b0[3] > small];
  if (!grew[0]) y0 = b0[0]; if (!grew[1]) y1 = b0[1]; if (!grew[2]) x0 = b0[2]; if (!grew[3]) x1 = b0[3];
  // 가장자리의 그림자·선(한 줄 전체가 고른 회색)은 사진이 아니므로 안쪽으로 깎음(각 변 최대 2%) — 순백 매트까지 넓힌 변은 이미 매트 바로 안이라 깎지 않음(밝은 지도 바탕을 깎지 않게)
  const flat = (pts) => { let s = 0, s2 = 0; for (const i of pts) { const v = (d[i] + d[i + 1] + d[i + 2]) / 3; s += v; s2 += v * v; } const n = pts.length, m = s / n; return Math.sqrt(Math.max(0, s2 / n - m * m)) < 7; };
  const lim = Math.round(Math.max(W, H) * 0.02);
  // 바로 안쪽 줄과 밝기가 같은 고른 줄(지도 가장자리 바다·육지처럼 사진 내용)은 깎지 않음 — 그림자·선은 줄마다 밝기가 바뀜
  const mean = (pts) => { let s = 0; for (const i of pts) s += d[i] + d[i + 1] + d[i + 2]; return s / pts.length / 3; };
  const edgeRow = (a, b) => flat(a) && Math.abs(mean(a) - mean(b)) > 1;
  if (!grew[0]) for (let k = 0; k < lim && y1 - y0 > 10 && edgeRow(rowPts(y0), rowPts(y0 + 1)); k++) y0++;
  if (!grew[1]) for (let k = 0; k < lim && y1 - y0 > 10 && edgeRow(rowPts(y1), rowPts(y1 - 1)); k++) y1--;
  if (!grew[2]) for (let k = 0; k < lim && x1 - x0 > 10 && edgeRow(colPts(x0), colPts(x0 + 1)); k++) x0++;
  if (!grew[3]) for (let k = 0; k < lim && x1 - x0 > 10 && edgeRow(colPts(x1), colPts(x1 - 1)); k++) x1--;
  return { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1, W, H };
}
async function rematImage(img, caption) {
  const p = findPhoto(img);
  if (p.w < 40 || p.h < 40) throw new Error("그림에서 사진 영역을 찾지 못했어요");
  return matCanvas(img, p, caption);
}
// 내가 찍은 사진(호규상 12/9 "사진은 테두리만 원칙대로 줘서 최소한의 가공만"): 사진 영역을 찾지 않고 사진 전체를 그대로 같은 흰 테두리 원칙(사진 96%·네 면 같은 2%)에 얹음 — 자르기·보정 없음
async function matPhoto(img, caption) {
  const W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
  return matCanvas(img, { x: 0, y: 0, w: W, h: H, W, H }, caption);
}
async function matCanvas(img, p, caption) {
  const W = Math.round(p.w / MAT.photo), side = Math.round(W * MAT.side), pw = W - 2 * side, ph = Math.round(pw * p.h / p.w);
  const bottom = Math.round(W * MAT.bottom), H = side + ph + bottom;  // 아래도 폭 기준(위좌우와 같은 기준 · 세로 그림일수록 두꺼워지던 것 획일화, 호규상 12/8)
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d");
  g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, W, H);
  const sh = Math.max(2, Math.round(W * 0.004));  // 아주 얇은 그림자 폭
  // 매트 바깥 그림자는 그리지 않음(사진 네 변 그림자만 · 허브 e6f0f56, 호규상 12/1 "매트 바깥 그림자 문장 빼기")
  g.save(); g.shadowColor = "rgba(0,0,0,0.22)"; g.shadowBlur = sh; g.fillStyle = "#FFFFFF"; g.fillRect(side, side, pw, ph); g.restore();  // 사진 네 변 그림자
  g.imageSmoothingQuality = "high"; g.drawImage(img, p.x, p.y, p.w, p.h, side, side, pw, ph);
  const gap = null;  // 그림 속 설명 줄은 그리지 않음 — 설명은 네이버 사진 설명 칸(호규상 12/17). caption 인자는 받기만 함
  return { canvas: c, src: p, W, H, side, bottom, pw, ph, gap };
}
window.rematImage = rematImage; window.matPhoto = matPhoto;  // 시험(dev/check_remat.js)에서 부름

/* ===== Gemini 워터마크 가리기(허브 3a940c9 · 호규상 12/2 "워터마크가 생기는 아래 하단의 프레임 크기를 통째로 하얗게 해서 그걸 가져와서 네가 잘라내면 될 일인데", "기존 내용은 그대로 두고")
   정보·읽을거리·문화 지시문은 비율을 아래로 한 칸 길게(1:1→4:5·3:2→1:1·2:1→3:2·4:5→2:3) 받고 맨 아래 띠를 순백으로 둠 → '그림 넣기'가 그 흰 띠를 통째로 잘라 원래 비율·크기로.
   워터마크(반짝이)는 오른쪽 아래, 가장자리에서 약 90~120px 안쪽(허브 실측) → 검사 상자는 그 둘레 70~140px. 여행·맛집은 그대로(흰 테두리 맞추기). */
const WM = { near: 70, far: 140 };
const WM_LEAD = { "1:1": ["4:5", 1080, 1080], "3:2": ["1:1", 1620, 1080], "2:1": ["3:2", 2160, 1080], "4:5": ["2:3", 1080, 1350], "16:9": ["4:3", 1920, 1080] };  // 16:9 = 정보·서술형·문화 대표(IMAGE_CONCEPT 10절)
const WM_WHITE = "The bottom part of the image below all content is left completely empty plain white #FFFFFF across the full width";
function wmFinal(prompt) {  // 흰 띠 문장이 있는 지시문: 첫머리(받을 비율) → 원래 비율
  const p = String(prompt || ""); if (!p.includes(WM_WHITE)) return "";
  const m = p.match(/^\s*(?:Square|Wide|Tall)\s+(\d+:\d+)\s+image/i); const got = m ? m[1] : "";
  return Object.keys(WM_LEAD).find(k => WM_LEAD[k][0] === got) || "";
}
function wmTool(x, i) {
  const fin = wmFinal(x.prompt);
  return fin ? `<button class="btn sm" type="button" data-wmfix="${i}" data-final="${fin}" title="Gemini가 ${WM_LEAD[fin][0]}로 만든 그림을 넣으면 맨 아래 흰 띠(워터마크 자리)를 통째로 잘라 ${fin}(${WM_LEAD[fin][1]}×${WM_LEAD[fin][2]})로 맞춰요">그림 넣기</button>` : "";  // 카드에 끌어다 놓기·붙여 넣기도 됨
}
function wmBox(W, H) { return { x0: W - WM.far, y0: H - WM.far, x1: W - WM.near, y1: H - WM.near }; }
// Gemini 웹에서 흰 띠 없이 받은 그림: 맨 아래 워터마크 자리를 이 비율만큼 잘라 냄(워드프레스 그림 카드에 넣을 때만 · 호규상 12/17 요청 6~8% 중 기본 7%)
const WEB_WM_CUT = 0.07;
function wmCropLead(img, fin, lead, opts) {
  // 아래 흰 띠만 잘라 냄 — 흰 띠 위 내용은 한 줄도 자르지 않음(허브 12/2 당뇨약 대표: 16:9 높이로 위에서 잘라 아래로 내려 그린 표 카드 셋째 줄이 잘림).
  // 대표처럼 비율이 정해진 그림은 남은 부분이 세로로 길면 좌우에 가장자리 바탕색 여백, 가로로 길면 좌우를 덜되 글자·그림이 있는 열이면 위아래 바탕색 여백으로 맞춤.
  const W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
  const src = document.createElement("canvas"); src.width = W; src.height = H; const sg = src.getContext("2d", { willReadFrequently: true }); sg.drawImage(img, 0, 0);
  const imd = sg.getImageData(0, 0, W, H), d = imd.data, box = wmBox(W, H);
  // 흰 줄 판정: 좌우 가장자리 3%(그림 둘레 테두리 선)와 워터마크 상자는 빼고, 나머지 점의 98.5% 이상이 거의 흰색(248 이상 · 내용 바탕 옅은 회색 #F3F4F6=243은 흰 줄 아님)이면 흰 줄.
  // 예전엔 한 줄의 모든 점이 245 이상이어야 해서, Gemini가 그림 둘레에 옅은 테두리 선을 두르거나 아래를 살짝 회색으로 칠하면 맨 아래 줄부터 실패 → 흰 띠 0px로 잘리지 않았음(호규상 12/3 "계속 저런 경고가 떠. 하단에 공간은 충분한데")
  const mx = Math.round(W * 0.03);
  // 글자 점: 흰 띠 위 자료 줄의 아랫부분(꼬리·받침 끝)은 줄마다 잉크가 1~2%뿐이라 '98.5% 흰색'에 걸려 흰 줄로 잘렸음(호규상 12/17 "여전히 아래 살짝 잘리고" — 자료 줄 아래 절반이 잘림)
  // → 진한 점(가장 밝은 채널 170 미만)이 둘 넘게 있는 줄은 흰 줄·띠 줄·빈 줄이 아님. 1줄씩 모든 점을 봄
  const inkRow = y => { let k = 0; for (let x = mx; x < W - mx; x++) { if (x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1) continue; const i = (y * W + x) * 4; if (Math.max(d[i], d[i + 1], d[i + 2]) < 170 && ++k > 2) return true; } return false; };
  const white = y => { if (inkRow(y)) return false; let n = 0, ok = 0; for (let x = mx; x < W - mx; x += 2) { if (x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1) continue; const i = (y * W + x) * 4; n++; if (Math.min(d[i], d[i + 1], d[i + 2]) >= 248) ok++; } return !n || ok / n >= 0.985; };
  // 맨 아래 3%는 테두리 선이 지나갈 수 있어 줄마다 따지지 않고, 그 칸의 60% 이상이 흰 줄이고 바로 위 줄도 흰 줄이면 흰 띠가 이어지는 것으로 봄
  const edge = Math.max(1, Math.round(H * 0.03)); let wn = 0; for (let y = H - edge; y < H; y++) if (white(y)) wn++;
  let top = H;
  if (wn / edge >= 0.6 && white(H - edge - 1)) { top = H - edge; while (top > 0 && white(top - 1)) top--; }  // 흰 띠가 시작하는 줄
  else { while (top > 0 && white(top - 1)) top--; }  // 맨 아래 칸이 흰 띠가 아니면 예전처럼 맨 아래부터 이어진 흰 줄만
  // 흰 띠를 '248 이상' 고정값으로만 찾으면 Gemini가 띠를 옅은 색(예: 하늘빛 240·255·255)으로 칠했을 때 덜 잘려, 남은 띠가 대표 맨 아래 흰 줄 + 비율 맞춤 좌우 여백(틀처럼 보임)으로 남았음
  // (호규상 12/3 "하단 중앙의 얇은 하얀 띠", 12/9 노로바이러스 대표 "또 고질병 도졌네") → 맨 아래 3% 칸의 색(가운데값)을 띠 색으로 잡아, 밝은 색(225 이상)이면 그 색(±10)으로 고르게 칠한 줄을 위로 이어 자름.
  // 원래 비율 높이까지만 · 글자·선·물건이 있는 줄이나 다른 색 바탕(옅은 회색 #F3F4F6은 흰 띠와 12 차이)에서 멈춤
  {
    const keepR = Math.round(W * (WM_LEAD[fin] || [0, 1, 1])[2] / (WM_LEAD[fin] || [0, 1, 1])[1]), pts = [];
    for (let y = H - edge; y < H; y++) for (let x = mx; x < W - mx; x += 4) { if (x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1) continue; pts.push((y * W + x) * 4); }
    const ref = pts.length ? [0, 1, 2].map(k => pts.map(i => d[i + k]).sort((p, q) => p - q)[pts.length >> 1]) : [0, 0, 0];
    const likeBand = y => { if (inkRow(y)) return false; let n = 0, ok = 0; for (let x = mx; x < W - mx; x += 2) { if (x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1) continue; const i = (y * W + x) * 4; n++; if (Math.abs(d[i] - ref[0]) <= 10 && Math.abs(d[i + 1] - ref[1]) <= 10 && Math.abs(d[i + 2] - ref[2]) <= 10) ok++; } return !n || ok / n >= 0.985; };
    if (WM_LEAD[fin] && H - edge > keepR && Math.min(...ref) >= 225 && likeBand(H - edge - 1)) { if (top === H) top = H - edge; while (top > keepR && top > 8 && likeBand(top - 1)) top--; }
  }
  // 흰 띠와 내용 사이 번짐 줄(흰색으로 섞여 밝아진 몇 줄)도 함께 잘라 냄: 바로 위 줄보다 밝은 줄(아래로 갈수록 점점 밝아지는 줄)은 1% 안에서 띠 쪽으로 넘김 · 고른 바탕 줄은 그대로
  // (호규상 12/3 "하단 중앙의 얇은 하얀 띠가 대표이미지에서 자꾸 나타나" — 번짐 줄이 남아 좌우 바탕색 여백 사이로 흰 선이 보였음)
  const rowMean = y => { let s = 0, n = 0; for (let x = mx; x < W - mx; x += 3) { const i = (y * W + x) * 4; s += d[i] + d[i + 1] + d[i + 2]; n++; } return s / n / 3; };
  // 흰 띠 위로 물건(저울 받침·그림자)이 몇 줄 걸친 그림(호규상 12/4 부당해고 대표 "하단 또 시작이네?"): 그 줄은 절반 넘게 흰색인데 물건 때문에 '흰 줄'이 아니어서 남았고, 결과 맨 아래에 흰 줄로 보였음
  // → 그 줄(3% 안)은 자르지 않고(물건이 잘리지 않게), 흰 점만 바로 위 내용 줄의 같은 열 색으로 칠함
  const wfrac = y => { let n = 0, ok = 0; for (let x = mx; x < W - mx; x += 2) { const i = (y * W + x) * 4; n++; if (Math.min(d[i], d[i + 1], d[i + 2]) >= 240) ok++; } return n ? ok / n : 0; };
  let strad = top; const sLim = Math.max(4, Math.round(H * 0.03));
  if (top < H && top > sLim + 2) { while (top - strad < sLim && wfrac(strad - 1) >= 0.5) strad--; if (wfrac(strad - 1) >= 0.5) strad = top; }  // 3%를 넘게 이어지면 걸친 줄이 아니라 흰 내용(카드)이라 건드리지 않음
  if (strad < top) {
    for (let y = strad; y < top; y++) for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; if (Math.min(d[i], d[i + 1], d[i + 2]) >= 225) { const j = ((strad - 1) * W + x) * 4; d[i] = d[j]; d[i + 1] = d[j + 1]; d[i + 2] = d[j + 2]; } }
    sg.putImageData(imd, 0, 0);
  } else if (top < H && top > 8) { const lim = Math.max(3, Math.round(H * 0.01)); for (let k = 0; k < lim && top > 2 && rowMean(top - 1) > rowMean(top - 2) + 4; k++) top--; }
  // 흰 띠가 약속보다 얇고 그 위가 아무것도 없는 밝은 한 가지 색 줄(Gemini가 띠 일부를 바탕색으로 칠함, 호규상 12/4 #5 "928×1152 · 흰 띠 111px")이면 원래 비율 높이까지는 그 빈 줄도 잘라 냄 — 글자·선이 있는 줄에서 멈춤
  const keep0 = Math.round(W * (WM_LEAD[fin] || [0, 1, 1])[2] / (WM_LEAD[fin] || [0, 1, 1])[1]);
  const blank = y => { if (inkRow(y)) return false; const a = []; for (let x = mx; x < W - mx; x += 2) { if (x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1) continue; a.push((y * W + x) * 4); } if (!a.length) return true; const m = [0, 1, 2].map(k => a.map(i => d[i + k]).sort((p, q) => p - q)[a.length >> 1]); if (Math.min(...m) < 225) return false; let ok = 0; for (const i of a) if (Math.abs(d[i] - m[0]) <= 8 && Math.abs(d[i + 1] - m[1]) <= 8 && Math.abs(d[i + 2] - m[2]) <= 8) ok++; return ok / a.length >= 0.985; };
  if (WM_LEAD[fin] && strad === top) while (top > keep0 && top > 8 && blank(top - 1)) top--;
  const band = H - top;
  let webCut = 0;
  if (band < 24) top = H;
  if (band < 24 && opts && opts.web) { webCut = Math.round(H * WEB_WM_CUT); top = H - webCut; }  // 흰 띠가 없으면 맨 아래 7%를 워터마크 자리로 잘라 냄
  // Gemini가 내용 둘레에 그린 얇은 테두리 선(호규상 12/6 "위에만 줄이 없고 좌 우 밑에만 프레임 선" — 흰 띠와 내용 사이 가로 선 + 양옆 세로 선이 남음, 그림 틀은 '테두리 없음'):
  // 가장자리 0.8% 안에서 줄 전체(85% 이상)가 바탕보다 어두운 얇은 선이면 바로 안쪽 점의 색으로 덮음. 그보다 굵게 이어지면(위 띠·진한 표지 바탕) 선이 아니라 내용이라 그대로 둠
  {
    const lw = Math.max(3, Math.round(Math.min(W, top) * 0.008)), dk = i => Math.max(d[i], d[i + 1], d[i + 2]) < 215;
    const colDark = x => { let n = 0, k = 0; for (let y = 0; y < top; y += 2) { n++; if (dk((y * W + x) * 4)) k++; } return n && k / n >= 0.85; };
    const rowDark = y => { let n = 0, k = 0; for (let x = 0; x < W; x += 2) { n++; if (dk((y * W + x) * 4)) k++; } return n && k / n >= 0.85; };
    const run = (f, at) => { let last = -1; for (let k = 0; k < lw; k++) if (f(at(k))) last = k; return last < 0 || f(at(lw)) || f(at(lw + 2)) ? 0 : last + 3; };  // 덮을 두께(선 + 번진 두 줄)
    const L = run(colDark, k => k), R = run(colDark, k => W - 1 - k), T = run(rowDark, k => k), B = top > lw * 4 ? run(rowDark, k => top - 1 - k) : 0;
    const cp = (i, j) => { d[i] = d[j]; d[i + 1] = d[j + 1]; d[i + 2] = d[j + 2]; };
    for (let y = 0; y < top; y++) { for (let x = 0; x < L; x++) cp((y * W + x) * 4, (y * W + L) * 4); for (let x = 0; x < R; x++) cp((y * W + W - 1 - x) * 4, (y * W + W - 1 - R) * 4); }
    for (let x = 0; x < W; x++) { for (let y = 0; y < T; y++) cp((y * W + x) * 4, (T * W + x) * 4); for (let y = 0; y < B; y++) cp(((top - 1 - y) * W + x) * 4, ((top - 1 - B) * W + x) * 4); }
    if (L || R || T || B) sg.putImageData(imd, 0, 0);
  }  // 흰 띠가 사실상 없으면(ChatGPT 등) 아래를 자르지 않음 — 얇게라도 있으면 그만큼은 잘라 냄(예전엔 140px 미만이면 하나도 안 잘라 워터마크가 그대로 남았음, 호규상 12/2 "그래서 잘리지가 않아")
  const med = pts => { const c = [0, 1, 2].map(k => pts.map(i => d[i + k]).sort((a, b) => a - b)[pts.length >> 1]); return `rgb(${c.join(",")})`; };
  const colPts = x => { const a = []; for (let y = 0; y < top; y += 3) a.push((y * W + x) * 4); return a; };
  const rowPts = y => { const a = []; for (let x = 0; x < W; x += 3) a.push((y * W + x) * 4); return a; };
  const [, fw0, fh0] = WM_LEAD[fin] || [0, 1080, 1080], fixed = lead || fin === "16:9";
  let sx = 0, sw = W, padX = 0, padY = 0, mode = "", sy = 0, sh = top, dw = W, dh = top;
  // 비율이 어긋나면(Gemini가 정한 비율대로 그리지 않음) 그림을 6%(+3%)까지 살짝 늘려 맞추고, 그래도 남으면 빈 쪽 가장자리를 덜어 냄 — 대표에 단색 여백 띠는 붙이지 않음
  // (호규상 12/17 "테두리 좀 어떻게 해봐 저게 매번 뭐야", "왜 크기 비율을 못 맞추지?" · 12/22 "고쳐")
  const STRETCH = 0.06;
  if (fixed) {
    const A = fw0 / fh0, r = W / top;
    // 6%(+3%)까지 늘려도 모자라면 단색 여백 띠를 붙이지 않고, 남는 만큼은 글자·물건이 가장 적은 가장자리를 덜어 채움(호규상 12/22 "고쳐" — 12/17 고친 뒤에도
    // Gemini가 비율을 크게 틀린 대표에서 오른쪽 회청색 띠가 남음: 9%를 넘는 나머지를 여백으로 채우던 길을 없앰). 대표 그림에는 단색 띠가 생기지 않음
    const lum = i => d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114;
    const bestCut = (total, keep, busyAt) => {  // 덜어 낼 양 끝(앞 off개 + 뒤 나머지)의 '내용 점' 합이 가장 적은 시작점 · 같으면 가운데 쪽
      const b = new Float64Array(total + 1); for (let t = 0; t < total; t++) b[t + 1] = b[t] + busyAt(t);
      let best = Math.round((total - keep) / 2), bv = Infinity;
      for (let off = 0; off <= total - keep; off++) { const v = b[off] + (b[total] - b[off + keep]) + Math.abs(off - (total - keep) / 2) * 1e-6; if (v < bv) { bv = v; best = off; } }
      return best;
    };
    const rowBusy = y => { let n = 0; for (let x = 3; x < W - 3; x += 3) { const i = (y * W + x) * 4; if (Math.abs(lum(i) - lum(i - 12)) > 24 || (y > 0 && Math.abs(lum(i) - lum(i - W * 4)) > 24)) n++; } return n; };
    const colBusy = x => { let n = 0; for (let y = 3; y < top - 3; y += 3) { const i = (y * W + x) * 4; if (Math.abs(lum(i) - lum(i - W * 12)) > 24 || (x > 0 && Math.abs(lum(i) - lum(i - 4)) > 24)) n++; } return n; };
    if (r < A - 0.005 && webCut) {  // 워드프레스 웹 그림(흰 띠 없음)이 세로로 김: 좌우 단색 띠 대신 가운데 기준 위아래를 덜어 16:9(1200×675)
      sh = Math.round(W / A); sy = Math.round((top - sh) / 2); dh = sh;
      mode = `위아래 ${sy}px·${top - sy - sh}px 덜어 ${fw0}:${fh0} 비율로`;
    }
    else if (r < A - 0.005) {  // 세로로 김: 가로로 살짝 늘리고, 그래도 모자라면 위아래 중 빈 쪽을 덜어 냄
      const lack = top * A - W; dw = W + (lack <= W * (STRETCH + 0.03) ? lack : W * STRETCH);
      sh = Math.min(top, Math.round(dw / A));
      if (sh < top) sy = bestCut(top, sh, rowBusy);
      mode = [`가로로 ${((dw / W - 1) * 100).toFixed(1)}% 늘림`, sh < top ? `위 ${sy}px·아래 ${top - sy - sh}px 덜어 냄(단색 띠 없음)` : ""].filter(Boolean).join(" · ");
    }
    else if (r > A + 0.005) {  // 가로로 김: 좌우가 빈 바탕이면 그대로 덜고, 내용이 있으면 세로로 살짝 늘린 뒤 남는 만큼 좌우 중 빈 쪽을 덜어 냄
      const cutW = Math.round((W - top * A) / 2), edgeL = med(colPts(0)), edgeR = med(colPts(W - 1));
      const busy = (x0, x1, edge) => { const e = edge.match(/\d+/g).map(Number); let n = 0, all = 0; for (let x = x0; x < x1; x += 2) for (let y = 0; y < top; y += 3) { const i = (y * W + x) * 4; all++; if (Math.max(Math.abs(d[i] - e[0]), Math.abs(d[i + 1] - e[1]), Math.abs(d[i + 2] - e[2])) > 40) n++; } return all && n / all > 0.01; };
      if (busy(0, cutW, edgeL) || busy(W - cutW, W, edgeR)) {
        const lack = W / A - top, dh2 = top + (lack <= top * (STRETCH + 0.03) ? lack : top * STRETCH);
        sw = Math.min(W, Math.round(dh2 * A)); if (sw < W) sx = bestCut(W, sw, colBusy); dw = sw; dh = dh2;
        mode = [dh2 > top ? `세로로 ${((dh2 / top - 1) * 100).toFixed(1)}% 늘림` : "", sw < W ? `왼쪽 ${sx}px·오른쪽 ${W - sx - sw}px 덜어 냄(단색 띠 없음)` : ""].filter(Boolean).join(" · ");
      }
      else { sx = cutW; sw = W - 2 * cutW; dw = sw; mode = `좌우 ${cutW}px씩 덜어 냄(빈 바탕)`; }
    }
  }
  const cw = dw + 2 * padX;  // 원본 픽셀 기준 바탕 너비(늘린 그림 + 여백)
  const ow = fixed ? fw0 : 1080, oh = fixed ? fh0 : Math.round(ow * top / W), k = ow / cw;
  const c = document.createElement("canvas"); c.width = ow; c.height = oh; const g = c.getContext("2d");
  if (padX) { g.fillStyle = med(colPts(0)); g.fillRect(0, 0, Math.ceil(padX * k) + 1, oh); g.fillStyle = med(colPts(W - 1)); g.fillRect(ow - Math.ceil(padX * k) - 1, 0, Math.ceil(padX * k) + 1, oh); }
  if (padY) { g.fillStyle = med(rowPts(0)); g.fillRect(0, 0, ow, Math.ceil(padY * k) + 1); g.fillStyle = med(rowPts(Math.max(0, top - 1))); g.fillRect(0, oh - Math.ceil(padY * k) - 1, ow, Math.ceil(padY * k) + 1); }
  g.imageSmoothingQuality = "high"; g.drawImage(src, sx, sy, sw, sh, padX * k, padY * k, dw * k, (fixed ? oh - 2 * padY * k : dh * k));  // src = 걸친 줄의 흰 점을 칠한 원본
  const cut = H - top;
  const tx = (opts && opts.texts) || {};
  const bf = fixed ? null : bandFit(c, tx.band);  // 본문 그림: 맨 위 띠 두께·띠 글자를 그림 너비에 맞춘 같은 크기로(호규상 12/17)
  const c2 = bf ? bf.canvas : c;
  const sl = fixed ? null : srcLineFit(c2, tx.src);  // 본문 그림: 맨 아래 자료 줄을 그림 너비에 맞춘 같은 크기로(호규상 12/17)
  const out = sl ? sl.canvas : c2;
  if (bf) mode = [mode, bf.meas].filter(Boolean).join(" · ");
  const srcWarn = fixed ? "" : tx.src && !sl ? `맨 아래 자료 줄('${tx.src}')을 찾지 못해 글자 크기를 맞추지 못했어요 — 그림 아래를 확인해 주세요` : sl && !tx.src ? "지시문에 '그림 글자' 줄이 없어 자료 줄을 새로 쓰지 못했어요(크기만 맞춤)" : "";  // 글자 크기가 그림마다 달라질 수 있는 경우를 숨기지 않음(호규상 12/17)
  return { canvas: out, mode: "lead", W: out.width, H: out.height, srcWarn, src: { W, H, keepH: top, cut, band, webCut, padX, padY, srcLine: sl ? sl.info : null, bandMap: bf ? { k: ow / W, bh: bf.bh, th: bf.th } : null },
           wmOk: webCut ? box.y0 >= sy + sh : band < 24 || box.y0 >= top, busy: webCut ? (box.y0 >= sy + sh ? 0 : 3) : band < 24 ? 1 : band < WM.far ? 2 : 0,
           meas: `넣은 그림 ${W}×${H} · ${webCut ? `흰 띠가 없어 맨 아래 ${webCut}px(${Math.round(WEB_WM_CUT * 100)}%)를 워터마크 자리로 잘라 냄` : `맨 아래 흰 띠 ${band}px만 잘라 냄`}(위 ${top}px 내용은 모두 남김)${mode ? " · " + mode : ""}${sl ? " · " + sl.meas : ""} → ${out.width}×${out.height}` };
}
// 자료 줄 글자 크기 맞추기(호규상 12/17 "이미지 하단의 크기가 이미지의 가로 세로 포맷 여부와 상관없이 블로그 상에서 동일한 크기의 폰트로 보여져야 함"):
// 블로그는 그림을 같은 너비로 보여 주므로, 맨 아래 자료 줄(위가 빈 바탕으로 떨어진 짧은 글자 한 줄)의 글자 높이를 그림 너비의 SRC_H(1080 너비에서 약 22px)로 다시 그림.
// Gemini가 그린 글자를 그대로 키우거나 줄임(글꼴·색 그대로) · 자료 줄이 아닌 것(띠·카드·막대)은 건드리지 않음 · 자르지 않음.
const SRC_H = 0.02;
// 맨 위 띠 두께·띠 글자 크기 맞추기(호규상 12/17 "가로, 세로 포맷 여부와 상관 없이 상단의 겨자색 띠는 동일한 두께가 되어야 함", "글씨크기도 틀리지"):
// 옛 지시문은 띠를 '그림 높이의 %'로 적어 가로로 긴 그림일수록 블로그(같은 너비)에서 띠·글자가 얇고 작게 보였음 → 띠 = 그림 너비의 BAND_H(10%: 호규상 12/17 "11%가 아니라 10%로 줄여. 너무 두꺼우니까"), 지시문도 너비 10%.
// 띠 글자 높이 = 너비의 BAND_TXT. 문구를 알면 정해진 밝은 겨자 BAND_BG·차콜 BAND_INK로 새로 칠하고 Noto Sans KR로 새로 씀, 모르면 Gemini 띠를 옮기고 정렬 그대로. 띠 아래 내용은 한 줄도 자르지 않음.
const BAND_H = 0.10, BAND_TXT = 0.034, BAND_BG = "#F4C430", BAND_INK = "#1F1A0E";
/* 띠 글자·자료 줄을 그림째 키우면 흐려짐(호규상 12/17 "하단의 설명글자들도 흐리고") → 지시문 '그림 글자' 줄의 같은 문구를 Noto Sans KR로 정해진 크기에 새로 씀.
   문구가 없으면 예전처럼 옮기되 키우는 것은 10%까지만(줄이는 것은 그대로). */
const FIT_UP = 1.1;
function figTexts(glyph) {
  const g = String(glyph || ""), q = rx => { const m = g.match(rx); return m ? m[1].trim() : ""; };
  return { band: q(/(?:^|[\/·]\s*)(?:분류\s*)?띠\s*["“]([^"”]+)["”]/), src: q(/출처\s*["“]([^"”]+)["”]/) };
}
async function figFonts(t) {  // 글꼴을 먼저 불러 둠(그리기는 동기)
  // 한글 글꼴은 글자 묶음별로 따로 받으므로 크기를 정하는 기준 글자 '가나다'도 함께 불러 둠(안 불러 두면 기준을 대체 글꼴로 재서 그림마다 글자 크기가 달라짐 · 12/17 시험에서 발견)
  try { await Promise.all([t?.band && document.fonts.load(`600 40px "Noto Sans KR"`, t.band + "가나다"), t?.src && document.fonts.load(`400 40px "Noto Sans KR"`, t.src + "가나다")].filter(Boolean)); } catch {}
}
// 글자 잉크 높이(위아래 실제 획)가 inkH가 되는 글꼴 크기
function fitFont(g, text, weight, inkH, maxW) {
  // 글자 크기는 문구마다 재지 않고 한글 높이('가나다' 획 높이)로 하나로 정함 — 예전엔 그 문구의 획 상자(g·p·괄호 꼬리 포함)로 맞춰
  // 꼬리 있는 문구는 글꼴이 작아짐(호규상 12/17 "글자 크기는 일관적인지" — 같은 너비 그림에서 자료 줄 1.67~2.04%로 달랐음). 너무 길 때만 줄임.
  g.font = `${weight} 100px "Noto Sans KR"`; const r = g.measureText("가나다"), m0 = g.measureText(text);
  const ih = (r.actualBoundingBoxAscent || 80) + (r.actualBoundingBoxDescent || 8);
  let px = 100 * inkH / ih; if (m0.width * px / 100 > maxW) px = 100 * maxW / m0.width;
  g.font = `${weight} ${px.toFixed(2)}px "Noto Sans KR"`;
  const m = g.measureText(text), rr = g.measureText("가나다");
  return { px, m, a: rr.actualBoundingBoxAscent, dd: rr.actualBoundingBoxDescent };  // a·dd = 한글 기준 위아래(자리 잡기도 한글 기준이라 문구가 달라도 같은 높이)
}
function inkColor(d, W, x0, y0, x1, y1, bg) {  // 원래 글자 색(획 가운데 점들의 중간값)
  const a = []; for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { const i = (y * W + x) * 4, k = Math.abs(d[i] - bg[0]) + Math.abs(d[i + 1] - bg[1]) + Math.abs(d[i + 2] - bg[2]); if (k > 180) a.push([d[i], d[i + 1], d[i + 2]]); }
  if (!a.length) return "#2B2B2B";
  a.sort((p, q) => Math.abs(q[0] - bg[0]) + Math.abs(q[1] - bg[1]) + Math.abs(q[2] - bg[2]) - Math.abs(p[0] - bg[0]) - Math.abs(p[1] - bg[1]) - Math.abs(p[2] - bg[2]));
  const top = a.slice(0, Math.max(1, Math.ceil(a.length * 0.15)));  // 바탕과 가장 먼 15%(획 가운데) — 가장자리 중간색이 섞이면 글자가 옅어짐
  return `rgb(${[0, 1, 2].map(j => top.map(v => v[j]).sort((p, q) => p - q)[top.length >> 1]).join(",")})`;
}
function bandFit(c, label) {
  const W = c.width, H = c.height, g = c.getContext("2d", { willReadFrequently: true }), d = g.getImageData(0, 0, W, H).data;
  const med = y => { const a = []; for (let x = Math.round(W * 0.02); x < W * 0.98; x += 3) a.push((y * W + x) * 4); return [0, 1, 2].map(k => a.map(i => d[i + k]).sort((p, q) => p - q)[a.length >> 1]); };
  // 띠가 맨 위에서 조금 내려와 위에 흰 여백이 있는 그림(호규상 12/17 어학 AI '구조 비교': 위 72px 흰 여백 → 띠가 안 맞춰져 9.3%로 남음)도 띠를 찾아 위 여백째 맨 위로 붙임 · 그림 높이 12% 안에서만 찾음
  const satOf = c_ => Math.max(...c_) - Math.min(...c_);
  let f = 0; while (f < H * 0.12 && satOf(med(f)) < 60) f++;  // 색이 나오는 첫 줄
  if (satOf(med(f)) < 60) return null;  // 맨 위가 색 띠(겨자·청록)가 아니면 그대로
  const col = med(Math.min(H - 1, f + 4)); if (satOf(col) < 60) return null;  // 띠 색은 가장자리 번진 줄(옅은 노랑) 말고 몇 줄 안에서
  const nr0 = i => Math.max(Math.abs(d[i] - col[0]), Math.abs(d[i + 1] - col[1]), Math.abs(d[i + 2] - col[2])) <= 30;
  const sh0 = y => { let n = 0, k = 0; for (let x = 0; x < W; x += 2) { n++; if (nr0((y * W + x) * 4)) k++; } return k / n; };
  let t0 = f; while (t0 < f + 6 && sh0(t0) <= 0.55) t0++;  // 띠 첫 줄(번진 줄은 위 여백과 같이 없앰)
  if (f > 0) { let k = 0; for (let y = 0; y < f; y++) { const m_ = med(y); if (satOf(m_) < 25 && Math.min(...m_) > 200) k++; } if (k < f * 0.9) return null; }  // 띠 위는 밝은 무늬 없는 여백일 때만
  const near = i => Math.max(Math.abs(d[i] - col[0]), Math.abs(d[i + 1] - col[1]), Math.abs(d[i + 2] - col[2])) <= 30;
  const share = y => { let n = 0, k = 0; for (let x = 0; x < W; x += 2) { n++; if (near((y * W + x) * 4)) k++; } return k / n; };
  // 띠 = 맨 위에서부터 띠 색이 줄의 55% 넘는 줄(가운데 글자 줄 포함) · 띠 아래 첫 다른 줄에서 멈춤
  let bh = t0; while (bh < H && share(bh) > 0.55) bh++; bh -= t0;
  if (bh < W * 0.03 || bh > W * 0.25 || bh > H * 0.4) return null;
  let tx0 = W, tx1 = -1, ty0 = bh, ty1 = -1;
  for (let y = t0; y < t0 + bh; y++) for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; if (Math.max(Math.abs(d[i] - col[0]), Math.abs(d[i + 1] - col[1]), Math.abs(d[i + 2] - col[2])) > 70) { if (x < tx0) tx0 = x; if (x > tx1) tx1 = x; if (y < ty0) ty0 = y; if (y > ty1) ty1 = y; } }
  ty0 -= t0; ty1 -= t0;  // 띠 안 자리로
  const th = Math.round(W * BAND_H);
  const hasTxt = tx1 >= tx0 && ty1 >= ty0;
  let ts = 1, tw = 0, tH = 0;
  if (hasTxt) { tw = tx1 - tx0 + 1; tH = ty1 - ty0 + 1; ts = W * BAND_TXT / tH; if (tw * ts > W * 0.9) ts = W * 0.9 / tw; if (tH * ts > th * 0.7) ts = th * 0.7 / tH; }
  const redraw = hasTxt && !!label;  // 문구를 알면 늘 같은 글꼴·크기로 새로 씀(6% 안 차이도 그대로 두면 그림마다 글자 크기가 달라짐 · 호규상 12/17)
  if (hasTxt && !redraw) ts = Math.min(ts, FIT_UP);
  if (!t0 && !redraw && Math.abs(th - bh) <= Math.max(2, W * 0.004) && (!hasTxt || Math.abs(ts - 1) < 0.06)) return null;  // 이미 맞음
  const e = t0 + bh;  // 띠 끝 줄(띠 위 여백 포함해 여기까지 바꿈)
  const o = document.createElement("canvas"); o.width = W; o.height = H - e + th; const og = o.getContext("2d");
  // 겨자 띠를 새로 쓸 때는 Gemini가 칠한 칙칙한 겨자(실측 #E1AA2F 꼴) 대신 정해진 밝은 겨자 #F4C430·어두운 차콜 #1F1A0E 글자로 칠함(호규상 12/17 "좀 더 밝은 겨자색 … 너무 칙칙하니까")
  const mustard = col[0] > col[1] && col[1] > col[2] && col[0] - col[2] > 100, paint = redraw && mustard;
  og.fillStyle = paint ? BAND_BG : `rgb(${col.join(",")})`; og.fillRect(0, 0, W, th);
  og.imageSmoothingQuality = "high";
  og.drawImage(c, 0, e, W, H - e, 0, th, W, H - e);
  if (redraw) {
    const ink = paint ? BAND_INK : inkColor(d, W, tx0, ty0 + t0, tx1, ty1 + t0, col), cx = (tx0 + tx1) / 2;
    const { m, a, dd } = fitFont(og, label, 600, W * BAND_TXT, W * 0.9), nw = m.width;
    og.fillStyle = ink; og.textBaseline = "alphabetic";
    og.fillText(label, Math.abs(cx - W / 2) < W * 0.04 ? (W - nw) / 2 : tx0, (th - (a + dd)) / 2 + a);
    tH = Math.round(a + dd); ts = 1;
  }
  else if (hasTxt) {
    const nw = tw * ts, nh = tH * ts, cx = (tx0 + tx1) / 2;
    const nx = Math.abs(cx - W / 2) < W * 0.04 ? (W - nw) / 2 : tx0;  // 가운데 정렬이면 가운데, 아니면 왼쪽 자리 그대로
    og.drawImage(c, tx0, ty0 + t0, tw, tH, nx, (th - nh) / 2, nw, nh);
  }
  return { canvas: o, bh, th, redraw, meas: `${t0 ? `띠 위 흰 여백 ${t0}px 없앰 · ` : ""}맨 위 띠 ${bh}px → ${th}px${redraw ? ` · 띠 글자 '${label}' ${tH}px로 새로 씀` : hasTxt ? ` · 띠 글자 ${tH}px → ${Math.round(tH * ts)}px` : ""}` };
}
window.bandFit = bandFit; window.figTexts = figTexts; window.figFonts = figFonts; window.fitFont = fitFont;
function srcLineFit(c, text) {
  const W = c.width, H = c.height, g = c.getContext("2d", { willReadFrequently: true }), d = g.getImageData(0, 0, W, H).data;
  const bgAt = y => { const a = []; for (let x = 0; x < W; x += 3) a.push((y * W + x) * 4); return [0, 1, 2].map(k => a.map(i => d[i + k]).sort((p, q) => p - q)[a.length >> 1]); };
  const bg = bgAt(H - 1);
  if (Math.min(...bg) < 200) return null;  // 맨 아래가 밝은 바탕이 아니면(진한 띠 안 자료 줄 등) 그대로
  const off = (i) => Math.max(Math.abs(d[i] - bg[0]), Math.abs(d[i + 1] - bg[1]), Math.abs(d[i + 2] - bg[2])) > 60;
  const rowInfo = y => { let n = 0, x0 = W, x1 = -1; for (let x = 0; x < W; x++) if (off((y * W + x) * 4)) { n++; if (x < x0) x0 = x; x1 = x; } return { n, x0, x1 }; };
  let y = H - 1; while (y >= 0 && rowInfo(y).n <= 2) y--;
  if (y < 0) return null;
  const b1 = y; let x0 = W, x1 = -1, maxN = 0;
  while (y >= 0) { const r = rowInfo(y); if (r.n <= 2) break; x0 = Math.min(x0, r.x0); x1 = Math.max(x1, r.x1); maxN = Math.max(maxN, r.n); y--; }
  const b0 = y + 1, hb = b1 - b0 + 1;
  let gap = 0; while (y >= 0 && rowInfo(y).n <= 2 && gap < W) { gap++; y--; }
  // 자료 줄로 볼 조건: 높이가 너비의 0.8~5%, 위로 빈 줄이 0.6% 넘게 떨어짐, 글자 폭이 너비의 80% 이하, 한 줄 안 글자 점이 줄 폭의 60% 이하(막대·띠가 아님)
  if (hb < W * 0.008 || hb > W * 0.05 || gap < Math.max(4, W * 0.006) || y < 0 || x1 - x0 > W * 0.8 || maxN > (x1 - x0 + 1) * 0.6) return null;
  // 한 줄로 이어진 글자인지: 글자 사이 빈 열이 너비의 5%를 넘으면 칸마다 따로 쓴 이름표(아래 3칸 띠 등)라 건드리지 않음
  let run = 0, maxRun = 0; for (let x = x0; x <= x1; x++) { let ink = false; for (let yy = b0; yy <= b1 && !ink; yy++) ink = off((yy * W + x) * 4); run = ink ? 0 : run + 1; maxRun = Math.max(maxRun, run); }
  if (maxRun > W * 0.05) return null;
  const tgt = Math.round(W * SRC_H); let sc = tgt / hb;
  const tw = (x1 - x0 + 1) * sc; if (tw > W * 0.92) sc = W * 0.92 / (x1 - x0 + 1);
  const redraw = !!text;  // 문구를 알면 늘 같은 글꼴·크기로 새로 씀(키우면 흐려지고, 6% 안 차이도 두면 그림마다 크기가 달라짐 · 호규상 12/17)
  if (!redraw) sc = Math.min(sc, FIT_UP);
  const padB = Math.round(W * 0.015);
  if (!redraw && Math.abs(sc - 1) < 0.06) { sc = 1; if (H - 1 - b1 >= padB * 0.6) return { canvas: c, info: { hb, tgt, sc: 1 }, meas: `자료 줄 글자 ${hb}px 그대로(너비의 ${(hb / W * 100).toFixed(1)}%)` }; }  // 크기는 맞는데 맨 아래에 붙었으면 아래 여백만 더함
  // 자료 줄 위는 글자 바로 위 2줄만 빼고 모두 그대로 둠(빈 줄 판정은 바탕과 60 넘게 다른 점만 봐서, 회색 바탕 위 흰 카드 아랫부분·옅은 그림자도 '빈 줄'로 셌음
  // → 예전엔 빈 줄째 바탕색으로 덮어 카드 아랫부분이 지워짐 · 호규상 12/17 어학 AI 그림, 위 빈 줄은 원래 간격 그대로 남음)
  // 문구를 알면 정해진 한 크기로 씀 — 한 줄에 안 들어가면 글자를 줄이지 않고 두 줄로 나눔(호규상 12/17 "글자 크기는 일관적인지" · 긴 문구만 작아지던 것)
  let lines = [text], LH = 0;
  if (redraw) {
    const f0 = fitFont(g, text, 400, tgt, Infinity);
    if (f0.m.width > W * 0.92) {
      const sp = [...text.matchAll(/ · | /g)].map(x => x.index), mid = text.length / 2;
      if (sp.length) { const k = sp.reduce((p, q) => Math.abs(q - mid) < Math.abs(p - mid) ? q : p); const cut = text.slice(k, k + 3) === " · " ? 3 : 1; lines = [text.slice(0, k).trim(), text.slice(k + cut).trim()]; }
    }
    LH = Math.round((f0.a + f0.dd) * 1.6);
  }
  const nh = redraw ? Math.round(tgt + (lines.length - 1) * LH) : Math.round(hb * sc), gapK = Math.min(2, gap);
  const keepH = b0 - gapK;
  const NH = keepH + gapK + nh + padB;
  const o = document.createElement("canvas"); o.width = W; o.height = NH; const og = o.getContext("2d");
  og.fillStyle = `rgb(${bg.join(",")})`; og.fillRect(0, 0, W, NH);
  og.drawImage(c, 0, 0, W, keepH, 0, 0, W, keepH);
  const cx = (x0 + x1) / 2, nw = (x1 - x0 + 1) * sc;
  const place = w => Math.abs(cx - W / 2) < W * 0.03 ? (W - w) / 2 : x1 > W * 0.7 && x0 > W * 0.4 ? x1 + 1 - w : x0;  // 가운데·오른쪽 정렬이면 그 정렬 그대로
  if (redraw) {
    const ink = inkColor(d, W, x0, b0, x1, b1, bg);
    let a = 0, dd = 0;
    lines.forEach((ln, k) => { const f = fitFont(og, ln, 400, tgt, W * 0.92); a = f.a; dd = f.dd; og.fillStyle = ink; og.textBaseline = "alphabetic"; og.fillText(ln, place(f.m.width), keepH + gapK + k * LH + (tgt - (a + dd)) / 2 + a); });
    return { canvas: o, info: { hb, tgt: Math.round(a + dd), sc, redraw: true, lines: lines.length }, meas: `자료 줄 '${text}' 너비의 ${((a + dd) / W * 100).toFixed(1)}% 높이로 새로 씀${lines.length > 1 ? "(두 줄)" : ""}(원래 ${hb}px)` };
  }
  og.imageSmoothingQuality = "high"; og.drawImage(c, x0, b0, x1 - x0 + 1, hb, place(nw), keepH + gapK, nw, nh);
  return { canvas: o, info: { hb, tgt: nh, sc }, meas: sc === 1 ? `자료 줄 아래 여백 ${padB}px 더함` : `자료 줄 글자 ${hb}px → ${nh}px(너비의 ${(nh / W * 100).toFixed(1)}%)` };
}
window.srcLineFit = srcLineFit;
window.wmCropLead = wmCropLead; window.wmBox = wmBox;  // 시험(dev/check_wm.js)에서 부름
const WMFIX = {};
document.addEventListener("click", e => {
  const b = e.target.closest("[data-wmfix]"); if (!b) return;
  const i = b.dataset.wmfix, inp = document.createElement("input"); inp.type = "file"; inp.accept = "image/*"; inp.hidden = true; document.body.appendChild(inp);
  inp.onchange = () => { const f = inp.files && inp.files[0]; inp.remove(); if (!f) return; const img = new Image(); img.onload = () => { WMFIX[i] = { img, fin: b.dataset.final || "" }; drawWmFix(i); }; img.onerror = () => toast("그림을 열지 못했어요"); img.src = URL.createObjectURL(f); };
  inp.click();
});
// 그림을 카드에 끌어다 놓거나, 카드에 마우스를 올린 채 붙여 넣으면(Ctrl+V) 바로 잘라 냄 — 파일 고르기 없이(호규상 12/2 "사진 갖다 붙이면?")
let WM_HOVER = null;
function wmTake(btn, file) {
  if (!btn || !file || !/^image\//.test(file.type)) return;
  const i = btn.dataset.wmfix || btn.dataset.remat, img = new Image();
  img.onload = () => { if (btn.dataset.wmfix != null) { WMFIX[i] = { img, fin: btn.dataset.final || "" }; drawWmFix(i); } else { REMAT[i] = { img, cap: REMAT[i]?.cap ?? btn.dataset.cap }; drawRemat(i); } };
  img.onerror = () => toast("그림을 열지 못했어요"); img.src = URL.createObjectURL(file);
}
const wmBtnOf = el => el?.closest?.(".ip-card")?.querySelector("[data-wmfix],[data-remat]");
document.addEventListener("mouseover", e => { const b = wmBtnOf(e.target); if (b) WM_HOVER = b; });
document.addEventListener("dragover", e => { if (wmBtnOf(e.target)) { e.preventDefault(); e.target.closest(".ip-card").classList.add("drop"); } });
document.addEventListener("dragleave", e => { e.target.closest?.(".ip-card")?.classList.remove("drop"); });
document.addEventListener("drop", e => { const b = wmBtnOf(e.target); if (!b) return; e.preventDefault(); e.target.closest(".ip-card").classList.remove("drop"); wmTake(b, e.dataTransfer?.files?.[0]); });
document.addEventListener("paste", e => {
  if (e.target.closest?.("input,textarea,[contenteditable]")) return;
  const f = [...(e.clipboardData?.files || [])].find(x => /^image\//.test(x.type)); const b = WM_HOVER && document.body.contains(WM_HOVER) ? WM_HOVER : null;
  if (f && b) { e.preventDefault(); wmTake(b, f); } else if (f) toast("붙여 넣을 그림 카드 위에 마우스를 올린 채 Ctrl+V 해 주세요");
});
async function drawWmFix(i) {
  const box = document.getElementById("ipRemat" + i), st = WMFIX[i]; if (!box || !st) return;
  try {
    const wp = DRAFT && DRAFT.style === "wp";
    // 워드프레스: 흰 띠 없이 온 Gemini 웹 그림도 맨 아래 7%를 잘라 냄, 대표는 지시문에 흰 띠 문장이 없어도 16:9(호규상 12/17)
    const texts = figTexts((imagePrompts(DRAFT?.text || "")[+i] || {}).glyph); await figFonts(texts);
    const r = wmCropLead(st.img, wp && +i === 0 && !WM_LEAD[st.fin] ? "16:9" : st.fin, +i === 0, { web: wp, texts }); st.r = r;
    if (wp) return drawWpImg(i, r, st);  // 워드프레스: 대표 1200×675·본문 긴 변 1600px WebP, 이미지 목록의 파일명으로 → 사이트에 올림
    const url = r.canvas.toDataURL("image/png");
    const warn = (r.srcWarn ? `<p class="ip-warn">${esc(r.srcWarn)}</p>` : "") + (!r.wmOk ? `<p class="ip-warn">워터마크 자리(오른쪽 아래 가장자리에서 ${WM.near}~${WM.far}px)가 다 가려지지 않았을 수 있어요 — 그림을 확인해 주세요</p>` : r.busy === 1 ? `<p class="ip-warn">Gemini가 맨 아래 흰 띠를 그리지 않아 자르지 못했어요 — 오른쪽 아래에 워터마크가 남아 있어요. Gemini에서 같은 프롬프트로 한 번 더 받아 주세요.</p>` : r.busy === 2 ? `<p class="ip-warn">맨 아래 흰 띠가 얇아(${r.src.band}px) 그만큼만 잘랐어요 — 워터마크 일부가 남았을 수 있어요. 오른쪽 아래를 확인하고, 남았으면 Gemini에서 한 번 더 받아 주세요.</p>` : "");
    box.hidden = false;
    box.innerHTML = `<img alt="워터마크를 가린 그림 #${+i + 1}" src="${url}">
      <p class="ip-meas">${esc(r.meas)} · 워터마크 자리 ${r.wmOk ? "가려짐" : "확인 필요"}</p>${warn}
      <div class="ip-btns"><a class="btn dark sm" download="그림${+i + 1}.png" href="${url}">PNG 받기</a><button class="btn sm" type="button" data-wmcopy="${i}">그림 복사</button></div>`;
  } catch (err) { toast(err.message); }
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-wmcopy]"); if (!b) return; const r = WMFIX[b.dataset.wmcopy]?.r; if (!r) return;
  try { const blob = await new Promise(ok => r.canvas.toBlob(ok, "image/png")); await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]); toast("그림을 복사했어요 — 네이버 편집기에 붙여 넣으세요"); }
  catch (err) { toast("이 브라우저에서는 그림 복사가 안 돼요 — ‘PNG 받기’로 받아 주세요"); }
});
/* 워드프레스 그림 저장: 네이버와 같은 그림(Gemini는 흰 띠를 잘라 워터마크 없앰) → 대표 가로 1200px·본문 긴 변 1600px, WebP 300KB 이하, 파일명은 '■ 이미지 목록' 그대로(호규상 12/7 "워드프레스에도 워터마크 없는 이미지") */
async function wpImgBlob(md, i, r) {  // 카드에 붙여 넣을 때와 자동 올리기가 같이 씀(한 곳)
  const info = wpInfo(md), it = info.imgs[+i] || {}, lead = it.kind ? it.kind === "대표" : +i === 0;
  // 비율은 그대로(네이버와 같은 그림): 대표는 가로 1200px, 본문은 긴 변 1600px 이하(키우지 않음)
  const sw = r.canvas.width, sh = r.canvas.height, k = Math.min(1, lead ? 1200 / sw : 1600 / Math.max(sw, sh));
  const W = Math.round(sw * k), H = Math.round(sh * k);
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d");
  g.imageSmoothingQuality = "high"; g.drawImage(r.canvas, 0, 0, W, H);
  // 화질 최대(호규상 12/7 "이미지의 퀄리티와 짜임새를 최고로"): 0.95부터, 대표만 300KB(포맷 규격)를 넘으면 한 단계씩 낮춤
  let q = 0.95, blob = null;
  for (; q >= 0.5; q -= 0.05) { blob = await new Promise(ok => cv.toBlob(ok, "image/webp", q)); if (!blob || !lead || blob.size <= 300 * 1024) break; }
  if (!blob || blob.type !== "image/webp") blob = await new Promise(ok => cv.toBlob(ok, "image/jpeg", 0.85));
  const name = (it.file || `image-${+i + 1}.webp`).replace(/\.(webp|jpe?g)$/i, "") + (blob.type === "image/webp" ? ".webp" : ".jpg");
  return { blob, name, cv, W, H, lead, it };
}
async function drawWpImg(i, r, st) {
  const box = document.getElementById("ipRemat" + i);
  const { blob, name, cv, W, H, lead, it } = await wpImgBlob(DRAFT.text, i, r);
  const url = URL.createObjectURL(blob); st.wp = { blob, name, cv, W, H, alt: it.alt || "", ok: r.wmOk };
  WPIMG[i] = st;
  box.hidden = false;
  box.innerHTML = `<img alt="${esc(it.alt || "")}" src="${url}" data-wpimgcopy="${i}" title="누르면 그림 파일이 복사돼요 — 워드프레스 편집기에서 Ctrl+V" style="cursor:copy">
    <p class="ip-meas">${W}×${H} · ${Math.round(blob.size / 1024)}KB · ${esc(name)}${lead && blob.size > 300 * 1024 ? " · 300KB 넘음" : ""} · 워터마크 자리 ${r.wmOk ? "잘림" : "확인 필요"}</p>
    ${!r.wmOk ? `<p class="ip-warn">워터마크가 남았을 수 있어요(${esc(r.meas)}) — 오른쪽 아래를 확인하고, 괜찮으면 '워드프레스에 올리기'를 눌러 주세요</p>` : ""}
    <p class="ip-meas" id="wpUp${i}"></p>
    <div class="ip-btns"><a class="btn dark sm" download="${esc(name)}" href="${url}" title="${esc(name)}">WebP 받기</a><button class="btn sm" type="button" data-wpimgcopy="${i}">그림 복사</button>${it.alt ? `<button class="btn sm wide" type="button" data-wpcopy="${esc(it.alt)}" title="워드프레스 미디어의 '대체 텍스트' 칸에 붙여 넣을 그림 설명">대체 텍스트(alt) 복사</button>` : ""}${!r.wmOk ? `<button class="btn sm" type="button" data-wpup="${i}">워드프레스에 올리기</button>` : ""}</div>`;
  if (r.wmOk) await wpManualUp(i);  // 워터마크 자리를 잘랐으면 바로 사이트에 올림
}
/* 그림 카드에 끌어다 놓은 그림 → 사이트에 올리고(초안에 wp_media로 기록) → 이미지 목록의 그림이 다 모이면 바로 발행(호규상 12/17 Gemini 웹 그림 → 워드프레스 한 번에)
   글 짜임·이미지 블록·대표 이미지·중복 방지는 자동 올리기와 같은 wpHtml·/api/wp/post */
const WPIMG = {};
const WPPUB = {};
async function wpManualUp(i) {
  const st = WPIMG[i], el = document.getElementById("wpUp" + i), did = DRAFT && DRAFT.id; if (!st?.wp || !did) return;
  const w = STATE.wp || {};
  if (!(w.site && w.user && w.has_pw)) { if (el) el.textContent = "워드프레스 설정(사이트·사용자 이름·애플리케이션 비밀번호)이 없어 올리지 않았어요 — 'WebP 받기'로 받아 주세요"; return; }
  try {
    if (el) el.textContent = "워드프레스에 올리는 중…";
    const up = await api("/api/wp/image", { draft_id: did, index: +i, name: st.wp.name, alt: st.wp.alt, data: await blobUrl(st.wp.blob) });
    if (el) el.innerHTML = `<b>워드프레스에 올림 ✓</b> · ${st.wp.W}×${st.wp.H} · ${Math.round(st.wp.blob.size / 1024)}KB`;
    await wpManualPublish(did, up.media);
  } catch (err) { if (el) el.innerHTML = `<em class="wp-warn">워드프레스에 올리지 못했어요: ${esc(err.message)}</em>`; }
}
document.addEventListener("click", e => { const b = e.target.closest("[data-wpup]"); if (b) wpManualUp(b.dataset.wpup); });
async function wpManualPublish(did, media) {
  let d = await api("/api/drafts/" + did); if (DRAFT && DRAFT.id === did) DRAFT = d;
  if (d.wp_post || WPPUB[did]) return;
  const info = wpInfo(d.text), all = info.imgs.length ? info.imgs : imagePrompts(d.text).map((_, k) => ({ file: `image-${k + 1}.webp` }));
  const have = all.filter(x => media[x.file] || media[String(x.file).replace(/\.webp$/i, ".jpg")]);
  const left = all.length - have.length;
  if (left > 0) { wpRunSay(did, { stage: `그림 카드로 올린 그림 ${have.length}/${all.length} · 남은 그림 ${left}장` }); return; }
  WPPUB[did] = true;
  try {
    const m = {}; for (const x of all) m[x.file] = media[x.file] || media[String(x.file).replace(/\.webp$/i, ".jpg")];
    const leadIt = all.find(x => x.kind === "대표") || all[0], featured = leadIt && m[leadIt.file] ? m[leadIt.file].id : 0;
    wpRunSay(did, { stage: "글 올리는 중" });
    await api("/api/wp/post", { draft_id: did, title: info.title || d.title || d.keyword, content: wpHtml(d.text, m), slug: info.slug, excerpt: info.summary, cat: info.cat, tags: info.tags, featured });
    WPRUN[did] = {};
    d = await api("/api/drafts/" + did); if (DRAFT && DRAFT.id === did) DRAFT = d;
    DRAFTS = await api("/api/drafts");
    wpRunSay(did, {}); toast(`‘${d.title || d.keyword}’ 워드프레스에 ${d.wp_post?.status === "publish" ? "발행" : "저장"}했어요`);
  } catch (err) { WPRUN[did] = { error: "글을 올리지 못했어요: " + err.message }; wpRunSay(did, {}); }
  finally { WPPUB[did] = false; }
}

const REMAT = {};
document.addEventListener("click", e => {
  const b = e.target.closest("[data-remat]"); if (!b) return;
  const i = b.dataset.remat, inp = document.createElement("input"); inp.type = "file"; inp.accept = "image/*";
  inp.hidden = true; document.body.appendChild(inp);  // 문서에 붙여야 모든 브라우저에서 파일 고르기 창이 뜸
  inp.onchange = () => { const f = inp.files && inp.files[0]; inp.remove(); if (!f) return; const img = new Image(); img.onload = () => { REMAT[i] = { img, cap: REMAT[i]?.cap ?? b.dataset.cap }; drawRemat(i); }; img.onerror = () => toast("그림을 열지 못했어요"); img.src = URL.createObjectURL(f); };
  inp.click();
});
async function drawRemat(i) {
  const box = document.getElementById("ipRemat" + i), st = REMAT[i]; if (!box || !st) return;
  try {
    const r = await rematImage(st.img, st.cap); st.r = r;
    if (DRAFT && DRAFT.style === "wp") return drawWpImg(i, { ...r, wmOk: true }, st);  // 워드프레스 여행·맛집: 흰 매트를 다시 맞춘 그림을 그대로 올림
    const url = r.canvas.toDataURL("image/png");
    box.hidden = false;
    box.innerHTML = `<img alt="테두리를 맞춘 그림 #${+i + 1}" src="${url}">
      <p class="ip-meas">${r.W}×${r.H}px · 사진 폭 ${(r.pw / r.W * 100).toFixed(1)}% · 네 면 ${r.side}px</p>
      ${st.cap ? `<p class="ip-meas">사진 설명: ${esc(st.cap)} — 네이버에서 그림을 누르고 '사진 설명' 칸에 붙여 넣으세요</p>` : ""}
      <div class="ip-btns"><a class="btn dark sm" download="그림${+i + 1}_테두리.png" href="${url}">PNG 받기</a><button class="btn sm" type="button" data-rematcopy="${i}">그림 복사</button>${st.cap ? `<button class="btn sm" type="button" data-copy="${esc(st.cap)}">사진 설명 복사</button>` : ""}</div>`;
  } catch (err) { toast(err.message); }
}
// 워드프레스 그림 복사: 클립보드는 PNG만 받으므로 같은 크기 PNG로 — 붙여 넣으면 편집기가 바로 올림(파일명·WebP를 지키려면 'WebP 받기')
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-wpimgcopy]"); if (!b) return; e.preventDefault(); const w = WPIMG[b.dataset.wpimgcopy]?.wp; if (!w?.cv) return;
  try { const blob = await new Promise(ok => w.cv.toBlob(ok, "image/png")); await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]); toast("그림을 복사했어요 — 워드프레스 이미지 블록에 붙여 넣으세요(PNG로 올라감)"); }
  catch (err) { toast("이 브라우저에서는 그림 복사가 안 돼요 — ‘WebP 받기’로 받아 주세요"); }
});
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-rematcopy]"); if (!b) return; const r = REMAT[b.dataset.rematcopy]?.r; if (!r) return;
  try { const blob = await new Promise(ok => r.canvas.toBlob(ok, "image/png")); await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]); toast("그림을 복사했어요 — 네이버 편집기에 붙여 넣으세요"); }
  catch (err) { toast("이 브라우저에서는 그림 복사가 안 돼요 — ‘PNG 받기’로 받아 주세요"); }
});
