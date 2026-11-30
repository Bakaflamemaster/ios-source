# -*- coding: utf-8 -*-
"""
把多个 iOS 软件源（爱签/ESign 格式）转换为 AltStore 源格式并合并去重。

- 自动下载各源
- 跳过无下载链接（信息卡 / 锁定付费）的应用
- 按应用名去重，同名保留版本更新者
"""
import json
import re
import hashlib
import urllib.request

OUT = "xiaowangzi_altstore.json"

# 源列表：prefix 用于区分 bundleIdentifier 前缀，label 作为 developerName
SOURCES = [
    {"url": "https://wz.iospo.cn/appstore", "prefix": "wz", "label": "小王子源"},
    {"url": "https://app.ioskuka.com/appstore", "prefix": "kuka", "label": "酷卡源"},
]

TYPE_CATEGORY = {
    0: "other",
    1: "utilities",
    2: "games",
    3: "entertainment",
    4: "utilities",
    5: "utilities",
}


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8")


def make_bundle(name, prefix):
    """生成确定性的 bundleIdentifier（源里没有，只能合成唯一 ID）。"""
    ascii_slug = re.sub(r"[^a-zA-Z0-9]+", "", name).lower()
    if not ascii_slug:
        ascii_slug = "app"
    h = hashlib.md5(name.encode("utf-8")).hexdigest()[:4]
    return "com.iospo.%s.%s%s" % (prefix, ascii_slug, h)


def normalize_version(version, download_url):
    """尽量提取出真正的版本号；提取不到就用 1.0。"""
    v = (version or "").strip()
    if re.match(r"^\d+(\.\d+){0,3}$", v):
        return v
    m = re.search(r"\d+(\.\d+){1,3}", v)
    if m:
        return m.group(0)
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
    if not s:
        return "2026-01-01"
    return s[:10]


def convert_source(src, prefix, label):
    converted = []
    skipped = 0
    for a in src.get("apps", []):
        name = a.get("name", "")
        dl = (a.get("downloadURL") or "").strip()
        if not dl:
            skipped += 1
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
            "bundleIdentifier": make_bundle(name, prefix),
            "developerName": label,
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
        app["versions"] = [{
            "version": ver,
            "date": date,
            "downloadURL": dl,
            "size": parse_size(a.get("size")),
        }]
        converted.append(app)
    return converted, skipped


def merge(apps):
    """按 name 去重，同名保留 versionDate 更新者。"""
    seen = {}
    for app in apps:
        name = app["name"]
        if name not in seen or app["versionDate"] > seen[name]["versionDate"]:
            seen[name] = app
    return list(seen.values())


def main():
    all_apps = []
    total_skipped = 0
    for s in SOURCES:
        print("下载源:", s["url"])
        raw = download(s["url"])
        src = json.loads(raw)
        apps, skipped = convert_source(src, s["prefix"], s["label"])
        all_apps.extend(apps)
        total_skipped += skipped
        print("  转换 %d 个，跳过锁定/无链接 %d 个" % (len(apps), skipped))

    merged = merge(all_apps)
    dupes = len(all_apps) - len(merged)

    out = {
        "name": "小王的ipa资源聚合",
        "identifier": "com.iospo.wz",
        "subtitle": "IPA及插件均来自互联网收集",
        "description": "聚合多个 iOS 软件源（AltStore 格式），仅供学习测试，请在 24 小时内卸载。",
        "iconURL": "",
        "website": "https://github.com/Bakaflamemaster/ios-source",
        "apps": merged,
    }

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("合并完成 ->", OUT)
    print("合并后应用总数:", len(merged), "（去重", dupes, "个，跳过锁定", total_skipped, "个）")


if __name__ == "__main__":
    main()
