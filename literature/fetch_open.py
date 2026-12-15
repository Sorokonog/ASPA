"""Cache external PDFs for local reading. Run with Python 3.9+."""
import concurrent.futures
import pathlib
import re
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
CACHE = ROOT / "local"


def download(item):
    key, url = item
    target = CACHE / (key + ".pdf")
    if target.exists() or (ROOT / "pdf" / target.name).exists():
        return key + " — уже сохранено"
    try:
        with urllib.request.urlopen(url, timeout=120) as response:
            data = response.read(100_000_001)
        if len(data) > 100_000_000 or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-4096:]:
            return f"{key} — проверить вручную {url}"
        with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            tmp.write(data)
        pathlib.Path(tmp.name).replace(target)
        return key + " — сохранено"
    except OSError as exc:
        return f"{key} — {exc} {url}"


def sources():
    for entry in (ROOT / "references.bib").read_text(encoding="utf-8").split("@"):
        key = re.match(r"\w+\{(Aspa\d+),", entry)
        link = re.search(r"url = \{(https://[^}]+)\}", entry)
        if key and link and re.search(r"(?:ypir\.lib\.yamaguchi-u\.ac\.jp/un/\d+/files/\d+|petit\.lib\.yamaguchi-u\.ac\.jp/\d+/files/\d+|(?:repository\.gatech\.edu|eldorado\.tu-dortmund\.de)/server/api/core/bitstreams/[\da-f-]+/content|cyber\.bibl\.u-szeged\.hu/index\.php/actcybern/article/download/\d+/\d+|\.pdf|/_pdf(?:/-char/ja)?|/pdf(?:/[^?]+)?)(?:[?#]|$)", link[1], re.I):
            yield key[1], link[1]


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for message in pool.map(download, sources()):
            print(message)
