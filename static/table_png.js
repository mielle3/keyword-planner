/* 표 그림(PNG) 원천 하나 — keyword planner 화면과 naver-blog make_mobile(Playwright로 이 파일을 불러 씀)이 같은 함수로 그린다(허브 2026-12-01 8b09d40).
   짜임은 naver-blog make_mobile.table_html(기준 품질 그림 매매방식표·휴장결제표)을 그대로 옮김:
   띠 안에 표 주제 / 둥근 카드(옅은 파랑 테두리) / 남색 머리 행·흰 세로선 / 첫 열 옅은 파랑 Bold / 주인공 값 겨자 받침·주인공 행 옅은 겨자 /
   '확인 필요'·'추정'은 작은 회색 / 숫자 Bold·단위 0.8배 / 값 칸 괄호 덧말은 다음 줄 작게 / 자료 줄 카드 아래 왼쪽 / 빈칸 없이 채움 / 2:1·3:2·4:5 자동.
   더한 규칙(호규상 12/1 "편집/조판이 아주 엉망"): 줄바꿈은 낱말(띄어쓰기) 단위만, 날짜·금액·'확인 필요'·'최대 6개월' 같은 묶음은 끊지 않음 /
   칸 폭은 내용 길이로 나눔 / 모든 행이 '확인 필요'·'미정'인 열은 뺌 / 한 표 안 날짜 꼴 통일('2027. 1. 13.', 확정 안 된 것 'M월 중(예정)') / 띠는 표 주제(글 제목 반복 안 함). */
