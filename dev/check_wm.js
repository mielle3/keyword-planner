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
  await pg.waitForFunction(() => typeof window.wmCoverCorner === "function");
  // 반짝이: 가장자리에서 off px 안쪽 중심, 지름 34px, 표식 색 #D2B4F0(그림·글자 테두리 회색과 겹치지 않게 연보라)
  const cases = [
    { name: "정보본문_1264x848", kind: "corner", W: 1264, H: 848, bg: "#FFFFFF", off: 105, cap: "지원금 조회 3단계" },
    { name: "정보본문_1456x720", kind: "corner", W: 1456, H: 720, bg: "#FFFFFF", off: 105, cap: "상권분석 화면 예시" },
    { name: "정보본문_옅은회색_1264x848", kind: "corner", W: 1264, H: 848, bg: "#F3F4F6", off: 120, cap: "매출 관리 요약" },
    { name: "대표_4x5_896x1152", kind: "lead", W: 896, H: 1152, fin: "1:1", off: 100 },
    { name: "대표_4x5_1080x1350", kind: "lead", W: 1080, H: 1350, fin: "1:1", off: 120 },
    { name: "대표_1x1_1024x1024_최종3x2", kind: "lead", W: 1024, H: 1024, fin: "3:2", off: 100 },
  ];
  let fail = 0; const rep = [];
  for (const c of cases) {
    const r = await pg.evaluate(async (c) => {
      const cv = document.createElement("canvas"); cv.width = c.W; cv.height = c.H; const g = cv.getContext("2d");
      g.fillStyle = c.bg; g.fillRect(0, 0, c.W, c.H);
      if (c.kind === "corner") {  // 소상공인 정보 그림 꼴: 위 겨자 띠 + 왼쪽 75% 카드 3장 + 아래 왼쪽 자료 줄, 오른쪽 아래 20%는 빈 바탕
        g.fillStyle = "#E2A72A"; g.fillRect(0, 0, c.W, Math.round(c.H * 0.11));
        for (let k = 0; k < 3; k++) { const x = 40 + k * (c.W * 0.75 - 40) / 3; g.fillStyle = "#1F4E79"; g.fillRect(x, c.H * 0.2, (c.W * 0.75 - 80) / 3 - 20, 40); g.fillStyle = "#D6E7F5"; g.fillRect(x, c.H * 0.2 + 40, (c.W * 0.75 - 80) / 3 - 20, c.H * 0.45); }
        g.fillStyle = "#2B2B2B"; g.font = '400 18px "Noto Sans KR"'; g.fillText("자료: 중소벤처기업부(2026. 12. 1.)", 40, c.H - 40);
      } else {  // 대표 꼴: 위쪽 최종 비율 안에 사진·제목, 아래 띠는 사진만 이어짐
        const sky = g.createLinearGradient(0, 0, 0, c.H); sky.addColorStop(0, "#9cc9ec"); sky.addColorStop(0.5, "#e8f1f8"); sky.addColorStop(0.51, "#3d7a52"); sky.addColorStop(1, "#24452f");
        g.fillStyle = sky; g.fillRect(0, 0, c.W, c.H);
        const keep = c.W * ({ "1:1": 1, "3:2": 2 / 3 }[c.fin]); g.fillStyle = "#1B2A4A"; g.fillRect(c.W * 0.3, keep * 0.12, c.W * 0.4, keep * 0.06);  // 칩은 최종 비율(위쪽) 안
      }
      const sx = c.W - c.off, sy = c.H - c.off;  // 반짝이(4갈래 별)
      g.fillStyle = "#D2B4F0"; g.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, rr = k % 2 ? 6 : 17; g.lineTo(sx + rr * Math.cos(a), sy + rr * Math.sin(a)); } g.closePath(); g.fill();
      const img = new Image(); await new Promise(o => { img.onload = o; img.src = cv.toDataURL("image/png"); });
      const before = cv.getContext("2d").getImageData(0, 0, c.W, c.H).data;
      const out = c.kind === "corner" ? await window.wmCoverCorner(img, c.cap) : window.wmCropLead(img, c.fin);
      const W = out.canvas.width, H = out.canvas.height, d = out.canvas.getContext("2d").getImageData(0, 0, W, H).data;
      const near = (i, rgb, t) => Math.abs(d[i] - rgb[0]) <= t && Math.abs(d[i + 1] - rgb[1]) <= t && Math.abs(d[i + 2] - rgb[2]) <= t;
      let spark = 0; for (let i = 0; i < d.length; i += 4) if (near(i, [0xD2, 0xB4, 0xF0], 10)) spark++;
      const m = { W, H, spark, wmOk: out.wmOk, meas: out.meas };
      if (c.kind === "corner") {
        const { x0, y0, cw, ch } = out.rect; let tx0 = 1e9, ty0 = 1e9, tx1 = -1, ty1 = -1, other = 0;
        const bg = out.bg;
        for (let y = y0; y < H; y++) for (let x = x0; x < W; x++) { const i = (y * W + x) * 4; if (!near(i, bg, 4)) { if (Math.max(...[0, 1, 2].map(k => Math.abs(d[i + k] - bg[k]))) > 60) { tx0 = Math.min(tx0, x); ty0 = Math.min(ty0, y); tx1 = Math.max(tx1, x); ty1 = Math.max(ty1, y); } else other++; } }
        let changed = 0; for (let y = 0; y < H; y += 3) for (let x = 0; x < W; x += 3) { if (x >= x0 && y >= y0) continue; const i = (y * W + x) * 4; if (d[i] !== before[i] || d[i + 1] !== before[i + 1] || d[i + 2] !== before[i + 2]) changed++; }
        Object.assign(m, { rect: out.rect, bg, text: [tx0, ty0, tx1, ty1], dx: Math.abs((tx0 + tx1) / 2 - (x0 + cw / 2)), dy: Math.abs((ty0 + ty1) / 2 - (y0 + ch / 2)), textH: ty1 - ty0 + 1, changed, busy: out.busy });
      } else {
        let topSame = 0, n = 0; const s = c.W / W;  // 결과 위쪽(제목 자리)이 원본 위쪽과 같은지: 남색 칩 자리 점 비교
        for (let y = Math.round(H * 0.13); y < H * 0.17; y += 2) for (let x = Math.round(W * 0.35); x < W * 0.65; x += 4) { n++; const i = (y * W + x) * 4; if (Math.abs(d[i] - 0x1B) < 12 && Math.abs(d[i + 2] - 0x4A) < 12) topSame++; }
        Object.assign(m, { chip: topSame / n, cut: out.src.cut, keepH: out.src.keepH });
      }
      return { inUrl: img.src, outUrl: out.canvas.toDataURL("image/png"), m };
    }, c);
    const m = r.m; const checks = [["반짝이 색 점 0개", m.spark === 0, `${m.spark}개`], ["도구 워터마크 검사", m.wmOk, m.wmOk ? "가려짐" : "확인 필요"]];
    if (c.kind === "corner") {
      checks.push(["설명 줄 구석 가운데", m.dx <= 3 && m.dy <= 3, `가로 차 ${m.dx.toFixed(1)}px·세로 차 ${m.dy.toFixed(1)}px · 글자 높이 ${m.textH}px`]);
      checks.push(["구석 밖 그대로", m.changed === 0, `바뀐 점 ${m.changed}개`]);
      checks.push(["덮은 구석 = 가로·세로 20% 이상", m.rect.cw >= c.W * 0.2 - 1 && m.rect.ch >= c.H * 0.2 - 1, `${m.rect.cw}×${m.rect.ch}px`]);
      checks.push(["바탕색 뽑기", m.bg.every((v, k) => Math.abs(v - parseInt(c.bg.slice(1 + 2 * k, 3 + 2 * k), 16)) <= 2), `rgb(${m.bg.join(",")})`]);
    } else {
      const [, fw, fh] = { "1:1": [0, 1080, 1080], "3:2": [0, 1620, 1080] }[c.fin];
      checks.push(["원래 비율·크기", m.W === fw && m.H === fh, `${m.W}×${m.H}`]);
      checks.push(["위쪽 칩 자리 그대로", m.chip > 0.9, `${(m.chip * 100).toFixed(0)}%`]);
      checks.push(["잘라 낸 띠 ≥ 워터마크 상자(140px)", m.cut >= 140, `아래 ${m.cut}px 잘라 냄(${(m.cut / c.H * 100).toFixed(1)}%)`]);
    }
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
