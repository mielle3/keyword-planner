// 뉴스 화면 '여러 개 골라 기획안 한꺼번에' 시험(호규상 12/1 "몇 가지를 선택한 후 기획안을 자동으로 한꺼번에 만들어달라고 할 수 없나" · 허브 orders 1dee1b5)
// 5개 고름(기사 4 + 블로그 제안 1) → 차례로 완료 · 하나 실패해도 나머지 계속 · 실패는 '다시' · 결과는 저장함 · 기획안을 만든 기사는 검토 표시 저절로 · 서랍이 열리지 않음
// /api/news·/api/analyze는 견본으로 바꿔 끼움(네트워크·AI 없이). 1440×900·1280×640·390×844 캡처.
// 실행: node dev/check_news_batch.js [캡처 폴더]
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || "", PORT = 8889;
const rows = ["금리 인하 발표", "청년 월세 지원", "실패할 기사", "전기요금 동결", "독감 백신 접종", "수능 성적 발표"].map((t, i) => ({
  title: `${t} — 견본 기사 ${i + 1}`, link: `https://example.com/news/${i + 1}`, source: "견본일보", pub: "12/1", terms: [t.split(" ").slice(0, 2).join(" ")] }));
const fake = kw => ({ id: "an-" + encodeURIComponent(kw), keyword: kw, topic: "경제 뉴스", score: 60, kind: "news", learned: "", score_notes: [],
  brief: { titles: [kw + " 정리"], outline: [], angle: "", why: "" }, metrics: {}, src: {} });

(async () => {
  let fail = 0; const ok = (c, m) => { if (!c) fail++; console.log((c ? "✓ " : "✗ ") + m); };
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpnb-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const clearSaved = async () => { for (const x of await (await fetch(`http://127.0.0.1:${PORT}/api/saved`)).json()) await fetch(`http://127.0.0.1:${PORT}/api/saved`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "remove", keyword: x.item.keyword }) }); };
  const br = await chromium.launch();
  for (const [w, h] of [[1440, 900], [1280, 640], [390, 844]]) {
    await clearSaved();  // 폭마다 빈 저장함에서 시작
    const pg = await br.newPage({ viewport: { width: w, height: h } });
    let calls = 0, failOn = true;
    await pg.route("**/api/news*", r => r.fulfill({ json: { fetched_at: new Date().toISOString(), sections: { "경제": rows }, dropped: {} } }));
    await pg.route("**/api/analyze", async r => {
      const kw = JSON.parse(r.request().postData() || "{}").keyword; calls++;
      await new Promise(z => setTimeout(z, 150));
      if (failOn && /실패/.test(kw)) return r.fulfill({ status: 500, json: { error: "견본 실패(검색 데이터를 못 가져옴)" } });
      return r.fulfill({ json: { keyword: kw, items: [fake(kw)] } });
    });
    await pg.goto(`http://127.0.0.1:${PORT}/`);
    await pg.evaluate(() => { localStorage.clear(); });
    await pg.click("[data-tab=news]"); await pg.waitForSelector("[data-pick^='nw:']");
    // 블로그 제안 목록도 고를 수 있게: 오늘의 추천 결과 견본
    await pg.evaluate(() => { RESULT = { generated_at: new Date().toISOString(), topics: [{ name: "경제 뉴스", items: [{ id: "p1", keyword: "예금 금리 비교", topic: "경제 뉴스", score: 70, brief: { titles: ["예금 금리 비교 정리"] }, metrics: {}, src: {} }] }], top: [] }; renderNews(); });
    const picks = await pg.$$("[data-pick^='nw:']");
    for (const i of [0, 1, 2, 3]) await picks[i].check();
    await pg.check("[data-pick='it:p1']");
    ok(await pg.$eval("#nbGo", b => b.textContent.trim()) === "선택한 5개 기획안 만들기", `${w} 5개 고르면 '선택한 5개 기획안 만들기' 단추`);
    if (OUT) await pg.screenshot({ path: path.join(OUT, `뉴스_고름_${w}.png`) });
    await pg.click("#nbGo");
    await pg.waitForFunction(() => BATCH && !BATCH.running, null, { timeout: 30000 });
    const st = await pg.evaluate(() => ({ states: BATCH.list.map(x => x.kw + ":" + x.state), saved: SAVED.map(s => s.item.keyword), drawer: !!document.querySelector(".drawer.open, #drawer[open], .drawer[aria-hidden=false]"),
      reviewed: [...reviewedSet()].length, line: document.querySelector("#newsBatch .nb-line:last-of-type")?.textContent || "", retry: document.querySelectorAll("[data-nbretry]").length }));
    ok(st.states.filter(s => /:ok$|:same$/.test(s)).length === 4 && st.states.some(s => /실패.*:fail$/.test(s)), `${w} 차례로 4개 완료·1개 실패, 실패 뒤도 계속 ${st.states.join(", ")}`);
    ok(st.saved.length === 4 && st.saved.includes("예금 금리 비교"), `${w} 다 만든 기획안은 저장함에 모임 ${st.saved.join(", ")}`);
    ok(st.reviewed === 3 && !st.drawer && st.retry === 1 && /5개 중 4개 완료 · 실패 1/.test(st.line), `${w} 검토 표시 저절로(기사 3)·서랍 안 열림·실패에 '다시' — '${st.line.trim()}'`);
    if (OUT) await pg.screenshot({ path: path.join(OUT, `뉴스_결과_${w}.png`) });
    failOn = false;
    await pg.click("[data-nbretry]"); await pg.waitForFunction(() => BATCH && !BATCH.running, null, { timeout: 15000 });
    const st2 = await pg.evaluate(() => ({ fails: BATCH.list.filter(x => x.state === "fail").length, saved: SAVED.length }));
    ok(st2.fails === 0 && st2.saved === 5, `${w} '다시' 누르면 그것만 다시 만들어 저장함 5개`);
    // 같은 핵심어가 이미 있으면 다시 만들지 않음
    const before = calls; await pg.locator("[data-pick^='nw:']").first().check(); await pg.click("#nbGo"); await pg.waitForFunction(() => BATCH && !BATCH.running);
    ok(calls === before, `${w} 같은 핵심어는 다시 만들지 않음(분석 호출 ${calls - before}번)`);
    await pg.close();
  }
  await br.close(); srv.kill();
  console.log(fail ? `✗ 뉴스 여러 개 기획안 시험 ${fail}곳 실패` : "✓ 뉴스 여러 개 기획안 시험 모두 통과");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
