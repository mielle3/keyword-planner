#!/usr/bin/env python3
"""고정 규칙 시험(허브 12/2 · 호규상 "이미 정해진 것은 변하지 말아야지 왜 변해?", "그 이후에 업데이트는 그 이후의 업데이트고") — 판을 올릴 때마다 stop_gate가 돌린다.
기준 견본(dev/fixed/, AI가 쓴 그대로 + dev 견본): 고성 여행·마운자로 정보(가져오기)·소상공인 정보·U17 정보·12/2 연금저축 서술형·문화 + 영화 표.
 ① 정보·서술형·문화 Gemini용: 맨 첫 문장 = 비율 한 칸 길게 + 'Layout rule: the bottom N% … pure white', 끝 흰 띠 문장 1개
 ② 여행: T2 문장 그대로(흰 띠 없음·매트 바깥 그림자 없음)
 ③ 띠 자리표시 0  ④ 장면 문장 원본과 같음(흰 띠·비율·AI 워터마크 문장만 다름)  ⑤ 표 그림 낱말 끊김 0(dev/check_table_png.js)
 ⑥ 옛 꼴로 저장돼 있던 초안(흰 띠 끝만·없음)도 열면 ①로 맞춰져 저장됨
"""
import os, re, sys, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import writer  # noqa: E402

FAIL = []
def ok(c, msg):
    if not c:
        FAIL.append(msg)

CASES = [("gosung_ai.md", "강원 고성 겨울 여행", "essay", "travel"), ("soho_ai.md", "소상공인 AI 도우미", "info", "A"),
         ("u17_ai.md", "u17 월드컵", "info", "A"), ("pension_ai_1202.md", "연금저축 IRP 세액공제", "essay", "A"),
         ("culture_ai.md", "국립현대미술관 겨울 전시", "essay", "G"), ("retire_ai_1202.md", "정년연장 65세 시행시기", "info", "A")]
HEAD = re.compile(r"\s*(?:Square|Wide|Tall) \d+:\d+ image \([^)]*\)\. Layout rule: the bottom (\d+)% of the image height is pure white #FFFFFF across the full width with nothing drawn in it")
EXT = {"4:5": "1:1", "1:1": "3:2", "3:2": "2:1", "2:3": "4:5", "4:3": "16:9"}

def ratio(b):
    m = writer._SNAP_RATIO.match(b or "")
    return next((k for k, v in writer.RATIO_FRONT.items() if m and v == m.group(0).strip()), "")

def sents(b):
    b = writer._OLD_WM_RX.sub(" ", writer._strip_ai_wm(writer._unwhite(b)))  # AI가 쓴 워터마크 여백 구절은 원본에서도 뺀 뒤 비교
    return [re.sub(r"\s+", " ", re.sub(r"^[\s.,;:]+", "", x)).strip() for x in writer._snap_sents(writer._SNAP_RATIO.sub("", b, count=1))]

def check(name, raw, new, kind):
    rb, nb = writer.prompt_blocks(raw), writer.prompt_blocks(new)
    ok(len(rb) == len(nb) and nb, f"{name}: 그림 수 같음 {len(rb)}→{len(nb)}")
    for i, (a, b) in enumerate(zip(rb, nb), 1):
        ok(not writer._PLACEHOLDER_RX.search(b), f"{name} #{i}: 띠 자리표시 남음")
        if kind == "travel":
            ok(b.count(writer.WHITE) == 1 and HEAD.match(b) and "shadow along its four outer edges" not in b and writer.NEW_T2_BORDER in b and "one single flat layer" not in b, f"{name} #{i}: 여행 T2 = 짧은 흰 테두리 문장(호규상 12/8 \"그 지시문을 심플하게\") · Gemini용 아래 흰 띠(12/22)·바깥 그림자 없음")
            continue
        if i == 1 and "16:9" in a[:40]:
            continue
        ok(HEAD.match(b) and b.count(writer.WHITE) == 1 and b.rstrip().endswith(writer.WHITE), f"{name} #{i}: Gemini용 흰 띠(맨 첫 문장 + 끝 1개)")
        ok(EXT.get(ratio(b)) == (ratio(writer._unwhite(a)) or ratio(a)) or (ratio(a) and EXT.get(ratio(b)) == ratio(a)), f"{name} #{i}: 비율 한 칸 길게({ratio(a)}→{ratio(b)})")
        sa, sb = sents(a), sents(b)
        miss = [x for x in sa if x not in sb and not writer._PLACEHOLDER_RX.search(x)]
        ok(not miss, f"{name} #{i}: 장면 문장 빠짐 {len(miss)}개 {miss[:1]}")
        ok(not writer._AI_WM.search(b), f"{name} #{i}: AI가 쓴 워터마크 띠 문장이 남음(흰 띠 규칙과 부딪힘)")

