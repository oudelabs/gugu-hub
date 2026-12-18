# GUGU 老屏幕节点 CRT

[English](README.md) · 简体中文

CRT（`ai.oudelabs.node.crt`，G4 协议级别 2，分类 `creative`）模拟传统显像管屏幕的扫描线、荧光栅格和弧面。对输出像素覆盖范围积分，减少取景摩尔纹。

## 许可与署名

- 源码和多语言文案采用 [MIT 许可](LICENSE)。构建使用的 [G4 WASM 头文件](../../skills/gugu-creator/references/g4_node.h)也采用 MIT。
- 扫描重建、弯曲屏幕和荧光遮罩参考 Timothy Lottes 的公共领域实现 `crt-lottes.glsl`，改写为面积平均的虚拟栅格、解析像素积分与保持均值的亮部处理。
- 封面为去除 EXIF 的 640×480 JPEG，左侧为原图，右侧应用 CRT `1.0.0`。见[来源与许可](cover-notice.txt)。

## 成品包

当前源码构建 `2.0.0`，成品摘要见[英文登记表](README.md#package-identity)。此前的包见 [1.0.1 源码及摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/crt)。

## 参数

| 参数 | 类型 | 范围 | 默认值 | 用途 |
| --- | --- | --- | --- | --- |
| `amount` | `number` | 0…1，步长 0.01 | 1 | 效果混合强度，0 直通 |
| `density` | `integer` | 120…420，步长 1 | 240 | 画面短边上的扫描线数 |
| `curvature` | `number` | 0…1，步长 0.01 | 0.35 | 屏幕桶形弯曲 |
| `mask` | `number` | 0…1，步长 0.01 | 0.6 | RGB 荧光栅格强度 |

## 从源码构建

需要 Python 3.11+、带 `wasm32` 目标的 LLVM `clang` 以及 `wasm-ld`。macOS 使用 Homebrew 时可运行 `brew install llvm lld` 安装。构建生成含 WGSL 和 WASM 的未签名跨平台 `.g4n`，可用文件、AirDrop 或局域网二维码导入 GUGU。

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/crt.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/crt.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/crt.g4n --qr import.png --port 0
```

## 实现

`crt_raster` 以面积平均生成线性 Rec.709 虚拟荧光栅格。`crt_screen` 施加等比曲面、解析积分的高斯扫描线和辉光、荧光栅格调制，随后转回线性 Rec.2020。按显示参考 SDR 的 0…1 亮度范围标定，照片 `hdr: "discard"`。图案保持亮度均值，各档 `mask` 取值的平均亮度一致。
