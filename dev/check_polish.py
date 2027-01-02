#!/usr/bin/env python3
"""윤문 시험(호규상 2026-12-31 "고민하고 적용할 것은 적용할 것", 허브 WRITING.md 8절). AI는 부르지 않고, 12/31 실제 AI(구독 CLI)가 돌려준 답(dev/polish_answers.json)으로
견본 7편의 윤문 전후를 대조한다: 사실·표·그림 자리·소제목 변화 0, 예고 문장 0. 나쁜 답·실패·취소도 본다."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import writer as w  # noqa: E402
FAIL = []
def ok(c, m):
    if not c: FAIL.append(m)
ANS = json.load(open("dev/polish_answers.json", encoding="utf-8"))
total = 0
for f, (style, ans) in ANS.items():
    t = w.top_fix(w.local_fix(open(f, encoding="utf-8").read()))
    chk = lambda x: w.check_draft(x, style, img=True)
    n, rec = w.polish_draft(t, lambda u: (ans, [], "시험"), chk)
    total += rec["fixed"]
    ok(rec["fixed"] > 0, f"{f}: 윤문이 들어감 {rec}")
    ok(w.compare_facts(w.extract_facts(t), n) == ([], []), f"{f}: 사실 그대로")
    keep = lambda x: [l for l in x.split("\n") if re.match(r"\s*(?:[|\[#■※]|~~~)", l) or "http" in l]
    ok(keep(t) == keep(n), f"{f}: 표·그림 자리·소제목·링크 그대로")
    e = w._body_bounds(t)[1]; e2 = w._body_bounds(n)[1]
    ok(t[e:] == n[e2:], f"{f}: 본문 뒤(자료·지시문·태그) 글자까지 그대로")
    ok(w.polish_find(n)[1]["preview"] == 0, f"{f}: 예고 문장 0건")
    ok(chk(n)["passed"] >= chk(t)["passed"] and w.body_chars(n) >= w.body_chars(t) * 0.9, f"{f}: 양식 검사·분량")
D = """[본문 시작]

고지서를 받으면 금액부터 보게 됩니다. 이 글에서는 신청 방법과 한도를 차례로 정리했습니다.

## 1. 신청
본문에서도 이 글에서는 서류를 차례로 정리했습니다.
기준은 총급여가 아니라 종합소득금액입니다. 마감은 12월 31일까지입니다.
상품이 아니라 계좌가 기준입니다. 서류는 미리 챙기시는 편이 안전합니다.
> ▪ 준비물: 신분증은 가져가시는 편이 좋습니다. 최대 30만 원까지 받을 수 있습니다.

| 구분 | 금액 |
| 가 | 30만 원 |