for f, kw, style, kind in CASES:
    raw = open(os.path.join(ROOT, "dev", "fixed", f), encoding="utf-8").read()
    st = writer.Store(tempfile.mkdtemp())
    rec = writer.save_draft(st, {}, {"keyword": kw, "style": style}, [], raw, "claude_code", "opus", None)  # 새 초안 저장(AI 첫 초안 길)
    check(f + " 새 초안", raw, st.get(rec["id"])["text"], kind)
    # ⑥ 옛 꼴로 저장돼 있던 초안: 저장 없이 원문 그대로 둔 뒤 열 때 맞춤
    st.drafts_dir.mkdir(parents=True, exist_ok=True); (st.drafts_dir / "old.md").write_text(raw, encoding="utf-8")
    st._write_index([{"id": "old", "keyword": kw, "style": style, "created_at": "2026-12-02T07:38:00+09:00"}] + st.index())
    if writer.needs_img_redo(st.get("old"), raw):
        writer.reframe_offline_and_save(st, "old")
    if kind != "travel":
        check(f + " 저장돼 있던 초안(열 때)", raw, st.get("old")["text"], kind)
# 정보·서술형·문화 대표 = 16:9 가로 표지(IMAGE_CONCEPT 10절 · 12/2): Gemini용은 4:3 + 맨 앞 흰 띠 25% + 끝 흰 띠, 자를 때 16:9(dev/check_wm.js 가로표지 두 경우)
for fmt_kind, style, kw in (("A", "info", "연금저축 IRP 세액공제"), ("G", "culture", "국립현대미술관 겨울 전시")):
    lead = writer._frame_piece(fmt_kind + " 대표 앞") + " Tone: bright blue and orange. The phrase '연말정산 전 확인' with a numbered list of three ways."
    t = ("# t\n\n## 1. 한도\n\n본문.\n\n■ Gemini 이미지 프롬프트\n\n[📸 이미지 #1: 대표 · " + fmt_kind + " (16:9)]\n~~~\n" + lead + "\n~~~\n\n■ 네이버 블로그 태그\n#a\n")
    st = writer.Store(tempfile.mkdtemp()); r = writer.save_draft(st, {}, {"keyword": kw, "style": style}, [], t, "claude_code", "opus", None)
    b = writer.prompt_blocks(st.get(r["id"])["text"])[0]
    ok(writer._frame_piece(fmt_kind + " 대표 앞").startswith("Wide 16:9 image") and b.startswith("Wide 4:3 image (1440×1080). Layout rule: the bottom 25%") and b.rstrip().endswith(writer.WHITE) and b.count(writer.WHITE) == 1,
       f"{fmt_kind} 대표 = 16:9 틀 → Gemini용 4:3 + 흰 띠 25%")
    ok(writer._unwhite(b).startswith("Wide 4:3 image (1440×1080), no border, no white band"), f"{fmt_kind} 대표 GPT용 되돌리기")
# 여행 + 대표 일러스트 코스 + 저장돼 있던 옛 틀(허브 12/2 삼척 가볼만한곳 8곳 '바꾸지 못함'): 열면 T2 고정 문장으로 맞춰지고 실패 상태가 남지 않음, 코스 대표는 그대로
_gb = writer.prompt_blocks(_g0 := open(os.path.join(ROOT, "dev", "fixed", "gosung_ai.md"), encoding="utf-8").read())
_course = ("Wide 16:9 image (1920×1080), a hand-drawn illustrated travel course map in soft watercolor style, '1일차' route '삼척해양레일바이크' → '장호항', '2일차' '환선굴' → '죽서루', the title '삼척 가볼만한 곳 8곳' at the top, illustration only.")
_old = _g0.replace(_gb[0], _course, 1)
for b in _gb[1:]:
    if writer._frame_piece("T2 공통 앞") in b:
        _old = _old.replace(b, b.replace(writer._frame_piece("T2 공통 앞"), writer.OLD_T2_V255))
