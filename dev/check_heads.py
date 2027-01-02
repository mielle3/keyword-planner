"""소제목 명사형 시험(허브 WRITING 7절 나 "소제목은 명사형 표제로 쓴다", 호규상 2027-01-02 "소제목 문장이 여전히 어색하구나 햇빛을 모은다...?? 이상하지 않아?").
'~모은다·~넘긴다' 같은 문장 꼴 소제목을 잡고, '바다'·명사구 소제목과 견본 원고는 통과하는지. 실행: python3 dev/check_heads.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402

fail = 0
def ok(c, name):
    global fail
    print(("✓ " if c else "✗ ") + name)
    fail += 0 if c else 1

bad = ("[본문 시작]\n# 우주정거장 전기\n\n서론 한 문장입니다. 서론 두 문장입니다.\n\n## 여객기보다 긴 날개로 햇빛을 모은다\n본문입니다.\n"
       "## 35분의 밤은 배터리로 넘긴다\n본문입니다.\n■ 전력 삼각형에서 공식이 나온다\n본문입니다.\n### 두 문제를 나란히 본다\n본문입니다.\n")
good = ("[본문 시작]\n# 제목\n\n서론입니다.\n\n## 1. 동해 바다 해돋이 명소\n## 2. 신청 방법과 필요 서류\n## 3. 20 대 80이 나타나는 이유\n■ 정리\n"
        "~~~\nA top band reads \"햇빛을 모은다\".\n~~~\n")
hv = writer.head_verb_issues(bad)
ok(len(hv) == 4, f"문장 꼴 소제목 4개를 잡음 {hv}")
ok(not writer.head_verb_issues(good), "명사구·'바다'·그림 지시문 속 글자는 통과")
c = writer.check_draft(bad, "info", img=True)
ok(any(x["name"].startswith("소제목: 명사형 표제") and not x["ok"] for x in c["items"]) and "소제목: 명사형 표제" in writer.MAJOR, "새 초안 검사 항목에 들어가고 고쳐 쓰기 대상(MAJOR)")
ok(not any(x["name"].startswith("소제목: 명사형") for x in writer.check_draft(bad, "info")["items"]), "이미 쓴 초안(img=False)은 검사하지 않음")
ok(not any(x["name"].startswith("소제목: 명사형") for x in writer.check_draft(bad, "ent", img=True)["items"]), "연예 글은 검사하지 않음")
for f in sorted(os.listdir(os.path.join(ROOT, "dev"))):
    if f.endswith(".md"):
        ok(not writer.head_verb_issues(open(os.path.join(ROOT, "dev", f), encoding="utf-8").read()), f"견본 {f}: 통과")
print("✓ 소제목 시험 모두 통과" if not fail else f"✗ 소제목 시험 {fail}곳 실패")
sys.exit(1 if fail else 0)
