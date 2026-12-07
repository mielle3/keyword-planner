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
app_src = rd("app.py")
ok(app_src.count("writer_guide_wp.md") >= 2, "app.py 업데이트·복구 파일 목록에 wp 지침")
ok('data-ws="wp"' in rd("static/index.html") and 'wp: "워드프레스"' in rd("static/app.js"), "화면 글 종류에 워드프레스")
print("✗ 워드프레스 시험 %d곳 실패" % len(FAIL) if FAIL else "✓ 워드프레스 시험 모두 통과")
sys.exit(1 if FAIL else 0)
