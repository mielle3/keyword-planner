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
vm.runInContext([esc, consts, ...["bodyPart", "refsPart", "tagsPart", "dduPart", "sitePart", "isTravelPost", "smartHtml"].map(pick)].join("\n"), ctx);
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
{ // 홈페이지 관련 쪽 링크 1개(호규상 12/28): 참고 자료 뒤·태그 앞에 링크 하나, 여행 낱말이 든 제목이어도 떠나셈 안내 4개는 안 붙음
  const md = "[본문 시작]\n# 종묘 명소 이야기\n\n본문입니다.\n\n■ 참고한 공식 자료\n- 국가유산청 https://a.kr\n\n■ 함께 볼 곳\n떠나셈(ddunasem.com)에서 이 글과 이어지는 내용을 볼 수 있습니다.\n- 서울 종로구의 역사와 유래: https://ddunasem.com/pick/h/11110\n\n■ 네이버 블로그 태그\n#종묘";
  const h = ctx.smartHtml(md), n = (h.match(/<a href=/g) || []).length;
  const ok = n === 1 && h.includes('href="https://ddunasem.com/pick/h/11110"') && !h.includes("떠나셈 안내") && !ctx.bodyPart(md).includes("함께 볼 곳") && h.indexOf("a.kr") < h.indexOf("함께 볼 곳") && h.indexOf("함께 볼 곳") < h.indexOf("#종묘");
  if (!ok) fail++;
  console.log(`${ok ? "✓" : "✗"} 글 끝 홈페이지 링크 ${n}개(1개여야 함)`);
}
process.exit(fail ? 1 : 0);
