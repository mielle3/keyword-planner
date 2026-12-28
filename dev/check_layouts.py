"""글 짜임 시험(호규상 2026-12-28 "정보/일반 글의 글 포맷이 너무 동일한 것 아니야?", "글의 성격에 맞게 돌려서 쓰는 방식으로 업데이트 할 것. 최소 3개").
① 실제 주제 이름으로 고른 짜임이 성격에 맞나 ② 연달아 같은 짜임이 없나 ③ 요청문에 그 짜임만 들어가나 ④ 짜임대로 쓴 글은 통과·총정리 틀로 쓴 글은 실패
⑤ 예전 초안(짜임 줄 없음)은 전처럼 검사 ⑥ 저장·덮어쓰기에 짜임이 남나. 실행: python3 dev/check_layouts.py"""
import datetime, json, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT); sys.dont_write_bytecode = True
import writer as w  # noqa: E402
w.refresh_remote_rules = lambda force=False: w.REMOTE
fail = 0


def ok(c, m):
    global fail
    fail += not c
    print(("✓ " if c else "✗ ") + m)


# ① 성격에 맞나(첫 후보)
for kw, want in (("국가장학금 신청기간", "total"), ("종부세 분납 계산", "case"), ("연말정산 환급액 조회", "steps"), ("패딩 세탁법", "steps"), ("실손보험 청구 방법", "steps"), ("명태 이름", "story"),
                 ("체크카드 신용카드 차이", "compare"), ("겨울 제철 음식 7가지", "list"), ("파레토 법칙", "explain"), ("한국은행 기준금리", "explain")):
    got = w.pick_layout({"keyword": kw}, [])
    ok(got == want, f"{kw} → {w.LAYOUTS[got]}")
ok(w.pick_layout({"keyword": "파레토 법칙", "user_note": "이야기형으로 써 줘"}, []) == "story", "메모에 짜임 이름을 적으면 그 짜임")
for kw in ("한국은행 기준금리", "엔화 환율 전망", "전기요금 누진세"):
    ok(not {"list", "story", "compare"} & set(w.layout_kind({"keyword": kw})[1]), f"{kw}: 안 맞는 짜임이 후보에 없음")
# ② 돌려 쓰기: 허브 주제 전체
recs, cnt, same = [], {}, 0
for t in json.load(open("data/evergreen_naver.json", encoding="utf-8"))["topics"]:
    it = {"keyword": t["kw"], "topic": t.get("cat", ""), "eg_type": t["type"], "eg_title": t["title"]}
    if w.pick_style(it) != "info":
        continue
    k = w.pick_layout(it, recs)
    same += bool(recs) and recs[0]["layout"] == k
    cnt[k] = cnt.get(k, 0) + 1
    recs.insert(0, {"style": "info", "layout": k})
ok(same == 0 and len(cnt) == 7 and max(cnt.values()) < len(recs) * 0.4, f"허브 주제 {len(recs)}개: 연달아 같은 짜임 {same}번 · {cnt}")
old = [{"style": "info"}] * 3  # 짜임 없는 예전 초안 = 총정리형
ok(w.pick_layout({"keyword": "국가장학금 신청기간"}, old) != "total", "예전 초안이 총정리형이었으면 다음 글은 다른 짜임")
ok(w.pick_layout({"keyword": "국가장학금 신청기간"}, [{"style": "wp"}, {"style": "essay"}]) == "total", "다른 글 종류는 세지 않음")
# ③ 요청문
D = datetime.date(2026, 12, 28)
st = w.Store(tempfile.mkdtemp())
base = {"id": "x", "brief": {}, "metrics": {}, "src": {}}
for k, nm in w.LAYOUTS.items():
    r = w.manual_prompt(st, {}, {**base, "keyword": "시험 글감", "layout": k}, [], D)
    others = [v for v in w.LAYOUTS.values() if v != nm and f"**{v}** —" in r["full"]]
    ok(f"## 이번 글 짜임: {nm}" in r["full"] and f"**{nm}** —" in r["full"] and f"## 이번 글 짜임: {nm}" in r["short"] and not others, f"요청문에 {nm} 하나만(전체·짧은 요청문)")
