// 표 그림 시험(호규상 12/1 "아니 진짜 너무 대충인거 아니야? 편집/조판이 아주 엉망이잖아" · 허브 8b09d40):
// 영화 표 견본(dev/sample_table_movie.json)을 static/table_png.js로 그려 — 낱말 중간 줄바꿈 0 · 전부 '확인 필요'인 열 빠짐 · 날짜 꼴 하나 · 띠 = 표 주제(글 제목 아님) ·
// 비율 2:1/3:2/4:5 · naver-blog check_tables(남색 머리·겨자·아래 빈칸) 통과 · 초안 화면(1440)에서 '표 그림 내려받기'가 이 그림을 냄. 전(옛 tablePng)·후 PNG를 남김.
// 실행: node dev/check_table_png.js [캡처 폴더]
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), "tbl-")), PORT = 8888;
const T = JSON.parse(fs.readFileSync(path.join(ROOT, "dev", "sample_table_movie.json"), "utf8"));

(async () => {
  let fail = 0; const ok = (c, m) => { if (!c) fail++; console.log((c ? "✓ " : "✗ ") + m); };
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kptb-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 500)); try { if ((await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok) break; } catch (e) {} }
  const br = await chromium.launch(); const pg = await br.newPage({ viewport: { width: 1440, height: 900 } });
  await pg.goto(`http://127.0.0.1:${PORT}/`); await pg.waitForFunction(() => window.KPTable);
  const r = await pg.evaluate(async T => {
    await KPTable.loadFonts();
    const cv = KPTable.draw(T);
    const p = KPTable.prepare(T);
    // 낱말 중간 줄바꿈: 그려진 줄 조각이 모두 원래 낱말(덩어리) 그대로인지 — 조각을 이어 붙였을 때 원래 칸 글자와 같고, 조각 하나가 낱말 둘로 쪼개진 곳 없음
    let split = 0;
    cv.kpLines.forEach((row, ri) => row.forEach((lines, ci) => {
      const words = cv.kpWords[ri][ci];
      const got = lines.flat();
      if (got.length !== words.length || got.some((w, i) => w !== words[i])) split++;
    }));
    const glued = ["2027. 1. 13.", "1만 원", "1월 중(예정)"].every(g => cv.kpWords.flat(2).some(w => w === g));
    return { png: cv.toDataURL("image/png"), size: cv.kpSize, dropped: p.dropped, head: p.head, caption: p.caption, split, glued,
             dates: p.body.map(r => r[1]) };
  }, T);
  fs.writeFileSync(path.join(OUT, "표_후.png"), Buffer.from(r.png.split(",")[1], "base64"));
  // 글자+공백+숫자단위('핀란드 130곳')가 붙지 않음 · 자료 줄은 표 크기와 상관없이 같은 글자 크기(허브 12/1 naver-blog 여권·EF 표)
  const r2 = await pg.evaluate(async () => {
    await KPTable.loadFonts();
    const A = { caption: "여권 순위", source: "자료: 헨리 여권 지수(시험용 견본)", rows: [["순위", "나라", "무비자 국가"], ["1위", "싱가포르", "싱가포르 192곳"], ["2위", "한국·일본", "190곳"], ["3위", "미국·덴마크·핀란드", "미국·덴마크·핀란드 130곳"]] };
    const B = { caption: "영어 능력 지수", source: "자료: EF EPI 2026(시험용 견본) · 점수는 600점 만점, 순위는 116개국 기준", rows: [["순위", "나라", "점수"], ...Array.from({ length: 9 }, (_, i) => [`${i + 1}위`, `나라 ${i + 1}`, `${650 - i * 7}점`])] };
    const ca = KPTable.draw(A), cb = KPTable.draw(B);
    return { joined: ca.kpLines.flat(3).join("|"), srcA: ca.kpSrcPx, srcB: cb.kpSrcPx, a: ca.toDataURL("image/png"), b: cb.toDataURL("image/png"), sizes: [ca.kpSize, cb.kpSize] };
  });
  fs.writeFileSync(path.join(OUT, "표_띄어쓰기.png"), Buffer.from(r2.a.split(",")[1], "base64"));
  fs.writeFileSync(path.join(OUT, "표_자료줄.png"), Buffer.from(r2.b.split(",")[1], "base64"));
  ok(/(^|\|)싱가포르 192곳(\||$)/.test(r2.joined) && /핀란드(\||\s)130곳/.test(r2.joined) && !/핀란드130|싱가포르192/.test(r2.joined), `글자+공백+숫자단위 안 붙음: ${r2.joined.split("|").filter(s => /곳/.test(s)).join(" / ")}`);
  ok(r2.srcA === r2.srcB && r2.srcA === 22, `두 표(${r2.sizes.map(s => s[0] + "×" + s[1]).join(", ")}) 자료 줄 글자 크기 같음 ${r2.srcA}/${r2.srcB}px`);
  ok(r.split === 0 && r.glued, `낱말 중간 줄바꿈 0곳, 날짜·금액·예정 묶음 안 끊김 (${r.split})`);
  ok(r.dropped.join() === "관람 등급" && !r.head.includes("관람 등급"), `전부 '미정(확인 필요)'인 열 뺌: ${r.dropped.join(", ")}`);
  ok(r.dates.every(d => /^\d{4}\. \d{1,2}\. \d{1,2}\.$|^\d{1,2}월 \S+\(예정\)$/.test(d)), `날짜 꼴 하나: ${r.dates.join(" | ")}`);
  ok(r.caption === T.caption && r.caption !== T.title, `띠 = 표 주제 '${r.caption}'(글 제목 반복 안 함)`);
  const [W, H] = r.size;
  ok([[2160, 1080], [1620, 1080], [1080, 1350]].some(([w, h]) => w === W && h === H), `비율 ${W}×${H}(2:1·3:2·4:5 중)`);
  // 옛 그림(바꾸기 전 tablePng)도 같은 표로 남김
  try {
    const old = execFileSync("git", ["show", "HEAD~0:static/app.js"], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26 });
    const m = old.match(/async function tablePng\(t, tag = "정리"\) \{[\s\S]*?\n\}\n/);
    if (m) {
      const png = await pg.evaluate(async ([src, T]) => { const f = new Function("return (" + src.replace(/^async function tablePng/, "async function") + ")")(); const b = await f({ caption: T.title, unit: T.unit, source: T.source, rows: T.rows }); return await new Promise(ok => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.readAsDataURL(b); }); }, [m[0], T]);
      fs.writeFileSync(path.join(OUT, "표_전.png"), Buffer.from(png.split(",")[1], "base64"));
    }
  } catch (e) { console.log("  (옛 그림은 남기지 못함: " + e.message.split("\n")[0] + ")"); }
  // 회귀 대조(허브 12/1 "한 결함 고치며 다른 데가 깨지지 않게"): naver-blog 여권·EF 원고의 표 전부 + 영화 견본 + 띄어쓰기 견본을 그려
  // 칸마다 ① 글자·띄어쓰기 그대로(덧말 안 띄어쓰기 포함) ② 10자 이하 짧은 칸은 한 줄 ③ 줄은 낱말 사이에서만 나뉨
  const nbPosts = path.resolve(ROOT, "..", "naver-blog", "posts");
  const specs = [["영화 견본", T], ["띄어쓰기 견본", { caption: "여권 순위", rows: [["순위", "나라", "무비자 국가"], ["1위", "싱가포르", "싱가포르 192곳"], ["2위", "한국", "170곳(역대 최대)"], ["3위", "미국·덴마크·핀란드", "미국·덴마크·핀란드 130곳"]] }]];
  for (const d of ["2026-12-01_지수_한국여권순위", "2026-12-01_지수_EF영어능력지수"]) {
    const f = path.join(nbPosts, d, "원고.md"); if (!fs.existsSync(f)) { ok(false, `naver-blog ${d} 원고 없음`); continue; }
    const raw = fs.readFileSync(f, "utf8"), L = raw.split("\n");
    const memo = fs.existsSync(path.join(nbPosts, d, "메모.txt")) ? fs.readFileSync(path.join(nbPosts, d, "메모.txt"), "utf8") : "";  // 발행 메모(주인공 값·행)는 메모.txt(naver-blog 규칙)
    const key = (raw.match(/주인공 값:\s*([^\n]+)/) || memo.match(/주인공 값:\s*([^\n]+)/) || [])[1] || "", keyrow = (raw.match(/주인공 행:\s*([^\n]+)/) || memo.match(/주인공 행:\s*([^\n]+)/) || [])[1] || "";
    let sec = "", k = 0;
    for (let i = 0; i < L.length; i++) {
      const t = L[i].trim(); if (t.startsWith("## ")) sec = t.slice(3).replace(/^\d+\.\s*/, "");
      if (!t.startsWith("|")) continue;
      let unit = ""; for (let u = i - 1; u >= 0 && u > i - 4; u--) { const s0 = L[u].trim(); if (!s0) continue; if (/^\(단위/.test(s0)) unit = s0; break; }
      const rows = []; while (i < L.length && L[i].trim().startsWith("|")) { const c = L[i].trim(); if (!/^\|[-:| ]+\|$/.test(c)) rows.push(c.replace(/^\||\|$/g, "").split("|").map(x => x.trim())); i++; }
      let j = i; while (j < L.length && !L[j].trim()) j++;
      const source = j < L.length && /^(자료|출처)\s*[:：]/.test(L[j].trim()) ? L[j].trim() : "";  // make_mobile과 같이 표 아래 '자료:' 줄
      specs.push([`${d.split("_").pop()} 표${++k}`, { caption: sec, unit, rows, source, key: key.trim(), keyrow: keyrow.trim() }]);
    }
  }
  const reg = await pg.evaluate(async specs => {
    await KPTable.loadFonts();
    const norm = s => String(s).replace(/\u00A0/g, " ").replace(/\*\*/g, "").replace(/\s*\(/g, " (").replace(/\s+/g, " ").trim();
    return specs.map(([name, t]) => {
      const cv = KPTable.draw(t), p = KPTable.prepare(t), bad = [];
      if (t.source && !cv.kpSrcPx) bad.push("자료 줄 없음");
      const hasKey = !!t.keyrow && p.body.some(r => r[0] === t.keyrow || r[1] === t.keyrow);
      if (hasKey && !cv.kpKeyRows) bad.push(`주인공 행 '${t.keyrow}' 겨자 받침 없음`);
      (cv.kpNumW || []).forEach(([ci, w, need]) => { if (w > need + 1) bad.push(`숫자 열 ${ci + 1} 폭 ${Math.round(w)} > 내용+여백 ${Math.round(need)}`); });
      const cellsTxt = [p.head, ...p.body];
      cv.kpLines.forEach((row, ri) => row.forEach((lines, ci) => {
        const want = norm(cellsTxt[ri][ci] || ""), got = norm(lines.map(l => l.join(" ")).join(" "));
        if (want !== got) bad.push(`글자 다름 '${want}' → '${got}'`);
        const mainLines = lines.filter(l => !/^\(/.test(l[0] || ""));
        const short = String(cellsTxt[ri][ci] || "").replace(/\([^()]*\)/g, "").trim().length <= 10;
        if (ri > 0 && ci > 0 && short && mainLines.length > 1) bad.push(`짧은 칸 두 줄 '${want}'`);
        if (ri > 0 && ci === 0 && lines.length > 1) bad.push(`첫 열 두 줄 '${want}'`);  // 첫 열은 한 줄(make_mobile td.f nowrap)
      }));
      return { src: !!cv.kpSrcPx, keyrow: t.keyrow || "", keyed: cv.kpKeyRows > 0, png: cv.toDataURL("image/png"), name, size: cv.kpSize.slice(0, 2).join("×"), cells: cv.kpLines.flat().length, bad, sample: cv.kpLines.flat().filter(ls => ls.flat().some(w => /역대|192곳|130곳/.test(w))).map(ls => ls.map(l => l.join(" ")).join(" / ")) };
    });
  }, specs);
  reg.forEach(r => fs.writeFileSync(path.join(OUT, `대조_${r.name.replace(/\s+/g, "_")}.png`), Buffer.from(r.png.split(",")[1], "base64")));
  reg.forEach(r => ok(!r.bad.length, `${r.name} (${r.size}, 칸 ${r.cells}${r.src ? ", 자료 줄" : ""}${r.keyed ? ", 주인공 행 " + r.keyrow + " 겨자" : ""}): 글자·띄어쓰기 그대로·짧은 칸 한 줄·숫자 열 폭${r.bad.length ? " — " + r.bad.slice(0, 3).join(" · ") : ""}${r.sample.length ? " · " + r.sample.join(" | ") : ""}`));
  // naver-blog check_tables(남색 머리 행·겨자·아래 빈칸) — 원천 하나를 불러 씀
  const nb = path.resolve(ROOT, "..", "naver-blog", "scripts");
  if (fs.existsSync(path.join(nb, "make_mobile.py"))) {
    const out = execFileSync("python3", ["-c", `import sys;sys.path.insert(0,${JSON.stringify(nb)});from pathlib import Path;import make_mobile as m;print(m.check_tables([Path(${JSON.stringify(path.join(OUT, "표_후.png"))})]))`], { encoding: "utf8" }).trim();
    ok(out === "[]", `naver-blog check_tables 통과 ${out}`);
  } else ok(false, "naver-blog 저장소가 옆에 없어 check_tables를 못 돌림");
  // 초안 화면(1440): 표가 든 초안의 '표 그림 내려받기'가 이 그림을 냄
  const md = `[블로그 포스팅 기획]\n■ 메인 키워드: 1월 개봉 영화\n■ 추천 제목\n1. ${T.title}\n\n---\n\n[본문 시작]\n\n도입 문단입니다. 시험용 견본입니다. 이 글은 표 그림 시험을 위한 짧은 견본이라 사실 확인 대상이 아닙니다. 문단을 조금 더 이어 씁니다.\n\n## 1. ${T.caption}\n\n` +
    T.rows.map((row, i) => "| " + row.join(" | ") + " |" + (i === 0 ? "\n|" + row.map(() => " --- ").join("|") + "|" : "")).join("\n") + `\n\n${T.source}\n\n## 마무리\n\n끝 문단입니다.\n\n---\n\n■ 네이버 블로그 태그\n#영화 #개봉 #1월영화 #극장 #할인\n`;
  const rec = await (await fetch(`http://127.0.0.1:${PORT}/api/draft/import`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: md, item: { keyword: "1월 개봉 영화" } }) })).json();
  await pg.click("[data-tab=drafts]"); await pg.evaluate(async id => { await loadDrafts(id); }, rec.id); await pg.waitForSelector("[data-tblpng]");
  const [dl] = await Promise.all([pg.waitForEvent("download"), pg.click("[data-tblpng]")]);
  const f = path.join(OUT, "표_초안화면.png"); await dl.saveAs(f);
  const sz = execFileSync("python3", ["-c", `from PIL import Image;print(*Image.open(${JSON.stringify(f)}).size)`], { encoding: "utf8" }).trim();
  ok(fs.statSync(f).size > 10000 && /^(2160 1080|1620 1080|1080 1350)$/.test(sz), `1440 초안 화면 '표 그림 내려받기' → 새 표 그림 ${sz}`);
  const toast = await pg.evaluate(() => document.querySelector(".toast, #toast")?.textContent || "");
  ok(/관람 등급/.test(toast), `뺀 열을 알림: ${toast.slice(0, 80)}`);
  await pg.screenshot({ path: path.join(OUT, "초안화면_1440.png") });
  await br.close(); srv.kill();
  console.log(fail ? `✗ 표 그림 시험 ${fail}곳 실패` : `✓ 표 그림 시험 모두 통과 (${OUT})`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
