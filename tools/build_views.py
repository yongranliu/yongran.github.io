"""给“回忆 / 放映 / 片架”三种看法准备素材，写到 assets/views/。

python3 tools/build_views.py      需要 Pillow 和 node（读 app.js 里逐部挑好的画面）
只重做变过的图：换电脑、换 Pillow 版本都不会产生多余的改动。
"""
import colorsys
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/views"
COLS = 14
CREAM, DARK = (255, 248, 234), (43, 33, 24)
MAX_STOPS = 14  # 旅程里最多停这么多部，再多一首歌就走不完了


def read(path, default):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def write(path, value):
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if not path.exists() or path.read_text("utf-8") != text:
        path.write_text(text, "utf-8")


def chosen_art():
    js = (ROOT / "app.js").read_text("utf-8")
    code = js[js.index("const DETAIL_ART="):js.index("function featuredStories")] + js[js.index("const SCENES="):].split("\n")[0]
    code += ";console.log(JSON.stringify({D:DETAIL_ART,F:FEATURE_STORIES,S:SCENES}))"
    got = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    art = {f["id"]: f["image"] for f in got["F"]}
    art.update({int(k): v["image"] for k, v in got["D"].items()})
    return art, {int(k): v for k, v in got["S"].items()}


def contrast(a, b):
    def lum(c):
        f = [x / 255 / 12.92 if x / 255 <= .03928 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + .05) / (b + .05)


def spine(path):
    """书脊颜色取自封面；字和底色至少 4.6:1。"""
    def tame(c, lo, hi, smax):
        h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in c])
        return tuple(255 * x for x in colorsys.hls_to_rgb(h, min(hi, max(lo, l)), min(smax, s)))
    hexa = lambda c: "#%02x%02x%02x" % tuple(int(round(x)) for x in c)
    small = Image.open(path).convert("RGB").resize((60, 84)).quantize(10, Image.MEDIANCUT).convert("RGB")
    best = []
    for n, c in small.getcolors(6000):
        _, l, s = colorsys.rgb_to_hls(*[x / 255 for x in c])
        best.append((n ** .55 * (.12 + (1 - abs(2 * l - 1)) * s), c))
    best.sort(reverse=True)
    a = tame(best[0][1], .24, .6, .62)
    b = tame(max(best[1:] or best, key=lambda x: x[0] * .02 + sum(abs(p - q) for p, q in zip(x[1], a)) / 300)[1], .3, .86, .75)
    ink = CREAM if contrast(a, CREAM) >= contrast(a, DARK) else DARK
    for _ in range(12):
        if contrast(a, ink) >= 4.6:
            break
        a = tuple(x * .93 for x in a) if ink == CREAM else tuple(x + (255 - x) * .08 for x in a)
    h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in a])
    return dict(ca=hexa(a), cb=hexa(b), ci=hexa(ink), ch=round(h * 360), cs=round(s, 2), cl=round(l, 2))