ok("이번 글 짜임: " not in w.draft_request({**base, "keyword": "강릉 가볼만한곳", "style": "essay", "layout": "story"}, {}, D), "읽을거리 글에는 붙지 않음")
ok("## 이번 글 짜임: " not in w.draft_request({**base, "keyword": "x", "style": "info", "layout": "story", "revise_instruction": "고쳐", "revise_source": "y"}, {}, D), "부분 수정 요청에는 붙지 않음")
g = open("writer_guide.md", encoding="utf-8").read()
ok("본문 구조 (고정)" not in g and "순서를 반드시 지킵니다. 괄호" not in g and "글 포맷(소제목 수" not in g and "이번 글 짜임" in g, "지침에 한 틀로 못 박는 옛 문장이 없음")

# ④ 검사
P = "퇴근길 편의점에서 이 말을 다시 만나는 날이 있습니다. 뜻을 모르면 같은 돈을 내고도 손해를 봅니다. 알고 나면 고르는 기준이 하나 생깁니다. "
FILL = "계산대 앞에 선 손님은 가격표의 작은 글씨를 먼저 읽습니다. 숫자는 매달 바뀌고 기준일은 아래 줄에 있습니다.\n\n"
TB = "| 구분 | 가 | 나 |\n| :--- | :--- | :--- |\n" + "".join(f"| 기준 {i} | {i}원 | {i * 2}원 |\n" for i in range(1, 7)) + "\n"


