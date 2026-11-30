#!/usr/bin/env python3
"""rules.json 만들기/검사: 글을 쓸 때 PC가 저장소에서 읽어 오는 규칙(그림 틀·그림 내용·그림 포맷·대표 그림·배색·작가 지침 지문).
원천은 writer.py 상수와 writer_guide*.md 하나뿐이고, rules.json은 이 스크립트가 만든다(손으로 고치지 않음).
  python3 dev/make_rules.py          # rules.json 다시 만듦
  python3 dev/make_rules.py --check  # rules.json이 지금 원천과 같은지(다르면 종료 코드 1) — stop_gate가 돌림
규칙 문장·배색·지침을 바꿨으면 writer.RULES_VER를 올리고 이 스크립트를 돌린 뒤 rules.json과 함께 올린다.
그러면 판 올림 없이 PC가 다음 글부터 새 규칙을 쓴다(호규상 2026-11-30)."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402

path = os.path.join(ROOT, "rules.json")
new = json.dumps(writer.rules_snapshot(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
if "--check" in sys.argv:
    try:
        old = open(path, encoding="utf-8").read()
    except OSError:
        old = ""
    if old != new:
        try:
            ov = json.loads(old).get("rules_ver") if old else None
        except ValueError:
            ov = None
        print(f"✗ rules.json이 writer.py·지침과 다름 — python3 dev/make_rules.py로 다시 만들 것" +
              (" (규칙이 바뀌었는데 RULES_VER가 그대로: writer.RULES_VER도 올릴 것)" if ov == writer.RULES_VER else ""))
        sys.exit(1)
    print(f"✓ rules.json = writer.py·지침 (판 {writer.RULES_VER})")
else:
    open(path, "w", encoding="utf-8").write(new)
    print(f"rules.json 만듦 (판 {writer.RULES_VER}, {len(new):,}자)")
