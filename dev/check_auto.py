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

# 설정 옮김: 2 → 3 한 번만
app.CONFIG_PATH.write_text(json.dumps({"auto_draft_per_day": 2}), encoding="utf-8")
app.AUTO3_FROM = "2000-01-01"
c1 = app.load_config()
ok(c1["auto_draft_per_day"] == 3 and json.loads(app.CONFIG_PATH.read_text(encoding="utf-8")).get("auto_draft_v") == 3, "업데이트 뒤 처음: 설정 2 → 3")
saved = json.loads(app.CONFIG_PATH.read_text(encoding="utf-8")); saved["auto_draft_per_day"] = 2; app.CONFIG_PATH.write_text(json.dumps(saved), encoding="utf-8")
ok(app.load_config()["auto_draft_per_day"] == 2, "그 뒤 사용자가 2로 바꾸면 2 그대로(한 번만 옮김)")
app.CONFIG_PATH.write_text(json.dumps({"auto_draft_per_day": 5}), encoding="utf-8")
ok(app.load_config()["auto_draft_per_day"] == 5, "사용자가 고른 5는 옮기지 않음")
app.AUTO3_FROM = "2999-01-01"
app.CONFIG_PATH.write_text(json.dumps({"auto_draft_per_day": 2}), encoding="utf-8")
ok(app.load_config()["auto_draft_per_day"] == 2, "시작일(12/2) 전에는 옮기지 않음")
ok(app.DEFAULT_CONFIG["auto_draft_per_day"] == 3 and app.DEFAULT_CONFIG.get("morning_drafts") is True, "기본값 3편 · 아침 글 2편 그대로")

print("✗ 미리 써 두기 시험 %d곳 실패" % len(FAIL) if FAIL else "✓ 미리 써 두기 시험 모두 통과")
sys.exit(1 if FAIL else 0)
