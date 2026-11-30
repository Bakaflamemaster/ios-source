# -*- coding: utf-8 -*-
"""
情海网盘 (wp.iosqh.top) iOS资源专区 -> AltStore/SideStore 软件源 (qinghai.json)
用法: python3 build_iosqh.py
"""
import json
import re
import time
import urllib.request
import collections
from urllib.parse import quote
from datetime import datetime, timezone

BASE = "https://wp.iosqh.top"


def api(path, retries=5):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(
                BASE + "/api/fs/list",
                data=json.dumps({"path": path, "password": "", "page": 1, "per_page": 0, "refresh": False}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(0.4 * (i + 1))
    raise last


def walk_all(root):
    files, dirs, locked = [], [], []
    queue = collections.deque([root])
    while queue:
        d = queue.popleft()
        try:
            data = api(d)
        except Exception as e:
            print("读取异常:", d, e)
            continue
        time.sleep(0.15)
        dd = data.get("data")
        content = (dd or {}).get("content") or []
        if data.get("code") != 200 or not dd:
            locked.append((d, data.get("message")))
            continue
        for it in content:
            full = (d.rstrip("/") + "/" + it["name"]) if d != "/" else ("/" + it["name"])
            if it.get("is_dir"):
                dirs.append(full)
                queue.append(full)
            else:
                it["_path"] = full
                files.append(it)
    return files, dirs, locked


def extract_version(name):
    base = re.sub(r"\.ipa$", "", name, flags=re.I)
    m = re.search(r"(?:v|V)?(\d+\.\d+(?:\.\d+)?)", base)
    if m:
        v = m.group(1)
        if v.count(".") == 1:
            v += ".0"
        return v
    return "1.0.0"


def to_utc(iso):
    try:
        s = iso
        if s.endswith("Z"):
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return iso


def main():
    print("抓取 /iOS资源专区 ……")
    files, dirs, locked = walk_all("/iOS资源专区")
    print("文件总数:", len(files), "目录数:", len(dirs))

    ext = collections.Counter()
    ipa_files = []
    for f in files:
        e = f["name"].rsplit(".", 1)[-1].lower() if "." in f["name"] else ""
        ext[e] += 1
        if e == "ipa":
            ipa_files.append(f)
    print("扩展名分布:", dict(ext.most_common(10)))
    print("IPA 数量:", len(ipa_files))

    apps = []
    for idx, f in enumerate(ipa_files):
        path = f["_path"]
        sign = f.get("sign") or ""
        dl = BASE + "/d" + quote(path, safe="/")
        if sign:
            dl += "?sign=" + quote(sign, safe="")
        folder = path.rsplit("/", 2)[1] if path.count("/") >= 2 else ""
        name = re.sub(r"\.ipa$", "", f["name"], flags=re.I)
        apps.append({
            "name": name,
            "bundleIdentifier": "com.qinghai.source.a%04d" % (idx + 1),
            "developerName": "情海网盘",
            "subtitle": folder,
            "localizedDescription": "来自情海网盘「%s」" % (folder or "根目录"),
            "iconURL": "https://ps.ssl.qhimg.com/t02c41682326eab1837.jpg",
            "versions": [{
                "version": extract_version(f["name"]),
                "date": to_utc(f.get("modified", "")),
                "localizedDescription": "大小 %.2f MB" % (f.get("size", 0) / 1048576.0),
                "downloadURL": dl,
                "size": int(f.get("size", 0)),
            }],
        })

    source = {
        "name": "情海网盘",
        "identifier": "com.qinghai.source",
        "subtitle": "iOS资源专区 IPA",
        "description": "由情海网盘 (wp.iosqh.top) iOS资源专区自动转换，共 %d 个 IPA，仅供学习测试。" % len(apps),
        "iconURL": "https://ps.ssl.qhimg.com/t02c41682326eab1837.jpg",
        "website": "https://wp.iosqh.top",
        "tintColor": "#fd1d1d",
        "featuredApps": [],
        "apps": apps,
        "news": [],
    }
    with open("qinghai.json", "w", encoding="utf-8") as fp:
        json.dump(source, fp, ensure_ascii=False, indent=2)
    print("已生成 qinghai.json，app 数:", len(apps))

    lines = ["# 情海网盘 iOS资源专区 文件清单", "", "> 共 %d 个文件，自动生成。" % len(files), ""]
    for f in sorted(files, key=lambda x: x["_path"]):
        path = f["_path"]
        sign = f.get("sign") or ""
        url = BASE + "/d" + quote(path, safe="/")
        if sign:
            url += "?sign=" + quote(sign, safe="")
        lines.append("- `%s`  %.2f MB\n  - %s" % (path, f.get("size", 0) / 1048576.0, url))
    with open("qinghai_files.md", "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print("已生成 qinghai_files.md")


if __name__ == "__main__":
    main()
