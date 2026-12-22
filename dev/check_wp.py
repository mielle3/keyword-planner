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
r = writer.check_draft(t, "wp", img=False)  # 글 검사(그림 지시문은 아래에서 네이버 그림 규칙으로 따로)
bad = [x for x in r["items"] if not x["ok"]]
for _kw in ("세종대왕 생애", "데미안 줄거리", "금리 인하 영향", "강릉 겨울 여행"):  # 워드프레스는 주제와 상관없이 떠나셈 안내 1개(호규상 12/22)
    _t = writer.add_ddu(t, {"style": "wp", "keyword": _kw})
    ok(_t.count(writer.DDU_HEAD) == 1 and writer.add_ddu(_t, {"style": "wp"}).count(writer.DDU_HEAD) == 1 and _t.index(writer.DDU_HEAD) > _t.index("■ 참고한 공식 자료"), f"워드프레스 '{_kw}' 글 말미(참고 자료 뒤)에 떠나셈 안내 1개")
ok(writer.DDU_HEAD not in writer.add_ddu(t.replace("■ 메인 키워드:", "■ 메인 키워드: 금리 "), {"style": "info", "keyword": "금리 인하 영향"}), "네이버 정보 글(비여행)에는 그대로 붙지 않음")
ok(bad == [], f"견본 wp 검사 전부 통과 (실패 {[x["name"] for x in bad]})")
nv = t.replace("■ 슬러그", "■ 주소").replace("## 정리", "## 마무리") + "\n[📸 이미지 #1 삽입 위치: a · b (1:1)]\n■ Gemini 이미지 프롬프트\n"
r2 = writer.check_draft(nv, "wp", img=False)
# 그림 장수(호규상 12/17 그림 한도 아끼기): 대표 1 + 본문 1~2(합계 2~3) 안내 · 예전(12/7 본문 3~5) 초안도 검사 통과 · 대표만 있으면 걸림
_iname = lambda tx: [x for x in writer.check_draft(tx, "wp", img=False)["items"] if x["name"].startswith("이미지 목록")][0]
ok("본문 1~2장" in _iname(t)["name"] and _iname(t)["ok"], "이미지 목록 검사 이름 = 대표 1장 + 본문 1~2장, 견본(본문 2장) 통과")
_old = t.replace("3. 본문 | 파일명: vector-components.webp", "3. 본문 | 파일명: distance-displacement.webp | alt: 경로 그림 | 위치: 벡터 스칼라 예시: 헷갈리는 짝 아래\n4. 본문 | 파일명: vector-components.webp")
ok(_iname(_old)["ok"], "예전 초안(본문 3장)도 이미지 목록 검사 통과(지우거나 줄이지 않음)")
_one = "\n".join(l for l in t.split("\n") if not l.startswith(("2. 본문", "3. 본문")))
ok(not _iname(_one)["ok"], "본문 그림 0장은 걸림")
_tr = t.replace("■ 메인 키워드: 벡터와 스칼라 차이", "■ 메인 키워드: 강릉 겨울 가볼만한 곳").replace("1. 벡터와 스칼라 차이, 크기와 방향으로 구분하는 기준", "1. 강릉 겨울 가볼만한 곳 6곳")
ok(writer.wp_img_n(_tr) == (5, 6) and writer.wp_img_n(t) == (2, 3) and writer.wp_img_n(t, "travel") == (5, 6), "워드프레스 그림 장수: 여행·맛집 5~6장, 그 밖 2~3장, 고른 포맷이 먼저(호규상 12/17)")
ok("본문 4~5장" in _iname(_tr)["name"] and _iname(_tr)["ok"], "여행 글 검사 이름 = 본문 4~5장, 예전처럼 본문 2장이어도 빨간불 아님")
_rw = writer.image_rules("wp")
ok("본문 4~5장(합계 5~6장)" in _rw and "본문 1~2장(합계 2~3장)" in _rw and "합계 2~3장" not in writer.image_rules(), "그림 규칙: 워드프레스만 여행·맛집 5~6·그 밖 2~3 줄, 네이버(3~6장)는 그대로")
ok("본문 1~2장" in rd("writer_guide_wp.md") and "본문 4~5장(합계 5~6장)" in rd("writer_guide_wp.md") and "본문 3~5장(H2마다" not in rd("writer_guide_wp.md").replace("12/7의 본문 3~5장", ""), "wp 지침: 그림 장수 2~3장")

