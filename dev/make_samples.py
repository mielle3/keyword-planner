"""허브 style-samples/korean-prose-samples.md · content/voice-profile.md → style_samples.json(맨 위 파일 = PC 업데이트가 복사함).
호규상 2027-01-02 "앞으로 모든 섹션은 글을 쓰기 전에 이 문서의 0장 요약 가이드와 해당 분야 표본 2~3편을 먼저 읽고 작성해라."
허브 판이 바뀌면 다시 돌린다: python3 dev/make_samples.py [허브 경로]"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), "command-center")
sp = open(os.path.join(HUB, "style-samples", "korean-prose-samples.md"), encoding="utf-8").read()
vp = open(os.path.join(HUB, "content", "voice-profile.md"), encoding="utf-8").read()

def block(text, start, stop):
    i = text.index(start); j = text.find(stop, i + len(start))
    return text[i:j if j > 0 else None].strip()

out = {"guide": block(sp, "### 0-3.", "### 0-4.") + "\n\n" + block(sp, "### 0-5.", "### 0-6."),
       "voice": block(vp, "## 2.", "## 5."), "sections": {}}
for sec in ("01", "02", "03", "04", "05"):
    part = block(sp, f"# {sec}.", f"# {int(sec) + 1:02d}." if sec != "05" else "## 부록")
    items = []
    for m in re.finditer(r"(?ms)^### (\d-\d+)\. (.+?)\n(.*?)(?=^### |\Z)", part):
        ex = re.search(r"- 원문 발췌:\n((?:\s*>.*\n?)+)", m.group(3))
        if not ex:
            continue
        paras = [re.sub(r"^\s*>\s?", "", l).strip() for l in ex.group(1).split("\n")]
        txt = "\n".join(p for p in paras if p)
        first = txt.split("\n")[0][:300]  # 첫 문단 한두 개만(호흡·말 순서 본보기, 지시문 길이)
        second = txt.split("\n")[1][:300] if "\n" in txt else ""
        items.append({"id": m.group(1), "title": m.group(2).strip(), "text": (first + ("\n" + second if second else "")).strip()})
    out["sections"][sec] = items
out["src"] = "허브 command-center style-samples/korean-prose-samples.md · content/voice-profile.md"
json.dump(out, open(os.path.join(ROOT, "style_samples.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in out["sections"].items()}, len(json.dumps(out, ensure_ascii=False)))
