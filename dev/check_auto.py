"""미리 써 두기 시험(호규상 12/1 "미리 써 두기 내일부터 매일 하루에 3편 쓰기", "단 주제는 섞어서" · 허브 orders 7c72560).
- 같은 분야 상위 글감이 몰린 견본 → 세 편이 서로 다른 분야, 아침 글 분야·대상은 피함, 분야가 모자라면 다음 순위
- 오늘 이미 쓴·쓰는 중인 미리 써 두기 편수만큼 뺌(전에는 다 쓴 자동 초안을 세지 못했음)
- 설정 2 → 3 옮김은 한 번만(뒤에 사용자가 2로 바꾸면 그대로)
실행: python3 dev/check_auto.py"""
import json, os, sys, tempfile
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["KEYWORD_PLANNER_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, ROOT)
sys.argv = ["app.py"]
import app  # noqa: E402
from datetime import datetime  # noqa: E402

FAIL = []


def ok(c, msg):
    print(("✓ " if c else "✗ ") + msg)
    if not c:
        FAIL.append(msg)


def item(i, kw, topic):
    return {"id": f"c{i}", "keyword": kw, "topic": topic}


# 상위 다섯이 모두 '재테크', 그다음 '여행'·'교육'·'건강'
its = [item(1, "적금 금리", "재테크"), item(2, "예금 금리", "재테크"), item(3, "청년도약계좌", "재테크"), item(4, "ISA 계좌", "재테크"),
       item(5, "연금저축", "재테크"), item(6, "강릉 여행", "여행"), item(7, "수능 등급컷", "교육"), item(8, "독감 예방접종", "건강")]
res = {"topics": [{"name": t, "items": [c for c in its if c["topic"] == t]} for t in ("재테크", "여행", "교육", "건강")], "top": [c["id"] for c in its]}
today = datetime.now(app.KST).date().isoformat()

p = app.pick_auto_drafts(res, 3, [], [], {})
ok([c["topic"] for c in p] == ["재테크", "여행", "교육"], "같은 분야가 몰린 상위 → 세 편 서로 다른 분야 " + str([(c["keyword"], c["topic"]) for c in p]))

p = app.pick_auto_drafts(res, 3, [], [], {"date": today, "today": "강릉 여행", "evergreen": "(이슈) 적금 금리"})
ok([c["topic"] for c in p] == ["교육", "건강", "재테크"] and all(c["keyword"] not in ("강릉 여행", "적금 금리") for c in p),
   "아침 글 분야(여행·재테크)·대상은 먼저 피하고, 모자라면 다음 순위 " + str([(c["keyword"], c["topic"]) for c in p]))

res2 = {"topics": [{"name": "재테크", "items": its[:5]}], "top": [c["id"] for c in its[:5]]}
p = app.pick_auto_drafts(res2, 3, [], [], {})
ok(len(p) == 3 and [c["keyword"] for c in p] == ["적금 금리", "예금 금리", "청년도약계좌"], "분야가 하나뿐이면 있는 만큼(1) 다르게, 나머지는 다음 순위 " + str([c["keyword"] for c in p]))

idx = [{"id": "d1", "keyword": "적금 금리", "topic": "재테크", "auto_pre": True, "created_at": today + "T08:00:00+09:00"}]
p = app.pick_auto_drafts(res, 3, idx, [{"keyword": "강릉 여행", "topic": "여행", "auto_pre": True}], {})
ok(len(p) == 1 and p[0]["topic"] in ("교육", "건강") and p[0]["keyword"] != "적금 금리",
   "오늘 다 쓴 1편 + 쓰는 중 1편 → 남은 1편, 그 분야들은 피함 " + str([(c["keyword"], c["topic"]) for c in p]))

# 미리 써 두기·아침 글 끔(호규상 12/6 "추천 글은 이제 미리 쓰지 말 것. 아무 것도 시키지 않으면 작성하지 말 것"): 업데이트 뒤 처음 한 번 끄고, 뒤에 직접 켠 것은 그대로
app.CONFIG_PATH.write_text(json.dumps({"auto_draft_per_day": 3, "morning_drafts": True, "auto_draft_v": 3}), encoding="utf-8")
c1 = app.load_config()
ok(c1["auto_draft_per_day"] == 0 and c1["morning_drafts"] is False and json.loads(app.CONFIG_PATH.read_text(encoding="utf-8")).get("auto_draft_v") == 4, "업데이트 뒤 처음: 미리 써 두기 3 → 0, 아침 글 켬 → 끔")
saved = json.loads(app.CONFIG_PATH.read_text(encoding="utf-8")); saved["auto_draft_per_day"] = 2; app.CONFIG_PATH.write_text(json.dumps(saved), encoding="utf-8")
ok(app.load_config()["auto_draft_per_day"] == 2, "그 뒤 호규상이 설정에서 직접 켜면 그대로(한 번만 끔)")
app.CONFIG_PATH.write_text(json.dumps({}), encoding="utf-8")
c0 = app.load_config()
ok(c0["auto_draft_per_day"] == 0 and c0["morning_drafts"] is False, "새 설치(설정 없음): 미리 써 두기 0 · 아침 글 끔")
ok(app.DEFAULT_CONFIG["auto_draft_per_day"] == 0 and app.DEFAULT_CONFIG.get("morning_drafts") is False, "기본값: 시키지 않으면 쓰지 않음")
app.CONFIG_PATH.write_text(json.dumps({}), encoding="utf-8")
ok(not app.pick_auto_drafts({"topics": []}, 0, [], [], {}), "하루 0편이면 고르는 글감 없음")

# 방송 프로그램 안내류 빼기(호규상 12/1 「신인감독 김연경2 방송 시간과 출연진 13명, 직관·다시보기 확인 기준」 → "그런 건 관심없어")
tvs = ["신인감독 김연경2 방송 시간", "나는 솔로 출연진", "흑백요리사2 다시보기", "최강야구 직관", "드라마 시청률 순위", "런닝맨 재방송 편성표"]
ok(all(app.broadcast_info(k) for k in tvs), "방송 안내 글감 판정 " + str([k for k in tvs if not app.broadcast_info(k)]))
nots = ["2027 예산 편성", "강릉 여행", "수능 등급컷", "영화 개봉 예정", "직장인 연말정산"]
ok(not any(app.broadcast_info(k) for k in nots), "방송 안내가 아닌 글감은 그대로 " + str([k for k in nots if app.broadcast_info(k)]))
its3 = [item(i, k, "방송" if i % 2 else "스타·연예인") for i, k in enumerate(tvs, 1)] + [item(11, "적금 금리", "재테크"), item(12, "강릉 여행", "여행"), item(13, "수능 등급컷", "교육")]
res3 = {"topics": [{"name": t, "items": [c for c in its3 if c["topic"] == t]} for t in ("방송", "스타·연예인", "재테크", "여행", "교육")], "top": [c["id"] for c in its3]}
p = app.pick_auto_drafts(res3, 3, [], [], {})
ok([c["keyword"] for c in p] == ["적금 금리", "강릉 여행", "수능 등급컷"], "방송 안내 글감이 상위 여섯을 차지해도 세 편은 다른 종류 " + str([c["keyword"] for c in p]))
app.CONFIG_PATH.write_text(json.dumps({"dislikes": ["로또"]}), encoding="utf-8")
c3 = app.load_config()
ok("신인감독 김연경" in c3["dislikes"] and "로또" in c3["dislikes"], "그 글감은 '관심 없음'으로 한 번 학습(기존 목록 유지)")
saved = json.loads(app.CONFIG_PATH.read_text(encoding="utf-8")); saved["dislikes"] = ["로또"]; app.CONFIG_PATH.write_text(json.dumps(saved), encoding="utf-8")
ok("신인감독 김연경" not in app.load_config()["dislikes"], "사용자가 '관심 없음'에서 지우면 다시 넣지 않음")
src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
ok(src.count("broadcast_info(") >= 6, "글감 모으는 자리·미리 써 두기·아침 글(이슈·계획·추천) 모두 거름")
print("✗ 미리 써 두기 시험 %d곳 실패" % len(FAIL) if FAIL else "✓ 미리 써 두기 시험 모두 통과")
sys.exit(1 if FAIL else 0)
