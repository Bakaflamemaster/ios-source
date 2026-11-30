# -*- coding: utf-8 -*-
"""
把多个 iOS 软件源转换为 AltStore 源格式并合并去重。

支持两种源格式：
- esign   爱签 / ESign 格式（wz、kuka 等），需转换
- altstore  AltStore 格式（zrh、apptesters、ittza 等），直接标准化

- 自动下载各源
- 跳过无下载链接（信息卡 / 锁定付费）的应用
- 按 bundleIdentifier 去重，再按应用名去重（同名保留版本更新者）
"""
import json
import re
import hashlib
import urllib.request

OUT = "xiaowangzi_altstore.json"

# 源列表：type=esign 需转换；type=altstore 直接标准化
SOURCES = [
    {"url": "https://wz.iospo.cn/appstore", "type": "esign", "prefix": "wz", "label": "小王子源"},
    {"url": "https://app.ioskuka.com/appstore", "type": "esign", "prefix": "kuka", "label": "酷卡源"},
    {"url": "https://repo.zrh.jp/source.json", "type": "altstore", "prefix": "zrh", "label": "ZZS源"},
    {"url": "https://repo.apptesters.org/", "type": "altstore", "prefix": "at", "label": "AppTesters"},
    {"url": "https://ittza7aa.com/repo.json", "type": "altstore", "prefix": "ittza", "label": "IttzA7aa"},
]

# 静态源：不下载、不自动更新，直接读取仓库内已有的本地文件参与合并
STATIC_SOURCES = [
    {"file": "qinghai.json", "type": "altstore", "prefix": "qh", "label": "情海网盘"},
]

TYPE_CATEGORY = {
    0: "other",
    1: "utilities",
    2: "games",
    3: "entertainment",
    4: "utilities",
    5: "utilities",
}

MAX_DESC = 300

GAME_KW = ["游戏", "game", "斗地主", "麻将", "消消乐", "赛车", "rpg", "模拟器", "minecraft", "我的世界", "酷跑", "棋牌", "捕鱼", "传奇", "三国", "西游", "五子棋", "象棋", "围棋", "泡泡龙", "街机", "射击", "冒险", "解谜", "休闲"]
MEDIA_KW = ["影视", "视频", "音乐", "music", "video", "短剧", "直播", "电视", "影院", "听书", "小说", "漫画", "阅读", "电台", "追剧", "电影", "播放器", "mv", "ktv", "点歌", "动漫", "综艺", "壁纸", "铃声", "tv"]


def infer_category(name):
    """源里没有 category 时，按应用名关键词粗略推断类别。"""
    n = (name or "").lower()
    if any(k in n for k in GAME_KW):
        return "games"
    if any(k in n for k in MEDIA_KW):
        return "entertainment"
    return "utilities"


def download(url):
    last_err = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=90).read().decode("utf-8")
        except Exception as e:
            last_err = e
    raise last_err


def make_bundle(name, prefix):
    """生成确定性的 bundleIdentifier（源里没有时合成唯一 ID）。"""
    ascii_slug = re.sub(r"[^a-zA-Z0-9]+", "", name).lower()
    if not ascii_slug:
        ascii_slug = "app"
    h = hashlib.md5(name.encode("utf-8")).hexdigest()[:4]
    return "com.iospo.%s.%s%s" % (prefix, ascii_slug, h)


def normalize_version(version, download_url):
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


def trim_desc(desc):
    desc = (desc or "").strip()
    if len(desc) > MAX_DESC:
        desc = desc[:MAX_DESC]
    return desc


def process_esign(src, prefix, label):
    """爱签 / ESign 格式：downloadURL 在 app 顶层，需合成 bundleIdentifier。"""
    out = []
    skipped = 0
    for a in src.get("apps", []):
        name = (a.get("name") or "").strip()
        dl = (a.get("downloadURL") or "").strip()
        if not name or not dl:
            skipped += 1
            continue
        ver = normalize_version(a.get("version"), dl)
        date = parse_date(a.get("versionDate"))
        desc = trim_desc(a.get("versionDescription"))
        subtitle = desc.split("\n")[0] if desc else name
        tint = (a.get("tintColor") or "").strip()
        if tint and not tint.startswith("#"):
            tint = "#" + tint
        out.append({
            "name": name,
            "bundleIdentifier": make_bundle(name, prefix),
            "developerName": label,
            "subtitle": subtitle,
            "localizedDescription": desc or name,
            "iconURL": a.get("iconURL", ""),
            "tintColor": tint,
            "category": TYPE_CATEGORY.get(a.get("type"), "other"),
            "version": ver,
            "versionDate": date,
            "versionDescription": desc,
            "downloadURL": dl,
            "size": parse_size(a.get("size")),
        })
    return out, skipped


