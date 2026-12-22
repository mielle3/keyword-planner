"""서론 시험(호규상 2026-12-22 "왜 이런 글이 필요하며 어떤 상황이나 인과관계로 이런 것을 알 필요가 있으니 한 번 알아보자 그런 식의 도입부가 항상 필요"):
지침 4종·요청문·상시 주제 안내에 '먼저 왜 알아야 하는지'가 있고, 검사가 바로 본론(파레토 '## 1. 기원과 명명 역사')을 잡는지. 실행: python3 dev/check_intro.py"""
import datetime, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402

fail = 0
def ok(c, name):
    global fail
    print(("✓ " if c else "✗ ") + name)
    fail += 0 if c else 1

for f in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md"):
    g = open(os.path.join(ROOT, f), encoding="utf-8").read()
    ok("왜 이 글이 필요한지" in g and "모르면 생기는 일" in g, f"{f}: 서론에서 먼저 왜 이 글이 필요한지")
st = writer.Store(tempfile.mkdtemp())
r = writer.manual_prompt(st, {}, {"keyword": "파레토 법칙", "id": "x", "brief": {}, "metrics": {}, "src": {}}, [], datetime.date(2026, 12, 22))
ok("왜 이 글이 필요한지" in r["full"] and "정의·연도·숫자로 시작 금지" in r["full"] and "글감을 소개하는 구체적 사실" not in r["full"], "요청문: 서론 첫 문단은 왜 이 글이 필요한지(정의·연도로 시작 금지)")
src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
ok("본론 소제목 흐름" in src and "왜 이 지식을 알아야 하는지" in src, "상시 주제 안내: 소제목 흐름은 본론, 서론에서 먼저 왜 알아야 하는지")

bad = "[본문 시작]\n# 파레토 법칙\n\n## 1. 파레토 법칙의 기원과 명명 역사\n파레토 법칙의 출발점은 1896년입니다.\n"
bad2 = "[본문 시작]\n# 파레토 법칙\n\n파레토 법칙은 20%가 80%를 만든다는 경험칙입니다. 1896년에 나왔습니다.\n\n## 1. 파레토 법칙의 기원과 명명 역사\n본문입니다.\n"
good = ("[본문 시작]\n# 파레토 법칙\n\n회의에서 '결국 고객 20%가 매출 80%를 만든다'는 말을 한 번쯤 듣습니다. 이 숫자를 그대로 믿고 나머지 고객을 소홀히 하면 오히려 손해를 볼 수 있습니다. "
        "어디서 나온 숫자인지, 언제 맞고 언제 틀리는지 알면 판단이 쉬워집니다.\n\n## 1. 파레토 법칙의 기원과 명명 역사\n본문입니다.\n")
ok(writer.intro_issue(bad) and writer.intro_issue(bad2) and not writer.intro_issue(good), "검사: 서론 없이·짧은 서론 뒤 '기원과 명명 역사'로 바로 시작 → 실패, 왜 알아야 하는지 서론 → 통과")
olds = ("첫 문장에는 글의 핵심 사실(숫자·순위·날짜)을 먼저", "3~4문장: 글감 소개", "결론·핵심 답 먼저)", "첫 문장이 답: 도입 첫 문장", "첫 문장은 글감을 소개하는 구체적 사실", "- 문단의 첫 문장에 그 문단의 답")
left = [(f, o) for f in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md", "rules.json") for o in olds if o in open(os.path.join(ROOT, f), encoding="utf-8").read()]
ok(not left, f"새 서론 규칙과 반대인 옛 문장이 지침에 없음 {left or ''}")
c = writer.check_draft(bad, "info")
ok(any(x["name"].startswith("서론: 바로 본론 아님") and not x["ok"] for x in c["items"]) and "서론: 바로 본론 아님" in writer.MAJOR, "검사 항목에 들어가고 고쳐 쓰기 대상(MAJOR)")
ok(not any(x["name"].startswith("서론") for x in writer.check_draft(bad, "ent")["items"]), "연예 글은 서론 검사 안 함(장면 한 줄로 바로 소식)")
for f in sorted(os.listdir(os.path.join(ROOT, "dev"))):
    if f == "sample_gemini_info_cover.md":  # 정의로 여는 옛 꼴("에너지캐시백은 … 제도입니다") → 걸려야 함
        ok("정의·연도·숫자로 시작" in writer.intro_issue(open(os.path.join(ROOT, "dev", f), encoding="utf-8").read()), f"견본 {f}: 정의로 시작 → 걸림")
    elif f.endswith(".md"):
        ok(not writer.intro_issue(open(os.path.join(ROOT, "dev", f), encoding="utf-8").read()), f"견본 {f}: 서론 검사 통과")
print("✓ 서론 시험 모두 통과" if not fail else f"✗ 서론 시험 {fail}곳 실패")
sys.exit(1 if fail else 0)
