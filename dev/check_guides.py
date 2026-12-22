"""배포 전 점검: 작가 지침 3종의 예전 판이 모두 자동 교체 목록(writer.OLD_*_GUIDES)에 들어 있는지.

쓰는 법(저장소 맨 위에서):  python3 dev/check_guides.py
- 지침을 고쳐 커밋하기 전에 돌리면, 지금 커밋된 판(HEAD)과 그 전 모든 판이 목록에 있는지 본다.
- 빠진 판이 있으면 넣어야 할 지문(writer.guide_fingerprint 값)을 보여 주고 1로 끝난다.
- 지문은 반드시 writer.guide_fingerprint로 계산한다(2026-11-29: 파일 원본 그대로 해시를 넣어 v175~v177 지침이 PC에서 교체되지 않았음).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import writer  # noqa: E402

bad = 0
for f, s in (("writer_guide.md", writer.OLD_DEFAULT_GUIDES), ("writer_guide_essay.md", writer.OLD_ESSAY_GUIDES),
             ("writer_guide_deal.md", writer.OLD_DEAL_GUIDES), ("writer_guide_wp.md", writer.OLD_WP_GUIDES), ("writer_guide_ent.md", writer.OLD_ENT_GUIDES)):
    now = writer.guide_fingerprint((ROOT / f).read_text(encoding="utf-8"))
    revs = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%h", "--", f], capture_output=True, text=True).stdout.split()
    miss = []
    for r in revs:
        fp = writer.guide_fingerprint(subprocess.run(["git", "-C", str(ROOT), "show", f"{r}:{f}"], capture_output=True).stdout.decode("utf-8"))
        if fp != now and fp not in s:
            miss.append((r, fp))
    if now in s:
        print(f"✗ {f}: 지금 판이 교체 목록에 들어 있음(업데이트하면 계속 덮어씀)")
        bad += 1
    for r, fp in miss:
        print(f"✗ {f}: {r} 판이 교체 목록에 없음 → \"{fp}\"")
        bad += 1
    if not miss and now not in s:
        print(f"✓ {f}: 예전 판 {len(revs)}개 모두 교체 목록에 있음")
sys.exit(1 if bad else 0)
