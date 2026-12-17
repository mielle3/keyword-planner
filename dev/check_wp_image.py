"""워드프레스 그림 카드 시험(호규상 12/17 Gemini 웹 그림 → 워드프레스 한 번에):
① 그림 카드에 넣은 그림을 사이트에 올리고 초안에 wp_media {파일명: {id, url, i}}로 기록 ② 대체 텍스트도 같이 보냄
③ 이미 글이 올라간 초안·파일명 없는 그림은 올리지 않음 ④ 올린 그림 번호는 자동 만들기(Antigravity)가 건너뜀(한도 아낌)
가짜 wp_call로 시험(실제 사이트에는 올리지 않음)."""
import sys, time, tempfile, pathlib, base64
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app

bad = []


class FakeStore(dict):
    def set_meta(self, did, **kw):
        self[did] = {**self[did], **kw}


app.WRITER = FakeStore({"a": {"text": "a"}, "done": {"text": "d", "wp_post": {"id": 9}}})
calls = []


def fake_wp_call(cfg, method, route, data=None, headers=None, query=None, timeout=60):
    calls.append((method, route, headers or {}, data))
    if route == "/wp/v2/media":
        return {"id": 100 + len(calls), "source_url": f"https://ex.test/{len(calls)}.webp"}
    return {}


app.wp_call = fake_wp_call
data = "data:image/webp;base64," + base64.b64encode(b"RIFF....WEBP").decode()
r = app.wp_image_upload({}, "a", {"index": 0, "name": "겨울 글램핑 대표.webp", "alt": "눈 덮인 글램핑장", "data": data})
r2 = app.wp_image_upload({}, "a", {"index": 2, "name": "glamping-2.webp", "alt": "", "data": data})
med = app.WRITER["a"].get("wp_media") or {}
if set(med) != {"겨울-글램핑-대표.webp", "glamping-2.webp"}:
    bad.append(f"① 기록된 파일명 틀림: {list(med)}")
if med.get("glamping-2.webp", {}).get("i") != 2 or med.get(r["name"], {}).get("i") != 0:
    bad.append(f"① 그림 번호(i) 기록 틀림: {med}")
if not all(v.get("id") and v.get("url") for v in med.values()):
    bad.append(f"① id·url이 비어 있음: {med}")
up = [c for c in calls if c[1] == "/wp/v2/media"]
if len(up) != 2 or up[0][2].get("Content-Type") != "image/webp" or b"WEBP" not in up[0][3]:
    bad.append(f"① 사이트로 보낸 파일 틀림: {[(c[1], c[2]) for c in up]}")
if not any(c[1].startswith("/wp/v2/media/") and (c[3] or {}).get("alt_text") == "눈 덮인 글램핑장" for c in calls):
    bad.append("② 대체 텍스트를 보내지 않음")
if sum(1 for c in calls if c[1].startswith("/wp/v2/media/")) != 1:
    bad.append("② 대체 텍스트가 빈 그림에도 대체 텍스트를 보냄")
n = len(calls)
for did, b, want in [("done", {"index": 0, "name": "x.webp", "data": data}, "이미 워드프레스"),
                     ("a", {"index": 1, "name": "", "data": data}, "파일명"),
                     ("없음", {"index": 0, "name": "x.webp", "data": data}, "찾지 못")]:
    try:
        app.wp_image_upload({}, did, b)
        bad.append(f"③ {did} {b.get('name')!r}: 막지 않고 올림")
    except app.WPError as e:
        if want not in str(e):
            bad.append(f"③ {did}: 안내 문구 틀림 {e}")
if len(calls) != n:
    bad.append("③ 막은 그림을 사이트에 보냄")

# ④ 자동 만들기가 올린 그림 번호(0·2)를 건너뜀
tmp = pathlib.Path(tempfile.mkdtemp())
app.genimg_dir = lambda did: tmp / did
W = app._writer
W.prompt_blocks = lambda t: ["p1", "p2", "p3"]
made = []


def fake_run(task, exe, model, work_dir, sub="", wait=None):
    made.append(task)
    f = tmp / f"src{len(made)}.png"
    f.write_bytes(b"\x89PNG")
    return {"ok": True, "reply": "", "error": "", "files": [str(f)]}


W._agy_image_run = fake_run
app.start_genimg("a")
end = time.time() + 10
while time.time() < end and app.genimg_state("a")["running"]:
    time.sleep(0.1)
s = app.genimg_state("a")
if len(made) != 1 or sorted(s["files"]) != [1] or s["skip"] != [0, 2]:
    bad.append(f"④ 올린 그림을 다시 만듦: 부른 횟수 {len(made)}, 상태 {s}")

if bad:
    print("실패:\n" + "\n".join(bad))
    sys.exit(1)
print("워드프레스 그림 카드 시험 통과: 올리기·wp_media 기록 · 대체 텍스트 · 올린 글·빈 파일명 막기 · 올린 그림은 다시 만들지 않음")
