# 选一台相机

[English](README.md) · 简体中文 · [GUGU Hub](../README.zh-CN.md)

按拍摄习惯选一台相机。点相机名就能看到操作说明，下载 `.g4c` 和对应的 `SHA256SUMS.txt` 核对文件。

| 相机 | 试试这样拍 | 拍摄档位 | 配方 |
| --- | --- | --- | --- |
| [创作起点](starter/README.zh-CN.md) | 点按对焦，单张拍摄 | 照片 | 公共配方 |
| [FIELD M](field-m/README.zh-CN.md) | 用双拨盘调白平衡和曝光 | 照片、实况照片、视频 | 公共配方 |
| [MMS 03](mms-03/README.zh-CN.md) | 用银色翻盖机的按键拍照 | 照片 | 自带「彩信」「银影」 |
| [放课后 17:03](after-school/README.zh-CN.md) | 锁定对焦、切换镜头，拍完把照片拖进相册 | 照片、实况照片、视频 | 自带「末班电车」 |

四台示例面向 **GUGU iOS 1.1.0**，需要支持**相机级别 1**。用「文件」或 AirDrop 在 GUGU 中打开相机包，导入后到「设置 → 切换相机」选用。用创作起点或 FIELD M 时，可以沿用自己收藏的公共配方。

## 做自己的相机

每台相机的介绍页都指向 [GUGU Creator 中的相机源码](../skills/gugu-creator/assets/cameras/)。在装有 Python 3.11+ 和 Swift 命令行工具的 macOS 上，从仓库根目录运行一次下面的命令，为新作品建立独立 ID。请使用新目录。想换个机身起步，可以把 `starter` 换成 `field-m`、`mms-03` 或 `after-school`。

```sh
python3 skills/gugu-creator/scripts/camera_package.py init ../my-camera --from starter --title "My Camera"
```

按[相机制作流程](../skills/gugu-creator/workflows/camera.md)修改、制包并在手机上试拍。保留署名并注明改动，改过的自带配方也要使用独立 ID。分发时从原来的源码目录重新制包，省略 `--trial`，再用 `--release` 检查成品。

你可以自行分享相机。Hub 欢迎对这四台示例提出改进建议，暂不单独收录第三方相机包。 [参与指南](../CONTRIBUTING.zh-CN.md) · [参考包与摘要](../skills/gugu-creator/workflows/camera-starter.md) · [许可](../LICENSE.zh-CN.md)
