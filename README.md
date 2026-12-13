# ios-source — 小王的ipa资源聚合

聚合多个 iOS 软件源的 AltStore / SideStore / LiveContainer 源。

## 源地址

推荐（国内可直连，gh-proxy 加速）：

```
https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps.json
```

直链（海外 / 代理环境）：

```
https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps.json
```

在 SideStore / LiveContainer 的「添加源」处粘贴即可导入。

## 分类源（按需导入，加载更快）

除合并源外，也可按类别分别导入：

| 分类 | 应用数 | 源地址 |
|------|:---:|------|
| 工具 | 3065 | `https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps_tools.json` |
| 游戏 | 197 | `https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps_games.json` |
| 影音 | 359 | `https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps_media.json` |
| 其他 | 291 | `https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps_other.json` |

> 以上为 gh-proxy 加速链接（国内可用）；raw 直链去掉前面的 `https://gh-proxy.com/` 前缀即可。

## 收录应用

共 **3912** 个应用，聚合自以下软件源（已转换为 AltStore 格式并去重）：

- 小王子源（wz.iospo.cn/appstore）
- 酷卡源（app.ioskuka.com/appstore）
- ZZS IPA Store（repo.zrh.jp）
- AppTesters IPA Repo（repo.apptesters.org）
- Ittz_A7aa（ittza7aa.com）
- SideStore Team Picks（community-apps.sidestore.io）
- AltGallery（bebound/AltGallery）
- 巨魔Pro IPA Store（ipa.g201.com）
- 小笨蛋软件库（app.200699.xyz）
- 叶子源（xk.yeziku.cn）
- 情海网盘（qinghai.json，静态源）

> 每个应用名前的 `[分类]` 标签优先采用源自带分类（更准），源未提供时才按关键词推断；新增应用会在每次更新时自动打标。

完整清单见 [apps_list.md](./apps_list.md) 或 [apps_list.csv](./apps_list.csv)（随每次自动更新同步刷新）。

## 情海源（静态）

情海网盘源单独存放于 [qinghai.json](./qinghai.json)，**不参与自动更新**，内容保持静态；它已同时合并进上面的 `apps.json` 和分类源中。

情海源独立订阅地址：

```
https://gh-proxy.com/https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/qinghai.json
```

## 自动更新

本仓库通过 GitHub Actions **每 6 小时**自动拉取各源、转换并合并更新（UTC 0/6/12/18 点，即北京时间 8/14/20/2 点），无需手动维护，也可在 Actions 页手动触发。

自动更新**只写入**这些生成文件：`apps.json`、4 个分类源（`apps_tools/games/media/other.json`）以及应用清单（`apps_list.md`、`apps_list.csv`）。以下静态资源**不会被自动更新改动**：`qinghai.json`、`qinghai_files.md`、`build_iosqh.py`、`README.md`、`convert_source.py`。

## 本地转换

`convert_source.py` 可手动拉取多源并转换合并：

```bash
python convert_source.py
```

## 注意

- 原始源不含 `bundleIdentifier`，转换时合成唯一 ID（可正常安装，但不会覆盖原版 App）。
- 各源中锁定付费 / 无下载链接的应用未收录。
- 应用 IPA 均来自互联网收集，仅供学习测试，请在 24 小时内卸载。
