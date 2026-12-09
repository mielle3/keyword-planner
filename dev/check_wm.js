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
      const at = (x, y) => px((x - ox) / ((sq ? keep : c.W) / W), y / sc);
      const keepOk = near(at(c.W / 2, keep * 0.05), [0xE2, 0xA7, 0x2A]) && near(at(c.W / 2, keep * 0.29), [0x1F, 0x4E, 0x79]) && near(at(c.W / 2, keep * 0.6), [0xD6, 0xE7, 0xF5]) && (!c.keep || near(at(c.W * 0.3, keep - 7), [0x2B, 0x2B, 0x2B]));
      let dark = 0; for (let y = Math.floor(H * 0.9); y < H; y++) for (let x = 0; x < W; x += 2) { const i = (y * W + x) * 4; if (d[i] < 70 && d[i + 1] < 70 && d[i + 2] < 70) dark++; }  // 맨 아래 내용 줄(진한 막대)이 결과 아래 10% 안에 남았나
      let bright = 0; for (let y = H - 3; y < H; y++) for (let x = Math.round(W * 0.2); x < W * 0.8; x += 2) { const i = (y * W + x) * 4; if (d[i] > 120) bright++; }  // 진한 바탕(#123F6E) 맨 아래 가운데에 밝은 줄(번짐 줄)이 남았나
      let fline = 0; for (let y = 0; y < H; y += 3) for (const x of [0, 1, 2, 3, W - 4, W - 3, W - 2, W - 1]) { const i = (y * W + x) * 4; if (d[i] < 120 && Math.abs(d[i] - d[i + 2]) < 30) fline++; } for (let x = Math.round(W * 0.2); x < W * 0.8; x += 3) for (let y = H - 5; y < H; y++) { const i = (y * W + x) * 4; if (d[i] < 120) fline++; }
      return { fline, bright, inUrl: img.src, outUrl: out.canvas.toDataURL("image/png"), m: { W, H, spark, wmOk: out.wmOk, busy: out.busy, cut: out.src.cut, meas: out.meas, keepOk, dark, padX: out.src.padX } };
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
      ["크기(흰 띠 위 전부·대표는 정사각)", Math.abs(m.W - fw) <= 1 && Math.abs(m.H - fh) <= 1, `${m.W}×${m.H}`], ["위쪽 내용(띠·카드 맨 아래까지) 그대로", m.keepOk, m.keepOk ? "그대로" : "달라짐"],
      ["잘라 낸 흰 띠 ≥ 워터마크 상자(140px) · 흰 띠 없으면 안 자름", c.nospark ? m.cut === 0 : m.cut >= 140, `${m.cut}px`]];
    if (c.cframe) checks.push(["좌·우·아래 테두리 선 없음", r.fline === 0, `진한 점 ${r.fline}개`]);
    if (c.blur) checks.push(["맨 아래 가운데 흰 선 없음", r.bright === 0, `밝은 점 ${r.bright}개`]);
    const bad = checks.filter(x => !x[1]); fail += bad.length;
    const line = `${bad.length ? "✗" : "✓"} ${c.name}: 반짝이 가장자리에서 ${c.off}px 안쪽 → ${m.meas} · ` + checks.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · ");
    rep.push(line); console.log(line);
    fs.writeFileSync(path.join(OUT, `${c.name}_전.png`), Buffer.from(r.inUrl.split(",")[1], "base64"));
    fs.writeFileSync(path.join(OUT, `${c.name}_후.png`), Buffer.from(r.outUrl.split(",")[1], "base64"));
  }
  fs.writeFileSync(path.join(OUT, "측정.txt"), rep.join("\n") + "\n");
  await br.close(); srv.kill();
  console.log(fail ? `✗ 워터마크 가리기 시험 ${fail}곳 실패` : `✓ 워터마크 가리기 시험 모두 통과 (결과: ${OUT})`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
