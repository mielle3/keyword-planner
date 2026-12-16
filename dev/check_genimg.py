"""그림 한도 시험(호규상 12/16 "저 방식은 추가로 돈이 나가는거잖아" → ③ 추가 요금 없이 한도가 풀리면 이어서 만들기):
① 오류 문구에서 풀리는 시각 읽기(잘린 문구 포함) ② 429에 걸리면 실패로 끝내지 않고 기다렸다가 남은 그림만 이어서 만듦
③ 기다리는 동안 다른 초안은 Antigravity를 부르지 않고 같이 기다림 ④ 한도가 아닌 오류는 예전처럼 오류로 끝남."""
import sys, time, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app

W = app._writer
bad = []
Q429 = "NO_IMAGE_TOOL: image generation quota exhausted (HTTP 429 RESOURCE_EXHAUSTED; resets in 3h30m24s)"
for text, want in [(Q429, 3 * 3600 + 30 * 60 + 24),
                   ("그림을 만들지 못했어요: NO_IMAGE_TOOL: image generation quota exhausted (HTTP 429 RESOURCE_EXHAUSTED; resets in 3h30m24", 12624),
                   ("You have exhausted your capacity on this model.", 1800),
                   ("RESOURCE_EXHAUSTED resets in 1d2h", 93600),
                   ("그림 파일이 없어요", None)]:
    got = W.image_quota_wait(text)
    if got != want:
        bad.append(f"① {text[:50]!r} → {got} (기대 {want})")

tmp = pathlib.Path(tempfile.mkdtemp())
app.genimg_dir = lambda did: tmp / did
app.WRITER = {"a": {"text": "a"}, "b": {"text": "b"}, "c": {"text": "c"}}
W.prompt_blocks = lambda t: ["p1", "p2", "p3"]
app.GENIMG_MARGIN = 0
calls, mode = [], {"q": {2}, "other": False}


def fake_run(task, exe, model, work_dir, sub="", wait=None):
    calls.append(task)
    if mode["other"]:
        return {"ok": False, "reply": "그림 파일이 없어요", "error": "", "files": []}
    if len(calls) in mode["q"]:
        return {"ok": False, "reply": Q429.replace("3h30m24s", "2s"), "error": "", "files": []}
    f = tmp / f"src{len(calls)}.png"
    f.write_bytes(b"\x89PNG")
    return {"ok": True, "reply": "", "error": "", "files": [str(f)]}


W._agy_image_run = fake_run


def wait(cond, sec):
    end = time.time() + sec
    while time.time() < end and not cond():
        time.sleep(0.1)
    return cond()


app.start_genimg("a")
if not wait(lambda: app.genimg_state("a")["wait_until"] > 0, 5):
    bad.append(f"② 429에 걸렸는데 기다림 표시가 없음: {app.genimg_state('a')}")
s = app.genimg_state("a")
if s["error"] or len(s["files"]) != 1:
    bad.append(f"② 기다리는 동안 상태 틀림: {s}")
# ③ 기다리는 동안 다른 초안
n = len(calls)
app.start_genimg("b")
if len(calls) != n or not app.genimg_state("b")["wait_until"]:
    bad.append("③ 한도 기다리는 중인데 다른 초안이 Antigravity를 부르거나 기다림 표시가 없음")
# 풀리면 이어서
if not wait(lambda: len(app.genimg_state("a")["files"]) == 3 and len(app.genimg_state("b")["files"]) == 3 and not app.genimg_state("a")["running"] and not app.genimg_state("b")["running"], 15):
    bad.append(f"② 풀린 뒤 이어서 만들지 않음: a={app.genimg_state('a')} b={app.genimg_state('b')}")
if app.genimg_state("a")["wait_until"] or app.genimg_state("a")["error"]:
    bad.append(f"② 다 만든 뒤에도 기다림·오류가 남음: {app.genimg_state('a')}")
if len(calls) != 4 + 3:  # a: 1 성공·1 한도·남은 2 이어서 / b: 3
    bad.append(f"② 부른 횟수 {len(calls)} (기대 7: 이미 만든 그림은 다시 만들지 않음)")
# ④ 한도가 아닌 오류
mode["other"] = True
app.start_genimg("c")
wait(lambda: not app.genimg_state("c")["running"], 5)
s = app.genimg_state("c")
if "그림을 만들지 못했어요" not in s["error"] or s["wait_until"]:
    bad.append(f"④ 한도가 아닌 오류가 오류로 끝나지 않음: {s}")

if bad:
    print("실패:\n" + "\n".join(bad))
    sys.exit(1)
print("그림 한도 시험 통과: 풀리는 시각 읽기 5 · 429 뒤 이어서 만들기 · 다른 초안 같이 기다림 · 다른 오류는 그대로")
