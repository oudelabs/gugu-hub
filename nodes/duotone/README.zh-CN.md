# GUGU 双色调节点 Duotone

[English](README.md) · 简体中文

Duotone（`ai.oudelabs.node.duotone`，G4 协议级别 2，分类 `adjust`）是纯 WGSL 入门范例。只需 Python 3.11+ 和支持 WebGPU 的浏览器。可直接编辑 `package/shaders/duotone.wgsl` 或 `package/manifest.json`，保存后浏览器热重载，用 `pack_g4.py --prepare` 制包。

## 许可与署名

- 节点源码、清单和多语言文案采用 [MIT 许可](LICENSE)。
- [封面](package/licenses/cover.txt)为去除 EXIF 的 640×480 JPEG，左侧为原图，右侧应用 `1.0.0` 默认参数。封面采用 CC BY 4.0。

## 成品包

当前源码构建 `2.0.0`，成品摘要见[英文登记表](README.md#release-package)。此前的包见 [1.0.1 源码及摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/duotone)。

## 参数

| 参数 | 类型 | 范围或预设 | 默认值 | 用途 |
| --- | --- | --- | --- | --- |
| `amount` | `number` | 0…1，步长 0.01 | 1 | 与原图的混合强度。0 直通 |
| `contrast` | `number` | −0.5…0.5，步长 0.01 | 0.12 | 用平滑 S 曲线拉开明暗 |
| `shadow_color` | `color` | `#1a2b56`、`#2b1d14`、`#0f332e`、`#3d1635` | `[0.016, 0.036, 0.095, 1]` | 暗部色调，线性 Rec.2020 |
| `highlight_color` | `color` | `#f5d092`、`#f4e6d2`、`#a8f0e0`、`#f7b2c4` | `[0.92, 0.72, 0.42, 1]` | 亮部色调，线性 Rec.2020 |

## 构建与预览

在本目录运行：

```bash
# 1. Live WebGPU browser preview with automatic hot reload on file edits
python3 ../../skills/gugu-creator/scripts/preview_g4.py package

# 2. Pack directly into a portable unsigned .g4n (auto-fills files & WGSL source digests)
python3 ../../skills/gugu-creator/scripts/pack_g4.py --prepare package release-out/duotone.g4n

# 3. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/duotone.g4n

# 4. Send to iPhone over LAN QR
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/duotone.g4n --qr import.png --port 0
```

## 实现

单遍 WGSL 计算着色器从预乘扩展线性 Rec.2020 输入求 BT.2020 亮度。将亮度转换到感知域，应用保端点的 S 曲线，再回到线性域，在暗部色与亮部色之间插值，并按 `amount` 与原图混合。使用 f32 运算，输出预乘 RGBA16F。本示例按整图执行。改成分块计划时，写出用局部坐标 `id.xy`，读取时计算整图位置。

`colorDomain` 的输入和输出均为 `display`，`hdr: "discard"`。`bypassWhen: {"amount": 0}` 表示数值为零时直通。`photo`、`preview`、`video` 共用轻量的 `main` 计划。
