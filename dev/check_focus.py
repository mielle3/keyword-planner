"""고단가 중점 키워드 시험(호규상 2026-12-03 "키워드 중점 키워드를 항상 우선 순위에 넣을 것").
① 중점 분야 6개 씨앗이 고른 주제와 상관없이 늘 후보에 들어감 ② 중점 판정(맞는 말·틀린 말) ③ TOP 10에서 중점 키워드가 점수와 상관없이 앞(급한 공공 일정 다음), 분야마다 최대 2개.
실행: python3 dev/check_focus.py"""
import datetime, os, sys, tempfile
os.environ.setdefault("KEYWORD_PLANNER_DATA", tempfile.mkdtemp())
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402

fail = 0
def say(ok, msg):
    global fail
    fail += not ok
    print(("✓ " if ok else "✗ ") + msg)

plan = app.build_seed_plan({"topics": ["영화"], "include_issues": False, "my_keywords": []}, datetime.date(2026, 12, 3), [], {})
cats = {p[4]["focus"] for p in plan if p[3] == "focus"}
say(cats == set(app.FOCUS), f"중점 분야 씨앗이 늘 후보에 들어감(주제 '영화'만 골라도): {len(cats)}/{len(app.FOCUS)}개 분야")
yes = ["연말정산 절세 방법", "IRP 세액공제 한도", "실업급여 수급 조건", "휴대폰 성지 시세", "샷시 교체 비용", "자격증 시험 일정", "전세보증금 반환 소송 없이"]
no = ["크리스마스 선물", "리스 차량", "강아지 간식", "넷플릭스 영화 추천", "임플란트 비용", "치아교정 비용", "개인회생 신청 자격", "라식 라섹 비교"]
bad = [k for k in yes if not app.focus_of(k)] + [k for k in no if app.focus_of(k)]
# 호규상 12/3 "겹치는 것 빼기"(허브 7a74084): 임플란트·개인회생 등 의료·파산류는 중점 아님, 날마다 돌아가는 씨앗(후보)에도 없음
allseeds = [sd for f in app.FOCUS.values() for sd in f["seeds"]]
drop = [x for x in allseeds if any(w in x for w in ["임플란트", "치아교정", "라식", "도수치료", "피부과", "탈모", "개인회생"])]
say(not drop and "병원·의료·시술" not in app.FOCUS, f"임플란트·개인회생은 중점 아님(후보 씨앗 {len(allseeds)}개 중 의료·개인회생 {len(drop)}개, 병원·의료·시술 분야 없음)")
noad = [x for x in allseeds if any(w in x for w in app.FOCUS_NOAD)]
say(bool(noad) and "noad" in app.FLAG_TEXT and "홍보 없이" in app.FLAG_TEXT["noad"], f"대출·보험 씨앗 {len(noad)}개는 기획안에 '상품 추천·홍보 없이 제도 설명' 한 줄")
say(not bad, f"중점 판정 맞는 말 {len(yes)}개·틀린 말 {len(no)}개" + (f" — 틀림: {bad}" if bad else ""))

def it(i, kw, score, topic="영화", **src):
    return {"id": f"k{i}", "keyword": kw, "score": score, "topic": topic, "focus": app.focus_of(kw), "src": src}
items = [it(0, "종부세 납부", 50, app.CIVIC_TOPIC, days_left=5, civic="종부세")] + \
        [it(i, f"영화 추천 {i}", 95 - i, "영화" if i % 2 else "드라마") for i in range(1, 9)] + \
        [it(20, "휴대폰 성지 시세", 40), it(21, "자급제 요금제 비교", 39), it(22, "인터넷 TV 가입 사은품", 38), it(23, "연말정산 절세", 30, "비즈니스·경제")]
top = app.pick_top(items)
pos = {k: top.index(k) for k in top}
say(top[0] == "k0", f"급한 공공 일정이 맨 앞: {top[0]}")
say([k for k in top[1:4]] == ["k23", "k20", "k21"], f"네이버 새 글 주제(연말정산)가 먼저, 그다음 중점 키워드가 점수(30~40점)가 낮아도 95점짜리보다 앞(호규상 12/28·12/3): {top[1:4]}")
say("k22" not in top[:4], "같은 중점 분야(IT·가전·통신)는 최대 2개")
print("✗ 중점 키워드 시험 실패" if fail else "✓ 중점 키워드 시험 모두 통과")
sys.exit(1 if fail else 0)
