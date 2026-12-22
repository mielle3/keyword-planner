// Gemini 워터마크 가리기 시험(허브 b8dc40b · 호규상 12/2): Gemini 꼴 견본(오른쪽 아래 가장자리에서 약 90~120px 안쪽에 반짝이)을 '그림 넣기' 도구에 넣고
// 결과 PNG를 픽셀로 잰다. 실행: node dev/check_wm.js [결과 폴더]
// 기준: 정보 본문 = 반짝이 색 점 0개 · 덮은 구석 = 바탕색(설명 글자 밖) · 설명 줄이 덮은 구석 가운데(가로·세로 차 3px 안) · 구석 밖 내용 그대로
//       대표 = 원래 비율·크기(1080 기준) · 반짝이 색 점 0개 · 위쪽 내용(제목 자리) 그대로
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), OUT = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), "wm-"));
const PORT = 8898;
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpdata-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  let ok = false;
  for (let k = 0; k < 60 && !ok; k++) { await new Promise(r => setTimeout(r, 500)); try { ok = (await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok; } catch (e) {} }
  if (!ok) { srv.kill(); throw new Error("app.py가 뜨지 않음"); }
  const br = await chromium.launch(); const pg = await br.newPage();
  await pg.goto(`http://127.0.0.1:${PORT}/`);
  await pg.waitForFunction(() => typeof window.wmCropLead === "function");
  // 반짝이: 가장자리에서 off px 안쪽 중심, 지름 34px, 표식 색 #D2B4F0(그림·글자 테두리 회색과 겹치지 않게 연보라)
  // 허브 3a940c9: 위쪽 = 원래 비율 내용, 맨 아래 띠 = 순백 + 반짝이(가장자리에서 off px 안쪽, 표식 색 #D2B4F0)
  const cases = [
    { name: "대표_4x5_896x1152", W: 896, H: 1152, fin: "1:1", off: 100 },
    { name: "대표_4x5_1080x1350", W: 1080, H: 1350, fin: "1:1", off: 120 },
    { name: "정보본문_1x1_1024x1024_원래3x2", W: 1024, H: 1024, fin: "3:2", off: 105 },
    { name: "정보본문_3x2_1264x848_원래2x1", W: 1264, H: 848, fin: "2:1", off: 105 },
    { name: "정보본문_2x3_832x1248_원래4x5", W: 832, H: 1248, fin: "4:5", off: 110 },
    // 호규상 12/2 실제 그림 꼴: 1:1로 받은 3:2 그림인데 내용이 83%(848px)까지 → 정한 비율(683px)로 자르면 아래 칩·자료 줄이 잘림
    { name: "실제꼴_1024x1024_내용83%", W: 1024, H: 1024, fin: "3:2", off: 105, keep: 848 },
    { name: "대표_실제꼴_928x1152_흰띠257", W: 928, H: 1152, fin: "1:1", off: 100, keep: 895, lead: true, down: true },
    { name: "ChatGPT꼴_흰띠없음_1536x1024", W: 1536, H: 1024, fin: "3:2", off: 0, keep: 1024, nospark: true },
    // 정보·서술형·문화 가로 표지(IMAGE_CONCEPT 10절): 4:3로 받아(Gemini 1184×880 · 1440×1080 꼴) 흰 띠를 잘라 16:9(1920×1080)
    { name: "가로표지_4x3_1184x880_원래16x9", W: 1184, H: 880, fin: "16:9", off: 100, lead: true, wide: true },
    { name: "가로표지_4x3_1440x1080_원래16x9", W: 1440, H: 1080, fin: "16:9", off: 110, lead: true, wide: true },
    // 내용이 아래로 내려온 그림(허브 12/2 당뇨약 대표): 흰 띠만 잘리고 맨 아래 내용 줄(자료 줄 자리 진한 막대)이 남아야 함
    { name: "내려온대표_4x3_1440x1080_내용900px", W: 1440, H: 1080, fin: "16:9", off: 100, lead: true, wide: true, keep: 900, down: true },
    { name: "내려온본문_1x1_1024x1024_내용880px", W: 1024, H: 1024, fin: "3:2", off: 100, keep: 880, down: true },
    // 흰 띠가 얇게만 생긴 그림(호규상 12/2 "하단 여백이 충분치 못한데 … 잘리지가 않아"): 예전엔 140px 미만이면 하나도 안 잘랐음 → 얇아도 그만큼은 잘라 냄
    // 호규상 12/3 실제 꼴: 흰 띠는 넉넉한데(33%) 그림 둘레에 옅은 테두리 선 → 예전엔 맨 아래 줄부터 '흰 줄 아님'이라 0px(경고만 뜨고 안 잘림)
    { name: "테두리선_1x1_1024x1024_원래3x2", W: 1024, H: 1024, fin: "3:2", off: 105, frame: true },
    { name: "테두리선_거의흰띠_1x1_1024x1024_원래3x2", W: 1024, H: 1024, fin: "3:2", off: 105, frame: true, offwhite: true },
    // 호규상 12/3 대표 실제 꼴: 진한 파랑 표지 1200×896, 흰 띠와 내용 사이에 번짐 줄 3줄 → 예전엔 남아서 결과 맨 아래 가운데에 얇은 흰 선
    { name: "번짐줄_대표_4x3_1200x896_원래16x9", W: 1200, H: 896, fin: "16:9", off: 100, lead: true, wide: true, dark: true, blur: true },
    // 호규상 12/4 부당해고 대표: 물건(저울 받침)이 흰 띠 위로 몇 줄 걸침 → 예전엔 그 줄이 남아 결과 맨 아래에 흰 줄. 물건은 안 자르고 흰 점만 바탕색으로
    { name: "걸친물건_대표_4x3_1200x896_원래16x9", W: 1200, H: 896, fin: "16:9", off: 100, lead: true, wide: true, dark: true, strad: true, blur: true },
    // 호규상 12/4 #5: 928×1152인데 흰 띠가 111px뿐이고 그 위는 빈 바탕색(옅은 회색) → 원래 비율 높이까지 빈 줄도 잘라 냄
    { name: "회색빈띠_4x5_928x1152_흰띠111", W: 928, H: 1152, fin: "1:1", off: 100, grayband: 113 },
    // 호규상 12/6 조문 인사말 본문: 내용 둘레 좌·우·아래(흰 띠와 내용 사이)에 얇은 진한 선 → 결과에 선이 남지 않아야 함
    { name: "내용테두리_4x5_928x1152_원래1x1", W: 928, H: 1152, fin: "1:1", off: 100, cframe: true },
    // 호규상 12/9 노로바이러스 대표 "또 고질병 도졌네": Gemini가 아래 띠를 순백이 아닌 옅은 하늘빛(236~247·255·255 얼룩)으로 칠함 → 예전엔 '248 이상'만 흰 줄로 봐서 덜 잘리고, 남은 띠 + 비율 맞춤 좌우 여백이 틀처럼 보였음
    { name: "옅은색띠_대표_4x3_1200x896_원래16x9", W: 1200, H: 896, fin: "16:9", off: 100, lead: true, wide: true, dark: true, blur: true, tint: true },
    { name: "얇은흰띠_4x5_896x1152_내용1060px", W: 896, H: 1152, fin: "1:1", off: 100, keep: 1060, down: true, lead: true, thin: true },
  ];
  const SIZE = { "1:1": [1080, 1080], "3:2": [1620, 1080], "2:1": [2160, 1080], "4:5": [1080, 1350], "16:9": [1920, 1080] };
  let fail = 0; const rep = [];
  for (const c of cases) {
    const r = await pg.evaluate(async (c) => {
      const S = { "1:1": [1080, 1080], "3:2": [1620, 1080], "2:1": [2160, 1080], "4:5": [1080, 1350], "16:9": [1920, 1080] }[c.fin];
      const keep = c.keep || Math.round(c.W * (c.wide ? 9 / 16 : S[1] / S[0]));
      const oldKeep = keep;
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, c.W, c.H);
      g.fillStyle = "#F3F4F6"; g.fillRect(0, 0, c.W, keep);  // 원래 비율 자리 = 옅은 회색 바탕(실제 그림처럼 흰 띠 바로 위까지 그림)
      g.fillStyle = "#E2A72A"; g.fillRect(0, 0, c.W, Math.round(keep * 0.11));  // 위 띠
      g.fillStyle = "#1F4E79"; g.fillRect(c.W * 0.1, keep * 0.25, c.W * 0.8, keep * 0.08);  // 카드 머리띠
      g.fillStyle = "#D6E7F5"; g.fillRect(c.W * 0.1, keep * 0.33, c.W * 0.8, keep * 0.55);  // 카드 몸(원래 비율 맨 아래까지 내용)
      if (c.keep) { g.fillStyle = "#2B2B2B"; g.fillRect(c.W * 0.1, keep - 12, c.W * 0.5, 10); }  // 맨 아래 자료 줄(잘리면 안 됨)
      if (c.dark) { g.fillStyle = "#123F6E"; g.fillRect(0, Math.round(keep * 0.11), c.W, keep - Math.round(keep * 0.11)); g.fillStyle = "#1F4E79"; g.fillRect(c.W * 0.1, keep * 0.25, c.W * 0.8, keep * 0.08); g.fillStyle = "#D6E7F5"; g.fillRect(c.W * 0.1, keep * 0.33, c.W * 0.8, keep * 0.55); }
      if (c.strad) { g.fillStyle = "#C89B3C"; g.fillRect(c.W * 0.05, keep - 30, c.W * 0.13, 38); }  // 흰 띠 위로 8줄 걸친 물건
      if (c.grayband) { g.fillStyle = "#F3F4F6"; g.fillRect(0, keep, c.W, c.grayband); }  // 흰 띠 자리 위쪽을 바탕색으로 칠한 그림
      if (c.blur && !c.strad) { [[150, 0], [200, 1], [235, 2]].forEach(([v, k]) => { g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(0, keep + k, c.W, 1); }); }  // 번짐 줄(흰 띠 첫 3줄이 덜 흼)
      if (c.offwhite) { const im = g.getImageData(0, keep, c.W, c.H - keep); for (let i = 0; i < im.data.length; i += 4) { const v = 249 + ((i * 2654435761) >>> 0) % 7; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; } g.putImageData(im, 0, keep); }  // 거의 흰 띠(249~255 얼룩)
      if (c.tint) { const im = g.getImageData(0, keep + 3, c.W, c.H - keep - 3); for (let i = 0; i < im.data.length; i += 4) { const n = ((i * 2654435761) >>> 0) % 12; im.data[i] = 236 + n; im.data[i + 1] = 255; im.data[i + 2] = 255 - (n % 3); } g.putImageData(im, 0, keep + 3); }  // 옅은 하늘빛 띠(순백 아님)
      if (c.cframe) { g.fillStyle = "#46493F"; g.fillRect(0, 0, 2, keep); g.fillRect(c.W - 2, 0, 2, keep); g.fillRect(0, keep - 2, c.W, 2); }  // 좌·우·아래 진한 선(위는 없음)
      if (c.frame) { g.strokeStyle = "#C9CFD6"; g.lineWidth = 3; g.strokeRect(6, 6, c.W - 12, c.H - 12); }  // 그림 둘레 옅은 테두리 선
      const sx = c.W - c.off, sy = c.H - c.off;
      if (!c.nospark) g.fillStyle = "#D2B4F0"; else g.fillStyle = "rgba(0,0,0,0)"; g.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, rr = k % 2 ? 6 : 17; g.lineTo(sx + rr * Math.cos(a), sy + rr * Math.sin(a)); } g.closePath(); g.fill();
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const out = window.wmCropLead(img, c.fin, !!c.lead);
      const W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      let spark = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - 0xD2) <= 10 && Math.abs(d[i + 1] - 0xB4) <= 10 && Math.abs(d[i + 2] - 0xF0) <= 10) spark++;
      const px = (x, y) => { const i = (Math.round(y) * W + Math.round(x)) * 4; return [d[i], d[i + 1], d[i + 2]]; };
      const near = (a, b) => a.every((v, k) => Math.abs(v - b[k]) <= 8);
      const sq = c.lead && !c.wide && keep < c.W, sc = out.src.keepH / H, ox = (c.W - (sq ? keep : c.W)) / 2;
      const bm = out.src.bandMap;  // 맨 위 띠 두께를 너비 기준으로 맞춘 만큼 아래 내용이 내려감(호규상 12/17)
      const at = (x, y) => { if (!bm) return px((x - ox) / ((sq ? keep : c.W) / W), y / sc); const yc = y * bm.k; return px(x * bm.k, yc >= bm.bh ? yc - bm.bh + bm.th : yc * bm.th / bm.bh); };
      const keepOk = near(at(c.W / 2, keep * 0.05), [0xE2, 0xA7, 0x2A]) && near(at(c.W / 2, keep * 0.29), [0x1F, 0x4E, 0x79]) && near(at(c.W / 2, keep * 0.6), [0xD6, 0xE7, 0xF5]) && (!c.keep || near(at(c.W * 0.3, keep - 7), [0x2B, 0x2B, 0x2B]));
      let dark = 0; for (let y = Math.floor(H * 0.9); y < H; y++) for (let x = 0; x < W; x += 2) { const i = (y * W + x) * 4; if (d[i] < 70 && d[i + 1] < 70 && d[i + 2] < 70) dark++; }  // 맨 아래 내용 줄(진한 막대)이 결과 아래 10% 안에 남았나
      let bright = 0; for (let y = H - 3; y < H; y++) for (let x = Math.round(W * 0.2); x < W * 0.8; x += 2) { const i = (y * W + x) * 4; if (d[i] > 120) bright++; }  // 진한 바탕(#123F6E) 맨 아래 가운데에 밝은 줄(번짐 줄)이 남았나
      let fline = 0; for (let y = 0; y < H; y += 3) for (const x of [0, 1, 2, 3, W - 4, W - 3, W - 2, W - 1]) { const i = (y * W + x) * 4; if (d[i] < 120 && Math.abs(d[i] - d[i + 2]) < 30) fline++; } for (let x = Math.round(W * 0.2); x < W * 0.8; x += 3) for (let y = H - 5; y < H; y++) { const i = (y * W + x) * 4; if (d[i] < 120) fline++; }
      return { fline, bright, inUrl: img.src, outUrl: out.canvas.toDataURL("image/png"), m: { W, H, spark, wmOk: out.wmOk, busy: out.busy, cut: out.src.cut, meas: out.meas, keepOk, dark, padX: out.src.padX, bdh: out.src.bandMap ? out.src.bandMap.th - out.src.bandMap.bh : 0 } };
    }, c);
    const kp = c.keep || Math.round(c.W * SIZE[c.fin][1] / SIZE[c.fin][0]);
    if (c.down) {  // 내려온 그림: 크기·위쪽 비교 대신 '맨 아래 내용 줄 남음'과 반짝이·흰 띠만 봄
      const m = r.m, ok2 = [c.thin ? ["얇은 띠 알림(워터마크 일부 남을 수 있음)", m.busy === 2, `알림 ${m.busy === 2 ? "뜸" : "안 뜸"}`] : ["반짝이 색 점 0개", m.spark === 0, `${m.spark}개`], ["맨 아래 내용 줄 남음(잘린 줄 0)", m.dark > 0, `진한 점 ${m.dark}개`], ["흰 띠만 잘라 냄", m.cut === c.H - c.keep, `${m.cut}px`], ["대표 비율", !c.lead || (c.wide ? (m.W === 1920 && m.H === 1080) : (m.W === 1080 && m.H === 1080)), `${m.W}×${m.H}${m.padX ? ` · 좌우 여백 ${m.padX}px` : ""}`]];
      const bad2 = ok2.filter(x => !x[1]); fail += bad2.length;
      const line2 = `${bad2.length ? "✗" : "✓"} ${c.name}: ${m.meas} · ` + ok2.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
      rep.push(line2); console.log(line2);
      fs.writeFileSync(path.join(OUT, `${c.name}_전.png`), Buffer.from(r.inUrl.split(",")[1], "base64")); fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
      continue;
    }
    const m = r.m, [fw, fh] = c.wide ? [1920, 1080] : c.lead || (c.fin === "1:1" && kp >= c.W) ? [1080, 1080] : [1080, Math.round(1080 * kp / c.W)];
    const checks = [["반짝이 색 점 0개", m.spark === 0, `${m.spark}개`], ["도구 워터마크 검사", m.wmOk, m.wmOk ? "가려짐" : "확인 필요"],
      ["크기(흰 띠 위 전부·대표는 정사각, 띠 두께 맞춘 만큼 더함)", Math.abs(m.W - fw) <= 1 && Math.abs(m.H - fh - m.bdh) <= 1, `${m.W}×${m.H}`], ["위쪽 내용(띠·카드 맨 아래까지) 그대로", m.keepOk, m.keepOk ? "그대로" : "달라짐"],
      ["잘라 낸 흰 띠 ≥ 워터마크 상자(140px) · 흰 띠 없으면 안 자름", c.nospark ? m.cut === 0 : m.cut >= 140, `${m.cut}px`]];
    if (c.cframe) checks.push(["좌·우·아래 테두리 선 없음", r.fline === 0, `진한 점 ${r.fline}개`]);
    if (c.blur) checks.push(["맨 아래 가운데 흰 선 없음", r.bright === 0, `밝은 점 ${r.bright}개`]);
    const bad = checks.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: 반짝이 가장자리에서 ${c.off}px 안쪽 → ${m.meas} · ` + checks.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
    fs.writeFileSync(path.join(OUT, `${c.name}_전.png`), Buffer.from(r.inUrl.split(",")[1], "base64"));
    fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  // 호규상 12/17: ① 자료 줄이 흰 띠 바로 위에 있으면 글자 아랫부분(잉크가 적은 줄)까지 흰 줄로 잘렸음 ② 비율이 달라도 블로그에서 자료 줄 글자가 같은 크기(그림 너비의 2%)
  // ③ 대표가 16:9보다 조금 세로로 길면 좌우 단색 띠 대신 살짝 늘림
  const SRC = [
    { name: "자료줄_1x1_1024x1024_원래3x2_글자18", W: 1024, H: 1024, fin: "3:2", px: 18, gap: 40 },
    { name: "자료줄_3x2_1264x848_원래2x1_글자40", W: 1264, H: 848, fin: "2:1", px: 40, gap: 40 },
    { name: "자료줄_2x3_832x1248_원래4x5_글자13", W: 832, H: 1248, fin: "4:5", px: 13, gap: 40 },
    { name: "자료줄_띠바로위_1x1_1024x1024_원래3x2", W: 1024, H: 1024, fin: "3:2", px: 22, gap: 2 },
  ];
  const blocks = [];
  for (const c of SRC) {
    const r = await pg.evaluate(async (c) => {
      const S = { "1:1": [1080, 1080], "3:2": [1620, 1080], "2:1": [2160, 1080], "4:5": [1080, 1350] }[c.fin];
      const keep = Math.round(c.W * S[1] / S[0]);
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, c.W, c.H);
      g.fillStyle = "#E2A72A"; g.fillRect(0, 0, c.W, Math.round(keep * 0.11));
      g.fillStyle = "#1F4E79"; g.fillRect(c.W * 0.06, keep * 0.2, c.W * 0.88, keep * 0.5);
      g.fillStyle = "#555555"; g.font = `${c.px}px sans-serif`; g.textBaseline = "alphabetic";
      const base = keep - c.gap; g.fillText("Source: Oak Valley (2026. 12. 17.) gjpqy", c.W * 0.06, base);
      const ink = cvs => { const W = cvs.width, H = cvs.height, d = cvs.getContext("2d").getImageData(0, 0, W, H).data; let b1 = -1, b0 = -1, x0 = W, x1 = -1;
        for (let y = H - 1; y >= 0; y--) { let n = 0; for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; if (Math.max(d[i], d[i + 1], d[i + 2]) < 170 && Math.abs(d[i] - d[i + 2]) < 20) { n++; x0 = Math.min(x0, x); x1 = Math.max(x1, x); } } if (n) { if (b1 < 0) b1 = y; b0 = y; } else if (b1 >= 0) break; }
        return { h: b1 - b0 + 1, w: x1 - x0 + 1, bottom: H - 1 - b1, W }; };
      const before = ink(cv);
      const sx = c.W - 100, sy = c.H - 100; g.fillStyle = "#D2B4F0"; g.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, rr = k % 2 ? 6 : 17; g.lineTo(sx + rr * Math.cos(a), sy + rr * Math.sin(a)); } g.closePath(); g.fill();
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const texts = { src: "Source: Oak Valley (2026. 12. 17.) gjpqy" }; await window.figFonts(texts);  // 실제 초안처럼 '그림 글자' 줄의 출처 문구를 넘김
      const out = window.wmCropLead(img, c.fin, false, { texts });
      // 새로 쓴 글자는 한글 높이로 정한 하나의 글꼴 크기(호규상 12/17 "글자 크기는 일관적인지") → 이 문구를 그 크기로 썼을 때의 획 높이를 기대값으로(꼬리 g·p·괄호는 2%보다 큼)
      const W_ = out.canvas.width, tg = document.createElement("canvas").getContext("2d"), f_ = window.fitFont(tg, texts.src, 400, W_ * 0.02, W_ * 0.92);
      const expH = (f_.m.actualBoundingBoxAscent + f_.m.actualBoundingBoxDescent) / W_, hangul = (f_.a + f_.dd) / W_;
      return { before, after: ink(out.canvas), meas: out.meas, redraw: !!out.src.srcLine?.redraw, expH, hangul, outUrl: out.canvas.toDataURL("image/png") };
    }, c);
    const a = r.after, b = r.before, asp = (a.w / a.h) / (b.w / b.h), rel = a.h / a.W;
    const ck = [r.redraw ? ["글자를 키우지 않고 새로 씀(선명)", /새로 씀/.test(r.meas), "새로 씀"] : ["글자 아랫부분 안 잘림(가로세로 비 그대로)", Math.abs(asp - 1) < 0.08, `비 ${asp.toFixed(3)}`], ["자료 줄 아래 여백 있음", a.bottom >= 4, `${a.bottom}px`],
                r.redraw ? ["자료 줄 글꼴 = 한글 높이 너비의 2%(±0.1), 쓴 획 높이 = 그 글꼴 기대값(±0.2)", Math.abs(r.hangul - 0.02) <= 0.001 && Math.abs(rel - r.expH) <= 0.002, `한글 ${(r.hangul * 100).toFixed(2)}% · 획 ${(rel * 100).toFixed(2)}%(기대 ${(r.expH * 100).toFixed(2)}%)`]
                         : ["자료 줄 글자 높이 = 너비의 2%(±0.2)", Math.abs(rel - 0.02) <= 0.002, `${(rel * 100).toFixed(2)}%`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length; blocks.push(rel);
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
    fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  {
    const spread = Math.max(...blocks) - Math.min(...blocks), ok = spread <= 0.003; if (!ok) fail++;
    const line = `${ok ? "✓" : "✗"} 비율이 달라도 자료 줄 글자 크기 같음: 너비 대비 ${blocks.map(v => (v * 100).toFixed(2) + "%").join(" · ")} (차이 ${(spread * 100).toFixed(2)}%p)`;
    rep.push(line); console.log(line);
  }
  // 호규상 12/17 "가로, 세로 포맷 여부와 상관 없이 상단의 겨자색 띠는 동일한 두께", "글씨크기도 틀리지", "상단 띠 두께 축소": 띠 두께 = 너비의 10%(호규상 12/17 "11%가 아니라 10%로"), 띠 글자 = 너비의 3.4%
  const BANDC = [{ name: "띠_1x1_1024x1024_원래3x2", W: 1024, H: 1024, fin: "3:2" }, { name: "띠_3x2_1264x848_원래2x1", W: 1264, H: 848, fin: "2:1" },
                 { name: "띠_2x3_832x1248_원래4x5", W: 832, H: 1248, fin: "4:5" }, { name: "띠_워드프레스겨자_1x1_1024x1024_원래1x1", W: 1024, H: 1024, fin: "1:1", teal: true }];
  const bandRel = [];
  for (const c of BANDC) {
    const r = await pg.evaluate(async (c) => {
      const S = { "1:1": [1080, 1080], "3:2": [1620, 1080], "2:1": [2160, 1080], "4:5": [1080, 1350] }[c.fin];
      const keep = Math.round(c.W * S[1] / S[0]), bh = Math.round(keep * 0.065);
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, c.W, c.H);
      const BC = c.teal ? "#F4C430" : "#E2A72A"; g.fillStyle = BC; g.fillRect(0, 0, c.W, bh);
      g.fillStyle = c.teal ? "#1F1A0E" : "#2B2B2B"; g.font = `bold ${Math.round(bh * 0.4)}px sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("Loan · Compare", c.W / 2, bh / 2);
      g.fillStyle = "#1F4E79"; g.fillRect(c.W * 0.06, keep * 0.3, c.W * 0.88, keep * 0.5);
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const texts = { band: "Loan · Compare" }; await window.figFonts(texts);
      const out = window.wmCropLead(img, c.fin, false, { texts }), W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      const bc = [parseInt(BC.slice(1, 3), 16), parseInt(BC.slice(3, 5), 16), parseInt(BC.slice(5, 7), 16)];
      const isB = i => Math.max(Math.abs(d[i] - bc[0]), Math.abs(d[i + 1] - bc[1]), Math.abs(d[i + 2] - bc[2])) <= 30;
      let band = 0; while (band < H && isB((band * W + 5) * 4)) band++;  // 왼쪽 가장자리 열에서 띠 두께
      let t0 = -1, t1 = -1, x0 = W, x1 = -1; for (let y = 0; y < band; y++) for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; if (!isB(i) && Math.max(Math.abs(d[i] - bc[0]), Math.abs(d[i + 1] - bc[1]), Math.abs(d[i + 2] - bc[2])) > 70) { if (t0 < 0) t0 = y; t1 = y; x0 = Math.min(x0, x); x1 = Math.max(x1, x); } }
      let navy = 0; for (let y = band; y < H; y += 4) { const i = (y * W + Math.round(W / 2)) * 4; if (Math.abs(d[i] - 0x1F) < 12 && Math.abs(d[i + 2] - 0x79) < 12) navy++; }
      return { W, H, band, th: t1 - t0 + 1, cx: (x0 + x1) / 2, navy, meas: out.meas };
    }, c);
    const bRel = r.band / r.W, tRel = r.th / r.W; bandRel.push([bRel, tRel]);
    const ck = [["띠 두께 = 너비의 10%(±0.5)", Math.abs(bRel - 0.10) <= 0.005, `${(bRel * 100).toFixed(2)}%`], ["띠 글자 높이 = 너비의 3.4%(±0.4)", Math.abs(tRel - 0.034) <= 0.004, `${(tRel * 100).toFixed(2)}%`],
                ["띠 글자 가운데", Math.abs(r.cx - r.W / 2) <= r.W * 0.01, `${Math.round(r.cx)}/${r.W / 2}`], ["띠 아래 내용(카드) 그대로", r.navy > 10, `${r.navy}`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  {
    const sb = Math.max(...bandRel.map(v => v[0])) - Math.min(...bandRel.map(v => v[0])), st = Math.max(...bandRel.map(v => v[1])) - Math.min(...bandRel.map(v => v[1]));
    const ok = sb <= 0.004 && st <= 0.004; if (!ok) fail++;
    const line = `${ok ? "✓" : "✗"} 비율이 달라도 띠 두께·띠 글자 같음: 띠 ${bandRel.map(v => (v[0] * 100).toFixed(1) + "%").join(" · ")} / 글자 ${bandRel.map(v => (v[1] * 100).toFixed(1) + "%").join(" · ")}`;
    rep.push(line); console.log(line);
  }
  {
    const r = await pg.evaluate(async () => {
      const W = 1440, H = 1080, keep = 870, cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, W, H);
      const gr = g.createLinearGradient(0, 0, W, keep); gr.addColorStop(0, "#C7DCF0"); gr.addColorStop(1, "#8DB2DD"); g.fillStyle = gr; g.fillRect(0, 0, W, keep);
      g.fillStyle = "#2E5E3A"; for (let x = 0; x < W; x += 40) g.fillRect(x, keep * 0.6 + (x % 120), 30, keep * 0.4 - (x % 120));
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const out = window.wmCropLead(img, "16:9", true), d = out.canvas.getContext("2d").getImageData(0, 0, out.canvas.width, out.canvas.height).data, OW = out.canvas.width;
      const px = (x, y) => { const i = (y * OW + x) * 4; return [d[i], d[i + 1], d[i + 2]]; };
      const flat = x => { const p = px(x, 100); return [200, 400, 700].every(y => px(x, y).every((v, k) => Math.abs(v - p[k]) <= 2)) && px(x, 1000).every((v, k) => Math.abs(v - p[k]) <= 2); };
      return { W: OW, H: out.canvas.height, padX: out.src.padX, flatL: flat(2), flatR: flat(OW - 3), meas: out.meas };
    });
    const ck = [["16:9 크기", r.W === 1920 && r.H === 1080, `${r.W}×${r.H}`], ["좌우 단색 띠 없음", !r.padX && !r.flatL && !r.flatR, `여백 ${r.padX}px · 왼쪽 단색 ${r.flatL} · 오른쪽 단색 ${r.flatR}`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} 대표_16x9보다5%세로로긴_1440x1080_내용870: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  // 워드프레스 그림 카드(호규상 12/17): 흰 띠 없이 온 Gemini 웹 그림 → 맨 아래 7%를 워터마크 자리로 잘라 냄, 대표는 16:9.
  // 깨끗(wmOk) = 워터마크 검사 상자(가장자리 70~140px)가 잘린 7% 안에 다 들어감 → 바로 올림. 아니면 '확인 필요'(wmOk=false, 사람이 보고 올리기).
  // 1024px 본문 그림은 7% = 72px라 상자(140px)를 다 덮지 못해 '확인 필요', 2000px 이상이면 깨끗. 정사각 대표는 16:9로 위아래를 덜면서 워터마크 자리도 빠짐.
  // 네이버 경로(web 아님)는 예전처럼 안 자름.
  for (const c of [{ name: "웹그림_대표_2400x2400_워터마크100px", W: 2400, H: 2400, off: 100, lead: true, want: true },
                   { name: "웹그림_본문_3000x2000_워터마크100px", W: 3000, H: 2000, off: 100, lead: false, want: true },
                   { name: "웹그림_대표_1024x1024_워터마크110px_위아래덜어16x9", W: 1024, H: 1024, off: 110, lead: true, want: true },
                   { name: "웹그림_본문_1024x1024_워터마크110px", W: 1024, H: 1024, off: 110, lead: false, want: false }]) {
    const r = await pg.evaluate(async c => {
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      const gr = g.createLinearGradient(0, 0, c.W, c.H); gr.addColorStop(0, "#C7DCF0"); gr.addColorStop(1, "#5A86B8"); g.fillStyle = gr; g.fillRect(0, 0, c.W, c.H);
      g.fillStyle = "#D2B4F0"; g.beginPath(); g.arc(c.W - c.off, c.H - c.off, 17, 0, 7); g.fill();
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const web = window.wmCropLead(img, c.lead ? "16:9" : "", c.lead, { web: true }), nav = window.wmCropLead(img, "", false);
      const d = web.canvas.getContext("2d").getImageData(0, 0, web.canvas.width, web.canvas.height).data;
      let spark = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - 0xD2) < 14 && Math.abs(d[i + 1] - 0xB4) < 14 && Math.abs(d[i + 2] - 0xF0) < 14) spark++;
      return { W: web.canvas.width, H: web.canvas.height, cut: web.src.webCut, ok: web.wmOk, spark, navCut: nav.src.webCut || 0, navH: nav.src.keepH, meas: web.meas };
    }, c);
    const want7 = Math.round(c.H * 0.07);
    const ck = [["맨 아래 7% 잘라 냄", r.cut === want7, `${r.cut}px`], ["대표 16:9", !c.lead || Math.abs(r.W / r.H - 16 / 9) < 0.01, `${r.W}×${r.H}`],
                [c.want ? "워터마크 없음·깨끗 → 바로 올림" : "검사 상자가 남음 → 확인 필요", c.want ? r.ok && r.spark === 0 : !r.ok, `wmOk ${r.ok} · 반짝이 점 ${r.spark}`],
                ["네이버 경로는 그대로(안 자름)", r.navCut === 0 && r.navH === c.H, `${r.navH}px`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  // 흐림(호규상 12/17 "하단의 설명글자들도 흐리고"): 작게 그린 자료 줄(13px) → 새로 쓴 글자가 그림째 키운 글자보다 선명해야 함 · 문구가 없으면 10%까지만 키움
  {
    const r = await pg.evaluate(async () => {
      const W = 832, H = 1248, keep = 1040, cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, W, H); g.fillStyle = "#1F4E79"; g.fillRect(50, 150, 730, 600);
      g.fillStyle = "#555555"; g.font = "13px sans-serif"; g.fillText("자료: 국민연금공단 (2026. 12. 17.)", 50, keep - 40);
      const t = "자료: 국민연금공단 (2026. 12. 17.)"; await window.figFonts({ src: t });
      const blur = c => { const w = c.width, h = c.height, d = c.getContext("2d").getImageData(0, 0, w, h).data; let mid = 0, solid = 0;
        for (let y = h - Math.round(w * 0.06); y < h; y++) for (let x = 0; x < w; x++) { const v = d[(y * w + x) * 4]; if (v < 110) solid++; else if (v < 235) mid++; } return { mid, solid, r: mid / Math.max(1, solid) }; };
      const cvs = () => { const c = document.createElement("canvas"); c.width = W; c.height = keep; c.getContext("2d").drawImage(cv, 0, 0); return c; };
      const up = window.srcLineFit(cvs(), ""), nw = window.srcLineFit(cvs(), t);
      return { upSc: up.info.sc, upH: up.info.tgt, nwH: nw.info.tgt, upB: blur(up.canvas), nwB: blur(nw.canvas), meas: nw.meas };
    });
    const ck = [["새로 쓴 글자 높이 = 너비의 2%(±0.2)", Math.abs(r.nwH / 832 - 0.02) <= 0.002, `${(r.nwH / 832 * 100).toFixed(2)}%`],
                ["새로 쓴 글자가 더 선명(흐린 점 비율이 낮음)", r.nwB.r < r.upB.r * 0.8, `흐린 점/진한 점 ${r.nwB.r.toFixed(2)} (키운 글자 ${r.upB.r.toFixed(2)})`],
                ["문구가 없으면 10%까지만 키움", r.upSc <= 1.1 + 1e-9, `${r.upSc.toFixed(2)}배`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} 자료줄_흐림_832x1248_글자13: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  // 긴 자료 줄(호규상 12/17 "글자 크기는 일관적인지"): 한 줄에 안 들어가는 문구는 글자를 줄이지 않고 두 줄로 — 짧은 문구와 같은 글자 크기
  {
    const r = await pg.evaluate(async () => {
      const mk = () => { const W = 832, keep = 1040, c = document.createElement("canvas"); c.width = W; c.height = keep; const g = c.getContext("2d");
        g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, W, keep); g.fillStyle = "#1F4E79"; g.fillRect(50, 150, 730, 600);
        g.fillStyle = "#555555"; g.font = "13px sans-serif"; g.fillText("자료: 국민연금공단 (2026. 12. 17.)", 50, keep - 40); return c; };
      const s1 = "자료: 국민연금공단 (2026. 12. 17.)", s2 = "자료: 국세청 연말정산 간소화 서비스 안내 · 기획재정부 2026년 세법 개정안 · 국민연금공단 (2026. 12. 17.)";
      await window.figFonts({ src: s1 + s2 });
      const a = window.srcLineFit(mk(), s1), b = window.srcLineFit(mk(), s2);
      return { aH: a.info.tgt, bH: b.info.tgt, bL: b.info.lines, meas: b.meas };
    });
    const ck = [["긴 문구는 두 줄", r.bL === 2, `${r.bL}줄`], ["두 줄이어도 글자 크기 같음(±1px)", Math.abs(r.aH - r.bH) <= 1, `짧은 문구 ${r.aH}px · 긴 문구 ${r.bH}px`]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} 긴자료줄_두줄: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  // 대표에 단색 띠 없음(호규상 12/22 "고쳐" — 12/17 뒤에도 비율이 크게 어긋난 대표에 오른쪽 회청색 띠): 세로로 많이 긴 그림·가로로 많이 긴 그림 둘 다
  // 바탕을 가로·세로 그라데이션으로 칠해, 단색 띠가 붙으면 가장자리 열·줄이 한 가지 색이 되어 걸림. 가운데 남색 정사각형은 온전히 남고 찌그러짐 7% 안
  for (const [name, W, H, keep] of [["대표_세로로많이긴_1024x1024_내용900", 1024, 1024, 900], ["대표_가로로많이긴_1920x700_양옆내용", 1920, 700, 700]]) {
    const r = await pg.evaluate(async ([W, H, keep]) => {
      const cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g = cv.getContext("2d");
      g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, W, H);
      for (let y = 0; y < keep; y++) for (let x = 0; x < W; x += 4) { g.fillStyle = `rgb(${120 + Math.round(100 * x / W)},${150 + Math.round(60 * y / keep)},200)`; g.fillRect(x, y, 4, 1); }
      if (W > keep * 2) { g.fillStyle = "#6B4F2A"; for (let y = 40; y < keep - 40; y += 30) { g.fillRect(20, y, 260, 8); g.fillRect(W - 280, y, 260, 8); } }  // 양옆 끝까지 내용(나무·글자 같은 줄무늬)
      g.fillStyle = "#1F3A79"; const q = Math.round(keep * 0.22); g.fillRect(Math.round(W / 2 - q / 2), Math.round(keep / 2 - q / 2), q, q);  // 가운데 정사각형
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const out = window.wmCropLead(img, "16:9", true), OW = out.canvas.width, OH = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, OW, OH).data;
      let x0 = OW, x1 = -1, y0 = OH, y1 = -1; for (let y = 0; y < OH; y++) for (let x = 0; x < OW; x++) { const i = (y * OW + x) * 4; if (d[i] < 60 && d[i + 2] > 90 && d[i + 2] < 150) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } }
      const flat = (pts) => { const v = pts.map(i => d[i]); return Math.max(...v) - Math.min(...v) <= 2; };  // 그라데이션이면 가장자리 줄·열 안에서 색이 달라야 함
      const col = x => { const a = []; for (let y = 0; y < OH; y += 4) a.push((y * OW + x) * 4 + 1); return a; }, row = y => { const a = []; for (let x = 0; x < OW; x += 4) a.push((y * OW + x) * 4); return a; };
      return { W: OW, H: OH, pad: out.src.padX + out.src.padY, ratio: (x1 - x0 + 1) / (y1 - y0 + 1), whole: x0 > 0 && y0 > 0 && x1 < OW - 1 && y1 < OH - 1,
               band: [flat(col(1)), flat(col(OW - 2)), flat(row(1)), flat(row(OH - 2))].some(Boolean), meas: out.meas };
    }, [W, H, keep]);
    const ck = [["16:9 크기", r.W === 1920 && r.H === 1080, `${r.W}×${r.H}`], ["단색 여백 띠 없음", r.pad === 0 && !r.band, `여백 ${r.pad}px · 가장자리 한 색 ${r.band}`],
                ["가운데 내용 온전", r.whole, String(r.whole)], ["찌그러짐 9% 안(정사각형 가로:세로)", r.ratio >= 0.91 && r.ratio <= 1.1, r.ratio.toFixed(3)]];
    const bad = ck.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${name}: ${r.meas} · ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
  }
  fs.writeFileSync(path.join(OUT, "측정.txt"), rep.join("\n") + "\n");
  await br.close(); srv.kill();
  console.log(fail ? `✗ 워터마크 가리기 시험 ${fail}곳 실패` : `✓ 워터마크 가리기 시험 모두 통과 (결과: ${OUT})`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
