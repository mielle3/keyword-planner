// 업데이트(호규상 12/30 "하루에 두 번만 하더라도 내가 F5 누르면 업댓 되겠지"): F5로 바로 적용, 쓰는 중이면 기다림, 같은 판은 한 번만 저절로 / 확인은 하루 두 번
const { chromium } = require("playwright"), { spawn, execFileSync } = require("child_process"), fs = require("fs"), os = require("os"), path = require("path");
const root = path.join(__dirname, ".."), dir = () => fs.mkdtempSync(path.join(os.tmpdir(), "kpupd-"));
let fail = 0; const say = (ok, m) => { console.log(ok ? "✓" : "✗", m); if (!ok) fail++; };
const py = `
import os, sys, json
sys.path.insert(0, "."); sys.dont_write_bytecode = True
import app
from datetime import datetime
D = lambda d, t: datetime.fromisoformat(f"2026-12-{d}T{t}:00").replace(tzinfo=app.KST)
s = [app.update_slot(D(d, t)) for d in (30, 31) for t in ("00:10", "06:29", "06:30", "12:00", "18:29", "18:30", "23:59")]
n = sum(a != b for a, b in zip(s, s[1:]))
log = []; st = {"busy": True, "err": ""}
app.check_update = lambda force=False: (log.append("확인"), app._update.update(available=True, latest="9", error=st["err"]))[1] or dict(app._update)
app.apply_update = lambda: log.append("적용")
app.update_busy = lambda: st["busy"]
a = app.update_step(""); b = app.update_step(a); st["busy"] = False; c = app.update_step(b); app.update_step(c)
st["err"] = "인터넷"; app._update["want"] = False; e = app.update_step("")
print(json.dumps({"n": n, "log": log, "retry": e == ""}))`;
(async () => {
  const r = JSON.parse(execFileSync("python3", ["-c", py], { cwd: root, env: { ...process.env, KEYWORD_PLANNER_DATA: dir() } }).toString().trim().split("\n").pop());
  say(r.n === 4, `이틀 동안 확인 때가 ${r.n}번 바뀜(하루 두 번)`);
  say(r.log.join() === "확인,적용,확인", `쓰는 중에는 기다렸다가 끝나면 한 번 적용: ${r.log}`);
  say(r.retry, "인터넷이 안 되면 다음 분에 다시 확인");
  const d = dir(); fs.writeFileSync(d + "/config.json", '{"port":8937,"morning_drafts":false}');
  const s = spawn("python3", ["app.py", "--no-browser"], { cwd: root, env: { ...process.env, KEYWORD_PLANNER_DATA: d }, stdio: "ignore" });
  try {
    for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 300)); try { if ((await fetch("http://127.0.0.1:8937/api/version")).ok) break; } catch {} }
    const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1280, height: 640 } });
    let applied = 0, u = { available: true, latest: "2099.1.1-1", current: "2026.11.21-1", notes: "", auto: true, busy: true };
    await p.route("**/api/update/check", r => r.fulfill({ json: u }));
    await p.route("**/api/update/apply", r => { applied++; r.fulfill({ json: { ok: true, message: "" } }); });
    const open = async () => { await p.goto("http://127.0.0.1:8937/"); await p.waitForSelector("#updateBar"); await p.waitForTimeout(400); return p.textContent("#updateBar"); };
    let t = await open(); say(applied === 0 && t.includes("쓰던 글이 끝나면"), "글을 쓰는 중이면 F5를 눌러도 끊지 않음");
    u.busy = false; t = await open(); say(applied === 1 && t.includes("다시 시작하는 중"), "F5를 누르면 누르지 않아도 바로 업데이트");
    t = await open(); say(applied === 1 && t.includes("지금 업데이트"), "같은 판을 되풀이해서 다시 시작하지 않음(단추는 남음)");
    u.auto = false; u.latest = "2099.1.1-2"; await open(); say(applied === 1, "자동 업데이트를 꺼 두면 알림만");
    await b.close();
  } finally { s.kill(); }
  console.log(fail ? `실패 ${fail}` : "모두 통과"); process.exit(fail ? 1 : 0);
})();
