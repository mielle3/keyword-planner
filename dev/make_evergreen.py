"""허브 지속형 지식 주제 목록(command-center content/evergreen/topics.jsonl) → data/evergreen_naver.json.
아침 글 상시 2편(네이버)이 이 목록에서 점수 순으로 고름(호규상 2026-12-21 "확인 후 리스트업해서 매일 2개씩 그런 주제를 섞도록 할 것").
목록은 허브가 관리하고, 이 파일은 공개 사본(주제·검색어·소제목·확인할 출처만). 쓰는 법: python3 dev/make_evergreen.py [허브 topics.jsonl 경로]"""
import json, sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "command-center" / "content" / "evergreen" / "topics.jsonl")
keep = ("id", "cat", "sub", "title", "kw", "kws", "type", "outline", "src", "season", "score")
rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
out = [{k: r.get(k) for k in keep} for r in rows if r.get("ch") == "naver" and r.get("status") == "대기"]
# Daily ops E칸과 같은 순서: 허브 schedule.json의 배치 날짜 순(같은 날은 점수 순), 배치되지 않은 주제는 그 뒤 점수 순
sch = json.loads((src.parent / "schedule.json").read_text(encoding="utf-8")).get("days", {})
day = {x["id"]: d for d, xs in sch.items() for x in xs}
for r in out:
    r["day"] = day.get(r["id"], "")
out.sort(key=lambda r: (r["day"] or "9999", -(r.get("score") or 0), r.get("id") or ""))
dst = Path(__file__).resolve().parents[1] / "data" / "evergreen_naver.json"
dst.write_text(json.dumps({"from": "command-center content/evergreen/topics.jsonl", "count": len(out), "topics": out}, ensure_ascii=False, indent=0), encoding="utf-8")
print(dst, len(out))
