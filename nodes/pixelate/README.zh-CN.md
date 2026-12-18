# GUGU 像素化节点 Pixelate

[English](README.md) · 简体中文

Pixelate（`ai.oudelabs.node.pixelate`，G4 协议级别 2，分类 `creative`）将画面切分成可调大小的方块，每块颜色取内部像素的面积平均。

## 许可与署名

- 源码和多语言文案采用 [MIT 许可](LICENSE)。构建使用的 [G4 WASM 头文件](../../skills/gugu-creator/references/g4_node.h)也采用 MIT。
- 封面为去除 EXIF 的 640×480 JPEG，左侧为原图，右侧应用 Pixelate `1.0.0`。见[来源与许可](cover-notice.txt)。

## 成品包

当前源码构建 `2.0.0`，成品摘要见[英文登记表](README.md#package-identity)。此前的包见 [1.0.1 源码及摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/pixelate)。

## 参数

| 参数 | 类型 | 范围 | 默认值 | 用途 |
| --- | --- | --- | --- | --- |
| `size` | `number`（%） | 0.2…15，步长 0.1 | 2 | 方块边长占画面短边的百分比 |

## 从源码构建

需要 Python 3.11+、带 `wasm32` 目标的 LLVM `clang` 以及 `wasm-ld`。macOS 使用 Homebrew 时可运行 `brew install llvm lld` 安装。构建生成含 WGSL 和 WASM 的未签名跨平台 `.g4n`，可用文件、AirDrop 或局域网二维码导入 GUGU。

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/pixelate.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/pixelate.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/pixelate.g4n --qr import.png --port 0
```

## 实现

`prepare.c` 以画面中心生成对称方格。`px_rows` 按行对每格内像素求平均，`px_cells` 合并竖向平均，`px_paint` 输出各格均值。扩展线性 Rec.2020 上的面积平均能减少细纹在取景、照片、Live Photo 和视频中的闪烁。节点声明 `hdr: "preserve"`，保留 HDR 高光。