def process_altstore(src, prefix, label):
    """AltStore 格式：标准化字段，补缺失的 bundleIdentifier / version / downloadURL。"""
    out = []
    skipped = 0
    for a in src.get("apps", []):
        name = (a.get("name") or "").strip()
        if not name:
            skipped += 1
            continue
        versions = a.get("versions")
        if not isinstance(versions, list) or not versions:
            versions = []
        v0 = versions[0] if versions else {}

        bundle = a.get("bundleIdentifier") or a.get("bundleID")
        if not bundle:
            bundle = make_bundle(name, prefix)

        version = a.get("version") or v0.get("version")
        dl = (a.get("downloadURL") or a.get("down") or v0.get("downloadURL") or "").strip()
        if not dl:
            skipped += 1
            continue

        ver = normalize_version(version, dl)
        date = parse_date(a.get("versionDate") or v0.get("date"))
        desc = trim_desc(a.get("localizedDescription"))
        subtitle = (a.get("subtitle") or (desc.split("\n")[0] if desc else name) or "").strip()
        icon = a.get("iconURL") or a.get("icon") or ""
        cat = a.get("category") or TYPE_CATEGORY.get(a.get("type")) or infer_category(name)
        dev = (a.get("developerName") or label or "").strip() or label

        out.append({
            "name": name,
            "bundleIdentifier": bundle,
            "developerName": dev,
            "subtitle": subtitle,
            "localizedDescription": desc or name,
            "iconURL": icon,
            "tintColor": "",
            "category": cat,
            "version": ver,
            "versionDate": date,
            "versionDescription": desc,
            "downloadURL": dl,
            "size": parse_size(a.get("size") or v0.get("size")),
        })
    return out, skipped


def merge(apps):
    """先按 bundleIdentifier 去重，再按 name 去重，均保留 versionDate 更新者。"""
    by_bundle = {}
    for app in apps:
        k = app["bundleIdentifier"]
        if k not in by_bundle or app["versionDate"] > by_bundle[k]["versionDate"]:
            by_bundle[k] = app
    by_name = {}
    for app in by_bundle.values():
        k = app["name"].lower()
        if k not in by_name or app["versionDate"] > by_name[k]["versionDate"]:
            by_name[k] = app
    return list(by_name.values())


def build_source(name, identifier, apps):
    return {
        "name": name,
        "identifier": identifier,
        "subtitle": "IPA及插件均来自互联网收集",
        "description": "聚合多个 iOS 软件源（AltStore 格式），仅供学习测试，请在 24 小时内卸载。",
        "iconURL": "",
        "website": "https://github.com/Bakaflamemaster/ios-source",
        "apps": apps,
    }


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


# 分类：category -> (输出文件, 中文名)
CATEGORY_FILES = [
    ("utilities", "apps_tools.json", "工具"),
    ("games", "apps_games.json", "游戏"),
    ("entertainment", "apps_media.json", "影音"),
    ("other", "apps_other.json", "其他"),
]


def main():
    all_apps = []
    total_skipped = 0
    for s in SOURCES:
        print("下载源 [%s]: %s" % (s["type"], s["url"]))
        raw = download(s["url"])
        src = json.loads(raw)
        if s["type"] == "esign":
            apps, skipped = process_esign(src, s["prefix"], s["label"])
        else:
            apps, skipped = process_altstore(src, s["prefix"], s["label"])
        all_apps.extend(apps)
        total_skipped += skipped
        print("  收录 %d 个，跳过 %d 个" % (len(apps), skipped))

    for s in STATIC_SOURCES:
        print("读取静态源 [%s]: %s" % (s["type"], s["file"]))
        try:
            with open(s["file"], encoding="utf-8") as f:
                src = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print("  静态源读取失败，跳过:", e)
            continue
        apps, skipped = process_altstore(src, s["prefix"], s["label"])
        all_apps.extend(apps)
        total_skipped += skipped
        print("  收录 %d 个，跳过 %d 个" % (len(apps), skipped))

    merged = merge(all_apps)
    dupes = len(all_apps) - len(merged)

    # 合并版
    write_json(OUT, build_source("小王的ipa资源聚合", "com.iospo.wz", merged))

    # 分类版
    print()
    print("分类源输出:")
    for cat, fname, cname in CATEGORY_FILES:
        cat_apps = [a for a in merged if a.get("category") == cat]
        write_json(fname, build_source("小王的ipa资源聚合 · " + cname, "com.iospo.wz." + cat, cat_apps))
        print("  %s（%s）: %d 个 -> %s" % (cname, cat, len(cat_apps), fname))

    import os
    size = os.path.getsize(OUT)
    print()
    print("合并完成 ->", OUT)
    print("合并后应用总数:", len(merged), "（去重", dupes, "个，跳过", total_skipped, "个）")
    print("合并版文件大小: %.2f MB" % (size / 1024 / 1024))


if __name__ == "__main__":
    main()
