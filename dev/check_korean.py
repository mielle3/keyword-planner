"""처음부터 한국어로(허브 WRITING 8절 7항, 호규상 2027-01-02 "너의 AI번역투 자체가 영어를 기반으로 하는것 같은데 그걸 고치지 못하면 언제너나 이런 어색한 글을 쓸 수 밖에 없어").
① 초안 지시문 맨 앞에 본보기·한국어 자료 먼저·영어 틀 금지 ② 번역투 틀 검사 ③ 번역투 지수(im-not-ai metrics_v2 weighted_total 0.5·by 피동·겹친 피동, 사물 주어는 어색한 의인화만(허브 1/2 바로잡음)) → 고쳐 쓰기(MAJOR)."""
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
    ok(p.startswith(writer.TOP_RULES) and p.index("# 먼저 읽을 것: 처음부터 한국어로") < p.index("지침") and "어색한 사물 의인화" in p and "영어 문장을 옮겨 적지 않습니다" in p and "## 한국어 본보기" in p and "voice-profile 2~4절" in p and "0-3·0-5" in p, f"{st} 지시문 맨 앞(최상위 기준 바로 다음, 작가 지침보다 먼저): 본보기·한국어 자료 먼저·영어 틀 금지")
ok("처음부터 한국어로" not in writer.system_prompt("지침", "기억", True, "ent"), "연예 글은 따로(친구에게 들려주듯)")
writer.VOICE["text"] = "문장이 짧고 ~입니다로 끝냄"
ok("'내 문체 프로필'(사용자 본인 글)이 있으면 그것이 1순위 본보기" in writer.system_prompt("지침", "기억", True, "info"), "문체 프로필이 있으면 1순위 본보기로")
writer.VOICE["text"] = ""
ok(writer.system_prompt("지침", "기억", True, "info").count("# 먼저 읽을 것") == 1, "두 번 붙지 않음")

for bad in ("데이터가 환자 수가 줄었다고 말합니다.", "이 공식이 답을 안내합니다.", "정부의 지원의 대상은 청년입니다.", "신청서가 접수되어집니다.", "제도에 있어서 중요합니다."):
    ok(bool(writer.top_issues(bad)[1]), f"번역투 틀 잡음: {bad}")
for good in ("이 표가 보여 주는 내용은 세 가지입니다.", "위 표를 보면 금액이 늘었습니다.", "이 표는 세 가지 차이를 보여 줍니다.", "세 가지 차이를 표로 정리했습니다.", "정부 지원 대상은 청년입니다.", "신청서가 접수됩니다."):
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
    ok(writer.tr_gate_ok(mt), f"{os.path.basename(f)}: 번역투 지수 {mt['tr']} · {mt['trf'] or '겹친 피동 없음'}")

# 표본 본보기(허브 voice-profile 1절 분야 짝, 1/2 "해당 분야 표본 2~3편을 먼저 읽고")
for topic, st, want in (("우주정거장 태양광 전기", "info", ["02", "03"]), ("근로장려금 신청", "info", ["03", "04"]), ("겨울철 난방비 아끼기", "info", ["04", "01"]), ("소설 서평", "essay", ["01", "05"])):
    got = writer.sample_sections(st, topic)
    ps = writer.pick_samples(st, topic)
    ok(got == want and len(ps) == 3 and [p[0] for p in ps] == [want[0], want[0], want[1]], f"{topic}: 표본 분야 {got} · {len(ps)}편 {[p[1][:14] for p in ps]}")
    ok(all(p[2].split("\n")[0] in writer.system_prompt("지침", "기억", True, st, topic) for p in ps), f"{topic}: 표본 발췌가 지시문에 들어감")
p = writer.system_prompt("지침", "기억", True, "info", "햇빛 전기")
ok("학교 영어에서는 미래 시제 will을 be going to와 같은 뜻으로" in p and "전화벨이 울린다" in p and "한 문장까지" in p and "옮겨 적지 않" in p and "옛 맞춤법" in p and "결론이 첫 문장에" in p, "도입 본보기 1순위(호규상 1/2 문법 2)·못한 예·소개 문장 한 문장·보도자료 짜임 따르지 않음·옮겨 적지 않음·05는 호흡만")
print("✓ 한국어로 쓰기 시험 모두 통과" if not fails else f"✗ 한국어로 쓰기 시험 {len(fails)}곳 실패")
sys.exit(1 if fails else 0)
