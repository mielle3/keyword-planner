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
# naver blog의 정보·읽을거리 그림 공통 문장(BASE, 비공개 저장소라 PC가 직접 못 읽음)을 옮긴 사본이 원천과 같은지(띠 높이만 허브 값)
nb = os.path.join(os.path.dirname(ROOT), "naver-blog", "scripts", "prompt_base.py")
if os.path.exists(nb):
    import importlib.util
    sys.dont_write_bytecode = True  # naver-blog 저장소에 .pyc를 남기지 않음(그 저장소가 __pycache__를 추적함 → pull이 막혔음)
    _s = importlib.util.spec_from_file_location("prompt_base", nb); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
    _want = _m.BASE.strip().replace(*writer.NB_BASE_BAND)
    for a, b in writer.BASE_OWN_EDITS:  # 우리가 정한 차이(2026-12-17 슬림 띠·겨자 띠·하단 여백)만 적용해 대조
        _want = _want.replace(a, b)
    if _want not in writer.IMAGE_CONCEPT:
        print("✗ naver-blog scripts/prompt_base.py BASE가 바뀜 — writer.IMAGE_CONCEPT의 BASE 사본을 새로 옮기고 RULES_VER를 올릴 것")
        sys.exit(1)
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
