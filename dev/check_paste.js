// 스마트에디터 서식 복사 시험(호규상 12/3 "정보형 소제목 02·05가 항상 다른 소제목보다 작다"):
// 발행 글 실측에서 <blockquote>가 든 글 상자는 네이버가 붙여 넣을 때 서식을 통째로 잃었음(소제목 19 → 기본 크기).
// 고정 견본 정보형 글마다 smartHtml 결과에 <blockquote>가 0개이고, 번호 소제목이 모두 se-fs-fs19인지 본다.
// 실행: node dev/check_paste.js
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, "..");
const src = fs.readFileSync(path.join(ROOT, "static", "app.js"), "utf8");
const pick = name => { const i = src.indexOf(`function ${name}(`); let d = 0, j = src.indexOf("{", i); for (; j < src.length; j++) { if (src[j] === "{") d++; else if (src[j] === "}" && !--d) break; } return src.slice(i, j + 1); };
const ctx = { STATE: null, DRAFT: null, document: undefined };
vm.createContext(ctx);
const esc = "function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');}";
const consts = src.match(/const DDU_RE = [^\n]+\nconst DDU_ABROAD_RE = [^\n]+/)[0];
vm.runInContext([esc, consts, ...["bodyPart", "refsPart", "tagsPart", "dduPart", "isTravelPost", "smartHtml"].map(pick)].join("\n"), ctx);
let fail = 0;
for (const f of fs.readdirSync(path.join(ROOT, "dev", "fixed")).filter(f => /\.md$/.test(f))) {
  const md = fs.readFileSync(path.join(ROOT, "dev", "fixed", f), "utf8");
  const h = ctx.smartHtml(md);
  const bq = (h.match(/<blockquote/g) || []).length;
  const heads = [...h.matchAll(/<p [^>]*><span class="se-fs-fs(\d+)[^"]*"[^>]*><span[^>]*>(\d\d)<\/span>/g)];
  const small = heads.filter(m => m[1] !== "19").map(m => m[2]);
  const ok = !bq && heads.length && !small.length;
  if (!ok) fail++;
  console.log(`${ok ? "✓" : "✗"} ${f}: 인용 상자 ${bq}개 · 번호 소제목 ${heads.length}개 중 19 아닌 것 ${small.length ? small.join(",") : "0"}`);
}
process.exit(fail ? 1 : 0);