def main():
    (OUT / "m").mkdir(parents=True, exist_ok=True)
    art, scenes = chosen_art()
    meta = read(ROOT / "metadata.json", {})
    old = {f["id"]: f for f in read(OUT / "films.json", [])}
    films = []
    for r in read(ROOT / "data.json", {})["records"]:
        i, m, s = r["id"], meta.get(str(r["id"]), {}), scenes.get(r["id"]) or [50, 20, 50]
        cover = r.get("cover") or ""
        wide = next((p for p in (art.get(i), f"assets/scene/{i}.webp", r.get("art"), cover) if p and (ROOT / p).exists()), None)
        if not wide or not (ROOT / cover).is_file():
            print("缺图，先跳过：", i, r["title"])
            continue
        f = dict(id=i, t=r["title"], d=m.get("date") or r.get("date") or "", s=r["status"], r=r.get("rating") or 0, c=r.get("comment") or "",
                 p=wide, cv=r.get("art") if r.get("art") and (ROOT / r["art"]).exists() else cover, fx=49 if i == 326895 else s[2], fy=s[1],
                 ep=r.get("episodes") or int(m.get("eps") or 0), pl=m.get("platform") or "TV")
        o = old.get(i, {})
        same = ("w", "h", "k", "ca", "cb", "ci", "ch", "cs", "cl")
        if o.get("p") == wide and o.get("cv") == f["cv"] and all(k in o for k in same):
            f.update({k: o[k] for k in same})
        else:
            im = Image.open(ROOT / wide).convert("RGB")
            f.update(w=im.width, h=im.height, k="%02x%02x%02x" % im.resize((1, 1), Image.BOX).getpixel((0, 0)), **spine(ROOT / cover))
        films.append(f)
    films.sort(key=lambda x: (x["d"] or "9999", x["id"]))

    # 胶片格和占位小图：排列或画面变了才重拼
    sign = hashlib.sha1(json.dumps([[f["id"], f["p"], f["fx"], f["fy"]] for f in films]).encode()).hexdigest()
    prev = read(OUT / "memory.json", {})
    if prev.get("sign") != sign or not all((OUT / n).exists() for n in ("frames.webp", "sheet.webp")):
        rows = -(-len(films) // COLS)
        frames, sheet = Image.new("RGB", (COLS * 256, rows * 144)), Image.new("RGB", (COLS * 160, rows * 90))

        def cells(f):
            im = Image.open(ROOT / f["p"]).convert("RGB")
            w, h = im.size
            cw, ch = (h * 16 / 9, h) if w / h > 16 / 9 else (w, w * 9 / 16)
            l, t = (w - cw) * f["fx"] / 100, (h - ch) * f["fy"] / 100
            return im.resize((160, 90), Image.LANCZOS), im.resize((256, 144), Image.LANCZOS, box=(l, t, l + cw, t + ch))

        with ThreadPoolExecutor() as pool:
            for n, (a, b) in enumerate(pool.map(cells, films)):
                sheet.paste(a, (n % COLS * 160, n // COLS * 90))
                frames.paste(b, (n % COLS * 256, n // COLS * 144))
        frames.save(OUT / "frames.webp", quality=66, method=5)
        sheet.save(OUT / "sheet.webp", quality=55, method=5)
        print("重拼了胶片：", len(films))

    # 回忆：看过的，加上打过分的；分最高的几部会停下来
    was = {m["id"]: m for m in prev.get("m", [])}
    seen = [(n, f) for n, f in enumerate(films) if f["s"] == 2 or f["r"]]
    big = {f["id"] for f in sorted((f for _, f in seen if f["r"] >= 9), key=lambda f: -f["r"])[:MAX_STOPS]}
    memory = []
    for n, f in seen:
        i, b = f["id"], int(f["id"] in big)
        file, o = OUT / f"m/{i}.webp", was.get(i, {})
        if file.exists() and o.get("p") == f["p"] and o.get("b") == b:
            w, h = o["w"], o["h"]
        else:
            im = Image.open(ROOT / f["p"]).convert("RGB")
            im.thumbnail((1700, 1000) if b else (900, 620), Image.LANCZOS)
            im.save(file, quality=84 if b else 78, method=5)
            w, h = im.size
        memory.append(dict(id=i, t=f["t"], d=f["d"], s=f["s"], r=f["r"], c=f["c"], p=f["p"], w=w, h=h, n=n, b=b, z=int((OUT / f"m/{i}-d.webp").exists())))
    keep = {str(m["id"]) for m in memory}
    for file in (OUT / "m").glob("*.webp"):
        if file.stem not in keep and not file.stem.endswith("-d"):
            file.unlink()
    write(OUT / "films.json", films)
    write(OUT / "memory.json", dict(sign=sign, rows=-(-len(films) // COLS), m=memory, stars=[dict(id=f["id"], t=f["t"], d=f["d"][:4]) for f in films if f["s"] == 1]))
    print(f"{len(films)} 部；回忆 {len(memory)} 部，停下来 {len(big)} 部")


if __name__ == "__main__":
    main()
