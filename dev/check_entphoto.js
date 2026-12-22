// 연예 글 사진 화면 시험(호규상 12/22 "초안을 쓰면 사진 파일도 찾아서 크롭해서 올려줘야 할 거 아냐"):
// 플래너가 내려받은 사진(여기서는 저장소의 실제 사진으로 대신)을 초안 화면이 가로 3:2 · 세로 4:5로 잘라 보여 주고,
// 출처 줄·원본 링크·'내려받기'(JPG, 긴 변 1600px 이하)·'출처 복사'가 있고, Gemini 그림 지시문 칸은 없는지 1366×768·390×844에서 잰다.
// 실제 위키미디어 검색은 하지 않음(바깥 연결 없이 돎). 실행: node dev/check_entphoto.js [캡처 폴더]
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || "", PORT = 8899;

(async () => {
  let fail = 0; const say = (ok, msg) => { if (!ok) fail++; console.log((ok ? "✓ " : "✗ ") + msg); };
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpent-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  // 초안 하나와 내려받은 사진 두 장(가로 1600×1000 · 세로 800×1200)을 미리 넣어 둠
  const did = execFileSync("python3", ["-c", `
import os, sys, json
sys.path.insert(0, ".")
import writer
from PIL import Image
st = writer.Store(sys.argv[1])
md = open("dev/sample_ent.md", encoding="utf-8").read()
rec = writer.save_draft(st, {}, {"keyword": "아이유 콘서트", "topic": "연예", "id": "t"}, [], md, "manual", "시험", None, style="ent")
d = os.path.join(sys.argv[1], "entphoto", rec["id"]); os.makedirs(d, exist_ok=True)
im = Image.open("dev/real_mats/1222_suitcase_band.webp").convert("RGB")
im.resize((1600, 1000)).save(os.path.join(d, "1.jpg"), quality=90)
im.resize((800, 1200)).save(os.path.join(d, "2.jpg"), quality=90)
cr = "사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용"
st.set_meta(rec["id"], ent_photos=[
  {"n": 1, "query": "IU singer", "file": "1.jpg", "page": "https://commons.wikimedia.org/wiki/File:A.jpg", "license": "CC BY-SA 4.0", "credit": cr, "w": 1600, "h": 1000, "where": "제목 아래"},
  {"n": 2, "query": "KSPO Dome", "file": "2.jpg", "page": "https://commons.wikimedia.org/wiki/File:B.jpg", "license": "CC BY-SA 4.0", "credit": cr, "w": 800, "h": 1200, "where": "숫자 뒤"},
  {"n": 3, "query": "nothing", "error": "이용 허락 사진을 찾지 못함"}], ent_rev=2)
old = writer.save_draft(st, {}, {"keyword": "MBC 연예대상", "topic": "연예", "id": "o"}, [], md, "manual", "시험", None, style="ent")
d2 = os.path.join(sys.argv[1], "entphoto", old["id"]); os.makedirs(d2, exist_ok=True)
im.resize((1600, 1000)).save(os.path.join(d2, "1.jpg"), quality=90)
st.set_meta(old["id"], ent_photos=[{"n": 1, "query": "Lotte", "file": "1.jpg", "page": "https://commons.wikimedia.org/wiki/File:Lotte_emblem.png", "license": "CC BY-SA 4.0", "credit": "사진: 옛규칙, CC BY-SA 4.0, 위키미디어 공용", "where": "x"}])  # v342 전에 찾은 사진(ent_rev 없음)
print(old["id"], end=" ")
json.dump({"date": "2026-12-22", "at": "2026-12-22 07:00", "seen": 64, "skipped": 22, "error": "", "items": [
  {"title": "송혜교·공유, 베드신까지 소화했다…'천천히 강렬하게' 파격 멜로 케미 아주아주 긴 제목이 화면 밖으로 넘치지 않는지 보려고 더 길게 씀", "source": "스포츠조선", "link": "https://news.example/1", "from": "구글 뉴스 연예", "rank": 25,
   "photo_query": "송혜교", "photos": 6, "photo_sample": "File:20230719 Song Hye-kyo (송혜교).jpg", "photo_page": "https://commons.wikimedia.org/wiki/File:x.jpg"},
  {"title": "BTS·임영웅, 세대별 올해를 빛낸 가수 1위", "source": "KBS", "link": "https://news.example/2", "from": "네이트 연예 랭킹", "rank": 3,
   "photo_query": "BTS", "photos": 9, "photo_sample": "File:BTS.jpg", "photo_page": "https://commons.wikimedia.org/wiki/File:y.jpg"}]},
  open(os.path.join(sys.argv[1], "ent_news.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(rec["id"])
`, data], { cwd: ROOT, env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } }).toString().trim().split(" ");
  const oldId = did.length > 1 ? did[0] : "", draftId = did[did.length - 1];
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const br = await chromium.launch();
  try {
    for (const [w, h] of [[1366, 768], [390, 844]]) {
      const pg = await br.newPage({ viewport: { width: w, height: h }, acceptDownloads: true });
      let refind = 0;  // 예전 초안이 화면을 열자마자 먼저 열릴 수 있어 화면 열기 전에 가로챔
      let dropNow = false;  // true가 되면 '관련 사진 없음 → 초안 지움' 응답
      await pg.route(`**/api/entphoto/${oldId}`, async r => { if (r.request().method() === "POST") refind++;
        await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(dropNow && r.request().method() === "GET" ? { running: false, photos: [], dropped: "MBC 연예대상" } : { running: true, photos: [] }) }); });
      await pg.goto(`http://127.0.0.1:${PORT}/#drafts`);
      await pg.waitForSelector(`[data-did="${draftId}"]`, { timeout: 15000 }); await pg.click(`[data-did="${draftId}"]`);
      await pg.waitForFunction(() => [...document.querySelectorAll(".ent-card img.ent-img[data-ratio]")].filter(i => i.complete && i.naturalWidth).length === 2, null, { timeout: 15000 });
      const m = await pg.evaluate(() => {
        const imgs = [...document.querySelectorAll(".ent-card img.ent-img")].map(i => ({ r: i.dataset.ratio, w: i.naturalWidth, h: i.naturalHeight, shownW: i.getBoundingClientRect().width, boxW: i.closest(".ent-card").getBoundingClientRect().width }));
        return { imgs, credits: [...document.querySelectorAll(".ent-card .ip-meas")].map(p => p.textContent), links: document.querySelectorAll(".ent-card a[href*='commons.wikimedia.org']").length,
          dl: document.querySelectorAll("[data-entdl]").length, copy: document.querySelectorAll(".ent-card [data-copy]").length, warn: document.querySelectorAll(".ent-card .ip-warn").length,
          gemini: !!document.querySelector(".img-prompts:not(.ent-photos)"), overflow: document.documentElement.scrollWidth > innerWidth + 1 };
      });
      const [a, b] = m.imgs;
      say(a.r === "3:2" && Math.abs(a.w / a.h - 1.5) < 0.01 && a.w <= 1600, `${w}: 가로 사진 → 3:2 (${a.w}×${a.h})`);
      say(b.r === "4:5" && Math.abs(b.w / b.h - 0.8) < 0.01 && Math.max(b.w, b.h) <= 1600, `${w}: 세로 사진 → 4:5 (${b.w}×${b.h})`);
      say(m.imgs.every(i => i.shownW <= i.boxW + 1) && !m.overflow, `${w}: 사진이 카드·화면 밖으로 넘치지 않음`);
      say(m.credits.length === 2 && m.credits.every(c => c.includes("CC BY-SA 4.0") && c.includes("위키미디어 공용")) && m.links === 2, `${w}: 사진마다 출처 줄·원본 링크`);
      say(m.dl === 2 && m.copy === 2 && m.warn === 1, `${w}: 내려받기·출처 복사 2장, 못 찾은 사진 안내 1장`);
      say(!m.gemini, `${w}: Gemini 그림 지시문 칸 없음`);
      // 이 시험용 Chromium은 한글 파일 이름을 'download'로 바꿔 저장함(ASCII 이름은 그대로) → 단추가 정한 이름은 a.download로 잼
      await pg.evaluate(() => { const o = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { window.__dlName = this.download; return o.call(this); }; });
      const [dlv] = await Promise.all([pg.waitForEvent("download"), pg.click('[data-entdl="1"]')]);
      const f = await dlv.path(), buf = fs.readFileSync(f), nm = await pg.evaluate(() => window.__dlName);
      say(nm === "아이유_콘서트_사진1.jpg" && buf[0] === 0xff && buf[1] === 0xd8, `${w}: 내려받기 → JPG (${nm}, ${Math.round(buf.length / 1024)}KB)`);
      if (OUT) await pg.screenshot({ path: path.join(OUT, `연예사진_${w}.png`), fullPage: true });
      // 예전 규칙(v342 전)으로 찾은 사진은 보여 주지 않고 다시 찾음(12/22 롯데 엠블럼·소방서가 남음)
      await pg.click(`[data-did="${oldId}"]`); await pg.waitForTimeout(1500);
      for (let k = 0; k < 20 && !refind; k++) await pg.waitForTimeout(250);  // 다시 찾기 요청이 나갈 때까지(최대 5초 더)
      const stale = await pg.evaluate(() => ({ imgs: document.querySelectorAll(".ent-card img").length, credit: document.body.innerText.includes("옛규칙"), wait: /찾는 중/.test(document.querySelector(".ent-photos")?.innerText || "") }));
      say(refind >= 1 && !stale.imgs && !stale.credit && stale.wait, `${w}: 예전 규칙 사진(엠블럼 등) 숨기고 다시 찾음 (요청 ${refind}번)`);
      // 관련 사진이 없어 초안을 지우면 → 알림 · 뉴스 탭 연예 소식으로 · 지운 안내 + 새 소식(호규상 12/22 "글 자체를 없애고 새로운 뉴스를 제안해")
      fs.writeFileSync(path.join(data, "ent_dropped.json"), JSON.stringify([{ at: "2026-12-22 15:00", keyword: "MBC 연예대상", queries: [] }]));
      dropNow = true;
      await pg.waitForFunction(() => !document.querySelector("#view-news").hidden && /초안을 지웠어요/.test(document.querySelector("#entNews")?.innerText || ""), null, { timeout: 12000 }).catch(() => {});
      const dr = await pg.evaluate(() => ({ news: !document.querySelector("#view-news").hidden, banner: (document.querySelector("#entNews .en-drop") || {}).innerText || "", items: document.querySelectorAll("#entNews .en-list li").length }));
      say(dr.news && /MBC 연예대상/.test(dr.banner) && dr.items >= 1, `${w}: 사진 없음 → 초안 지움 알림 · 연예 소식에서 새 소식 ${dr.items}건 제안`);
      fs.unlinkSync(path.join(data, "ent_dropped.json"));
      await pg.unroute(`**/api/entphoto/${oldId}`);
      // 연예 소식(뉴스 탭 맨 위): 07:00 기준 목록·사진 확인·'글 쓰기' → 연예 글 요청(제목·링크·사진 검색어가 메모로)
      let sent = null;
      await pg.route("**/api/draft", async r => { sent = JSON.parse(r.request().postData() || "{}"); await r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ job: 1, status: {} }) }); });
      await pg.evaluate(() => { STATE.ai = { provider: "gemini", gemini: true }; });
      await pg.click("[data-tab=news]"); await pg.waitForSelector("#entNews .en-list li", { timeout: 15000 });
      const en = await pg.evaluate(() => {
        const box = document.querySelector("#entNews"), r = box.getBoundingClientRect();
        const lis = [...box.querySelectorAll(".en-list li")];
        return { n: lis.length, meta: box.querySelector(".en-meta").textContent, over: lis.some(li => li.scrollWidth > li.clientWidth + 1 || li.getBoundingClientRect().right > r.right + 1),
          btnIn: lis.every(li => { const b = li.querySelector("button").getBoundingClientRect(); return b.right <= r.right + 1 && b.width > 40; }), pageOver: document.documentElement.scrollWidth > innerWidth + 1 };
      });
      say(en.n === 2 && /07:00 기준/.test(en.meta) && /22건 뺌/.test(en.meta), `${w}: 연예 소식 2건 · 07:00 기준 · 뺀 기사 수`);
      say(!en.over && en.btnIn && !en.pageOver, `${w}: 연예 소식 긴 제목도 칸 안·글 쓰기 단추 보임`);
      if (OUT) await pg.screenshot({ path: path.join(OUT, `연예소식_${w}.png`) });
      await pg.click('[data-entwrite="1"]'); await pg.waitForTimeout(500);
      const it = (sent || {}).item || {};
      say(it.style === "ent" && it.topic === "연예" && /BTS·임영웅/.test(it.user_note || "") && /검색어는 'BTS'/.test(it.user_note || "") && it.keyword && it.keyword.length <= 30,
        `${w}: 글 쓰기 → 연예 글 요청(소식 제목·사진 검색어 메모) ${it.keyword || ""}`);
      await pg.close();
    }
  } catch (e) { say(false, "화면 시험 오류: " + e.message); }
  await br.close(); srv.kill();
  console.log(fail ? `✗ 연예 사진 화면 시험 ${fail}곳 실패` : "✓ 연예 사진 화면 시험 모두 통과");
  process.exit(fail ? 1 : 0);
})();
