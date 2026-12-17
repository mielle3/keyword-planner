// 흰 테두리 다시 맞추기 시험(허브 05f3ee4 · 호규상 12/1): Gemini 꼴 그림(두꺼운 매트·아래로 치우친 설명)을 넣고
// 결과 PNG의 여백·설명 위아래 빈칸을 픽셀로 잰다. 실행: node dev/check_remat.js [결과 폴더]
// 기준: 사진 폭 96%(±0.5%p) · 위·좌·우 여백 = 폭의 2%(호규상 12/17)(±1px, 세 변 차이 1px 안) · 아래 = 높이의 8%(±1px) (호규상 12/1 "위 좌, 우 1.5% 그대로 두고 아래만 8%로", 허브 d95ac9c) · 설명 위·아래 빈칸 차이 2px 안
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), "remat-"));
const PORT = 8899;

(async () => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpdata-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  let ok = false;
  for (let k = 0; k < 60 && !ok; k++) { await new Promise(r => setTimeout(r, 500)); try { ok = (await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok; } catch (e) {} }
  if (!ok) { srv.kill(); throw new Error("app.py가 뜨지 않음"); }
  const br = await chromium.launch(); const pg = await br.newPage();
  await pg.goto(`http://127.0.0.1:${PORT}/`);
  await pg.waitForFunction(() => typeof window.rematImage === "function");
  await pg.evaluate(() => document.fonts.load('400 20px "Noto Sans KR"', "고성"));
  const font = await pg.evaluate(() => [...document.fonts].filter(f => /Noto Sans KR/.test(f.family) && f.status === "loaded").length);
  console.log(font ? `✓ 설명 글꼴 Noto Sans KR Regular 읽힘(${font}개 파일)` : "✗ 설명 글꼴 Noto Sans KR를 읽지 못함");
  const cases = [  // 실측(1268×850, 설명 위 약 40px·아래 약 18px)과 같은 꼴 + 세로 그림
    { name: "실측꼴_1268x850", W: 1268, H: 850, px: 62, py: 48, pw: 1144, ph: 712, capAbove: 40, capBelow: 18, cap: "강원 고성 7번 국도 해안" },
    { name: "세로_1080x1350", W: 1080, H: 1350, px: 90, py: 80, pw: 900, ph: 1110, capAbove: 70, capBelow: 22, cap: "속초 중앙시장 닭강정" },
    // 3겹(호규상 12/1 캡처 "이건 마치 3중이잖아"): 옅은 회색 바깥 + 작은 흰 폴라로이드 카드 + 사진
    { name: "3겹_768x1000", W: 768, H: 1000, px: 125, py: 140, pw: 460, ph: 535, capAbove: 38, capBelow: 40, cap: "매장 카운터 · 모바일 웹 이용", card: true },
  ];
  let fail = font ? 0 : 1; const rep = []; const CAPH = {};
  for (const c of cases) {
    const r = await pg.evaluate(async (c) => {
      // 1) Gemini 꼴 입력 그림: 흰 매트 + 바깥 회색 선 + 사진 둘레 그림자 + 밝은 하늘이 있는 사진 + 아래로 치우친 설명
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = c.card ? "#f2f2f2" : "#fff"; g.fillRect(0, 0, c.W, c.H);
      if (c.card) { g.save(); g.shadowColor = "rgba(0,0,0,.25)"; g.shadowBlur = 12; g.fillStyle = "#fff"; g.fillRect(c.px - 25, c.py - 25, c.pw + 50, c.ph + 25 + c.capAbove + 22 + c.capBelow); g.restore(); }
      g.strokeStyle = "#d0d0d0"; g.lineWidth = 2; g.strokeRect(6, 6, c.W - 12, c.H - 12);
      g.save(); g.shadowColor = "rgba(0,0,0,.35)"; g.shadowBlur = 10; g.fillStyle = "#888"; g.fillRect(c.px, c.py, c.pw, c.ph); g.restore();
      const sky = g.createLinearGradient(0, c.py, 0, c.py + c.ph); sky.addColorStop(0, "#cfe6f7"); sky.addColorStop(0.45, "#e9f3fb"); sky.addColorStop(0.46, "#1f7fa8"); sky.addColorStop(1, "#2b5d3a");
      g.fillStyle = sky; g.fillRect(c.px, c.py, c.pw, c.ph);
      for (let k = 0; k < 900; k++) { g.fillStyle = `hsl(${(k * 37) % 360},45%,${30 + (k % 40)}%)`; g.fillRect(c.px + (k * 97) % (c.pw - 8), c.py + c.ph * 0.5 + (k * 53) % (c.ph * 0.5 - 8), 6, 6); }
      g.fillStyle = "#222"; g.font = '400 22px "Noto Sans KR"'; g.textAlign = "center"; await document.fonts.load('400 22px "Noto Sans KR"', c.cap);
      const m = g.measureText(c.cap); g.fillText(c.cap, c.W / 2, c.py + c.ph + c.capAbove + m.actualBoundingBoxAscent);
      const inUrl = cv.toDataURL("image/png");
      const img = new Image(); await new Promise(ok => { img.onload = ok; img.src = inUrl; });
      // 2) 다시 맞추기
      const out = await window.rematImage(img, c.cap);
      const W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      // 3) 결과를 따로 잼(도구 내부 값을 믿지 않음): 사진 = 흰색에서 40 넘게 벗어난 점이 행·열의 절반 넘는 구간, 설명 = 아래 띠에서 160보다 어두운 점
      const far = (i) => Math.max(255 - d[i], 255 - d[i + 1], 255 - d[i + 2]) > 40;
      const rows = [], cols = [];
      for (let y = 0; y < H; y++) { let n = 0; for (let x = 0; x < W; x++) n += far((y * W + x) * 4); rows.push(n / W > 0.5); }
      const y0 = rows.indexOf(true), y1 = rows.lastIndexOf(true);
      for (let x = 0; x < W; x++) { let n = 0; for (let y = y0; y <= y1; y++) n += far((y * W + x) * 4); cols.push(n / (y1 - y0 + 1) > 0.5); }
      const x0 = cols.indexOf(true), x1 = cols.lastIndexOf(true);
      let t0 = -1, t1 = -1;
      for (let y = y1 + 1; y < H; y++) for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; if (d[i] < 160 && d[i + 1] < 160 && d[i + 2] < 160) { if (t0 < 0) t0 = y; t1 = y; break; } }
      const inM = { left: c.px, right: c.W - c.px - c.pw, top: c.py, bottom: c.H - c.py - c.ph, capAbove: c.capAbove, capBelow: c.capBelow };
      return { inUrl, outUrl: out.canvas.toDataURL("image/png"), W, H, inM,
        m: { top: y0, left: x0, right: W - 1 - x1, bottom: H - 1 - y1, photoW: x1 - x0 + 1, capAbove: t0 - (y1 + 1), capBelow: H - 1 - t1, capH: t1 - t0 + 1,
          edge: Math.min(...[[0, 0], [W >> 1, 0], [0, H >> 1], [W - 1, H - 1], [W >> 1, H - 1], [W - 1, H >> 1]].map(([x, y]) => { const i = (y * W + x) * 4; return Math.min(d[i], d[i + 1], d[i + 2]); })) } };
    }, c);
    const { W, H, m } = r, side = W * 0.02, bot = W * 0.08;
    const checks = [
      ["사진 폭 96%", Math.abs(m.photoW / W - 0.96) <= 0.005, `${(m.photoW / W * 100).toFixed(2)}%`],
      ["위·좌·우 2%", [m.top, m.left, m.right].every(v => Math.abs(v - side) <= 1) && Math.max(m.top, m.left, m.right) - Math.min(m.top, m.left, m.right) <= 1, `위 ${m.top} 좌 ${m.left} 우 ${m.right}px (기준 ${side.toFixed(1)}px)`],
      ["아래 8%", Math.abs(m.bottom - bot) <= 1, `아래 ${m.bottom}px (기준 ${bot.toFixed(1)}px)`],
      ["설명 정가운데", Math.abs(m.capAbove - m.capBelow) <= 2, `설명 위 ${m.capAbove}px / 아래 ${m.capBelow}px`],
      ["매트 바깥 그림자 없음", m.edge >= 254, `매트 가장자리 가장 어두운 값 ${m.edge}(255 = 순백 · 허브 e6f0f56)`],
    ];
    CAPH[c.name] = m.capH / W;  // 블로그에서 같은 폭으로 보일 때의 글자 높이
    const bad = checks.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: 넣은 그림 ${c.W}×${c.H} (위 ${r.inM.top} 좌 ${r.inM.left} 우 ${r.inM.right} 아래 ${r.inM.bottom}px, 설명 위 ${r.inM.capAbove} / 아래 ${r.inM.capBelow}px) → 결과 ${W}×${H}: ` + checks.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
    fs.writeFileSync(path.join(OUT, `${c.name}_전.png`), Buffer.from(r.inUrl.split(",")[1], "base64"));
    fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  // 내 사진 흰 테두리(호규상 12/9 "사진은 테두리만 원칙대로 줘서 최소한의 가공만"): 찍은 사진 전체를 자르지 않고 같은 원칙(사진 96%·위좌우 2%·아래 8%·설명 정가운데)
  //   찍은 사진 꼴 = 위가 밝고 고른 하늘(예전 findPhoto라면 깎일 줄)·네 모서리에 서로 다른 색 표식 → 네 표식이 모두 사진 칸 모서리에 남아야 함(잘린 줄 0)
  for (const c of [{ name: "내사진_가로_1600x1200", W: 1600, H: 1200, cap: "낙산사 의상대 앞 바다" }, { name: "내사진_세로_1200x1600", W: 1200, H: 1600, cap: "" }]) {
    const r = await pg.evaluate(async (c) => {
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = "#F4F7FA"; g.fillRect(0, 0, c.W, c.H * 0.4);  // 거의 흰 하늘(고른 줄)
      g.fillStyle = "#3C6E8F"; g.fillRect(0, c.H * 0.4, c.W, c.H * 0.6);
      const mk = [["#E53935", 0, 0], ["#43A047", c.W - 24, 0], ["#1E88E5", 0, c.H - 24], ["#FDD835", c.W - 24, c.H - 24]];
      for (const [col, x, y] of mk) { g.fillStyle = col; g.fillRect(x, y, 24, 24); }
      const img = new Image(); await new Promise(ok => { img.onload = ok; img.src = cv.toDataURL("image/png"); });
      const out = await window.matPhoto(img, c.cap);
      const W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      const px = (x, y) => { const i = (Math.round(y) * W + Math.round(x)) * 4; return [d[i], d[i + 1], d[i + 2]]; };
      const s = out.side, k = out.pw / c.W, at = (x, y) => px(s + x * k, s + y * k);
      return { W, H, side: out.side, bottom: out.bottom, pw: out.pw, ph: out.ph, gap: out.gap,
        corners: [at(4, 4), at(c.W - 5, 4), at(4, c.H - 5), at(c.W - 5, c.H - 5)], sky: at(c.W / 2, 30), corner0: px(0, 0), outUrl: out.canvas.toDataURL("image/png") };
    }, c);
    const near = (a, hex) => { const b = [1, 3, 5].map(j => parseInt(hex.slice(j, j + 2), 16)); return a.every((v, j) => Math.abs(v - b[j]) <= 12); };
    const checks = [
      ["사진 폭 96%", Math.abs(r.pw / r.W - 0.96) <= 0.005, `${(r.pw / r.W * 100).toFixed(2)}%`],
      ["위·좌·우 2%", Math.abs(r.side - r.W * 0.02) <= 1, `${r.side}px (기준 ${(r.W * 0.02).toFixed(1)}px)`],
      ["아래 8%(폭 기준)", Math.abs(r.bottom - r.W * 0.08) <= 1, `${r.bottom}px (기준 ${(r.W * 0.08).toFixed(1)}px)`],
      ["사진 비율 그대로", Math.abs(r.pw / r.ph - c.W / c.H) < 0.01, `${r.pw}×${r.ph}`],
      ["자른 곳 없음(네 모서리 표식·밝은 하늘 남음)", near(r.corners[0], "#E53935") && near(r.corners[1], "#43A047") && near(r.corners[2], "#1E88E5") && near(r.corners[3], "#FDD835") && near(r.sky, "#F4F7FA"), r.corners.map(x => x.join(",")).join(" / ")],
      ["바깥 모서리 순백", r.corner0.every(v => v >= 254), r.corner0.join(",")],
      c.cap ? ["설명 정가운데", r.gap && Math.abs(r.gap.above - r.gap.below) <= 2, r.gap ? `위 ${r.gap.above} / 아래 ${r.gap.below}px` : "없음"] : ["설명 비우면 글자 없음", !r.gap, r.gap ? "글자 있음" : "없음"],
    ];
    const bad = checks.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name} → ${r.W}×${r.H}: ` + checks.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
    fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  // 실제 Gemini 흰 매트 그림(호규상 12/17 속초 글): 육지가 흰색에 가까운 지도(247·246·242)가 바다 띠만 남게 잘렸음 → 사진(지도) 전체가 남는지, 설명 글자 크기가 같은지
  const REAL = [["1217_sokcho_map.webp", "속초 위치 개념도 · 강원특별자치도", [1798, 1734]], ["1217_sokcho_boat.webp", "아바이마을 갯배와 수로 · 속초 청호동", [1868, 1134]]];
  for (const [f, cap, [ew, eh]] of REAL) {
    const b64 = fs.readFileSync(path.join(__dirname, "real_mats", f)).toString("base64");
    const r = await pg.evaluate(async ([b, cap]) => {
      const img = new Image(); img.src = "data:image/webp;base64," + b; await img.decode();
      const out = await window.rematImage(img, cap), W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      let y0 = -1, y1 = -1; for (let y = out.side + out.ph; y < H; y++) { let ink = false; for (let x = 0; x < W && !ink; x++) { const i = (y * W + x) * 4; ink = Math.max(d[i], d[i + 1], d[i + 2]) < 170; } if (ink) { if (y0 < 0) y0 = y; y1 = y; } }
      return { W, H, src: out.src, capH: y1 - y0 + 1, outUrl: out.canvas.toDataURL("image/png") };
    }, [b64, cap]);
    const okW = Math.abs(r.src.w - ew) <= ew * 0.02 && Math.abs(r.src.h - eh) <= eh * 0.02;
    const line = `${okW ? "✓" : "✗"} 실제_${f}: 찾은 사진 ${r.src.w}×${r.src.h} (실측 ${ew}×${eh}, ±2%)`;
    if (!okW) fail++; rep.push(line); console.log(line);
    CAPH["실제_" + f] = r.capH / r.W;
    fs.writeFileSync(path.join(OUT, `실제_${f}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  // 설명 글자 크기 = 그림 폭 대비 같음(블로그는 폭을 맞춰 보여 줌 · 호규상 12/2): 가로·세로·정사각 그림의 글자 높이/폭 비가 서로 10% 안
  const ratios = Object.entries(CAPH).map(([k, v]) => [k, v]);
  const mx = Math.max(...ratios.map(x => x[1])), mn = Math.min(...ratios.map(x => x[1]));
  const capLine = `${mx / mn <= 1.1 ? "✓" : "✗"} 설명 글자 크기(글자 높이 ÷ 그림 폭): ` + ratios.map(([k, v]) => `${k} ${(v * 1000).toFixed(1)}‰`).join(" · ");
  if (mx / mn > 1.1) fail++; rep.push(capLine); console.log(capLine);
  fs.writeFileSync(path.join(OUT, "측정.txt"), rep.join("\n") + "\n");
  await br.close(); srv.kill();
  console.log(fail ? `✗ 흰 테두리 다시 맞추기 시험 ${fail}곳 실패` : `✓ 흰 테두리 다시 맞추기 시험 모두 통과 (결과: ${OUT})`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
