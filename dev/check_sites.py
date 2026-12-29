"""홈페이지 글감 → 이을 쪽 대조(손으로 돌림, 인터넷 필요): 쪽이 열리는지, 그 주제 낱말이 본문에 몇 번 나오는지.
data/naver_sites.json에 글감을 더하기 전에 돌려, 낱말이 거의 없는 쪽은 본문을 읽고 정한다(2026-12-29: 분야가 비슷하다고 이었더니 '손익계산서'·'표준점수'처럼 그 말이 한 번도 없는 쪽이 많았음).
실행: python3 dev/check_sites.py"""
import html, json, re, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data"
kw = {t["id"]: t["kw"] for t in json.loads((D / "evergreen_naver.json").read_text(encoding="utf-8"))["topics"]}
pages = [p for s in json.loads((D / "naver_sites.json").read_text(encoding="utf-8"))["sites"] for p in s["pages"]]


def text(p):
    try:
        r = urllib.request.Request(urllib.parse.quote(p["url"], safe=":/%"), headers={"User-Agent": "Mozilla/5.0"})
        b = urllib.request.urlopen(r, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        return None, str(e)
    b = re.sub(r"<script.*?</script>|<style.*?</style>|<nav.*?</nav>|<footer.*?</footer>", "", b, flags=re.S)
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", " ", b))), ""


fail = 0
with ThreadPoolExecutor(6) as ex:
    for p, (t, err) in zip(pages, ex.map(text, pages)):
        fail += t is None
        print(("✗ " + err if t is None else "✓"), urllib.parse.unquote(p["url"]), "|", " · ".join(f"{kw[i]} {[(t or '').count(w) for w in kw[i].split()]}" for i in p["ids"]))
print(f"쪽 {len(pages)}개 · 안 열림 {fail}")
sys.exit(1 if fail else 0)
