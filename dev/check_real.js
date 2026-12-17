// 실제 그림 고정 시험(호규상 2026-12-17 "고정 시험 추가"): 호규상이 보낸 실제 Gemini 그림(dev/real_figs)을 판마다 '그림 넣기'(wmCropLead)로 다시 넣고 잰다.
// 가짜 그림 시험(check_wm)만으로는 띠 위 흰 여백·회색 바탕 위 흰 카드·꼬리 있는 영문 출처를 못 잡아 블로그에서 틀린 그림이 되풀이됐음 → 실제 그림으로 잰다.
// 기준(모든 그림):
//   ① 맨 위 띠: 맨 위(0줄)에서 시작, 두께 = 그림 너비의 10%(±0.3) · 띠 색 = 밝은 겨자 #F4C430(±10)
//   ② 띠 글자: 획 높이 = 정해진 글꼴(한글 높이 너비 3.4%)로 그 문구를 쓴 기대값(±0.3) · 모든 그림에서 같음(차이 0.2%p 안)
//   ③ 자료 줄: 획 높이 = 정해진 글꼴(한글 높이 너비 2%)로 그 문구를 쓴 기대값(±0.25) · 아래 여백 너비 1% 이상
//   ④ 내용 그대로: 띠 아래 ~ 자료 줄 위 내용이 넣기 전 그림과 같음(어긋난 줄 0 — 카드 아랫부분 지움·잘림을 잡음)
// 실행: node dev/check_real.js [결과 폴더]   새로 문제가 된 그림은 dev/real_figs에 넣고 figs.json에 한 줄 더한다.
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const ROOT = path.resolve(__dirname, ".."), FIG = path.join(__dirname, "real_figs");
const OUT = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), "real-"));
const PORT = 8895;
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const figs = JSON.parse(fs.readFileSync(path.join(FIG, "figs.json"), "utf8")).figs;
  const data = fs.mkdtempSync(path.join(os.tmpdir(), "kpdata-"));
  fs.writeFileSync(path.join(data, "config.json"), JSON.stringify({ port: PORT }));
  const srv = spawn("python3", ["app.py", "--no-browser"], { cwd: ROOT, env: { ...process.env, KEYWORD_PLANNER_DATA: data, PYTHONDONTWRITEBYTECODE: "1" }, stdio: "ignore" });
  let ok = false;
  for (let k = 0; k < 60 && !ok; k++) { await new Promise(r => setTimeout(r, 500)); try { ok = (await fetch(`http://127.0.0.1:${PORT}/api/version`)).ok; } catch (e) {} }
  if (!ok) { srv.kill(); throw new Error("app.py가 뜨지 않음"); }
  const br = await chromium.launch(); const pg = await br.newPage();
  let fail = 0; const bandInk = [];
  try {
    await pg.goto(`http://127.0.0.1:${PORT}/`);
    await pg.waitForFunction(() => typeof window.wmCropLead === "function" && typeof window.fitFont === "function");
    for (const f of figs) {
      const ext = path.extname(f.file).slice(1).replace("jpg", "jpeg");
      const url = `data:image/${ext};base64,` + fs.readFileSync(path.join(FIG, f.file)).toString("base64");
      const r = await pg.evaluate(async ([url, f]) => {
        const img = new Image(); await new Promise((o, e) => { img.onload = o; img.onerror = e; img.src = url; });
        const texts = { band: f.band, src: f.src }; await window.figFonts(texts);
        const out = window.wmCropLead(img, f.fin, false, { texts }), c = out.canvas, W = c.width, H = c.height;
        const od = c.getContext("2d").getImageData(0, 0, W, H).data;
        const iw = img.naturalWidth, ih = img.naturalHeight, ic = document.createElement("canvas"); ic.width = iw; ic.height = ih;
        const ig = ic.getContext("2d"); ig.drawImage(img, 0, 0); const id = ig.getImageData(0, 0, iw, ih).data;
        const px = (d, w, x, y) => { const i = (y * w + x) * 4; return [d[i], d[i + 1], d[i + 2]]; };
        const mus = p => p[0] > 180 && p[2] < 110 && p[0] - p[2] > 90;
        // ① 띠(맨 위 · 왼쪽 8% 세로줄로 잼)
        const bx = Math.round(W * 0.08); let b0 = 0; while (b0 < H && !mus(px(od, W, bx, b0))) b0++;
        let b1 = b0; while (b1 < H && mus(px(od, W, bx, b1))) b1++;
        const bandCol = px(od, W, Math.round(W * 0.03), Math.round((b0 + b1) / 2));
        // ② 띠 글자 획 높이(띠 안 진한 점)
        let t0 = -1, t1 = -1;
        for (let y = b0; y < b1; y++) { let n = 0; for (let x = 0; x < W; x++) if (Math.max(...px(od, W, x, y)) < 110) n++; if (n) { if (t0 < 0) t0 = y; t1 = y; } }
        const g = document.createElement("canvas").getContext("2d");
        const fb = window.fitFont(g, f.band, 600, W * 0.034, W * 0.9), fs_ = window.fitFont(g, f.src, 400, W * 0.02, W * 0.92);
        const bExp = (fb.m.actualBoundingBoxAscent + fb.m.actualBoundingBoxDescent) / W, sExp = (fs_.m.actualBoundingBoxAscent + fs_.m.actualBoundingBoxDescent) / W;
        // ③ 자료 줄: 아래에서 위로 첫 글자 줄 묶음(회색 글자 · 채도 낮음)
        const inkRow = (d, w, y, x1) => { let n = 0; for (let x = 0; x < x1; x++) { const p = px(d, w, x, y); if (Math.max(...p) < 170 && Math.max(...p) - Math.min(...p) < 40) n++; } return n > 1; };
        const srcBox = (d, w, h) => { let y = h - 1; while (y > 0 && !inkRow(d, w, y, Math.round(w * 0.8))) y--; const s1 = y; while (y > 0 && inkRow(d, w, y, Math.round(w * 0.8))) y--; return [y + 1, s1]; };
        const [s0, s1] = srcBox(od, W, H);
        // ④ 내용 그대로: 넣기 전 그림의 띠 끝 ~ 자료 줄 위를 넣은 뒤 그림의 같은 곳과 비교(위아래 3줄 안에서 가장 잘 맞는 자리)
        const ibx = Math.round(iw * 0.08); let ib0 = 0; while (ib0 < ih * 0.2 && !mus(px(id, iw, ibx, ib0))) ib0++;
        let ib1 = ib0; while (ib1 < ih && mus(px(id, iw, ibx, ib1))) ib1++;
        // 넣기 전 그림의 자료 줄: 맨 아래 흰 띠(Gemini 원본)는 건너뜀
        let ibot = ih - 1; const wrow = y => { for (let x = Math.round(iw * 0.03); x < iw * 0.97; x += 3) if (Math.min(...px(id, iw, x, y)) < 246) return false; return true; };
        while (ibot > 0 && wrow(ibot)) ibot--;
        const [is0] = srcBox(id, iw, ibot + 1);
        let best = null;
        if (iw === W) {
          const L = Math.min(is0 - 4 - (ib1 + 3), s0 - 4 - (b1 + 3));
          for (let sh = -3; sh <= 3; sh++) {
            let badRows = 0, sum = 0;
            for (let k = 0; k < L; k++) {
              const yi = ib1 + 3 + k, yo = b1 + 3 + k + sh; if (yo < 0 || yo >= H) { badRows++; continue; }
              let rs = 0; for (let x = 0; x < W; x += 2) { const a = px(id, iw, x, yi), b = px(od, W, x, yo); rs += Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]); }
              const m = rs / (W / 2) / 3; sum += m; if (m > 10) badRows++;
            }
            if (!best || badRows < best.badRows || (badRows === best.badRows && sum < best.sum)) best = { badRows, sum, L, sh };
          }
        }
        return { meas: out.meas, W, H, b0, band: (b1 - b0) / W, bandCol, bInk: t1 >= t0 && t0 >= 0 ? (t1 - t0 + 1) / W : 0, bExp, bHan: (fb.a + fb.dd) / W,
                 sInk: (s1 - s0 + 1) / W, sExp, sHan: (fs_.a + fs_.dd) / W, pad: (H - 1 - s1) / W, keep: best, url: c.toDataURL("image/png") };
      }, [url, f]);
      fs.writeFileSync(path.join(OUT, f.file.replace(/\.\w+$/, "_후.png")), Buffer.from(r.url.split(",")[1], "base64"));
      const P = v => (v * 100).toFixed(2) + "%", hex = "#F4C430", tgt = [0xF4, 0xC4, 0x30];
      const ck = [
        ["띠 맨 위에서 시작", r.b0 === 0, `${r.b0}px`],
        ["띠 두께 = 너비 10%(±0.3)", Math.abs(r.band - 0.10) <= 0.003, P(r.band)],
        [`띠 색 = ${hex}(±10)`, r.bandCol.every((v, i) => Math.abs(v - tgt[i]) <= 10), `rgb(${r.bandCol.join(",")})`],
        ["띠 글꼴 = 한글 높이 너비 3.4%, 획 = 기대값(±0.3)", Math.abs(r.bHan - 0.034) <= 0.0015 && Math.abs(r.bInk - r.bExp) <= 0.003, `획 ${P(r.bInk)}(기대 ${P(r.bExp)})`],
        ["자료 줄 글꼴 = 한글 높이 너비 2%, 획 = 기대값(±0.25)", Math.abs(r.sHan - 0.02) <= 0.001 && Math.abs(r.sInk - r.sExp) <= 0.0025, `획 ${P(r.sInk)}(기대 ${P(r.sExp)})`],
        ["자료 줄 아래 여백 너비 1% 이상", r.pad >= 0.01, P(r.pad)],
        ["띠 아래~자료 줄 위 내용 그대로(어긋난 줄 0)", !!r.keep && r.keep.L > 50 && r.keep.badRows === 0, r.keep ? `${r.keep.L}줄 중 ${r.keep.badRows}줄 다름` : "너비가 달라 비교 못 함"]];
      const bad = ck.filter(x => !x[1]); fail += bad.length; bandInk.push(r.bInk);
      console.log(`${bad.length ? "✗" : "✓"} ${f.file} (${r.W}×${r.H}): ` + ck.map(x => `${x[0]} ${x[2]}${x[1] ? "" : " ✗"}`).join(" · "));
    }
    const spread = Math.max(...bandInk) - Math.min(...bandInk), sOk = spread <= 0.002; if (!sOk) fail++;
    console.log(`${sOk ? "✓" : "✗"} 모든 그림 띠 글자 같은 크기: ${bandInk.map(v => (v * 100).toFixed(2) + "%").join(" · ")} (차이 ${(spread * 100).toFixed(2)}%p)`);
  } finally { await br.close(); srv.kill(); }
  console.log(fail ? `✗ 실제 그림 고정 시험 ${fail}곳 실패 (결과: ${OUT})` : `✓ 실제 그림 고정 시험 모두 통과 — ${figs.length}장 (결과: ${OUT})`);
  process.exit(fail ? 1 : 0);
})();