def doc(key, parts, box=""):
    """parts = [(소제목, 덧붙일 것)]"""
    b, n = P + "\n\n[📸 이미지 #1 삽입 위치: 대표 썸네일]\n\n" + box, 1
    for i, (h, x) in enumerate(parts):
        b += f"## {h}\n\n" + FILL * (72 // len(parts)) + x + "\n\n"
        if n < 4:
            n += 1; b += f"[📸 이미지 #{n} 삽입 위치: {h}]\n\n"
    pr = "\n\n".join(f"[📸 이미지 #{i}: 그림]\n~~~\nA photo of a shop.\n~~~" for i in range(1, n + 1))
    line = f"■ 글 짜임: {w.LAYOUTS[key]}\n" if key else ""
    return (f"[블로그 포스팅 기획]\n{line}■ 메인 키워드: 시험\n■ 추천 제목\n1. 가\n2. 나\n3. 다\n\n---\n\n[본문 시작]\n\n{b}※ 2026년 12월 28일 기준입니다.\n\n---\n\n■ 참고한 공식 자료\n- 기관 – https://a.go.kr\n\n---\n\n"
            f"■ Gemini 이미지 프롬프트\n\n{pr}\n\n---\n\n■ 네이버 블로그 태그\n" + " ".join(f"#태그{i}" for i in range(12)))


GOOD = {
    "steps": ([("시작 전에 챙길 것", "✅ 신분증: 유효 기간 안"), ("1단계. 접속", TB), ("2단계. 입력", ""), ("3단계. 제출", ""), ("막히기 쉬운 곳", "> ⚠️ 오류"), ("끝난 뒤 확인할 것", "")], ""),
    "compare": ([("한 표로 보는 둘의 차이", TB), ("돈이 빠져나가는 때", ""), ("쌓이는 기록", ""), ("체크카드가 맞는 경우", ""), ("신용카드가 맞는 경우", "")], ""),
    "case": ([("계산에 쓰는 기준", TB), ("사례 1. 월급 250만 원 직장인", "가상 예시입니다.\n\n① 가\n\n② 나"), ("사례 2. 부양가족이 둘", "① 가\n\n② 나"), ("사례 3. 중간에 퇴사", "① 가\n\n② 나"), ("세 사례를 나란히 놓으면", TB)], ""),
    "story": ([("소금으로 월급을 받던 병사들", ""), ("장부에 처음 적힌 이름", ""), ("뜻밖에 바뀐 주인", ""), ("오늘 계산대에 남은 말", "")], ""),
    "explain": ([("왜 하필 20 대 80인가", ""), ("숫자는 어디서 왔나", TB), ("모든 가게에 들어맞나", ""), ("내 가게에서는 어떻게 쓰나", "")], "> 💡 답은 한 문장입니다.\n\n"),
    "list": ([(f"{i}. 항목{i}", "") for i in range(1, 7)] + [("모아 보기", TB)], ""),
}
TOTAL_FRAME = [("핵심만 먼저 보기", "✔ 가: 1\n\n✔ 나: 2\n\n✔ 다: 3\n\n✔ 라: 4"), ("목차", "1. 가")] + [(f"{i}. 소제목{i}", TB + "> 💡 결론") for i in range(1, 6)] + [("한눈에 요약", "▪ 가"), ("자주 묻는 질문", "\n\n".join(f"**Q. 물음{i}**\n답입니다." for i in range(4)))]
for k, (parts, box) in GOOD.items():
    t = doc(k, parts, box)
    c = w.check_draft(t, "info")
    bad = [x["name"] + " " + x["note"] for x in c["items"] if not x["ok"] and not x["name"].startswith(("그림", "이미지"))]
    ok(not bad, f"{w.LAYOUTS[k]}대로 쓴 글 통과 {bad or ''}")
    t2 = doc(k, TOTAL_FRAME)
    c2 = w.check_draft(t2, "info")
    ok(any(x["name"].startswith("짜임") and not x["ok"] for x in c2["items"]) and w._needs_rewrite(c2), f"{w.LAYOUTS[k]}인데 총정리 틀로 쓰면 실패 → 고쳐 씀")
    ok(w.style_from_text(t, "강릉 맛집") == "info" and w.text_layout(w.local_fix(t)) == k, f"{w.LAYOUTS[k]}: 다듬은 뒤에도 짜임·글 종류가 남음")
for key in ("total", ""):
    c = w.check_draft(doc(key, TOTAL_FRAME), "info")
    names = [x["name"] for x in c["items"]]
    ok(any("핵심만 먼저" in n for n in names) and not any(n.startswith("짜임") for n in names) and all(x["ok"] for x in c["items"] if x["name"].startswith(("핵심만", "목차", "소제목 5", "섹션마다", "표 3", "한눈에", "자주"))), ("총정리형" if key else "짜임 줄 없는 예전 초안") + ": 전과 같은 검사")
u = w._fix_request("## 이번 글 짜임: 이야기형\n", "글", {"items": [{"name": "짜임", "ok": False, "note": ""}]})
ok("9. 출력 양식" not in u and "이번 글 짜임'" in u, "고쳐 쓰기 요청이 총정리 양식으로 되돌리지 않음")
# ⑥ 저장
r = w.save_draft(st, {}, {**base, "keyword": "시험"}, [], doc("story", *GOOD["story"]), "antigravity", "m", True)
ok(st.get(r["id"]).get("layout") == "story", "저장한 초안에 짜임")
st.overwrite(r["id"], doc("explain", *GOOD["explain"]))
ok(st.get(r["id"]).get("layout") == "explain", "덮어쓰면 새 짜임으로")
t = w.set_layout_line("[블로그 포스팅 기획]\n■ 메인 키워드: 가\n", "case")
ok(w.text_layout(t) == "case" and w.set_layout_line(t, "story") == t, "AI가 짜임 줄을 빠뜨리면 넣고, 있으면 그대로")
ok(w.dry_endings("확인하시기 바랍니다.\n잘 자랍니다.\n놀랍니다.\n꽃이랍니다.\n친구랍니다.") == "확인하시기 바랍니다.\n잘 자랍니다.\n놀랍니다.\n꽃입니다.\n친구입니다.", "말투 다듬기가 '바랍니다'를 망가뜨리지 않음(12/28 발행 글 7편)")
(st.drafts_dir / f"{r['id']}.md").write_text(doc("story", *GOOD["story"]) + "\n확인하시기 바입니다.", encoding="utf-8"); st.fix_coined_all()
ok("바입니다" not in st.get(r["id"])["text"] and "시기 바랍니다" in st.get(r["id"])["text"], "저장된 초안의 '바입니다'를 켤 때 바로잡음")
js = open("static/app.js", encoding="utf-8").read()
ok(all(f'{k}: "{v}"' in js for k, v in w.LAYOUTS.items()), "화면의 짜임 이름이 writer.LAYOUTS와 같음")
print(f"✗ 글 짜임 시험 {fail}곳 실패" if fail else "✓ 글 짜임 시험 모두 통과")
sys.exit(1 if fail else 0)
