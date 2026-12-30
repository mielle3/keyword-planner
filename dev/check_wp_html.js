// 워드프레스 본문 복사(wpHtml) 시험: 견본 글 → h2·h3·표(자료 설명)·목록·굵게·이미지 자리·출처 링크, 네이버 서식 없음 (호규상 12/7 "편집을 안해도 되도록")
// 실행: node dev/check_wp_html.js
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
const src = fs.readFileSync(path.join(ROOT, "static/app.js"), "utf8");
const a = src.indexOf("function wpField("), b = src.indexOf("async function copyWp(");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const d0 = src.indexOf("const DDU_TEXT = "), d1 = src.indexOf("\n", src.indexOf("function dduPart("));
const F = new Function("esc", src.slice(d0, d1) + "\n" + src.slice(a, b) + "; return { wpHtml, wpInfo, wpBody };")(esc);
const md = fs.readFileSync(path.join(ROOT, "dev/fixed_wp/wp_sample.md"), "utf8");
const h = F.wpHtml(md), info = F.wpInfo(md);
let bad = 0;
const ok = (c, m) => { console.log((c ? "✓ " : "✗ ") + m); if (!c) bad++; };
const cnt = re => (h.match(re) || []).length;
ok(cnt(/<h3 class="wp-block-heading has-text-color" style="color:#111111;margin-top:72px;[^"]*font-size:24px/g) === 6 + 1 + 1 && cnt(/<h4 class="wp-block-heading has-text-color" style="color:#111111;margin-top:40px;[^"]*font-size:19px/g) === 2 && !/<h2/.test(h), `소제목 검정 H3 ${cnt(/<h3 /g)}개(본문 6 + 참고 자료 1 + 떠나셈 안내 1 · 12/12 견본에 역사 H2 더함)·H4 ${cnt(/<h4 /g)}개·H2 없음(호규상 12/8 "2안 고고")`);
ok(cnt(/<figure class="wp-block-table"><table>/g) === 3 && cnt(/<figcaption class="wp-element-caption"><mark style="background-color:rgba\(0,0,0,0\);color:#767676" class="has-inline-color">자료/g) === 3, "표 3개: 블록 기본 꼴(칸에 style 없음)·자료 줄 회색 표 설명");
ok(/has-text-align-right/.test(h), "오른쪽 정렬 표(숫자 칸) 정렬 유지");
ok(cnt(/<ul class="wp-block-list has-text-color" style="color:#313131;margin-top:0;margin-bottom:30px;font-size:17px;line-height:1.85">/g) >= 3 && /<li>벡터와 스칼라 차이는 방향입니다/.test(h), "목록·정리 3줄이 목록 블록으로(본문과 같은 17px·1.85)");
ok(/^<!-- wp:group [^\n]*"background":"#16233B"[\s\S]*?>요약<\/p>[\s\S]*?font-size:21px;line-height:1.6">벡터와 스칼라 차이를 크기와 방향이라는[\s\S]*?<!-- \/wp:group -->\n\n<!-- wp:paragraph [^\n]*\n<p class="has-text-color" style="color:#313131;margin-top:0;margin-bottom:30px;font-size:17px;line-height:1.85">물리 문제에서[^<]*<strong>벡터는/.test(h) && !/<mark[^>]*#DCEFF2/.test(h), "맨 위 남색 띠(한눈에 보기 + 요약문) → 도입(왜 필요한지 → 핵심 답 굵게)(형광펜 없음)·17px·1.85·문단 아래 30px");
ok(cnt(/<!-- wp:table \{"hasFixedLayout":false/g) === 3 && !/has-fixed-layout/.test(h), "표 칸 너비는 내용에 맞춤(고정 너비 아님)");
ok(cnt(/<!-- wp:(paragraph|list) [^>]*"margin":\{"top":"0","bottom":"(30px|8px|12px|0)"\}/g) === cnt(/<!-- wp:(paragraph|list) /g) && cnt(/<!-- wp:(paragraph|list) /g) >= 15, "모든 문단·목록 간격을 블록에 직접(테마에 맡기지 않음)");
const im = h.indexOf("<!-- wp:image"), hh = h.indexOf(">벡터 크기 구하는 법</h3>");
ok(cnt(/<!-- wp:image/g) === 2 && im > -1 && h.indexOf("<!-- wp:image", h.indexOf(">벡터 크기 구하는 법</h3>")) > hh && (() => { const i3 = h.indexOf("<!-- wp:image", hh); return h.slice(hh, i3).split("<p ").length === 2; })() && /<img alt="가로 3, 세로 4인/.test(h), "본문 이미지 빈 블록 2개(alt 포함 · 호규상 12/17 대표 1 + 본문 1~2), 마지막은 '벡터 크기 구하는 법' 소제목 아래 첫 문단 다음");
ok(!/cover\.webp/.test(h), "대표 이미지는 본문에 넣지 않음(글 정보 칸으로)");
ok(/<a href="https:\/\/www\.moe\.go\.kr\/"[^>]*>교육부 「2015 개정 교육과정 과학과 교육과정」/.test(h), "출처는 기관·자료 이름에 링크");
ok(!/함께 보면 좋은 글/.test(h), "주소 없는 관련 글은 본문에 넣지 않음");
ok(!/se-|nanummaruburi|■|\[본문 시작\]|\*\*|^#/m.test(h), "네이버 서식·기획 칸·마크다운 기호 없음");
const op = cnt(/<!-- wp:[a-z-]+/g), cl = cnt(/<!-- \/wp:[a-z-]+ -->/g);
ok(op === cl, `블록 여닫음 짝 맞음 (${op}·${cl})`);
ok(info.title.startsWith("벡터와 스칼라 차이") && info.slug === "vector-and-scalar" && info.tags.length === 4 && info.cat === "물리" && info.catUnsure, "글 정보: 제목·슬러그·태그 4개·카테고리(확인 필요 표시)");
{ const mdc = md.replace(/ – (?=https?:|\(주소)/g, ": "); ok(mdc !== md && F.wpHtml(mdc) === F.wpHtml(md), "자료·관련 글 줄을 쌍점으로 적어도(12/31 줄표 금지) 결과가 같음"); }
const md2 = md.replace("등속 직선 운동 공식 정리 – (주소 확인 필요)", "등속 직선 운동 공식 정리 – https://booknstudy.com/uniform-motion/");
ok(/>함께 보면 좋은 글<\/h3>/.test(F.wpHtml(md2)) && /href="https:\/\/booknstudy\.com\/uniform-motion\/"/.test(F.wpHtml(md2)), "주소 있는 관련 글은 '함께 보면 좋은 글'로 링크");
ok(!/#16233B/.test(F.wpHtml(md.replace(/■ 요약문:[^\n]*\n/, ""))), "요약문이 없으면 남색 띠 없음");
{ // 떠나셈 안내: 워드프레스는 모든 글 말미(호규상 12/22 "워드프레스 글에도 항상 말미에 떠나셈 간접홍보를 할 것")
  const dd = md.replace(/(■\s*참고한 공식 자료[^\n]*\n(?:[^\n■]+\n)*)/, "$1\n■ 떠나셈 안내\n떠나셈(ddunasem.com)은 여행 홈페이지입니다.\n- 떠나셈 홈: https://ddunasem.com\n- 명소 이야기: https://ddunasem.com/pick/\n\n");
  const hd = F.wpHtml(dd), i = hd.lastIndexOf(">떠나셈 안내</h3>");
  ok(i > hd.lastIndexOf(">참고 자료</h3>") && hd.indexOf(">참고 자료</h3>") > 0 && /href="https:\/\/ddunasem\.com\/pick\/"[^>]*>명소 이야기</.test(hd.slice(i)) && /떠나셈\(ddunasem\.com\)은 여행 홈페이지입니다/.test(hd.slice(i)) && !/■/.test(hd),
     "떠나셈 안내가 참고 자료 뒤 말미에 소개 문단 + 링크로 들어감");
  const h0 = F.wpHtml(md), dd0 = require("child_process").execFileSync("python3", ["-c", "import sys;sys.path.insert(0,'.');import writer;print(writer.DDU_BLOCK)"], { cwd: ROOT, encoding: "utf8" }).trim();
  ok(/>떠나셈 안내<\/h3>/.test(h0) && /href="https:\/\/ddunasem\.com\/#outing=food"/.test(h0) && src.includes("const DDU_TEXT = " + JSON.stringify(dd0) + ";"), "안내 칸이 없는 예전 초안에도 같은 떠나셈 안내(writer.DDU_BLOCK과 같은 글)가 말미에 붙음");
}
if (process.argv[2]) fs.writeFileSync(process.argv[2], h);
console.log(bad ? `✗ 워드프레스 본문 복사 시험 ${bad}곳 실패` : "✓ 워드프레스 본문 복사 시험 모두 통과");
process.exit(bad ? 1 : 0);
