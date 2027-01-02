"""AI 말투 빼기(허브 tools/humanize, 호규상 2027-01-02 "글 좀 잘 쓰자. AI스러움을 제거하기 위한 모든 플러그인 등 방안을 네게 제안했잖아.").
im-not-ai metrics_v2 게이트(static/humanize_kr 사본)로 윤문 뒤 risk_band·문장 꼴 소제목을 재고, low가 아니거나 소제목이 남으면 한 번 더 윤문(최대 POLISH_ROUNDS).
실제 문제 글: dev/iss_0102_bad.txt(1/2 우주정거장 글, '햇빛을 모은다'·'배터리로 넘긴다')."""
import os, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer

fails = []
def ok(c, m):
    print(("✓ " if c else "✗ ") + m)
    c or fails.append(m)

chk = lambda t: writer.check_draft(t, "info", img=True)
iss = open(os.path.join(ROOT, "dev", "iss_0102_bad.txt"), encoding="utf-8").read()
m0 = writer.ai_metrics(iss)
ok(m0 is not None and m0["heads"] == 2, f"게이트가 잼: 문제 글 전 {m0}")

good = "[1] 태양전지 날개 8장과 발전량\n[2] 지구 그림자 35분과 배터리\n[3] 직류를 교류로 바꿨다가 다시 직류로 되돌릴 이유가 없으니 정거장 전체가 직류로 돌아갑니다."
calls = []
def caller(answers):
    def call(req):
        calls.append(req)
        return (answers[min(len(calls), len(answers)) - 1],)
    return call

calls.clear()
new, rec = writer.polish_draft(iss, caller([good, ""]), chk)
m1 = writer.ai_metrics(new)
ok(m1["band"] == "low" and m1["heads"] == 0 and not writer.head_verb_issues(new) and rec["rounds"] == 1,
   f"문제 글 후: {m1}, 윤문 {rec['rounds']}번, 기록 '{rec.get('ai')}'")
ok("## 태양전지 날개 8장과 발전량" in new and "## 지구 그림자 35분과 배터리" in new, "소제목이 명사구 표제로 바뀜")

calls.clear()
half = "[1] 태양전지 날개 8장과 발전량\n[2] 35분의 밤은 배터리로 넘긴다"
again = "[1] 지구 그림자 35분과 배터리"
new2, rec2 = writer.polish_draft(iss, caller([half, again]), chk)
ok(rec2["rounds"] == 2 and len(calls) == 2 and writer.ai_metrics(new2)["heads"] == 0, f"소제목이 남으면 한 번 더 윤문(두 번째 요청에 남은 소제목만): {rec2['rounds']}번")
ok("35분의 밤은 배터리로 넘긴다" in calls[1] and "햇빛을 모은다" not in calls[1], "두 번째 요청에는 남은 소제목만")

calls.clear()
stuck = "[1] 여객기보다 긴 날개로 햇빛을 모은다"
_n, rec3 = writer.polish_draft(iss, caller([stuck]), chk)
ok(len(calls) <= writer.POLISH_ROUNDS, f"최대 {writer.POLISH_ROUNDS}번에서 멈춤({len(calls)}번)")

for bad, why in (("날개로 햇빛을 모읍니다", "아직 문장"), ("날개와 배터리", "숫자 빠짐"), ("태양전지 날개 12장", "본문에 없는 숫자")):
    o = "35분의 밤은 배터리로 넘긴다" if why == "숫자 빠짐" else "여객기보다 긴 날개로 햇빛을 모은다"
    ok(bool(writer.head_line_ok(o, bad, writer.body_part(iss))), f"나쁜 소제목 고침은 원문 그대로: '{bad}'({why})")

e2 = "[본문 시작]\n# 시험\n\n첫 문장은 이렇습니다. 둘째 문장도 그렇습니다. 셋째 문장은 좋습니다. 넷째 문장도 좋습니다.\n\n가는 길입니다. 오는 길입니다. 먼 길입니다. 짧은 길입니다.\n\n## 1. 요약\n본문입니다.\n"
_w, n = writer.polish_find(e2)
ok(n["e2"] >= 1, "E-2: 같은 끝말이 4문장 넘게 이어지면 찾음")
f5 = "[본문 시작]\n# 시험\n\n전략적 함의가 있습니다. 실천적 기반을 봅니다. 구조적 문제를 봅니다.\n\n## 1. 요약\n본문입니다.\n"
_w, n = writer.polish_find(f5)
ok(n["f5"] == 3, "F-5: '~적 N' 추상 말이 세 번 넘으면 찾음")
_w, n = writer.polish_find(f5.replace("구조적 문제를 봅니다.", "목적 달성을 봅니다."))
ok(n["f5"] == 0, "F-5: 두 번까지·'목적' 같은 명사는 안 셈")
ok("절대 건드리지 않는 것" in writer.POLISH_SYSTEM and "문장 꼴 소제목" in writer.POLISH_SYSTEM, "윤문 지시문에 im-not-ai '절대 건드리지 않는 것'과 소제목 규칙")

for f in sorted(glob.glob(os.path.join(ROOT, "dev", "sample_gemini_*.md")))[:5]:
    t = open(f, encoding="utf-8").read()
    m = writer.ai_metrics(t)
    ok(m and writer.ai_gate_ok(m), f"견본 {os.path.basename(f)}: {m} → 게이트 통과(두 번째 윤문 없음)")

print("✓ AI 말투 시험 모두 통과" if not fails else f"✗ AI 말투 시험 {len(fails)}곳 실패")
sys.exit(1 if fails else 0)