■ 참고한 공식 자료
- 국세청: https://nts.go.kr/a
"""
u = w._polish_units(D)
ok([x[2] for x in u] == ["본문에서도 이 글에서는 서류를 차례로 정리했습니다.", "상품이 아니라 계좌가 기준입니다.", "신분증은 가져가시는 편이 좋습니다."], f"걸린 문장만 보냄: {[x[2] for x in u]}")
ok("국세청" not in w.polish_request(D) and "| 가" not in w.polish_request(D), "표·자료는 보내지 않음")
n, d, b = w.polish_apply(D, "[1] 삭제\n[2] 상품이 아니라 계좌가 기준입니다.\n[3] 신분증은 가져가시길 권합니다.\n[9] 없는 번호입니다.")
ok(d == 2 and not b and n == D.replace("본문에서도 이 글에서는 서류를 차례로 정리했습니다.\n", "").replace("가져가시는 편이 좋습니다", "가져가시길 권합니다"), f"고친 문장만 바뀜 {d} {b}")
for old, bad in (("한도는 600만 원으로 이어집니다.", "한도는 900만 원입니다."), ("일부 가구만 받는다는 뜻입니다.", "가구가 받습니다."), ("결국 최대 5년까지 됩니다.", "5년 됩니다."),
                 ("결국 신청하지 않으면 받지 못합니다.", "신청하면 받습니다."), ("결국 'KB 연금'이 기준입니다.", "'NH 연금'이 기준입니다."), ("결국 신청이 먼저입니다.", "신청이 먼저예요."),
                 ("결국 신청이 먼저입니다.", "봄바람 같은 설렘으로 골목 카페 풍경까지 담은 신청이 먼저입니다."), ("기준은 총급여가 아니라 종합소득금액입니다.", "기준은 종합소득금액입니다."),
                 ("6곳을 차례로 담았습니다.", "들를 곳은 6곳을 꼽습니다."), ("결국 신청이 먼저입니다.", "신청이 먼저다."), ("신고하면 개선에 보탬이 됩니다.", "신고하면 개선으로 이어집니다."), ("다른 답을 발견했다면 신고해 두는 편이 좋습니다.", "다른 답을 발견했다면 신고해 주세요. 신고해 두면 좋습니다."),
                 ("결국 신청이 먼저입니다.", "신청 — 먼저입니다."), ("결국 신청이 먼저입니다.", "신청이 도움이 됩니다.")):
    ok(w.polish_line_ok(old, bad, ""), f"되돌려야 할 답: {old} → {bad}")
ok(not w.polish_find(D.split("## 1.")[0])[1]["preview"], "도입 끝 글 소개 한 문장은 둠(허브 8절 2항 bddfa74, 호규상 1/2 문법 2)")
ok(w.polish_find(D)[1]["preview"] == 1, "두 번째 글 소개 문장(본문 속)은 걸림")
ok(w.polish_line_ok("이 글에서는 6곳을 차례로 담았습니다.", "", "다른 글"), "그 문장에만 있는 숫자는 지우지 못함")
ok("6곳" in w.polish_request("[본문 시작]\n\n길은 짧습니다.\n\n## 1. 길\n이 글에서는 6곳을 차례로 담았습니다. 길은 짧습니다.\n"), "꼭 남길 값을 요청문에 적음")
chk = lambda x: w.check_draft(x, "info", img=True)
def boom(_u): raise w.WriterError("한도")
n, rec = w.polish_draft(D, boom, chk); ok(n == D and "한도" in rec["note"], "실패해도 초안 그대로")
def stop(_u): raise w.DraftCancelled("취소")
try: w.polish_draft(D, stop, chk); ok(False, "취소는 그대로 올림")
except w.DraftCancelled: pass
called = []
clean = "[본문 시작]\n\n고지서를 받으면 금액부터 보게 됩니다.\n"
n, rec = w.polish_draft(clean, lambda u: called.append(u), chk); ok(n == clean and not called, "고칠 곳이 없으면 AI를 부르지 않음")
it = lambda s, st="info", img=True: [x["ok"] for x in w.check_draft(s, st, img=img)["items"] if x["name"].startswith("AI 말투 되풀이")]
ok(it(D) == [False] and it(clean) == [True] and not it(D, img=False) and not it(D, "ent"), "표시는 새로 쓴 초안에만, 연예 글 제외")
ok(w.polish_find("[본문 시작]\n\n광고, 신고, 하지만, 그대로입니다. 산책로가 바다로 이어집니다. 뿐만 아니라 가깝습니다. \"결국 이겼다.\"라고 했습니다.\n")[0] == {}, "멀쩡한 문장은 안 잡음")
for g in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md"):
    s = open(g, encoding="utf-8").read()
    ok(("예고 문장" in s or "글을 소개하는 문장" in s or "이 글에서 다룰 것" in s) and "되풀이를 막는 꼴" in s, f"{g}: 8절 2·3번")
    ok(not re.search(r"편이 안전합니다'처럼|위해 정리했습니다'\)", s), f"{g}: 권하는 예에서 뺌")
for old, new in (("마당에 들어가지 않으시는 편이 좋습니다.", "마당에 들어가지 않아야 합니다."), ("넣을 금액을 정하시는 편이 안전합니다.", "넣을 금액을 정해 보시길 권합니다.")):
    ok(not w.polish_line_ok(old, new, ""), f"바로 말하기·권하기 둘 다 받음(문맥대로, 호규상 12/31): {new}")
if FAIL:
    print(f"✗ 윤문 시험 {len(FAIL)}건 실패"); [print("  ✕", x) for x in FAIL]; sys.exit(1)
print(f"✓ 윤문 시험 통과(견본 {len(ANS)}편 {total}문장 고침, 사실·표·그림 자리 변화 0, 예고 문장 0)")
