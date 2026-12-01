// 그림자 잘림 시험(호규상 12/1 "왜 밑에는 그림자가 없어? 이런 실수는 왜 생기는걸까" — 초안 목록에서 고른 카드의 아래 그림자가 목록 칸 끝에서 잘림):
// 딱딱한 그림자(번지기 0, 오른쪽·아래로 민 그림자)가 있는 보이는 요소마다, 그림자 끝(오른쪽·아래)이 가장 가까운 넘침 자르기 조상 칸 안에 들어오는지 잰다.
// 스크롤 칸이면 스크롤 내용 끝(scrollHeight·scrollWidth)까지, 자르기 칸이면 보이는 칸 끝까지. 1440×900·1280×640·390×844.
// 실행: node dev/check_shadow.js [캡처 폴더]
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || "", PORT = 8890;

const MEASURE = () => {
  const bad = [];
  for (const el of document.querySelectorAll("body *")) {
    const cs = getComputedStyle(el);
    if (cs.boxShadow === "none" || !el.getClientRects().length || cs.visibility === "hidden") continue;
    // 번지기 0인 그림자 중 가장 많이 민 값(오른쪽 ox, 아래 oy)
    let ox = 0, oy = 0;
    for (const part of cs.boxShadow.split(/,(?![^(]*\))/)) {
      if (/inset/.test(part)) continue;
      const n = (part.replace(/rgba?\([^)]*\)|#[0-9a-f]+|[a-z]+\([^)]*\)/gi, "").match(/-?\d+(\.\d+)?px/g) || []).map(parseFloat);
      if (n.length >= 2 && (n[2] || 0) === 0) { ox = Math.max(ox, n[0] + (n[3] || 0)); oy = Math.max(oy, n[1] + (n[3] || 0)); }
    }
    if (ox <= 0 && oy <= 0) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    let a = el.parentElement;
    while (a && a !== document.body && a !== document.documentElement) {
      const s = getComputedStyle(a);
      if (/(auto|scroll|hidden|clip)/.test(s.overflowX + s.overflowY) && a.getClientRects().length) break;
      a = a.parentElement;
    }
    if (!a || a === document.body || a === document.documentElement) continue;
    const s = getComputedStyle(a), ar = a.getBoundingClientRect();
    const left = ar.left + a.clientLeft, top = ar.top + a.clientTop;
    const scrollY = /(auto|scroll)/.test(s.overflowY), scrollX = /(auto|scroll)/.test(s.overflowX);
    // 요소 자체가 칸 밖으로 스크롤돼 안 보이면(가려진 줄) 대상 아님
    const viewBottom = top + a.clientHeight, viewRight = left + a.clientWidth;
    if (r.top >= viewBottom || r.left >= viewRight || r.bottom <= top || r.right <= left) continue;
    if (!scrollY && r.bottom > viewBottom + 0.5) continue;  // 요소부터 잘린 칸(말줄임 등)은 그림자 문제가 아님
    if (!scrollX && r.right > viewRight + 0.5) continue;
    const endBottom = scrollY ? top - a.scrollTop + a.scrollHeight : viewBottom;
    const endRight = scrollX ? left - a.scrollLeft + a.scrollWidth : viewRight;
    const cutB = r.bottom + oy - endBottom, cutR = r.right + ox - endRight;
    if (cutB > 0.5 || cutR > 0.5) {
      const name = el.id ? "#" + el.id : el.tagName.toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/).join(".") : "");
      const an = a.id ? "#" + a.id : a.tagName.toLowerCase() + (typeof a.className === "string" && a.className ? "." + a.className.trim().split(/\s+/)[0] : "");
      bad.push(`${name} (그림자 ${ox}/${oy}px) — ${an} 안에서 ${cutB > 0.5 ? "아래 " + cutB.toFixed(1) + "px" : ""}${cutB > 0.5 && cutR > 0.5 ? "·" : ""}${cutR > 0.5 ? "오른쪽 " + cutR.toFixed(1) + "px" : ""} 잘림`);
    }
  }
  return [...new Set(bad)];
};

(async () => {
  let fail = 0;
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpsh-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const imp = async (f, kw) => (await (await fetch(`http://127.0.0.1:${PORT}/api/draft/import`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: fs.readFileSync(path.join(ROOT, "dev", f), "utf8"), item: { keyword: kw } }) })).json());
  const br = await chromium.launch();
  const one = await imp("sample_gemini_travel_dump.md", "강원 고성 가볼만한 곳");  // 카드 하나뿐(호규상 캡처 상태)
  const scen = async (pg, w, label, prep) => {
    await prep(pg); await pg.waitForTimeout(400);
    const bad = await pg.evaluate(MEASURE);
    if (bad.length) fail += bad.length;
    console.log(`${bad.length ? "✗" : "✓"} ${w} ${label}: 그림자 잘림 ${bad.length}곳${bad.length ? "\n    " + bad.join("\n    ") : ""}`);
    if (OUT) await pg.screenshot({ path: path.join(OUT, `그림자_${label.replace(/[^\w가-힣]+/g, "_")}_${w}.png`) });
  };
  for (const [w, h] of [[1440, 900], [1280, 640], [390, 844]]) {
    const pg = await br.newPage({ viewport: { width: w, height: h } });
    await pg.goto(`http://127.0.0.1:${PORT}/`); await pg.waitForTimeout(600);
    await scen(pg, w, "오늘 화면", async () => {});
    await scen(pg, w, "초안 목록 카드 하나·고름", async p => { await p.click("[data-tab=drafts]"); await p.evaluate(async id => { await loadDrafts(id); }, one.id); });
    if (w === 1440) { await imp("sample_chatgpt_us_stock.md", "미국 배당 ETF"); await imp("sample_gemini_info_cover.md", "에너지캐시백 신청 방법"); }
    await scen(pg, w, "초안 목록 마지막 카드 고름", async p => { await p.evaluate(async () => { const ds = await api("/api/drafts"); await loadDrafts(ds[ds.length - 1].id); const l = document.querySelector(".draft-list"); if (l) l.scrollTop = l.scrollHeight; }); });
    await scen(pg, w, "새 글 창", async p => { await p.click("#writeNew"); await p.waitForSelector("#wCat", { state: "visible" }); const m = await p.$("#writeDialog .mine-body"); if (m) await m.evaluate(e => e.scrollTop = e.scrollHeight); });
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
    await scen(pg, w, "가져오기 창", async p => { await p.click("[data-tab=drafts]"); await p.click("#importBtn"); await p.fill("#impText", fs.readFileSync(path.join(ROOT, "dev", "sample_gemini_travel_dump.md"), "utf8")); await p.evaluate(() => impPreview(true)); await p.waitForSelector("#iStyle", { state: "visible" }); await p.evaluate(() => { const m = document.querySelector("#importDialog .mine-body"); m.scrollTop = m.scrollHeight; }); });
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
    await scen(pg, w, "뉴스 화면", async p => { await p.click("[data-tab=news]"); });
    await scen(pg, w, "설정 화면", async p => { await p.click("[data-tab=settings]"); });
    await pg.close();
  }
  await br.close(); srv.kill();
  console.log(fail ? `✗ 그림자 잘림 시험 ${fail}곳 실패` : "✓ 그림자 잘림 시험 모두 통과");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
