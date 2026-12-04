# 秋日银杏原始素材

[English](README.md) · 简体中文

原始素材组 `f8071100-73e2-4bcd-89db-a39de243df91`，修订 `1`，ABI `1`，用 iPhone 15 Pro 拍摄。覆盖 `linear-raw`、`raw`、`log`、`system` 四种 G4 输入来源。

## 场景与原件

明亮蓝天下的银杏、树荫下的草地和较暗的树干，可以用来比较天空与树叶颜色、高光过渡、光晕和颗粒。

| 包内路径 | 类型 | `inputSource` | 采集规格（均为 1× 主摄） | 编码尺寸 | 方向 | 时长 |
| --- | --- | --- | --- | --- | --- | --- |
| `originals/proraw.dng` | `photo` | `linear-raw` | Apple ProRAW 12 MP | 4032×3024 | EXIF 6 | — |
| `originals/bayer.dng` | `photo` | `raw` | Bayer RAW 12 MP | 4032×3024 | EXIF 6 | — |
| `originals/system.jpg` | `photo` | `system` | 系统 JPEG，Display P3 | 4032×3024 | EXIF 6 | — |
| `originals/system.mov` | `video` | `system` | H.264 SDR，30 fps，Display P3 | 1440×1080 | 90° | 2.998 s |
| `originals/apple-log.mov` | `video` | `log` | Apple ProRes 422，10 位 Apple Log，30 fps，Rec.2020 | 1920×1080 | 90° | 3.000 s |

这一组涵盖表中原件。Live Photo 静动态配对和 Apple Log 2 需用其他素材验证。原件已核对 EXIF GPS、XMP 位置字段、QuickTime ISO 6709、相机序列号和可识别的人像特写。

## 成品包

完整 `.g4o` 由 GitHub Release 提供，文件身份与摘要见[英文登记表](README.md#release-package)。下载后可校验，或通过 Files、AirDrop 和局域网二维码导入 iPhone 的 GUGU。

```sh
python3 ../../skills/gugu-creator/scripts/g4_check.py --release /path/to/autumn-ginkgo.g4o
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py /path/to/autumn-ginkgo.g4o --qr import.png --port 0
```

## 许可

封面与 `.g4o` 原件均采用 [CC BY-NC 4.0](licenses/license.txt)。
