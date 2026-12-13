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
    {"url": "https://community-apps.sidestore.io/sidecommunity.json", "type": "altstore", "prefix": "ss", "label": "SideStore精选"},
    {"url": "https://raw.githubusercontent.com/bebound/AltGallery/refs/heads/master/all-apps.json", "type": "altstore", "prefix": "altg", "label": "AltGallery"},
    {"url": "https://ipa.g201.com/data/source.json", "type": "altstore", "prefix": "g201", "label": "巨魔ProIPAStore"},
    {"url": "https://app.200699.xyz/appstore", "type": "esign", "prefix": "bdd", "label": "小笨蛋软件库"},
    {"url": "https://xk.yeziku.cn/appstore", "type": "esign", "prefix": "yzk", "label": "叶子源"},
    {"url": "https://ccxhuan.top/appstore", "type": "esign", "prefix": "ccx", "label": "ccxhuan源"},
    {"url": "https://yxy.ioswg.com/appstore", "type": "esign", "prefix": "yxy", "label": "yxy源"},
    {"url": "https://qnq.ioswg.com/appstore", "type": "esign", "prefix": "qnq", "label": "qnq源"},
    {"url": "https://app.jikebird.com/appstore", "type": "esign", "prefix": "jike", "label": "jikebird源"},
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

# 部分源（如 ipa.g201.com）使用中文 category，需归一化到 AltStore 四大类
CN_CATEGORY_MAP = {
    "应用商店": "utilities",
    "影音娱乐": "entertainment",
    "影音": "entertainment",
    "音乐": "entertainment",
    "视频": "entertainment",
    "模拟器": "games",
    "游戏": "games",
    "网络工具": "utilities",
    "其他": "other",
    "开发调试": "utilities",
    "社交通讯": "utilities",
    "社交": "utilities",
    "系统工具": "utilities",
    "阅读漫画": "entertainment",
    "阅读": "entertainment",
    "越狱组件": "utilities",
    "实用工具": "utilities",
    "效率工具": "utilities",
}

# 英文别名 -> 四大类
EN_CATEGORY_ALIAS = {
    "utility": "utilities", "utilities": "utilities", "tools": "utilities",
    "tool": "utilities", "productivity": "utilities", "social": "utilities",
    "game": "games", "games": "games", "action": "games", "arcade": "games",
    "entertainment": "entertainment", "music": "entertainment",
    "video": "entertainment", "media": "entertainment", "news": "entertainment",
    "books": "entertainment", "other": "other", "misc": "other",
}

# 源自带的中文分类 -> 细分标签（比关键词推断更准）
CN_CATEGORY_FINE = {
    "应用商店": "系统工具",
    "影音娱乐": "影音",
    "影音": "影音",
    "音乐": "影音",
    "视频": "影音",
    "模拟器": "游戏",
    "游戏": "游戏",
    "网络工具": "网络工具",
    "其他": "其他",
    "开发调试": "系统工具",
    "社交通讯": "社交",
    "社交": "社交",
    "系统工具": "系统工具",
    "阅读漫画": "阅读",
    "阅读": "阅读",
    "越狱组件": "系统工具",
    "实用工具": "系统工具",
    "效率工具": "办公",
}

# esign 源 type 字段 -> 细分标签
TYPE_FINE = {2: "游戏", 3: "影音", 0: "其他"}

MAX_DESC = 120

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


def normalize_category(cat, name=""):
    """把任意来源的 category 归一化到 AltStore 四大类（utilities/games/entertainment/other）。"""
    if not cat:
        return infer_category(name)
    c = str(cat).strip()
    if c in ("utilities", "games", "entertainment", "other"):
        return c
    if c in CN_CATEGORY_MAP:
        return CN_CATEGORY_MAP[c]
    low = c.lower()
    if low in EN_CATEGORY_ALIAS:
        return EN_CATEGORY_ALIAS[low]
    return infer_category(name)


def source_fine_label(cat, name=""):
    """优先用源自带的分类（中文分类更准），否则回退到关键词推断。"""
    if cat:
        c = str(cat).strip()
        if c in CN_CATEGORY_FINE:
            return CN_CATEGORY_FINE[c]
    return None


