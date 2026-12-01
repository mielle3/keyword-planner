// 고르기 줄 오와 열 · 테두리 두께 시험(호규상 12/1 "그래도 오와 열은 맞추자", "전체적인 테두리 두께를 줄일 것"):
// 새 글 창(글 종류·이미지 포맷·대표 그림·카테고리)과 초안 화면(대표 그림·그림 포맷) 고르기 줄을 1440×900·1280×640·390×844에서 잰다.
// 실패: 한 줄 안 칸 폭 차이 1px 초과, 같은 묶음 줄 끝(오른쪽) 2px 초과 어긋남, 가로 넘침, CSS에 2px 이상 테두리.
// 실행: node dev/check_layout.js [캡처 폴더]
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || "", PORT = 8897;

(async () => {
  let fail = 0; const say = (ok, msg) => { if (!ok) fail++; console.log((ok ? "✓ " : "✗ ") + msg); };
  // CSS 테두리 두께: 2px 이상(1.5px 포함 1px 넘는 값) 0곳이어야 함
  const css = fs.readFileSync(path.join(ROOT, "static", "app.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const thick = [...css.matchAll(/border(?:-(?:top|right|bottom|left))?(?:-width)?\s*:[^;}]*?(\d*\.?\d+)px/g)].filter(m => !/radius/.test(m[0]) && parseFloat(m[1]) > 1);
  say(!thick.length, `CSS 테두리 1px 넘는 곳 ${thick.length}곳${thick.length ? ": " + thick.slice(0, 5).map(m => m[0].trim()).join(" | ") : ""}`);
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kplay-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const md = fs.readFileSync(path.join(ROOT, "dev", "sample_gemini_travel_end.md"), "utf8").replace("[본문 시작]\n", "[본문 시작]\n\n1박 2일 코스로 돌았습니다.\n");  // 일차가 있는 여행 글 → '일러스트 코스' 추천 표시가 보이게
  const rec = await (await fetch(`http://127.0.0.1:${PORT}/api/draft/import`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: md, item: { keyword: "강원 고성 가볼만한 곳" } }) })).json();
  const br = await chromium.launch();
  const measure = (sel) => [...document.querySelectorAll(sel)].filter(s => s.offsetParent).map(s => {
    // 잘림: 칸 안 내용(추천 표시 포함)이 칸 밖으로 넘치지 않고, 추천 표시는 칸 밖에 걸쳐 놓지 않음(호규상 12/1 '추천' 잘림)
    const clip = [...s.children].filter(c => getComputedStyle(c).display !== "none" && (c.scrollWidth > c.clientWidth + 1 || c.scrollHeight > c.clientHeight + 1 || (c.textContent.trim() && c.getBoundingClientRect().height < parseFloat(getComputedStyle(c).fontSize) * 1.6) || (c.classList.contains("rec") && getComputedStyle(c, "::after").position === "absolute"))).map(c => c.textContent.trim());
    const recs = s.querySelectorAll(".rec").length;
    const squash = s.getBoundingClientRect().height + 1 < Math.max(0, ...[...s.children].filter(c => getComputedStyle(c).display !== "none").map(c => c.getBoundingClientRect().height));  // 줄이 칸보다 낮게 눌림(12/1 가져오기 창 단계 줄 2px)
    if (squash) clip.push("줄 높이 눌림");
    const els = [...s.children].filter(c => getComputedStyle(c).display !== "none"), kids = els.map(c => c.getBoundingClientRect());
    // 칸 구분선: 같은 줄에서 앞 칸 바로 뒤 칸(빈칸 포함)은 왼쪽 구분선이 보여야 함 — 없으면 앞 칸이 넓어 보임(12/1 '문화' 칸)
    const noLine = els.filter((c, i) => i && Math.round(kids[i].top) === Math.round(kids[i - 1].top) && parseFloat(getComputedStyle(c).borderLeftWidth) === 0 && parseFloat(getComputedStyle(els[i - 1]).borderRightWidth) === 0
      && getComputedStyle(c).boxShadow === "none" && ![c, els[i - 1]].some(x => x.getAttribute("aria-checked") === "true")).length;  // 고른 칸은 검은 바탕 끝이 경계
    const r = s.getBoundingClientRect();
    const rows = {}; kids.forEach(k => { const y = Math.round(k.top); (rows[y] = rows[y] || []).push(Math.round(k.width * 10) / 10); });
    const hs = kids.map(k => k.height), hSpread = Math.round((Math.max(...hs) - Math.min(...hs)) * 10) / 10;  // 줄바꿈해도 칸 높이 같음
    return { id: s.id, clip, recs, noLine, hSpread, right: Math.round(r.right * 10) / 10, rows: Object.values(rows) };
  });
  for (const [w, h] of [[1440, 900], [1280, 640], [390, 844]]) {
    const pg = await br.newPage({ viewport: { width: w, height: h } });
    await pg.goto(`http://127.0.0.1:${PORT}/`);
    await pg.click("#writeNew"); await pg.waitForSelector("#wCat", { state: "visible" }); await pg.waitForTimeout(300);
    await pg.fill("#wKeyword", "강원 고성 1박 2일 여행"); await pg.click('[data-wi="travel"]'); await pg.waitForTimeout(300);  // 추천 표시가 뜨는 경우
    const groups = [["새 글 창", await pg.evaluate(measure, "#writeDialog .seg")]];
    if (OUT) await pg.screenshot({ path: path.join(OUT, `새글창_${w}.png`), fullPage: false });
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
    // 원고 가져오기 창(v245): 고성 견본(그림 지시문이 끝에 몰린 Gemini 꼴)을 넣고 '고르기·확인' 화면
    await pg.click("[data-tab=drafts]"); await pg.waitForTimeout(300);
    await pg.click("#importBtn"); await pg.waitForSelector("#impText", { state: "visible" });
    await pg.fill("#impText", fs.readFileSync(path.join(ROOT, "dev", "sample_gemini_travel_dump.md"), "utf8"));
    await pg.evaluate(() => impPreview(true)); await pg.waitForSelector("#iStyle", { state: "visible" }); await pg.waitForTimeout(300);
    groups.push(["가져오기 창", await pg.evaluate(measure, "#importDialog .seg")]);
    if (OUT) await pg.screenshot({ path: path.join(OUT, `가져오기창_${w}.png`), fullPage: false });
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
    await pg.evaluate(async id => { await loadDrafts(id); }, rec.id); await pg.waitForTimeout(600);
    groups.push(["초안 화면", await pg.evaluate(measure, ".img-prompts .seg")]);
    const over = await pg.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    if (OUT) { const s = await pg.$(".img-prompts"); await s.scrollIntoViewIfNeeded(); await pg.screenshot({ path: path.join(OUT, `초안화면_${w}.png`) }); }
    say(!over, `${w}×${h} 가로 넘침 없음`);
    for (const [name, segs] of groups) {
      for (const s of segs) {
        const spread = Math.max(...s.rows.map(r => Math.max(...r) - Math.min(...r)));
        say(!s.clip.length, `${w} ${name} #${s.id}: 칸 밖 잘림·걸침 ${s.clip.length}곳${s.clip.length ? " " + s.clip.join(",") : ""}${s.recs ? " (추천 표시 " + s.recs + "개)" : ""}`);
        say(s.hSpread <= 1, `${w} ${name} #${s.id}: 칸 높이 차이 ${s.hSpread}px`);
        say(!s.noLine, `${w} ${name} #${s.id}: 칸 구분선 빠진 곳 ${s.noLine}곳`);
        say(spread <= 1, `${w} ${name} #${s.id}: 칸 폭 ${s.rows.map(r => r.join("/")).join(" | ")}px (차이 ${spread.toFixed(1)}px) · 줄 끝 x=${s.right}`);
      }
      const rights = segs.map(s => s.right);
      if (rights.length) say(Math.max(...rights) - Math.min(...rights) <= 2, `${w} ${name} 줄 끝 맞춤: ${rights.join(", ")} (어긋남 ${(Math.max(...rights) - Math.min(...rights)).toFixed(1)}px)`);
    }
    // 뉴스 화면: 위 '블로그 제안' 줄과 아래 기사 줄의 고르기 네모가 같은 열(왼쪽 끝·크기) — 뉴스·분석 결과는 견본(v250)
    await pg.route("**/api/news*", r => r.fulfill({ json: { fetched_at: new Date().toISOString(), sections: { "경제": [1, 2, 3].map(i => ({ title: `견본 기사 ${i}`, link: `https://example.com/${i}`, source: "견본", pub: "12/1", terms: ["견본 " + i] })) }, dropped: {} } }));
    await pg.click("[data-tab=news]"); await pg.waitForSelector("[data-pick^='nw:']");
    await pg.evaluate(() => { RESULT = { generated_at: new Date().toISOString(), topics: [{ name: "경제 뉴스", items: [{ id: "p1", keyword: "견본 제안", topic: "경제 뉴스", score: 70, brief: { titles: ["견본 제안 정리"] }, metrics: {}, src: {} }] }], top: [] }; renderNews(); });
    const boxes = await pg.$$eval("#view-news .nr-check", ls => ls.map(l => { const r = l.getBoundingClientRect(); return [Math.round(r.left * 10) / 10, Math.round(r.width * 10) / 10, Math.round(r.height * 10) / 10]; }));
    const lefts = boxes.map(b => b[0]), sizes = boxes.map(b => b[1] + "×" + b[2]);
    say(boxes.length >= 4 && Math.max(...lefts) - Math.min(...lefts) <= 1 && new Set(sizes).size === 1, `${w} 뉴스 고르기 네모 같은 열: 왼쪽 끝 ${[...new Set(lefts)].join("/")} · 크기 ${[...new Set(sizes)].join("/")} (${boxes.length}개)`);
    if (OUT) await pg.screenshot({ path: path.join(OUT, `뉴스_${w}.png`) });
    await pg.close();
  }
  await br.close(); srv.kill();
  console.log(fail ? `✗ 화면 정렬·테두리 시험 ${fail}곳 실패` : "✓ 화면 정렬·테두리 시험 모두 통과");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