ok(sum(1 for x in r2["items"] if not x["ok"]) >= 3, "네이버식·틀 어긋난 글은 3곳 이상 걸림")
sp = writer.system_prompt(writer.Store(tempfile.mkdtemp()).guide("wp"), "", True, "wp")
ok(all(x in sp for x in ("#E2A72A", "그림 틀 (고정", "그림 내용 (고정")), "wp 요청문에 네이버와 같은 그림 규칙(그림 틀·그림 내용·배색) — 호규상 12/7 \"이미지 조건은 똑같잖아\"")
ok("#F7F6F2" not in rd("writer_guide_wp.md") and "네이버 글과 같은 그림 규칙" in rd("writer_guide_wp.md"), "wp 지침: 따로 정한 그림 디자인 없음, 네이버와 같은 그림 규칙")
ok(writer.draft_img_issues({"style": "wp"}, t) is not None and writer.image_prompt_issues(t, "wp") is not None, "wp 초안 그림 지시문도 네이버와 같은 그림 검사")
g = rd("writer_guide_wp.md")
ok("## 7. 쓰는 방법" in g and "## 8. 편집" in g and "답은 요약문과 도입 안에" in g, "wp 지침에 쓰는 방법(검색 의도·왜 필요한지 다음에 답·키워드 배치)·편집 절")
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
sn = writer.snap_frames(t, {"style": "wp", "keyword": "벡터와 스칼라 차이"})
bl = writer.prompt_blocks(sn)
ok(len(bl) == 3 and all(writer.WHITE in b for b in bl), "저장 때 네이버와 같은 틀 맞춤: 지시문마다 흰 띠 문장(Gemini 워터마크 자리)")
# 통일·차별 기준(호규상 12/7 "블로그의 양식을 그대로 갖다 쓰되, 상단 띠의 차콜 색상을 변경" → 청록 띠 + 흰 글자, "양식의 일관성이 없음")
_tf = lambda b: b[b.index("Style:"):b.index("Keep the text minimal")] if "Style:" in b and "Keep the text minimal" in b else ""
body_fr = {_tf(b) for b in bl[1:]}
ok(len(body_fr) == 1 and "" not in body_fr, "한 글의 본문 그림이 모두 같은 틀 문장(글꼴·배색·띠)")
ok(all("full-width mustard band in bright mustard #F4C430" in b and "dark charcoal #1F1A0E label" in b and "teal #1F7A8C band" not in b for b in bl[1:]), "워드프레스 본문 그림: 맨 위 띠는 밝은 겨자 #F4C430·어두운 차콜 #1F1A0E 글자(청록 없음 · 호규상 12/17)")
_nv_src = sn
for a, b in writer.WP_BAND_SWAP:
    _nv_src = _nv_src.replace(b, a)
_nrec = {"style": "info", "keyword": "벡터와 스칼라 차이", "img_format": "info"}
ok(writer.snap_frames(_nv_src, _nrec) == _nv_src and _nv_src != sn, "네이버 틀과 다른 곳은 띠 색 문장뿐(띠 색을 되돌리면 네이버 틀 그대로)")
ok(writer.snap_frames(sn, {"style": "wp", "keyword": "벡터와 스칼라 차이"}) == sn, "두 번 맞춰도 같음")
ok(all(a not in writer.image_rules("wp") for a, _ in writer.WP_BAND_SWAP) and all(b in writer.image_rules("wp") for _, b in writer.WP_BAND_SWAP), "워드프레스 요청문의 그림 규칙: 띠 색만 밝은 겨자 #F4C430으로")

nop = t[:t.find("■ Gemini 이미지")]
ok(any(not x["ok"] and "Gemini 이미지 프롬프트" in x["name"] for x in writer.check_draft(nop, "wp", img=False)["items"]), "Gemini 지시문이 없으면 걸림(호규상 12/7 \"AI로 만들거야\")")
ok("AI(Gemini·GPT)" in sp and "#F7F6F2" not in sp, "요청문: 이미지는 AI가 만듦, 워드프레스 전용 색 없음")
app_src = rd("app.py")
ok(app_src.count("writer_guide_wp.md") >= 2, "app.py 업데이트·복구 파일 목록에 wp 지침")
ok('data-ws="wp"' in rd("static/index.html") and 'wp: "워드프레스"' in rd("static/app.js"), "화면 글 종류에 워드프레스")

# 원고 가져오기(호규상 12/13): 워드프레스 글은 기본값('소제목마다 자동')이어도 그림 지시문을 지우지 않고 워드프레스 종류로 들어옴
import tempfile
_t = rd("dev/fixed_wp/wp_sample.md")
_md, _info = writer.import_pipeline(_t)
_n = len([b for b in writer.prompt_blocks(_md) if not b.startswith("(지시문 없음")])
ok(_info["prompts"] == 3 and _n == 3 and "삽입 위치" not in writer.body_part(_md), f"가져오기 기본값: 워드프레스 지시문 3개 그대로·본문 그림 자리 안 만듦 (지금 {_n}개)")
ok(writer.style_from_text(_md) == "wp" and writer.import_preview(_t)["auto"]["style"] == "wp", "가져온 워드프레스 글은 워드프레스 종류로 판정")
_st = writer.Store(tempfile.mkdtemp())
_r = writer.save_draft(_st, {}, {"keyword": "벡터와 스칼라 차이", "style": writer.style_from_text(_md)}, [], writer.local_fix(_md), "manual", "원고 가져오기", None)
writer.conform_img_format(_st, _r["id"])
_saved = (_st.get(_r["id"]) or _r).get("text", "")
ok(len([b for b in writer.prompt_blocks(_saved) if not b.startswith("(지시문 없음")]) == 3, "가져와 저장한 뒤에도 지시문 3개")
ok(writer.reformat_name({"style": "wp", "text": "공주 겨울 여행 가볼만한곳"}) == "워드프레스", "여행 주제 워드프레스 글도 네이버 여행 포맷으로 다시 짜지 않음")

print("✗ 워드프레스 시험 %d곳 실패" % len(FAIL) if FAIL else "✓ 워드프레스 시험 모두 통과")
sys.exit(1 if FAIL else 0)
