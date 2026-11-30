# ios-source

iOS 软件源（AltStore / SideStore / LiveContainer 格式）。

## 源地址

### 源 1：小王的ipa资源聚合

```
https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/apps.json
```

### 源 2：情海网盘 iOS资源专区

```
https://raw.githubusercontent.com/Bakaflamemaster/ios-source/main/qinghai.json
```

在 SideStore / LiveContainer 中「添加源」处粘贴对应地址即可导入。

## 更新方式

- `apps.json`：由 GitHub Actions 每小时自动同步（源：wz.iospo.cn）。
- `qinghai.json`：手动更新（源：wp.iosqh.top），本地运行 `python build_iosqh.py` 后提交。

## 本地转换

```bash
python convert_source.py    # 小王子源 -> apps.json
python build_iosqh.py       # 情海网盘 -> qinghai.json
```

## 注意

- 两个源均不含真实 `bundleIdentifier`，转换时合成了唯一 ID（可正常安装，但不会覆盖原版 App）。
- 应用 IPA 均来自互联网收集，仅供学习测试，请自行甄别风险。
