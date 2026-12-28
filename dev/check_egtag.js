// 초안 목록 '상시' 표시(호규상 2026-12-28 "상시는 상시라고 표시할 것"): 상시 아침 글에만 붙고 세 화면 크기에서 잘리지 않음. 실행: node dev/check_egtag.js [캡처 폴더]
const { chromium } = require("playwright"), { spawn, execFileSync } = require("child_process"), fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || "", PORT = 8896;
(async () => {
  let fail = 0; const say = (ok, m) => { if (!ok) fail++; console.log((ok ? "✓ " : "✗ ") + m); };
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpeg-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const env = { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" };
  const items = [["am-evergreen-naver-1-2", "학위 종류"], ["am-evergreen-naver-1-3", "3.3% 원천징수"], ["am-travel-naver-1-0", "서귀포 겨울 가볼만한곳"], ["am-econ-wp-1-5", "프리랜서 세금"], ["4fdf1786f8cf", "국가장학금 신청기간"]];
  execFileSync("python3", ["-c", `import json,sys,time;sys.path.insert(0,'.');import app
for i,k in json.loads(sys.argv[1]):
    app._writer.save_draft(app.WRITER,{}, {'id':i,'keyword':k,'style':'info','auto_pre':True},[],'# '+k+' 총정리\\n\\n'+('■ 글 짜임: 이야기형\\n' if '학위' in k else '')+'본문 시험 문장입니다. '*200,'antigravity','m',True); time.sleep(0.01)`, JSON.stringify(items)], { cwd: ROOT, env, stdio: "pipe" });
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env, stdio: "ignore" });
  try {
    for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
    const br = await chromium.launch();
    for (const [w, h] of [[1440, 900], [1280, 640], [390, 844]]) {
      const pg = await br.newPage({ viewport: { width: w, height: h } });
      await pg.goto(`http://127.0.0.1:${PORT}/`); await pg.click("[data-tab=drafts]"); await pg.waitForSelector(".dl-item");
      const rows = await pg.evaluate(() => [...document.querySelectorAll(".dl-item")].map(e => { const t = e.querySelector(".dl-eg"), r = e.getBoundingClientRect(), b = t && t.getBoundingClientRect();
        return { kw: e.querySelector(".dl-kw").textContent, tag: t ? t.textContent : "", inside: !t || (b.left >= r.left && b.right <= r.right && b.height < 24) }; }));
      const eg = rows.filter(r => r.tag === "상시");
      say(rows.length === items.length && eg.length === 2 && eg.every(r => /학위 종류|원천징수/.test(r.kw)) && rows.every(r => r.inside), `${w}×${h} 상시 글 2편에만 '상시' 표시·칸 안에 온전히`);
      await pg.click(".dl-item:has(.dl-eg)"); await pg.waitForSelector(".dv-meta .dl-eg");
      say(!(await pg.evaluate(() => document.documentElement.scrollWidth > innerWidth)), `${w}×${h} 초안 화면에도 '상시' 표시·가로 넘침 없음`);
      say((await pg.evaluate(() => [...document.querySelectorAll('.dl-lay')].map(e => e.textContent).join())).includes('이야기형') && await pg.evaluate(() => [...document.querySelectorAll('.dl-item')].every(e => [...e.querySelectorAll('.dl-lay')].every(t => t.getBoundingClientRect().right <= e.getBoundingClientRect().right))), `${w}×${h} 글 짜임 이름 표시·칸 안에 온전히`);
      if (OUT) { await pg.evaluate(() => document.querySelector("#draftList").scrollIntoView()); await pg.screenshot({ path: path.join(OUT, `eg_${w}.png`) }); }
      await pg.close();
    }
    await br.close();
  } finally { srv.kill(); }
  console.log(fail ? `✗ 상시 표시 시험 ${fail}곳 실패` : "✓ 상시 표시 시험 모두 통과"); process.exit(fail ? 1 : 0);
})();
