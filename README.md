# ios-source

小王子 iOS 软件源（AltStore / SideStore / LiveContainer 格式）。

## 源地址

```
https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps.json
```

在 SideStore / LiveContainer 中「添加源」处粘贴该地址即可导入。

## 说明

- 源数据来自[小王子 iOS 官方软件源](https://wz.iospo.cn/appstore)（爱签 / ESign 格式），已转换为 AltStore 源格式。
- 共收录 **63** 个应用（工具、游戏、影音等）。
- 原源中 22 个锁定付费 / 信息卡应用因无直接下载链接，未收录。

## 本地转换

`convert_source.py` 可将原始源重新转换为本格式：

```bash
python convert_source.py
```

## 注意

- 原始源中不含 `bundleIdentifier`，转换时用 `com.iospo.wz.<name><hash>` 合成了唯一 ID（可正常安装，但不会覆盖原版 App）。
- 应用 IPA 均来自互联网收集，仅供学习测试，请自行甄别风险。
