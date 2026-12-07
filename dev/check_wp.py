"""워드프레스(booknstudy.com) 글 종류 시험(호규상 2026-12-07 「WORDPRESS 글 작성 포맷」).
- 견본(dev/fixed_wp/wp_sample.md)이 wp 검사 전부 통과, 네이버식 나쁜 예는 걸림
- wp 요청문·지침에 네이버 그림 틀·Gemini 이미지 프롬프트·📸가 없음, wp 초안은 네이버 그림 검사 대상 아님
- 글 종류 목록(app.py·화면)과 업데이트 파일 목록에 wp가 있음
실행: python3 dev/check_wp.py"""
import os, sys, tempfile
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402

FAIL = []
def ok(c, m):
    print(("✓ " if c else "✗ ") + m)
    if not c: FAIL.append(m)
rd = lambda f: open(os.path.join(ROOT, f), encoding="utf-8").read()

t = rd("dev/fixed_wp/wp_sample.md")
r = writer.check_draft(t, "wp", img=True)
bad = [x for x in r["items"] if not x["ok"]]
ok(bad == [], f"견본 wp 검사 전부 통과 (실패 {[x["name"] for x in bad]})")
nv = t.replace("■ 슬러그", "■ 주소").replace("## 정리", "## 마무리") + "\n[📸 이미지 #1 삽입 위치: a · b (1:1)]\n■ Gemini 이미지 프롬프트\n"
r2 = writer.check_draft(nv, "wp", img=True)
ok(sum(1 for x in r2["items"] if not x["ok"]) >= 3, "네이버식·틀 어긋난 글은 3곳 이상 걸림")
sp = writer.system_prompt(writer.Store(tempfile.mkdtemp()).guide("wp"), "", True, "wp")
ok(not any(x in sp for x in ("#E2A72A", "그림 틀 (고정", "구분색")), "wp 요청문에 네이버 그림 틀 없음")
ok("#F7F6F2" in rd("writer_guide_wp.md") and "1200×675" in rd("writer_guide_wp.md"), "wp 지침에 대표 이미지 규격(#F7F6F2·1200×675)")
ok(writer.draft_img_issues({"style": "wp"}, t) is None, "wp 초안은 네이버 그림 검사 대상 아님")
g = rd("writer_guide_wp.md")
ok("## 7. 쓰는 방법" in g and "## 8. 편집" in g and "첫 문장이 답" in g, "wp 지침에 쓰는 방법(검색 의도·첫 문장 답·키워드 배치)·편집 절")
names = [x["name"] for x in r["items"]]
ok(any("메인 키워드: 도입" in n for n in names) and any("보조 키워드가 소제목" in n for n in names) and any("억지 반복" in n for n in names), "검사에 키워드 배치 3항목")
# 사이트 글 목록: 공개 REST를 흉내 내어 요청문에 실제 카테고리·글 주소가 붙는지, 못 읽으면 빈 글
import io, json as _j, urllib.request as _u
_real = _u.urlopen
def _fake(req, timeout=0):
    u = req.full_url
    data = [{"id": 3, "name": "물리", "count": 4}, {"id": 4, "name": "빈 칸", "count": 0}] if "/categories?" in u else \
           [{"title": {"rendered": "힘의 합성과 분해 &amp; 예시"}, "link": "https://booknstudy.com/force/", "categories": [3]}]
    return io.BytesIO(_j.dumps(data).encode())
class _Ctx(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
_u.urlopen = lambda req, timeout=0: _Ctx(_fake(req).getvalue())
ctx = writer.wp_site_context(force=True)
ok("물리" in ctx and "빈 칸" not in ctx and "힘의 합성과 분해 & 예시 – https://booknstudy.com/force/ · 물리" in ctx, "사이트 카테고리·글 목록(제목 – 주소 · 카테고리)을 요청문용으로")
def _boom(*a, **k): raise OSError("blocked")
_u.urlopen = _boom
ok(writer.wp_site_context(force=True) == "", "사이트를 못 읽으면 빈 글(지침 4절대로 '확인 필요')")
_u.urlopen = _real
f = writer.local_fix(t)
ok(f.count("Wide 4:3 image, ") == 2 and f.count(writer.WHITE) == 2 and writer.local_fix(f) == f, "지시문 첫머리 'Wide 4:3 image,'·끝 흰 띠 문장을 프로그램이 붙임(두 번 해도 같음)")
ok(writer.check_draft(f, "wp", img=True)["ok"], "붙인 뒤에도 wp 검사 전부 통과")
nop = t[:t.find("■ Gemini 이미지")]
ok(any(not x["ok"] and "Gemini 이미지 프롬프트" in x["name"] for x in writer.check_draft(nop, "wp", img=True)["items"]), "Gemini 지시문이 없으면 걸림(호규상 12/7 \"AI로 만들거야\")")
ok("Gemini AI" in sp and "#F7F6F2" in sp, "요청문: 이미지는 Gemini가 만듦·대표 배경색")
app_src = rd("app.py")
ok(app_src.count("writer_guide_wp.md") >= 2, "app.py 업데이트·복구 파일 목록에 wp 지침")
ok('data-ws="wp"' in rd("static/index.html") and 'wp: "워드프레스"' in rd("static/app.js"), "화면 글 종류에 워드프레스")
print("✗ 워드프레스 시험 %d곳 실패" % len(FAIL) if FAIL else "✓ 워드프레스 시험 모두 통과")
sys.exit(1 if FAIL else 0)
