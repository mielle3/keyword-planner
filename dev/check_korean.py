"""처음부터 한국어로(허브 WRITING 8절 7항, 호규상 2027-01-02 "너의 AI번역투 자체가 영어를 기반으로 하는것 같은데 그걸 고치지 못하면 언제너나 이런 어색한 글을 쓸 수 밖에 없어").
① 초안 지시문 맨 앞에 본보기·한국어 자료 먼저·영어 틀 금지 ② 번역투 틀 검사 ③ 번역투 지수(im-not-ai metrics_v2 weighted_total 0.5·사물 주어·by 피동·겹친 피동) → 고쳐 쓰기(MAJOR)."""
import os, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer

fails = []
def ok(c, m):
    print(("✓ " if c else "✗ ") + m)
    c or fails.append(m)

for st in ("info", "essay", "deal", "wp"):
    p = writer.system_prompt("지침", "기억", True, st)
    ok(p.startswith(writer.TOP_RULES) and p.index("# 먼저 읽을 것: 처음부터 한국어로") < p.index("지침") and "사물이 주어인 문장" in p and "영어 문장을 옮겨 적지 않습니다" in p, f"{st} 지시문 맨 앞(최상위 기준 바로 다음, 작가 지침보다 먼저): 본보기·한국어 자료 먼저·영어 틀 금지")
ok("처음부터 한국어로" not in writer.system_prompt("지침", "기억", True, "ent"), "연예 글은 따로(친구에게 들려주듯)")
writer.VOICE["text"] = "문장이 짧고 ~입니다로 끝냄"
ok("1순위 본보기는 맨 아래 '내 문체 프로필'" in writer.system_prompt("지침", "기억", True, "info"), "문체 프로필이 있으면 1순위 본보기로")
writer.VOICE["text"] = ""
ok(writer.system_prompt("지침", "기억", True, "info").count("# 먼저 읽을 것") == 1, "두 번 붙지 않음")

for bad in ("이 표는 세 가지 차이를 보여 줍니다.", "정부의 지원의 대상은 청년입니다.", "신청서가 접수되어집니다.", "제도에 있어서 중요합니다."):
    ok(bool(writer.top_issues(bad)[1]), f"번역투 틀 잡음: {bad}")
for good in ("세 가지 차이를 표로 정리했습니다.", "정부 지원 대상은 청년입니다.", "신청서가 접수됩니다."):
    ok(not writer.top_issues(good)[1], f"바른 문장은 통과: {good}")
ok("번역투 없음" in writer.MAJOR and "번역투 지수" in writer.MAJOR, "번역투 검사에 걸리면 고쳐 쓰기(MAJOR)")

base = "[본문 시작]\n# 시험\n\n아침에 고지서를 받아 든 사람은 금액부터 봅니다. 그 금액이 어떻게 나왔는지 알면 다음 달도 미리 셈할 수 있습니다.\n\n## 1. 계산 방법\n"
dbl = base + "매달 다시 계산되어진 금액이 나옵니다. 해마다 잊혀진 기준을 다시 봅니다.\n"  # metrics_v2는 '되어진·잊혀진'꼴만 셈('되어집니다'는 위 번역투 틀 검사가 잡음)
m = writer.ai_metrics(dbl)
ok(m and "겹친 피동" in m["trf"] and not writer.tr_gate_ok(m), f"겹친 피동이 있으면 지수 게이트에서 걸림: {m}")
q = base + "작품 「씌여진 영화, 씌여질 역사」를 냈습니다.\n"
ok(writer.tr_gate_ok(writer.ai_metrics(q)), "따옴표 안 작품 제목은 안 셈(「씌여진 영화」)")

rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "dev", "sample_gemini_*.md")))[:5] + [os.path.join(ROOT, "dev", "iss_0102_bad.txt")]:
    t = open(f, encoding="utf-8").read()
    mt = writer.ai_metrics(t)
    rows.append((os.path.basename(f), mt["tr"]))
    ok(writer.tr_gate_ok(mt), f"{os.path.basename(f)}: 번역투 지수 {mt['tr']} · {mt['trf'] or '사물 주어·겹친 피동 없음'}")

print("✓ 한국어로 쓰기 시험 모두 통과" if not fails else f"✗ 한국어로 쓰기 시험 {len(fails)}곳 실패")
sys.exit(1 if fails else 0)