st = writer.Store(tempfile.mkdtemp()); st.drafts_dir.mkdir(parents=True, exist_ok=True); (st.drafts_dir / "s.md").write_text(_old, encoding="utf-8")
st._write_index([{"id": "s", "keyword": "삼척 가볼만한곳", "style": "essay", "img_format": "travel", "lead_style": "course", "created_at": "2026-12-02T10:56:00+09:00"}])
for _ in range(3):  # 열 때마다(앱 GET과 같은 길)
    if st.get("s")["img_state"] == "pending":
        writer.reframe_offline_and_save(st, "s")
_sb = writer.prompt_blocks(st.get("s")["text"])
ok(st.get("s")["img_state"] == "" and _sb[0] == writer._lead_white(_course) and all("shadow along its four outer edges" not in b for b in _sb) and not writer.frame_issues(st.get("s"), st.get("s")["text"]),
   "여행+일러스트 코스+옛 틀: 열면 T2로 맞춰지고 '바꾸지 못함' 없음, 코스 대표 그대로 " + str(writer.frame_issues(st.get("s"), st.get("s")["text"])[:2]) + " " + st.get("s")["img_state"])
# 떠나셈 안내(허브 12/2): 국내 여행 견본(고성) 본문에 1개(새 초안·두 번 저장해도 1개), 해외·비여행 견본에 0개
_g = open(os.path.join(ROOT, "dev", "fixed", "gosung_ai.md"), encoding="utf-8").read()
st = writer.Store(tempfile.mkdtemp()); r = writer.save_draft(st, {}, {"keyword": "강원 고성 겨울 여행", "style": "essay"}, [], _g, "claude_code", "opus", None)
st.overwrite(r["id"], st.get(r["id"])["text"])
ok(st.get(r["id"])["text"].count(writer.DDU_HEAD) == 1 and "https://ddunasem.com/#outing=food" in st.get(r["id"])["text"], "국내 여행(고성) 본문에 떠나셈 안내 1개")
for f, kw in (("u17_ai.md", "u17 월드컵"), ("pension_ai_1202.md", "연금저축 IRP 세액공제")):
    st = writer.Store(tempfile.mkdtemp()); r = writer.save_draft(st, {}, {"keyword": kw, "style": "info"}, [], open(os.path.join(ROOT, "dev", "fixed", f), encoding="utf-8").read(), "claude_code", "opus", None)
    ok(writer.DDU_HEAD not in st.get(r["id"])["text"], f"비여행({f})에 떠나셈 안내 0개")
ok(writer.add_ddu(_g.replace("강원 고성", "일본 오사카"), {"keyword": "일본 오사카 겨울 여행"}).count(writer.DDU_HEAD) == 0, "해외 여행에 떠나셈 안내 0개")
# 위치 개념도 없음(호규상 12/28 "여행 블로그에 위치개념도를 자꾸 넣는데 그거 빼 앞으로 별 효용이 없음"): 요청문에 옛 지시 없음 · 새 초안의 #2에 있으면 걸림 · 대표 일러스트 지도와 저장된 옛 초안은 그대로
import datetime as _dt
for _st in ("essay", "info", "deal", "wp"):
    _f = writer.manual_prompt(writer.Store(tempfile.mkdtemp()), {}, {"keyword": "포항 겨울 가볼만한곳", "style": _st, "topic": "국내여행", "id": "m", "brief": {}, "metrics": {}, "src": {}}, [], _dt.date(2026, 12, 28))["full"]
    ok(not any(w in _f for w in ("위치 개념도", "whole of South Korea", "지도 그림으로 둡니다", "역사·흥미로운 이야기, 지도 그림")) and "지도 그림" in _f, f"요청문({_st}): 위치 개념도를 시키는 옛 문장 없음 · 넣지 말라는 줄 있음")
_b2 = writer.prompt_blocks(_g)[1]
_loc = lambda t, **k: [x for x in (writer.image_prompt_issues(t, "essay", "travel", **k) or []) if "위치 개념도" in x]
_gm = _g.replace(_b2, _b2 + " A simple outline of the whole of South Korea with one pin, label '위치 개념도'.")
ok(_gm != _g and _loc(_gm, lang=True) and not _loc(_g, lang=True) and not _loc(_gm), "새 초안 #2 위치 개념도 → 고쳐 쓰기, 없는 글 통과, 저장된 옛 초안은 그대로")
_b1 = writer.prompt_blocks(_g)[0]
ok(not _loc(_g.replace(_b1, _b1 + " illustrated location map"), lang=True, lead_style="map"), "대표(#1) 장소·동선 일러스트 지도는 걸리지 않음")
# 저장함 상태(허브 12/2 '당뇨약 — 쓸 예정'): 같은 키워드 초안 → 작성 중, 초안 발행 완료·내 블로그 글 → 발행 완료, 앞선 단계는 되돌리지 않음
os.environ.setdefault("KEYWORD_PLANNER_DATA", tempfile.mkdtemp())
import app  # noqa: E402
_sv = [{"item": {"keyword": "당뇨약"}, "status": "쓸 예정"}, {"item": {"keyword": "연금저축 세액공제"}, "status": "쓸 예정"},
       {"item": {"keyword": "강원 고성 여행"}, "status": "쓸 예정"}, {"item": {"keyword": "김장 김치"}, "status": "발행 완료"}, {"item": {"keyword": "마운자로"}, "status": "쓸 예정"}]
