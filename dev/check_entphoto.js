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
  {"n": 3, "query": "nothing", "error": "이용 허락 사진을 찾지 못함"}])
print(rec["id"])
`, data], { cwd: ROOT, env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } }).toString().trim();
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const br = await chromium.launch();
  try {
    for (const [w, h] of [[1366, 768], [390, 844]]) {
      const pg = await br.newPage({ viewport: { width: w, height: h }, acceptDownloads: true });
      await pg.goto(`http://127.0.0.1:${PORT}/#drafts`);
      await pg.waitForSelector(`[data-did="${did}"]`, { timeout: 15000 }); await pg.click(`[data-did="${did}"]`);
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
      await pg.close();
    }
  } catch (e) { say(false, "화면 시험 오류: " + e.message); }
  await br.close(); srv.kill();
  console.log(fail ? `✗ 연예 사진 화면 시험 ${fail}곳 실패` : "✓ 연예 사진 화면 시험 모두 통과");
  process.exit(fail ? 1 : 0);
})();
