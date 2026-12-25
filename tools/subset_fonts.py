"""把首页用得到的字单独打包成小字体，其余的字留在另一份里、用到才加载。字形不变。
用法：python3 tools/subset_fonts.py（需要 fontTools 和 brotli；改了界面文字后想重新打包时才要跑）
原始字体不动，新文件写到 assets/fonts/core/。"""
import json, re
from pathlib import Path
from fontTools import subset
from fontTools.merge import Merger
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS, OUT = ROOT / "assets/fonts", ROOT / "assets/fonts/core"
FULL = {
    "sans": ("Journal Sans", "noto-sans-sc-journal-400-700.woff2", "400 700"),
    "display": ("Journal Display", "noto-serif-sc-journal-display-400-600.woff2", "400 600"),
}

def used_chars():
    text = "".join((ROOT / f).read_text("utf-8") for f in ("index.html", "app.js", "music.js", "memory.html", "room.html", "shelf.html"))
    for r in json.loads((ROOT / "data.json").read_text("utf-8"))["records"]:
        text += r["title"] + (r["comment"] or "") + "".join(map(str, r["tags"])) + "".join(map(str, r["userTags"]))
    return {ord(c) for c in text if ord(c) > 31} | set(range(32, 127)) | set(map(ord, "，。、；：？！“”‘’《》（）—…·★☆♡♫↗→←↑↓"))

def css_range(codes):
    codes, out = sorted(codes), []
    for c in codes:
        if out and c == out[-1][1] + 1: out[-1][1] = c
        else: out.append([c, c])
    return ",".join(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}" for a, b in out)

def cut(source, codes, target=None):
    font = TTFont(source)
    opts = subset.Options(drop_tables=["GSUB", "GPOS", "GDEF", "DSIG", "vhea", "vmtx", "VORG"], flavor="woff2" if target else None, notdef_outline=True)
    s = subset.Subsetter(opts); s.populate(unicodes=codes); s.subset(font)
    if target: font.flavor = "woff2"; font.save(target)
    return font

def main():
    OUT.mkdir(exist_ok=True)
    want, css = used_chars(), ["/* 由 tools/subset_fonts.py 生成 */"]
    for key, (family, file, weight) in FULL.items():
        have = set(TTFont(FONTS / file).getBestCmap())
        for part, codes in (("core", have & want), ("rest", have - want)):
            cut(FONTS / file, codes, OUT / f"{key}-{part}.woff2")
            css.append(f'@font-face{{font-family:"{family}";src:url("{key}-{part}.woff2") format("woff2");font-weight:{weight};font-display:swap;unicode-range:{css_range(codes)}}}')
    # 霞鹜文楷原本切成 97 片，首页的字散在很多片里；把这些字挑出来合成一片
    tmp, parts, got = OUT / "_tmp", [], set()
    tmp.mkdir(exist_ok=True)
    for f in sorted((FONTS / "wenkai").glob("*.woff2")):
        codes = (set(TTFont(f).getBestCmap()) & want) - got
        if not codes: continue
        font = cut(f, codes); font.flavor = None
        for tag in ("GSUB", "GPOS", "GDEF", "vhea", "vmtx", "VORG", "DSIG"):
            if tag in font: del font[tag]
        p = tmp / f"{len(parts)}.ttf"; font.save(p); parts.append(str(p)); got |= codes
    merged = Merger().merge(parts); merged.flavor = "woff2"; merged.save(OUT / "hand-core.woff2")
    for p in tmp.iterdir(): p.unlink()
    tmp.rmdir()
    css.append(f'@font-face{{font-family:"LXGW WenKai Screen";src:url("hand-core.woff2") format("woff2");font-display:swap;unicode-range:{css_range(got)}}}')
    (OUT / "core.css").write_text("\n".join(css) + "\n", "utf-8")
    print(len(want), "个常用字;", {p.name: p.stat().st_size // 1024 for p in OUT.iterdir()})

if __name__ == "__main__": main()