# 细分分类（按顺序匹配，命中第一个即返回）
FINE_CATS = [
    ("游戏", ["游戏", "game", "斗地主", "麻将", "消消乐", "minecraft", "我的世界", "酷跑", "棋牌", "捕鱼", "传奇", "三国", "西游", "五子棋", "象棋", "围棋", "泡泡龙", "街机", "射击", "冒险", "解谜", "rpg", "模拟器", "吃鸡", "王者", "农场", "停车场", "足球", "篮球", "赛车", "竞速", "跑酷", "僵尸", "丧尸", "战争", "放置", "休闲", "益智", "纸牌", "扑克", "塔防", "策略", "密室", "逃脱", "贪吃蛇", "俄罗斯方块", "2048", "数独", "扫雷", "挖金", "弹珠", "格斗", "拳击", "摔跤", "台球", "保龄球", "高尔夫", "钓鱼", "烹饪", "装修", "经营", "餐厅", "超市", "城市", "王国", "城堡", "勇者", "骑士", "巫师", "魔法", "英雄", "江湖", "武侠", "修仙", "仙侠", "末日", "生存", "荒岛", "海盗", "太空", "星球", "宇宙", "恐龙", "动物", "宠物", "萌宠", "庄园", "家园", "小镇", "村庄", "过关", "关卡", "闯关", "candy", "crush", "saga", "puzzle", "car", "racing", "soccer", "football", "pop", "jurassic", "lego"]),
    ("影音", ["影视", "视频", "音乐", "追剧", "电影", "短剧", "直播", "播放器", "video", "music", "player", "听歌", "音频", "录音", "铃声", "酷狗", "网易云", "spotify", "vlc", "影院", "电视", "tv", "动漫", "综艺", "剪辑", "剪映", "特效", "电台", "ktv", "点歌", "字幕", "抖音", "tiktok", "bilibili", "哔哩哔哩", "youtube", "快手", "爱奇艺", "腾讯视频", "优酷", "netflix", "disney", "芒果", "咪咕", "西瓜"]),
    ("社交", ["微信", "微博", "telegram", "whatsapp", "line", "discord", "facebook", "instagram", "twitter", "聊天", "社交", "通讯", "soul", "探探", "陌陌", "钉钉", "企业微信", "reddit", "电报", "qq"]),
    ("阅读", ["小说", "阅读", "读书", "听书", "电子书", "漫画", "番茄", "kindle", "书籍", "文库", "书城", "anime", "manga", "comic", "番剧", "轻小说"]),
    ("摄影修图", ["相机", "拍照", "摄影", "美图", "修图", "美颜", "b612", "醒图", "图片", "照片", "抠图", "滤镜", "自拍", "camera", "壁纸", "海报", "截图", "拼图", "相册", "picsart", "wink", "美易"]),
    ("办公", ["office", "文档", "笔记", "便签", "邮箱", "mail", "会议", "wps", "扫描", "ocr", "办公", "word", "excel", "ppt", "表格", "演示", "日历", "备忘录", "待办", "记事"]),
    ("购物", ["购物", "淘宝", "京东", "拼多多", "天猫", "闲鱼", "shop", "商城", "海淘", "优惠"]),
    ("出行", ["地图", "导航", "出行", "打车", "公交", "地铁", "gps", "carplay", "高德", "航班", "火车", "骑行", "定位"]),
    ("网络工具", ["网络", "代理", "vpn", "加速器", "浏览器", "下载", "网盘", "测速", "loon", "shadowrocket", "surge", "clash", "git", "ssh", "远程", "百度网盘", "wifi", "路由", "云盘", "宽带", "迅雷", "夸克", "网测", "网速"]),
    ("系统工具", ["系统", "清理", "加速", "越狱", "签名", "证书", "插件", "助手", "文件", "压缩", "解压", "存储", "传输", "root", "工具", "计算器", "测量", "转换", "troll", "inject", "tweak", "replacer", "duplicator", "patch", "输入法", "键盘"]),
    ("健康", ["健康", "运动", "健身", "跑步", "睡眠", "瑜伽", "计步", "步数", "冥想", "饮食"]),
    ("学习", ["学习", "教育", "课程", "英语", "词典", "翻译", "题库", "背单词", "课堂", "启蒙", "单词"]),
    ("金融", ["银行", "金融", "理财", "记账", "股票", "汇率", "支付", "钱包", "保险", "证券"]),
    ("生活", ["生活", "天气", "闹钟", "美食", "外卖", "快递", "家居", "时钟", "计时", "星座", "运势", "菜谱", "智联", "智家", "物联", "摄像机", "摄像头", "扫地", "米家", "智能"]),
]


