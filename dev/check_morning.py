"""아침 6편 시험(호규상 2026-12-09 "매일 아침 7:30분 지역 가볼만한 곳 및 여행 주제 관련 글 2개 상시 키워드 중 2개 + 경제/사회/혜택 분야 등 관련 2개
합이 6개 글 제미나이 통해 자동 생성해둘 것. (1세트는 네이버 블로그용 + 나머지 1세트는 워드프레스용)").
① 분야마다 2편(네이버 1 · 워드프레스 1), 합 6편 ② 이미 쓴 글·내 블로그 글·7일 안 같은 대상·방송 안내는 건너뜀 ③ 분석 글감이 없어도 6편
④ 워드프레스 편만 style=wp로 넣음 ⑤ 설정 기본 켬·07:30.
실행: python3 dev/check_morning.py"""
import datetime, json, os, sys, tempfile
os.environ.setdefault("KEYWORD_PLANNER_DATA", tempfile.mkdtemp())
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402

fail = 0
def say(ok, msg):
    global fail
    fail += not ok
    print(("✓ " if ok else "✗ ") + msg)

today = datetime.date(2026, 12, 9)
app.EVERGREEN = {"사회·정치": ["주민등록등본 인터넷 발급", "여권 재발급"], "요리·레시피": ["김치찌개 맛있게 끓이는법"], "건강·의학": ["혈압 정상 수치"], "자동차": ["자동차 검사 예약"]}
app.EG_TOPIC_OF = {app.norm(k): t for t, ks in app.EVERGREEN.items() for k in ks}
egs = [("혈압 정상 수치", {})] + [(k, {}) for ks in app.EVERGREEN.values() for k in ks]
res = {"topics": [{"name": "국내여행", "items": [{"id": "a", "keyword": "12월 국내여행", "topic": "국내여행", "score": 80},
                                               {"id": "b", "keyword": "강릉 겨울 가볼만한곳", "topic": "국내여행", "score": 70}]},
                  {"name": "경제 뉴스", "items": [{"id": "c", "keyword": "청년도약계좌 신청", "topic": "경제 뉴스", "score": 75},
                                                {"id": "d", "keyword": "에너지바우처 신청", "topic": "경제 뉴스", "score": 60}]},
                  {"name": "영화", "items": [{"id": "e", "keyword": "12월 개봉 영화", "topic": "영화", "score": 99}]}], "top": ["e", "a", "c"]}
idx = [{"keyword": "강릉 겨울 가볼만한곳"}]
rows = [{"date": "2026-12-07", "state": "발행", "title": "청년도약계좌 신청 방법 정리", "targets": "청년도약계좌"}]
picks, miss = app.pick_morning(res, idx, rows, today, egs, ["여권 재발급 준비물 총정리"], [])
got = [(p["cat"], p["channel"], p["keyword"]) for p in picks]
for g in got:
    print("   ", *g)
cnt = {(c, ch): sum(1 for p in picks if (p["cat"], p["channel"]) == (c, ch)) for c, _ in app.MORNING_CATS for ch, _ in app.MORNING_CHANNELS}
say(len(picks) == 6 and set(cnt.values()) == {1} and not miss, f"분야 3 × (네이버 1 · 워드프레스 1) = 6편: {len(picks)}편, 빈칸 {miss}")
kws = [p["keyword"] for p in picks]
say(len(set(map(app.norm, kws))) == 6, "6편 키워드가 모두 다름")
bad = [k for k in ("강릉 겨울 가볼만한곳", "청년도약계좌 신청", "여권 재발급", "12월 개봉 영화", "혈압 정상 수치") if k in kws]
say(not bad, f"이미 쓴 글·7일 안 같은 대상·내 블로그 글·다른 분야·의료 주제 건너뜀: 걸린 것 {bad}")
say("12월 국내여행" in kws and "에너지바우처 신청" in kws, "오늘 분석에 나온 여행·경제 글감을 먼저 씀")
eg = [p["item"].get("topic") for p in picks if p["cat"] == "evergreen"]
say(len(set(eg)) == 2, f"상시 2편은 서로 다른 분야: {eg}")
p2, m2 = app.pick_morning({}, [], [], today, egs, [], [])
say(len(p2) == 6 and not m2, f"분석 기록이 없어도 6편(여행은 지역 돌려 쓰기, 경제는 생활 제도 일정): {[p['keyword'] for p in p2]}")
q = []
app.ai_ready = lambda c: True
app.enqueue_draft = lambda item, auto=False: q.append((item, auto))
app.cfg_with_posts = lambda: {**app.load_config(), "_my_posts": []}
app.overlap_rows = lambda cfg: []
app.load_eg_check = lambda: {"results": {}}
out = app.run_morning()
say(len(q) == 6 and all(a for _, a in q), f"run_morning이 자동 작업 6개를 넣음: {len(q)}개")
say(sorted(i.get("style") or "" for i, _ in q) == ["", "", "", "wp", "wp", "wp"], "워드프레스 3편만 style=wp(네이버 3편은 글 종류 자동)")
say(all(i["user_note"].startswith("[아침 자동 · ") for i, _ in q), "작가에게 분야·채널 안내를 붙임")
say(len(out.get("picks") or []) == 6 and json.loads(app.MORNING_PATH.read_text(encoding="utf-8")).get("picks"), "morning.json에 고른 6편 기록")
c = app.load_config()
say(c.get("morning_drafts") is True and c.get("morning_time") == "07:30" and not c.get("auto_draft_per_day"), "설정: 아침 글 켬·07:30, '미리 써 두기'(하루 N편)는 꺼 둔 그대로")
print("실패", fail) if fail else print("모두 통과")
sys.exit(1 if fail else 0)
