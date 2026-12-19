# GUGU Hub 许可声明

[English](LICENSE.md) · 简体中文

版本：2026-12-19。本仓库由 OUDE（杭州偶得网络科技有限公司，以下简称 OUDE）发布，Copyright (c) 2026 杭州偶得网络科技有限公司。各部分适用以下许可：

| 内容 | 许可 |
| --- | --- |
| `skills/gugu-creator/references/camera.schema.json`、`skills/gugu-creator/assets/cameras/` 下的相机清单、机身声明及机身本地化文案 | MIT |
| `skills/gugu-creator/assets/cameras/` 下的插画、封面、自制音效与配方 | OUDE 按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 授权。MMS 03 的快门采样由 LamaMakesMusic 以 CC0 提供。保留各相机与配方中的署名及许可。 |
| `skills/gugu-creator/scripts/camera_*.py`、`skills/gugu-creator/scripts/camera_page.swift`、`skills/gugu-creator/references/camera-body-rules.json` 及 `skills/gugu-creator/references/builtin-validation.json` | [PolyForm Shield 1.0.0](https://polyformproject.org/licenses/shield/1.0.0) |
| [G4 包读取与 WGSL 一致性验证套件](conformance/README.zh-CN.md) | 套件代码、文档、索引、合成材料及随附的 G4 协议级别 2 接口采用 MIT 许可。读取套件内的 GUGU Creator 保留 `gugu-creator/LICENSE.md`、`gugu-creator/LICENSE.zh-CN.md` 及随附声明中列明的原许可。外部工具链及 Cargo 依赖保留各自许可。 |
| `CONTRIBUTING.md`、`SECURITY.md`、`README.md`、本文件及这些文档的语言版本、`cameras/` 和 `conformance/` 下的 Markdown 指南，以及 `skills/gugu-creator/` 的说明、工作流、[独立分发许可](skills/gugu-creator/LICENSE.zh-CN.md)与规范文档快照 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `skills/gugu-creator/scripts/preview_g4.py`、`recipes/*/build.py`、根目录的 `.gitignore`、`.github/workflows/`、`.github/scripts/prepare_audit.py`、`.github/generated.json`，以及 `skills/gugu-creator/references/` 中的 ABI 接口文件与清单（`g4-abi-1.wgsl`、`g4-abi-2.wgsl`、`g4-gradient-mask.wgsl`、`g4_node.h`、`source-manifest.json`） | MIT，全文见下文 |
| `skills/gugu-creator/scripts/` 中的 `g4_check.py`、`pack_g4.py`、`serve_import_qr.py` 与 `.github/scripts/audit_repo.py` | [PolyForm Shield 1.0.0](https://polyformproject.org/licenses/shield/1.0.0)。Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司 |
| `nodes/spektranode/` | 源码为 [GPL-3.0-only](nodes/spektranode/LICENSE)，烘焙光谱胶卷与相纸数据为 [CC BY-SA 4.0](nodes/spektranode/SPEKTRAFILM_LICENSE.txt)（源自 Andrea Volpato / Spektrafilm）；详见该目录 `README.md` 与许可文件 |
| `nodes/duotone/`、`nodes/pixelate/`、`nodes/emboss/`、`nodes/crt/` | 源码均为 MIT（见各自目录 `LICENSE`；`crt` 扫描线与荧光栅格模型参考 Timothy Lottes 公有领域 `crt-lottes.glsl`） |
| `nodes/` 中其他收录的开源节点 | 按各自目录 `LICENSE`、`licenses/license.txt` 及 `README.md` 声明的开源许可授权 |
| `recipes/` 中收录的开源配方 | 配方说明、清单与本地化文案默认适用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)（如另行声明开源许可，以与 `manifest.json` 同级的 `licenses/license.txt` 和作品目录根的 `README.md` 为准）；随包携带的第三方或开源节点、材料按各自包内 `licenses/`；引用的内置官方节点不随包分发 |
| `originals/` 中收录的原始素材组（含 Release 中的 `.g4o` 原件） | 默认适用 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)（如目录内另行声明许可，以其 `licenses/license.txt` 与 `README.md` 为准） |
| 封面、样张与样视频 | 按各自来源说明或所属目录 `licenses/cover.txt` / `cover-notice.txt` 的许可单独授权，不随所属资源的许可再授权；没有这两种说明的（例如 `originals/autumn-ginkgo/` 由原件生成的封面），封面随所属资源的许可授权 |
| GUGU 内置的官方节点包 | 不在本仓库分发，只随 GUGU App 内置；只许在 GUGU 中使用，见包内 `licenses/license.txt` 与 GUGU 使用条款 |

本文中的 GUGU 指 OUDE 发布的相机 App。

第三方代码、模型、LUT、字体、纹理和影像按各自许可保存。作者可自行定价分享自制配方，包括只引用 GUGU 内置官方节点的配方。配方授权仅涵盖作者有权许可的内容，引用内置节点不授予分发节点包的权利。GUGU 首装官方配方的原有设置与封面只可在 GUGU 中使用和免费分享。含有这些内容的配方，包括基于官方配方的改编，均不得出售。作者自行分发的作品适用作者声明的许可。参与本仓库的方式见[参与指南](CONTRIBUTING.zh-CN.md)。

## 名称与标识

GUGU 和 GUGU Hub 的名称与标识不在以上任何许可范围内。可以如实说明与 GUGU 兼容，但不得把这些名称或标识用作其它产品、服务或资源集合的名称，也不得暗示由 OUDE 提供或认可。

## 格式来源与署名

如果你的产品公开支持 GUGU 文件（`.g4n`、`.g4r`、`.g4o`、`.g4c`）的读写、转换或预览，请在功能说明或关于页注明「兼容 [GUGU](https://gugu.cam) 文件格式」。

如果你基于 GUGU 文件格式修改并发布自己的格式，即使使用新名称，也请注明「本格式参考了 [GUGU](https://gugu.cam) 的文件格式规范」。

以上两条是格式来源标注请求。分享格式规范原文或改编版本时，按 CC BY 4.0 署名，保留版权与许可声明，并注明改动。

## MIT 许可全文（适用于上表列明的文件）

Copyright (c) 2026 杭州偶得网络科技有限公司

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