def infer_fine_category(name):
    """按应用名关键词推断细分分类标签。"""
    n = (name or "").lower()
    for label, kws in FINE_CATS:
        if any(k in n for k in kws):
            return label
    return "其他"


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


def clean_url(u):
    """规范化 URL，避免 SideStore 解码报 'Invalid URL string'。
    - 占位符（img/ipa 等非 http(s) 字符串）返回空串
    - 含中文/空格的 URL 做百分号编码（保留链接可用性）
    """
    from urllib.parse import quote
    s = str(u or "").strip()
    if not s.startswith(("http://", "https://")):
        return ""
    if re.search(r"[\x00-\x1f]", s):
        return ""
    # 对非 ASCII 与空格等做百分号编码；quote 的 safe 保留 URL 结构符号
    safe = ":/?&=+$,;@%!~*'()[]#-._"
    return quote(s, safe=safe)


DEFAULT_TINT = "#0A84FF"


def clean_tint(t):
    """规范化 tintColor 为合法 hex（#RRGGBB / #RRGGBBAA）。
    SideStore 解码时 tintColor 必须是合法 hex，空串会报 'Hex code is invalid'。
    """
    s = str(t or "").strip()
    if not s.startswith("#"):
        s = "#" + s
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s) or re.fullmatch(r"#[0-9a-fA-F]{8}", s):
        return s
    return DEFAULT_TINT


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
        dl = clean_url(a.get("downloadURL") or "")
        if not name or not dl:
            skipped += 1
            continue
        ver = normalize_version(a.get("version"), dl)
        date = parse_date(a.get("versionDate"))
        desc = trim_desc(a.get("versionDescription"))
        subtitle = desc.split("\n")[0] if desc else name
        tint = clean_tint(a.get("tintColor"))
        out.append({
            "name": name,
            "bundleIdentifier": make_bundle(name, prefix),
            "developerName": label,
            "subtitle": subtitle,
            "localizedDescription": desc or name,
            "iconURL": clean_url(a.get("iconURL", "")),
            # versionDescription 与 localizedDescription 内容重复，不输出以减小源文件体积
            "tintColor": tint,
            "category": normalize_category(TYPE_CATEGORY.get(a.get("type")), name),
            "version": ver,
            "versionDate": date,
            "downloadURL": dl,
            "size": parse_size(a.get("size")),
            "_fine": TYPE_FINE.get(a.get("type")),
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

        # 过滤占位垃圾数据：如 IttzA7aa 源里 name="name" / icon="img" / downloadURL="ipa" 的条目
        if name.lower() in ("name", "app", "unknown", "null") and prefix != "wz":
            skipped += 1
            continue

        version = a.get("version") or v0.get("version")
        dl = (a.get("downloadURL") or a.get("down") or v0.get("downloadURL") or "").strip()
        if not dl:
            skipped += 1
            continue
        dl = clean_url(dl)
        if not dl:
            skipped += 1
            continue

        ver = normalize_version(version, dl)
        date = parse_date(a.get("versionDate") or v0.get("date"))
        desc = trim_desc(a.get("localizedDescription"))
        subtitle = (a.get("subtitle") or (desc.split("\n")[0] if desc else name) or "").strip()
        icon = clean_url(a.get("iconURL") or a.get("icon") or "")
        raw_cat = a.get("category")
        cat = normalize_category(raw_cat or TYPE_CATEGORY.get(a.get("type")), name)
        dev = (a.get("developerName") or label or "").strip() or label

        out.append({
            "name": name,
            "bundleIdentifier": bundle,
            "developerName": dev,
            "subtitle": subtitle,
            "localizedDescription": desc or name,
            "iconURL": icon,
            "tintColor": clean_tint(a.get("tintColor")),
            # versionDescription 与 localizedDescription 内容重复，不输出以减小源文件体积
            "category": cat,
            "version": ver,
            "versionDate": date,
            "downloadURL": dl,
            "size": parse_size(a.get("size") or v0.get("size")),
            "_fine": source_fine_label(raw_cat, name),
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
        "iconURL": "https://github.com/Bakaflamemaster.png",
        "website": "https://github.com/Bakaflamemaster/ios-source",
        "apps": apps,
    }


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


# 4 大类 -> 中文名（清单与分类源共用）
CAT_CN = {
    "utilities": "工具",
    "games": "游戏",
    "entertainment": "影音",
    "other": "其他",
}
CAT_ORDER = ["工具", "游戏", "影音", "其他"]


def human_size(n):
    """字节数转可读体积。"""
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        return "0 B"
    if n >= 1 << 30:
        return "%.1f GB" % (n / (1 << 30))
    if n >= 1 << 20:
        return "%.1f MB" % (n / (1 << 20))
    if n >= 1 << 10:
        return "%.1f KB" % (n / (1 << 10))
    return "%d B" % n


def write_lists(merged):
    """生成应用清单：apps_list.md（Markdown 表格）与 apps_list.csv（Excel 友好）。"""
    import csv
    import os

    groups = {}
    for a in merged:
        groups.setdefault(CAT_CN.get(a.get("category"), "其他"), []).append(a)

    lines = [
        "# 小王的ipa资源聚合 - 应用清单",
        "",
        "- 应用总数：%d" % len(merged),
        "- 生成时间：%s" % __import__("datetime").date.today().isoformat(),
        "",
    ]
    for cat in CAT_ORDER:
        lst = groups.get(cat, [])
        if not lst:
            continue
        lst.sort(key=lambda x: x["name"].lower())
        lines.append("## %s（%d 个）" % (cat, len(lst)))
        lines.append("")
        lines.append("| # | 应用名 | 版本 | 开发者 | 大小 |")
        lines.append("|---|--------|------|--------|------|")
        for i, a in enumerate(lst, 1):
            lines.append("| %d | %s | %s | %s | %s |" % (
                i, a["name"], a.get("version", ""), a.get("developerName", ""), human_size(a.get("size"))))
        lines.append("")
    with open("apps_list.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    with open("apps_list.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["应用名", "版本", "开发者", "类别", "大小", "下载链接"])
        for a in sorted(merged, key=lambda x: x["name"].lower()):
            w.writerow([
                a["name"], a.get("version", ""), a.get("developerName", ""),
                CAT_CN.get(a.get("category"), "其他"), human_size(a.get("size")),
                a.get("downloadURL", ""),
            ])

    return (
        os.path.getsize("apps_list.md"),
        os.path.getsize("apps_list.csv"),
    )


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
        try:
            raw = download(s["url"])
            src = json.loads(raw)
        except Exception as e:
            print("  下载/解析失败，跳过该源:", type(e).__name__, str(e)[:100])
            continue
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

    # 给每个应用名加细分分类前缀（优先用源自带分类，其次关键词推断）+ 更新日期后缀
    for app in merged:
        label = app.pop("_fine", None) or infer_fine_category(app["name"])
        new_name = "[%s] %s" % (label, app["name"])
        # 追加更新日期：只显示完整有效的 YYYY-MM-DD，跳过默认占位与异常格式
        date = str(app.get("versionDate") or "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) and date != "2026-01-01":
            new_name = "%s (%s)" % (new_name, date)
        app["name"] = new_name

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

    # 清单（Markdown + CSV）
    md_size, csv_size = write_lists(merged)

    print()
    print("合并完成 ->", OUT)
    print("合并后应用总数:", len(merged), "（去重", dupes, "个，跳过", total_skipped, "个）")
    print("合并版文件大小: %.2f MB" % (size / 1024 / 1024))
    print("清单: apps_list.md (%.0f KB), apps_list.csv (%.0f KB)" % (md_size / 1024, csv_size / 1024))


if __name__ == "__main__":
    main()
