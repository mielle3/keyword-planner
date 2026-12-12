"""글 쓰는 일꾼 시험(호규상 12/12 아침 글이 '곧 시작'에서 멈춤):
① 아침 글(자동 초안)이 숨은 그림 지시문 정리보다 먼저 ② 돌던 정리는 비켜섬 ③ 일꾼이 오류로 꺼져도 다시 돎."""
import sys, time, threading, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app

Q = app.DRAFT_Q
Q["queue"].clear(); Q["current"] = None
bad = []
# ① 순서
app.enqueue_draft({"imgframe": True, "target_id": "a", "keyword": "옛 초안 a"}, auto=True)
app.enqueue_draft({"imgframe": True, "target_id": "b", "keyword": "옛 초안 b"}, auto=True)
app.enqueue_draft({"keyword": "공주 겨울 가볼만한곳"}, auto=True)
app.enqueue_draft({"keyword": "적금 추천"}, auto=True)
app.enqueue_draft({"keyword": "직접 누른 글"})
order = [j["keyword"] for j in Q["queue"]]
if order != ["직접 누른 글", "공주 겨울 가볼만한곳", "적금 추천", "옛 초안 a", "옛 초안 b"]:
    bad.append(f"순서 틀림: {order}")
# ② 돌던 정리는 비켜섬 + 띠 표시
Q["queue"].clear()
Q["current"] = {"job": 99, "item": {"imgframe": True, "target_id": "c", "keyword": "옛 초안 c"}, "auto": True, "keyword": "옛 초안 c", "stage": "", "started": time.time()}
st = app.draft_status()
if not st["bg_running"] or st["current"] is not None:
    bad.append("뒤 작업이 도는데 띠가 알 수 없음")
app._writer.CANCEL.clear()
app.enqueue_draft({"keyword": "부여 겨울 가볼만한곳"}, auto=True)
if not (Q["current"].get("yield") and app._writer.CANCEL.is_set()):
    bad.append("아침 글이 와도 뒤 작업이 비켜서지 않음")
Q["current"] = None; Q["queue"].clear(); app._writer.CANCEL.clear()
# ③ 일꾼이 오류로 꺼져도 다시 돎
calls = []
real = app._draft_worker_loop
def boom():
    calls.append(1)
    if len(calls) == 1:
        raise RuntimeError("시험용 오류")
    time.sleep(60)
app._draft_worker_loop = boom
orig_sleep = app.time.sleep
threading.Thread(target=app.draft_worker, daemon=True).start()
for _ in range(80):
    if len(calls) >= 2:
        break
    orig_sleep(0.1)
if len(calls) < 2:
    bad.append("일꾼이 오류 뒤 다시 돌지 않음")
app._draft_worker_loop = real
print("\n".join(bad) if bad else "일꾼 시험 통과(순서·비켜서기·띠 표시·다시 켜짐)")
sys.exit(1 if bad else 0)