_out = app.sync_saved_status(_sv, [{"title": "강원 고성 겨울 여행 코스 6곳"}], [{"keyword": "당뇨 약", "status": "초안"}, {"keyword": "연금저축  세액공제", "status": "발행 완료"}, {"keyword": "김장 김치", "status": "초안"}])
ok(_out and [x["status"] for x in _out] == ["작성 중", "발행 완료", "발행 완료", "발행 완료", "쓸 예정"], "저장함: 초안 → 작성 중·발행 완료/내 블로그 → 발행 완료·되돌리지 않음 " + str([x["status"] for x in (_out or [])]))
# 마운자로(가져오기 길)
g = open(os.path.join(ROOT, "dev", "sample_gemini_info_cover.md"), encoding="utf-8").read()
pv = writer.import_preview(g, keyword="에너지캐시백 신청 방법", item={"style": "info"})
st = writer.Store(tempfile.mkdtemp()); r = writer.save_draft(st, {}, {"keyword": "에너지캐시백 신청 방법", "style": "info"}, [], pv["text"], "manual", "원고 가져오기", None)
for i, b in enumerate(writer.prompt_blocks(st.get(r["id"])["text"]), 1):
    ok(HEAD.match(b) and b.count(writer.WHITE) == 1, f"마운자로(가져오기) #{i}: Gemini용 흰 띠")
    ok(not writer._PLACEHOLDER_RX.search(b), f"마운자로(가져오기) #{i}: 띠 자리표시 남음")