(function (root) {
  const C = { band: "#E2A72A", ink: "#2B2B2B", head: "#1F4E79", first: "#EAF2FA", line: "#C8C8C8", cardLine: "#D6E7F5", na: "#8A8F98", note: "#5A6270", keyRow: "#FCEFC8", white: "#FFFFFF" };
  const FONT = "'Noto Sans KR Variable', 'Noto Sans KR', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif";
  const NB = " ";
  const UNKNOWN = /^\s*(?:미정|확인\s*필요|추정|—|-|)\s*(?:\(\s*(?:확인\s*필요|미정|추정)\s*\))?\s*$/;

  // ---- 데이터 손질(그리기 전): 빈 열 빼기·날짜 꼴·덩어리 묶기 ----
  function prepare(t) {
    let rows = (t.rows || []).map(r => r.map(c => String(c == null ? "" : c).replace(/\*\*/g, "").trim()));
    const ncol = Math.max(0, ...rows.map(r => r.length));
    rows = rows.map(r => r.concat(Array(ncol - r.length).fill("")));
    let head = rows[0] || [], body = rows.slice(1);
    const dropped = [];
    if (body.length) {  // 모든 행이 '확인 필요'·'미정'인 열은 표에서 뺌(호규상 "애매하고 모르는 걸 강조하려고 글을 쓸 필요는 없지")
      const keep = head.map((_, ci) => ci === 0 || !body.every(r => UNKNOWN.test(r[ci] || "")));
      head.forEach((h, ci) => { if (!keep[ci]) dropped.push(h); });
      head = head.filter((_, ci) => keep[ci]); body = body.map(r => r.filter((_, ci) => keep[ci]));
    }
    // 날짜 꼴 통일(WRITING 6절): 'YYYY년 M월 D일' → 'YYYY. M. D.', 확정 안 된 'YYYY년 M월 중'·'M월 중' → 'M월 중(예정)'
    const fix = c => c.replace(/(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일/g, "$1. $2. $3.")
      .replace(/(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?(?!\d)/g, "$1. $2. $3.")
      .replace(/(?:\d{4}\s*년\s*)?(\d{1,2})\s*월\s*(중|중순|초|말|하순|상순)(?!\s*\(예정\))/g, "$1월 $2(예정)");
    body = body.map(r => r.map(fix));
    let caption = String(t.caption || "").trim();
    if (!caption || (t.title && caption.replace(/\s/g, "") === String(t.title).replace(/\s/g, ""))) caption = head.filter(Boolean).slice(0, 3).join(" · ");  // 글 제목은 반복하지 않음 → 표 주제로
    if (head.length > 6 && body.length <= 2) {  // 옆으로 긴 표는 세로로(make_mobile과 같음)
      const all = [head].concat(body); const tr = all[0].map((_, ci) => all.map(r => r[ci]));
      head = tr[0]; body = tr.slice(1);
    }
    return { caption, unit: t.unit || "", source: t.source || "", key: (t.key || "").trim(), keyrow: (t.keyrow || "").trim(), head, body, dropped };
  }

  // 끊지 않을 묶음: 날짜·금액·숫자+단위(+이하/이상)·'최대 6개월'·'확인 필요'·'M월 중(예정)'
  const GLUE = [/\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\./g, /(?:최대|최소|약|연|월|주)\s*\d[\d,.]*\s*(?:만\s*|억\s*|천\s*)?(?:원|개월|일|년|명|곳|개|%p|%|배|위|회)?(?:\s*(?:이하|이상|이내|까지))?/g,
    /\d[\d,.]*\s*(?:만\s*|억\s*|천\s*)?(?:원|개월|일|년|월|명|곳|개|%p|%|배|위|회|편|시간|분)(?:\s*(?:이하|이상|이내|까지|중\(예정\)))?/g, /\(?\s*확인\s*필요\s*\)?/g, /\d{1,2}월\s*\S+\(예정\)/g];
  const glue = s => GLUE.reduce((a, rx) => a.replace(rx, m => m.replace(/ /g, NB)), s);

  // 칸 → 조각(글자·굵기·배율·색·줄바꿈): make_mobile cell()과 같은 규칙
  function pieces(raw, first, isHead, key) {
    const out = [];
    const push = (text, w, s, c, br) => { if (text) out.push({ text, w, s, c, br: !!br }); };
    if (isHead) { push(glue(raw), 600, 1, C.white); return out; }
    if (first) { push(raw.replace(/ /g, NB), 700, 1, C.ink); return out; }  // 첫 열은 한 줄(make_mobile td.f nowrap — '여권 평균 입국 가능 / 곳'으로 끊기던 것)
    if (UNKNOWN.test(raw) && raw) { push(glue(raw), 400, 0.7, C.na); return out; }
    let rest = glue(raw);
    if (raw.replace(/\([^()]*\)/g, "").trim().length <= 10) rest = rest.replace(/ (?![^()]*\))/g, NB);  // 짧은 칸(10자 이하)은 통째로 한 줄 — 넘칠 때만 낱말 단위로 줄바꿈(make_mobile cell() 'len(raw) <= 10' 규칙, '싱가포르 192곳' 두 줄 · 허브 12/1)
    const notes = [];
    rest = rest.replace(/\s*\(([^()]*)\)/g, (m, inner) => { if (/예정/.test(inner) && !/확인|추정/.test(inner)) return m; notes.push("(" + inner + ")"); return ""; });
    const isKey = key && raw.replace(/\s/g, "") === key.replace(/\s/g, "");
    const rx = /([−\-+]?\d[\d,]*(?:\.\d+)?)((?: |\s)?(?:곳|원|%p|%|배|개|위|년|월|명|만|억|편|회|일|개월))?/g;
    let i = 0, m;
    while ((m = rx.exec(rest))) {
      if (m.index > i) push(rest.slice(i, m.index), isKey ? 700 : 400, 1, C.ink);
      push(m[1], 700, 1, C.ink);
      if (m[2]) push(m[2], isKey ? 700 : 400, 0.8, C.ink);
      i = m.index + m[0].length;
    }
    if (i < rest.length) push(rest.slice(i), isKey ? 700 : 400, 1, C.ink);
    notes.forEach((n, k) => push(glue(n), 400, /확인|추정/.test(n) ? 0.7 : 0.72, /확인|추정/.test(n) ? C.na : C.note, k === 0));
    if (isKey) out.forEach(p => p.key = true);
    return out;
  }

  function draw(tin, opt = {}) {
    const t = prepare(tin);
    const cv = (opt.canvas || document.createElement("canvas")), x = cv.getContext("2d");
    const font = (w, px) => { x.font = `${w} ${px}px ${FONT}`; };
    const ncol = t.head.length, nrow = t.body.length;
    let W = nrow <= 3 ? 2160 : (ncol <= 2 && nrow >= 7 ? 1080 : 1620), H = W === 2160 ? 1080 : W === 1080 ? 1350 : 1080;
    const cells = [t.head.map(c => pieces(c, false, true)), ...t.body.map(r => r.map((c, ci) => pieces(c, ci === 0, false, t.key)))];
    const keyRows = t.body.map(r => !!t.keyrow && (r[0] === t.keyrow || r[1] === t.keyrow));
    const NUMCOL = t.head.map((_, ci) => t.body.length > 0 && t.body.every(r => /^[\d.,~\-−+]+\s*(?:위|점|%|%p|개|곳|명|세)?$/.test(String(r[ci] || "").trim())));  // 숫자만 있는 열
    // 조각 → 낱말 토큰(띄어쓰기에서만 끊음, NBSP는 묶음)
    const tokens = cellP => {  // 조각 사이 띄어쓰기도 지킴: 앞 조각이 공백으로 끝났거나 이 조각이 공백으로 시작하면 띄움('핀란드 130곳'이 '핀란드130곳'으로 붙던 것 · 허브 12/1)
      const out = []; let pend = false;
      cellP.forEach(p => {
        const words = p.text.split(/ +/);
        const first = words.findIndex(w => w);
        words.forEach((wd, k) => {  // 덧말 조각(br)은 첫 낱말만 새 줄, 그 안 띄어쓰기는 그대로('(역대 최대)'가 '(역대최대)'로 붙던 것 · v252 부작용)
          if (!wd) return;
          const br = p.br && k === first;
          out.push({ ...p, text: wd.replace(/\u00A0/g, " "), sp: !!out.length && !br && (k > first || pend || /^ /.test(p.text)), br });
          pend = false;
        });
        pend = / $/.test(p.text);
      });
      return out;
    };
    const chunks = tk => { const out = []; tk.forEach(k => { if (!out.length || k.sp || k.br) out.push({ parts: [k], sp: !!k.sp && out.length > 0, br: !!k.br }); else out[out.length - 1].parts.push(k); }); return out; };
    const TK = cells.map(r => r.map(c => chunks(tokens(c))));
    const measure1 = (tk, fs) => { font(tk.w, fs * tk.s); return x.measureText(tk.text).width; };
    const measure = (ch, fs) => ch.parts.reduce((a, k) => a + measure1(k, fs), 0);
    const space = fs => { font(400, fs); return x.measureText(" ").width; };
    function layout(fs, pv) {
      const padX = fs * 0.7, padY = fs * pv, lh = fs * 1.3;
      // 열 최소폭 = 가장 긴 덩어리, 최대폭 = 한 줄 전체(첫 열·짧은 머리칸은 한 줄 그대로)
      const minW = Array(ncol).fill(0), maxW = Array(ncol).fill(0);
      TK.forEach((r, ri) => r.forEach((tk, ci) => {
        let line = 0, mx = 0, mn = 0;
        tk.forEach(k => { const w = measure(k, fs); mn = Math.max(mn, w); if (k.br) { mx = Math.max(mx, line); line = w; } else line += (line && k.sp ? space(fs) : 0) + w; });
        mx = Math.max(mx, line);
        const nowrap = ci === 0 || (ri === 0 && t.head[ci].length <= 8);
        const kk = tk.some(ch => ch.parts.some(k => k.key)) ? fs * 1.0 : 0;
        minW[ci] = Math.max(minW[ci], (nowrap ? mx : mn) + padX * 2 + kk);
        maxW[ci] = Math.max(maxW[ci], mx + padX * 2 + kk);
      }));
      return { padX, padY, lh, minW, maxW };
    }
    function wrapCell(tk, width, fs) {
      const lines = [[]]; let cur = 0;
      tk.forEach(ch => {  // 덩어리 사이(띄어쓰기)에서만 줄을 바꿈
        const w = measure(ch, fs), sp = lines[lines.length - 1].length && ch.sp ? space(fs) : 0;
        const parts = ch.parts.map((k, i) => ({ ...k, w0: measure1(k, fs), sp0: 0 }));
        if (ch.br || (lines[lines.length - 1].length && cur + sp + w > width + 0.5)) { lines.push(parts); cur = w; }  // 0.5px 여유: 칸 폭을 딱 맞춰 잡은 줄이 소수점 차이로 넘어가지 않게
        else { parts[0].sp0 = sp; lines[lines.length - 1].push(...parts); cur += sp + w; }
      });
      return lines.filter(l => l.length);
    }
    function build(fs, pv, CW) {
      const L = layout(fs, pv);
      const sMin = L.minW.reduce((a, b) => a + b, 0), sMax = L.maxW.reduce((a, b) => a + b, 0);
      if (sMin > CW) return null;
      // 남는 폭은 글자 칸에만 나눔 — 숫자만 있는 칸(순위·점수 등)은 내용+여백 그대로(호규상 12/1 "칸 폭은 내용 길이로", EF 순위 칸이 360px로 넓었던 것)
      const grow = NUMCOL.map((n, ci) => n ? 0 : L.maxW[ci]), gSum = grow.reduce((a, b) => a + b, 0) || 1;
      const cardW = sMax <= CW ? Math.min(CW, sMax * 1.5) : CW;  // 글자가 높이에 막혀 표가 좁으면 한 칸만 지나치게 넓히지 않고 카드를 줄여 가운데(EF 순위표 나라 칸)
      const colW = sMax <= CW ? L.maxW.map((v, ci) => v + (cardW - sMax) * (gSum > 1 ? grow[ci] / gSum : v / sMax)) : L.minW.map((v, ci) => v + (CW - sMin) * (L.maxW[ci] - v) / Math.max(1, sMax - sMin));
      const wrapped = TK.map(r => r.map((tk, ci) => wrapCell(tk, colW[ci] - L.padX * 2 - (tk.some(ch => ch.parts.some(k => k.key)) ? fs : 0), fs)));
      const lineH = l => Math.max(...l.map(k => fs * k.s)) * 1.3;
      const rowH = wrapped.map((r, ri) => Math.max(...r.map(ls => ls.reduce((a, l) => a + lineH(l), 0))) + L.padY * 2 * (ri === 0 ? (pv + 0.05) / pv : 1));
      return { ...L, cardW, colW, wrapped, rowH, lineH, tableH: rowH.reduce((a, b) => a + b, 0) };
    }
    const SRC_PX = 22, srcFont = () => font(400, SRC_PX);  // 자료 줄은 표 크기와 상관없이 같은 크기(기준 품질 그림 · 허브 12/1), 길면 줄바꿈
    const srcLines = cw => { if (!t.source) return []; srcFont(); const out = []; let line = ""; for (const w of t.source.split(/\s+/)) { const c = line ? line + " " + w : w; if (x.measureText(c).width <= cw || !line) line = c; else { out.push(line); line = w; } } if (line) out.push(line); return out; };
    const srcHeight = cw => { const n = srcLines(cw).length; return n ? n * SRC_PX * 1.4 + 14 : 0; };
    function fit(Wc, Hc, lo, hi) {
      const band = Hc * 0.11, padX = 72, CW = Wc - padX * 2;
      const avail = fs => Hc - band - 2 * 56 - 24 - (t.unit ? fs * 0.62 + 10 : 0) - srcHeight(CW);
      let best = null;
      for (let fs = lo; fs <= hi; fs++) { const b = build(fs, 0.55, CW); if (!b || b.tableH > avail(fs)) break; best = { fs, b }; }
      if (!best) return null;
      let pv = 0.55;  // 글자가 폭에 막혀 더 못 커지면 행 높이를 늘려 위아래 빈칸을 채움
      while (pv < 1.6) { const b = build(best.fs, pv + 0.05, CW); if (!b || b.tableH > avail(best.fs)) break; pv += 0.05; best.b = b; }
      return { ...best, band, padX, CW, avail: avail(best.fs) };
    }
    let F = fit(W, H, 18, 64);
    if (!F) { W = 1080; H = 1350; F = fit(W, H, 15, 48) || (() => { for (let fs = 15; fs >= 12; fs--) { const b = build(fs, 0.55, W - 144); if (b) return { fs, b, band: H * 0.11, padX: 72, CW: W - 144, avail: 0 }; } return null; })(); }
    if (!F) throw new Error("표가 너무 넓어 그릴 수 없어요");
    if (F && W !== 1080 && F.b.cardW < F.CW * 0.75) {  // 좁고 긴 표(카드가 폭의 3/4도 안 참)는 세로 4:5로 다시 맞춰 보고 글자가 더 커지면 그쪽(빈칸 없이 채움)
      const P = fit(1080, 1350, 15, 64);
      if (P && P.fs > F.fs) { F = P; W = 1080; H = 1350; }
    }
    const { fs, b, band } = F, CW = b.cardW, padX = (W - CW) / 2;
    cv.width = W; cv.height = H;
    x.fillStyle = C.white; x.fillRect(0, 0, W, H);
    x.fillStyle = C.band; x.fillRect(0, 0, W, band);
    x.fillStyle = C.ink; x.textBaseline = "middle"; x.textAlign = "center";
    let bf = H * 0.048; font(700, bf); while (x.measureText(t.caption).width > W - 120 && bf > 14) { bf--; font(700, bf); }
    x.fillText(t.caption, W / 2, band / 2);
    x.textAlign = "left";
    const unitH = t.unit ? fs * 0.62 + 10 : 0, srcH = srcHeight(Math.max(CW, F.CW * 0.6));
    let y = band + (H - band - (unitH + b.tableH + srcH)) / 2;
    if (t.unit) { font(400, fs * 0.62); x.fillStyle = C.na; x.textAlign = "right"; x.fillText(t.unit, padX + CW, y + fs * 0.31); x.textAlign = "left"; y += unitH; }
    // 카드
    const R = 18, cy = y, ch = b.tableH;
    x.save(); x.shadowColor = "rgba(31,78,121,.08)"; x.shadowBlur = 14; x.shadowOffsetY = 4; x.fillStyle = C.white; x.beginPath(); x.roundRect(padX, cy, CW, ch, R); x.fill(); x.restore();
    x.save(); x.beginPath(); x.roundRect(padX, cy, CW, ch, R); x.clip();
    let ry = cy;
    b.wrapped.forEach((r, ri) => {
      const rh = b.rowH[ri];
      let cx = padX;
      r.forEach((lines, ci) => {
        const cw = b.colW[ci];
        const bg = ri === 0 ? C.head : keyRows[ri - 1] ? C.keyRow : ci === 0 ? C.first : C.white;
        x.fillStyle = bg; x.fillRect(cx, ry, cw, rh);
        if (ri === 0 && ci < ncol - 1) { x.fillStyle = C.white; x.fillRect(cx + cw - 1, ry, 2, rh); }
        const textH = lines.reduce((a, l) => a + b.lineH(l), 0);
        let ly = ry + (rh - textH) / 2;
        lines.forEach(l => {
          const lw = l.reduce((a, k) => a + k.sp0 + k.w0, 0), lhh = b.lineH(l);
          let lx = ci === 0 && ri > 0 && !NUMCOL[0] ? cx + b.padX : cx + (cw - lw) / 2;  // 숫자만 있는 첫 열은 가운데
          if (l.some(k => k.key)) {  // 주인공 값 겨자 받침(둥근)
            x.fillStyle = C.band; x.beginPath(); x.roundRect(lx - fs * 0.5, ly + lhh * 0.05, lw + fs, lhh * 0.9, 12); x.fill();
          }
          l.forEach(k => {
            lx += k.sp0; font(keyRows[ri - 1] && ri > 0 ? Math.max(k.w, 700) : k.w, fs * k.s);
            x.fillStyle = k.c; x.textBaseline = "alphabetic";
            x.fillText(k.text, lx, ly + lhh * 0.5 + fs * k.s * 0.36);
            lx += k.w0;
          });
          ly += lhh;
        });
        cx += cw;
      });
      if (ri > 0 && ri < b.wrapped.length - 1) { x.fillStyle = C.line; x.fillRect(padX, ry + rh - 1, CW, 1); }
      ry += rh;
    });
    x.restore();
    x.strokeStyle = C.cardLine; x.lineWidth = 2; x.beginPath(); x.roundRect(padX, cy, CW, ch, R); x.stroke();
    y = cy + ch;
    if (t.source) { const ls = srcLines(Math.max(CW, F.CW * 0.6)); srcFont(); x.fillStyle = C.na; x.textBaseline = "top"; ls.forEach((ln, i) => x.fillText(ln, padX, y + 14 + i * SRC_PX * 1.4)); cv.kpSrcPx = SRC_PX; }
    cv.dataset.dropped = JSON.stringify(t.dropped);
    const joinLine = l => { const out = []; l.forEach(k => { if (!out.length || k.sp0 > 0) out.push(k.text); else out[out.length - 1] += k.text; }); return out; };
    cv.kpLines = b.wrapped.map(r => r.map(ls => ls.map(joinLine)));  // 시험: 줄마다 덩어리 목록
    cv.kpWords = TK.map(r => r.map(tk => tk.map(ch => ch.parts.map(k => k.text).join(""))));
    cv.kpSize = [W, H, fs];
    cv.kpKeyRows = keyRows.filter(Boolean).length;  // 시험: 주인공 행 겨자 받침 줄 수
    cv.kpNumW = NUMCOL.map((n, ci) => n ? [ci, b.colW[ci], b.maxW[ci]] : null).filter(Boolean);  // 시험: 숫자 열 폭 ≤ 내용+여백
    cv.dataset.fs = String(fs);
    return cv;
  }

  // 낱말 중간 줄바꿈 점검(시험용): 그려진 줄의 끝·처음이 한 낱말을 가르지 않았는지 — 원문 띄어쓰기 낱말과 줄 조각을 대조
  function lines(tin) {
    const cv = draw(tin); return { canvas: cv, dropped: JSON.parse(cv.dataset.dropped || "[]") };
  }
  async function loadFonts() {
    try { await Promise.all(["400", "600", "700"].map(w => document.fonts.load(`${w} 30px ${FONT}`, "가A1"))); } catch (e) {}
  }
  async function png(t) { await loadFonts(); const cv = draw(t); return new Promise(ok => cv.toBlob(ok, "image/png")); }
  root.KPTable = { prepare, draw, png, loadFonts, lines, GLUE, glue };
})(typeof window !== "undefined" ? window : globalThis);
