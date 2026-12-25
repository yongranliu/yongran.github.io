"""把 Bangumi 公开收藏同步到 data.json / metadata.json，并补齐新作品的封面。

只用标准库：python3 tools/sync_bangumi.py
收藏没有变化、快照也不到 7 天时不写任何文件，避免每天都产生一次空提交。
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = 1152693
API = "https://api.bgm.tv/v0"
HEADERS = {"User-Agent": "frame-notes-sync/1.0", "Accept": "application/json"}


def get(url, attempts=3):
    for n in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as res:
                return res.read()
        except Exception:
            if n == attempts - 1:
                raise
            time.sleep(2 * (n + 1))


def fetch_collections():
    rows, total = [], None
    while total is None or len(rows) < total:
        page = json.loads(get(f"{API}/users/{USER}/collections?subject_type=2&limit=50&offset={len(rows)}"))
        total = page["total"]
        if not page["data"]:
            break
        rows += page["data"]
    if len(rows) != total or len({r["subject_id"] for r in rows}) != total:
        sys.exit(f"返回不完整：{len(rows)} / {total}，不改动现有数据")
    return rows


def to_record(row, old):
    s, sid = row["subject"], row["subject_id"]
    return {
        "id": sid,
        "title": s.get("name_cn") or s.get("name") or "未命名作品",
        "originalTitle": s.get("name") or "",
        "status": row["type"],
        "rating": row.get("rate") or 0,
        "comment": row.get("comment") or "",
        "userTags": row.get("tags") or [],
        "tags": [t["name"] for t in (s.get("tags") or [])[:12]],
        "date": s.get("date") or old.get("date", ""),
        "episodes": s.get("eps") or 0,
        "progress": row.get("ep_status") or 0,
        "updatedAt": row["updated_at"],
        "summary": s.get("short_summary") or "",
        "coverUrl": (s.get("images") or {}).get("common") or old.get("coverUrl", ""),
        "cover": old.get("cover", ""),
        **({"art": old["art"]} if old.get("art") else {}),
        "globalScore": s.get("score") or 0,
        "rank": s.get("rank") or 0,
        "type": 2,
    }


def mine(r):
    """只比较自己会改的字段；社区评分每天都在小幅变动，不算变化。"""
    return r["status"], r["rating"], r["comment"], r["progress"], tuple(r["userTags"]), r["title"]


def main():
    data = json.loads((ROOT / "data.json").read_text("utf-8"))
    meta = json.loads((ROOT / "metadata.json").read_text("utf-8"))
    before = {r["id"]: r for r in data["records"]}
    records = [to_record(row, before.get(row["subject_id"], {})) for row in fetch_collections()]
    if len(records) < len(before) * 0.8:
        sys.exit(f"收藏从 {len(before)} 部骤减到 {len(records)} 部，可能是接口异常，先不改动")

    for r in records:
        key = str(r["id"])
        if key not in meta:
            s = json.loads(get(f"{API}/subjects/{key}"))
            meta[key] = {"date": s.get("date") or "", "platform": s.get("platform") or "",
                         "summary": s.get("summary") or "", "eps": s.get("eps") or 0}
        path = ROOT / "assets" / f"{key}.jpg"
        if not path.exists() and re.match(r"https://lain\.bgm\.tv/", r["coverUrl"]):
            image = get(re.sub(r"/r/\d+/", "/r/800/", r["coverUrl"]))
            if image[:3] == b"\xff\xd8\xff":
                path.write_bytes(image)
        r["cover"] = f"assets/{key}.jpg" if path.exists() else ""

    after = {r["id"]: r for r in records}
    changed = [i for i in before.keys() | after.keys()
               if i not in before or i not in after or mine(before[i]) != mine(after[i])]
    now = datetime.now(timezone.utc)
    age = now - datetime.fromisoformat(data["fetchedAt"].replace("Z", "+00:00"))
    if not changed and age < timedelta(days=7):
        print("没有变化")
        return
    data.update(fetchedAt=now.isoformat(), total=len(records), records=records)
    for name, value in (("data.json", data), ("metadata.json", meta)):
        (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"已同步 {len(records)} 部，{len(changed)} 部有变化")


if __name__ == "__main__":
    main()