# ⑤ 표 그림
if "--no-table" not in sys.argv:
    env = dict(os.environ, NODE_PATH=subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    t = subprocess.run(["node", "dev/check_table_png.js"], capture_output=True, text=True, env=env, timeout=300)
    ok(t.returncode == 0, "표 그림 시험(낱말 끊김 등): " + (t.stdout.strip().splitlines() or ["?"])[-1])

# ⑦ 그림 넣기 = 아래 흰 띠만 잘라 냄, 내용은 한 줄도 안 자름(허브 12/2 당뇨약 대표) — 내려온 대표·본문 견본 포함(dev/check_wm.js)
if "--no-table" not in sys.argv:
    w = subprocess.run(["node", "dev/check_wm.js", tempfile.mkdtemp()], capture_output=True, text=True, env=env, timeout=300)
    ok(w.returncode == 0, "그림 넣기(흰 띠만 자르기·내용 줄 빠짐 0): " + (w.stdout.strip().splitlines() or ["?"])[-1])

# ⑧ 최상위 기준(호규상 2026-12-31 "아래 기준을 최상위 규칙으로 지켜줘", 허브 COMMON_RULES 20번 1·2항)
for g in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md", "writer_guide_ent.md"):
    s = open(os.path.join(ROOT, g), encoding="utf-8").read()
    ok(s.count(writer.TOP_RULES) == 1 and s.index(writer.TOP_RULES) == s.index("\n## ") + 1, f"{g}: 최상위 기준이 맨 앞 칸에 그대로")
    rest = s.replace(writer.TOP_RULES, "")
    ok(not re.search(r"[—–]", rest), f"{g}: 지침 속 긴 줄표 없음")
    ok(not [l for l in rest.split("\n") if "한눈에" in l and "금지" not in l], f"{g}: 글에 넣게 하는 '한눈에' 없음")
for f in ("daily_plan_guide.md", "static/app.js", "data/evergreen_naver.json", "data/evergreen_wp.json"):
    ok("한눈에" not in open(os.path.join(ROOT, f), encoding="utf-8").read(), f"{f}: '한눈에' 없음")
for k, v in writer.LAYOUT_NOTE.items():
    ok("한눈에" not in v and "물음 꼴로 씁니다" not in v, f"글 짜임 {k}: '한눈에'·물음 꼴 소제목 없음")
ok(writer.system_prompt("# 고친 지침", "", True).startswith(writer.TOP_RULES), "사용자가 고친 지침에도 최상위 기준이 맨 앞")
ok(writer.system_prompt(open("writer_guide.md", encoding="utf-8").read(), "", True).count(writer.TOP_RULES) == 1, "기본 지침에는 한 번만")
for n_ in ("A 대표 앞", "G 대표 앞"):
    p_ = writer._frame_piece(n_); ok("attention-grabbing" not in p_ and "plain factual title" in p_ and "no highlighter bar" in p_, f"{n_}: 담백한 사실 제목·형광 바탕 없음")
for n_ in ("A 공통 앞", "G 공통 앞"):
    ok(writer._frame_piece(n_).endswith(writer.TITLE_PLAIN), f"{n_}: 담백한 사실 제목·형광 바탕 없음")
ok("담백한 사실 제목만" in writer.image_rules() and "담백한 사실 제목만" in writer.image_rules("wp"), "그림 규칙에 1항")
_bad = {"긴 줄표": "이 제도는 — 다릅니다.", "한눈에": "표로 한눈에 들어옵니다.", "결론적으로": "결론적으로 같습니다.", "알아보겠습니다": "기준을 알아보겠습니다.",
        "질문형": "## 누가 받을 수 있나", "질문형 2": "## 신청은 언제까지인가요?", "질문형 3": "## 왜 하필 20 대 80인가"}
for k, v in _bad.items():
    ok(writer.top_issues(v)[0], f"2항 검사가 '{k}'을 잡음")
for v in ("신청에 있어서 필요합니다.", "계산하는 것을 가능하게 한다.", "장점을 가지고 있습니다.", "지급되어집니다.", "그것은 제도의 핵심이다."):
    ok(writer.top_issues(v)[1], f"번역투 검사: {v}")
_good = "## 신청 대상과 금액\n한도는 10~20만 원입니다.\n신분증을 가지고 있으면 됩니다.\n**Q. 누가 받을 수 있나요?**\n## 바나나 하나\n## 겨울 코로나\n- 자료: https://a.kr/x–y"
ok(writer.top_issues(_good) == ([], []), f"멀쩡한 글은 통과: {writer.top_issues(_good)}")
_f = writer.top_fix("## 기준 — 금액\n이 제도는 — 3년째 — 있습니다. 10–20만 원, 3%–5%.\n결론적으로, 같습니다.\n| 가 | — |\n기온은 –3도입니다.\n- 국세청 자료 – https://nts.go.kr/a\n호수를 한눈에 보려면\n~~~\nA slide — clean. Title '연표 — 규격'.\n~~~")
ok(_f == "## 기준: 금액\n이 제도는, 3년째, 있습니다. 10~20만 원, 3%~5%.\n같습니다.\n| 가 | - |\n기온은 -3도입니다.\n- 국세청 자료: https://nts.go.kr/a\n호수를 보려면\n~~~\nA slide — clean. Title '연표: 규격'.\n~~~", "새 초안 줄표 다듬기: " + _f)
ok(writer.top_fix("■ 검색 의도: 정보 — 차이") == "■ 검색 의도: 정보, 차이", "쌍점이 이미 있으면 쉼표로")
for q in ("한 자루에 담긴 네 가지 숫자", "겉모습은 그대로, 속을 다듬었다"):
    ok(writer.FIG_COPY_RX.search(q), f"1항 검사가 그림 제목 '{q}'를 잡음")
for q in ("주요 규격", "주요 사양", "연표 (2004~2026)", "2025년 복각판 변경 사항", "레귤레이터 심 배출량 조절", "겨울 바다", "캐나다"):
    ok(not writer.FIG_COPY_RX.search(q), f"1항 검사: '{q}'는 통과")
_n = lambda img: [x["name"] for x in writer.check_draft("## 왜 그런가\n글 — 글", "info", img=img)["items"] if x["name"].startswith(("최상위", "번역투"))]
ok(len(_n(True)) == 3 and not _n(False), "최상위 기준·번역투 검사는 새로 쓴 초안에만(이미 쓴 초안은 그대로)")

if FAIL:
    print(f"✗ 고정 규칙 시험 {len(FAIL)}곳 실패 — 판을 올리지 않음")
    for x in FAIL[:30]:
        print("  ✕", x)
    sys.exit(1)
print("✓ 고정 규칙 시험 모두 통과(견본 6편 새 초안·저장돼 있던 초안·가져오기·표 그림)")
