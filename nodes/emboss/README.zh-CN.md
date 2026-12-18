# GUGU 浮雕节点 Emboss

[English](README.md) · 简体中文

Emboss（`ai.oudelabs.node.emboss`，G4 协议级别 2，分类 `creative`）从画面明暗生成多尺度浅浮雕，以单方向光表现细节、轮廓和体积。

## 许可与署名

- 源码和多语言文案采用 [MIT 许可](LICENSE)。构建使用的 [G4 WASM 头文件](../../skills/gugu-creator/references/g4_node.h)也采用 MIT。
- 封面为去除 EXIF 的 640×480 JPEG，左侧为原图，右侧应用 Emboss `1.0.0`。见[来源与许可](cover-notice.txt)。

## 成品包

当前源码构建 `2.0.0`，成品摘要见[英文登记表](README.md#package-identity)。此前的包见 [1.0.1 源码及摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/emboss)。

## 参数

| 参数 | 类型 | 范围 | 默认值 | 用途 |
| --- | --- | --- | --- | --- |
| `relief` | `number` | 0…1，步长 0.01 | 0.45 | 浮雕深度 |
| `light_angle` | `number`（°） | 0…360，步长 1 | 225° | 光源方向，0° 向右，顺时针为正 |
| `light_height` | `number`（°） | 10…80，步长 1 | 40° | 光源相对于表面的高度角 |
| `color` | `color` | 线性 Rec.2020 RGBA | 暖灰石膏（`#dcd7ca`） | 材质色与叠加到原图的透明度 |

## 从源码构建

需要 Python 3.11+、带 `wasm32` 目标的 LLVM `clang` 以及 `wasm-ld`。macOS 使用 Homebrew 时可运行 `brew install llvm lld` 安装。构建生成含 WGSL 和 WASM 的未签名跨平台 `.g4n`，可用文件、AirDrop 或局域网二维码导入 GUGU。

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/emboss.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/emboss.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/emboss.g4n --qr import.png --port 0
```

## 实现

将感知亮度降采样到相对参考尺寸的高度网格，短边最多 960 格。用可分离高斯分别处理 1 个参考像素的细尺度和 6 个参考像素的粗尺度。`em_slope` 求表面梯度和凹槽遮蔽，`em_shade` 施加方向漫反射与少量 Blinn–Phong 高光。效果尺度锚定输入短边，取景、照片、Live Photo 和视频的浮雕质感一致。
