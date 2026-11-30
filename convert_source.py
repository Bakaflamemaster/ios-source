# -*- coding: utf-8 -*-
"""
把小王子 iOS 源 (wz.iospo.cn/appstore 的爱签/ESign 格式)
转换为 AltStore / SideStore / LiveContainer 源格式 (apps.json)。
"""
import json
import re
import hashlib

SRC = "appstore_raw.txt"
OUT = "xiaowangzi_altstore.json"

def make_bundle(name):
    """生成确定性的 bundleIdentifier（源里没有，只能合成唯一 ID）。"""
    ascii_slug = re.sub(r"[^a-zA-Z0-9]+", "", name).lower()
    if not ascii_slug:
        ascii_slug = "app"
    h = hashlib.md5(name.encode("utf-8")).hexdigest()[:4]
    return "com.iospo.wz.%s%s" % (ascii_slug, h)

TYPE_CATEGORY = {
    0: "other",
    1: "utilities",
    2: "games",
    3: "entertainment",
    4: "utilities",
}

def normalize_version(version, download_url):
    """尽量提取出真正的版本号；提取不到就用 1.0。"""
    v = (version or "").strip()
    m = re.match(r"^\d+(\.\d+){0,3}$", v)
    if m:
        return v
    # 从版本字段里找版本号
    m = re.search(r"\d+(\.\d+){1,3}", v)
    if m:
        return m.group(0)
    # 从下载链接里找版本号
    if download_url:
        m = re.search(r"\d+(\.\d+){1,3}", download_url)
        if m:
            return m.group(0)
    return "1.0"

def parse_size(s):
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return 0

def parse_date(s):
    # "2026-11-12T15:17:07+08:00" -> "2026-11-12"
    if not s:
        return "2026-01-01"
    return s[:10]

def main():
    with open(SRC, encoding="utf-8") as f:
        src = json.load(f)

    converted = []
    skipped = []

    for a in src.get("apps", []):
        name = a.get("name", "")
        dl = (a.get("downloadURL") or "").strip()
        if not dl:
            skipped.append((name, "无下载链接(信息卡或锁定付费)"))
            continue

        ver = normalize_version(a.get("version"), dl)
        date = parse_date(a.get("versionDate"))
        desc = (a.get("versionDescription") or "").strip()
        subtitle = desc.split("\n")[0] if desc else name
        tint = (a.get("tintColor") or "").strip()
        if tint and not tint.startswith("#"):
            tint = "#" + tint

        app = {
            "name": name,
            "bundleIdentifier": make_bundle(name),
            "developerName": "小王子iOS源",
            "subtitle": subtitle,
            "localizedDescription": desc or name,
            "iconURL": a.get("iconURL", ""),
            "tintColor": tint,
            "category": TYPE_CATEGORY.get(a.get("type"), "other"),
            "appPermissions": {"entitlements": [], "privacy": {}},
            "version": ver,
            "versionDate": date,
            "versionDescription": desc,
            "downloadURL": dl,
            "size": parse_size(a.get("size")),
        }
        # 附带单个版本的 versions 数组，兼容新版客户端
        app["versions"] = [{
            "version": ver,
            "date": date,
            "downloadURL": dl,
            "size": parse_size(a.get("size")),
        }]
        converted.append(app)

    # 顶部说明
    msg = (src.get("message") or "").strip()
    description = "小王子 iOS 软件源（AltStore 转换版）。\n\n" + msg

    out = {
        "name": src.get("name", "小王子iOS软件源"),
        "identifier": "com.iospo.wz",
        "subtitle": "IPA及插件均来自互联网收集",
        "description": description,
        "iconURL": src.get("sourceicon", ""),
        "website": src.get("sourceURL", "https://wz.iospo.cn/appstore"),
        "apps": converted,
    }

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("转换完成 ->", OUT)
    print("成功转换应用数:", len(converted))
    print()
    print("跳过的应用(无下载链接):", len(skipped))
    for n, r in skipped:
        print("  -", n, "|", r)

if __name__ == "__main__":
    main()
