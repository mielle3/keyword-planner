"""아침 글이 말없이 사라지지 않음(호규상 12/30 "왜 플래너 아무 글도 안 올라와 있니?"):
① 쓰는 도중 꺼졌다 켜져도 남은 글을 이어 씀 ② AI가 실패하면 까닭을 남기고 20분 뒤 다시, 네 번까지 ③ 취소·다 쓴 글(지운 글 포함)은 다시 쓰지 않음
④ 글감을 고르다 난 오류는 하루 세 번까지 다시 ⑤ 다른 PC가 켜져 있으면 두고, 꺼졌으면 이어받음. 진짜 일꾼 코드로 돌리고 AI 글쓰기만 가짜."""
import os, sys, tempfile, threading, time
from pathlib import Path

os.environ["KEYWORD_PLANNER_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
import app  # noqa: E402

fail = 0


def say(ok, msg):
    global fail
    fail += not ok
    print("✓" if ok else "✗", msg)


today = app.datetime.now(app.KST).date().isoformat()
made, broken = [], set()
app.cfg_with_posts = lambda: {**app.load_config(), "_my_posts": []}
app.ai_ready = lambda c: True
app.tool_fit = lambda k, c: None
app.overlap_rows = lambda c: []
app.load_eg_check = lambda: {"results": {}}
app.rank_issues = lambda *a, **k: []
app._writer._fetch_repo_bytes = lambda n: (_ for _ in ()).throw(OSError("시험: 인터넷 안 씀"))
app._writer.frame_issues = lambda *a: []
index = []
app.WRITER.index = lambda: list(index)
app.WRITER.get = lambda i: {}


def fake(store, cfg, item, *a, **k):
    if item["keyword"] in broken:
        raise app._writer.WriterError("Antigravity 로그인이 풀렸어요")
    made.append(item["keyword"])
    index.append({"id": f"d{len(made)}", "item_id": item["id"], "keyword": item["keyword"], "title": item["keyword"], "created_at": today})
    return {"id": f"d{len(made)}", "title": item["keyword"], "check": {"passed": 1, "total": 1}}


app._writer.make_draft = fake
Q = app.DRAFT_Q
states = lambda: [j["state"] for j in app._morning_state()["jobs"].values()]


def work():  # 줄 선 것을 진짜 일꾼으로 다 씀
    app._dq_wake.set()
    for _ in range(100):
        if not Q["queue"] and not Q["current"]:
            break
        time.sleep(0.05)


def reboot():  # 껐다 켬: 메모리만 사라짐
    Q["queue"].clear(); Q["current"] = None; app.MORNING["last"] = {}


out = app.run_morning()
kws = [p["keyword"] for p in out["picks"]]
say(len(kws) == len(Q["queue"]) == 4 and states() == ["wait"] * 4, f"고른 글을 쓰기 전에 파일에 남김: {kws}")
reboot()
say(not Q["queue"] and sorted(app.morning_resume(today)) == sorted(kws) and len(Q["queue"]) == 4, "쓰기 전에 꺼졌다 켜져도 네 편을 다시 줄 세움")
say(app.morning_resume(today) == [] and len(Q["queue"]) == 4, "이미 줄 선 글은 두 번 넣지 않음")
app.cancel_draft(next(j["job"] for j in Q["queue"] if j["keyword"] == kws[0]))
broken.add(kws[1])
threading.Thread(target=app.draft_worker, daemon=True).start()
work()
st = app._morning_state()["jobs"]
bad = next(j for j in st.values() if j["item"]["keyword"] == kws[1])
say(states() == ["cancelled", "failed", "done", "done"] and "로그인" in bad["error"] and sorted(made) == sorted(kws[2:]), f"편마다 결과를 남김: {states()} · 까닭 '{bad['error']}'")
reboot()
say(app.morning_resume(today) == [], "실패한 글은 20분 안에는 다시 하지 않음, 취소한 글·다 쓴 글은 그대로")
index.clear()  # 호규상이 초안을 지움
real_wait, app.MORNING_WAIT = app.MORNING_WAIT, 0
say(real_wait == 1200 and app.morning_resume(today) == [kws[1]], "20분 뒤 실패한 글만 다시(지운 초안은 되살리지 않음)")
work()
for _ in range(6):
    app.morning_resume(today); work()
say(app._morning_state()["jobs"][next(i for i, j in st.items() if j is bad)]["tries"] == app.MORNING_TRIES == 4 and len(made) == 2, "네 번까지만 다시 씀")
app.morning_mark(next(i for i, j in st.items() if j["state"] == "done"), "failed", "나중에 고치다 실패")
say(states().count("done") == 2, "다 쓴 글을 나중에 고치다 실패해도 다시 쓰지 않음")
s = app._morning_state(); bad = next(j for j in s["jobs"].values() if j["state"] == "failed"); bad["tries"] = 1; s["host"] = "다른PC"; app.morning_save(s)
app.other_hosts = lambda: ["다른PC"]
a = app.morning_resume(today)
app.other_hosts = lambda: []
app.i_lead = lambda need_ai=False: True
say(a == [] and app.morning_resume(today) == [kws[1]] and app._morning_state()["host"] == app.HOST, "다른 PC가 켜져 있으면 두고, 꺼졌으면 이어받음")
work(); app.morning_mark("x-직접", "failed")
app.MORNING_PATH.unlink(); reboot()
real_pick, app.pick_morning = app.pick_morning, lambda *a, **k: 1 / 0
runs, nows = [], app.run_morning
due = lambda: (lambda t: t.get("date") != today or 0 < (t.get("crash") or 0) < 3)(app._morning_state())
while due() and len(runs) < 9:
    try:
        nows()
    except ZeroDivisionError:
        runs.append(1)
say(len(runs) == 3 and "ZeroDivisionError" in app._morning_state()["errors"][0], f"고르다 오류가 나면 까닭을 남기고 하루 세 번까지 다시: {len(runs)}번")
app.pick_morning = real_pick
print("실패", fail) if fail else print("모두 통과")
sys.exit(1 if fail else 0)
