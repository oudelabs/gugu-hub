---
name: gugu-creator
description: 为 GUGU 相机制作、修改、打包或复核 G4 节点（.g4n）与成像配方（.g4r）。适用于用内置节点把画面想法、.cube 或 PNG 3D LUT 做成可试拍配方，开发 WGSL／WASM 成像节点，或校验、试拍与发布 G4 作品。
---

# GUGU Creator

把画面想法做成可在 GUGU 取景、拍照、拍 Live Photo 和录视频的配方。

## 选择工作流

- **做或改配方**。先查 [GUGU 内置节点能力说明](references/official-node-capabilities.md)，用目标 App 已有的节点、参数和材料组合效果。普通 `.cube` 或 PNG 3D LUT 直接用内置 LUT 节点，见[配方快速试拍](workflows/recipe.md#快速试拍内置节点配方)。
- **开发自制节点**。用户明确要节点，或已有节点缺少必要的处理或交互时，走[节点快速试拍](workflows/node.md#快速试拍自制节点)。想马上拍出效果时封装为 `.g4r`，只要节点时交付 `.g4n`。
- **检查现有作品**。只查包结构时跑 `g4_check.py`，说明 `warnings` 和 `notChecked`。要判断画质、用途交付或性能时，走[质量复核](workflows/review.md)。
- **采集原始素材组**。用 GUGU App 采集和导出 `.g4o`，见[原始素材规范](references/original-guide.md#采集与导出)。

## 确定本轮交付

- **快速试拍（默认）**。确认目标画面与关键调值，交付经静态校验的候选和试拍要点。缺少设备、权限或执行环境时，交付已完成的内容并标明待验证项。
- **正式精修或验收**。精修按[配方 SOP](workflows/recipe.md#1-风格合同与节点选择)或[节点 SOP](workflows/node.md#1-成熟实现与视觉基准先行)完成合同、校样与用途核验。改已有作品时，先用原参数复现问题，再按[本轮改动](references/review-evidence.md#按改动选择校样)检查坏例和已认可画面。验收按[质量复核](workflows/review.md)检查候选并记录结论。
- **公开发布**。按[节点交付清单](workflows/node.md#6-交付发版与下一步)或[配方交付清单](workflows/recipe.md#6-交付发版与复核)核对最终候选、封面、许可和摘要。`.g4o` 用 `g4_check.py --release` 检查，再用 `exiftool` 按[原始素材验收规则](references/original-guide.md#验收)复核原件隐私。按本次授权发布，向 GUGU Hub 提 PR 时按仓库的 `CONTRIBUTING.md` 提交源码、小素材和许可，成品包走 Release。

手机上的操作按本次任务授权执行。

## 工具与示例

从 Skill 根目录运行以下命令，需要 Python 3.11+。WebGPU 预览只监听本机，扫码会在局域网临时共享指定的包。也可用文件或 AirDrop 导入。

| 工具 | 用法 |
| --- | --- |
| 检查包 | `python3 scripts/g4_check.py <包>`。发版用 `--release`，并核对报告中的未验项。 |
| 封装 | `python3 scripts/pack_g4.py --prepare <草稿目录> <输出.g4n 或 .g4r>`。草稿结构见[节点源码](workflows/node.md#源码工程source目录结构)或[配方源码](workflows/recipe.md#4-封装文案与身份规则)。 |
| 单节点试拍与 WebGPU 预览 | 命令和调参步骤见[节点快速试拍](workflows/node.md#快速试拍自制节点)。 |
| 手机导入 | 文件、AirDrop 与扫码步骤见[手机导入](workflows/recipe.md#手机导入)。 |

字段与接口按需查 [G4 包格式](references/g4.md)、[配方规范](references/recipe-guide.md)、[节点规范](references/node-guide.md)及[节点运行接口](references/node-interface.md)。[来源清单](references/source-manifest.json)用 `source` 标识上游规范，公开副本用 `snapshot` 定位到 `references/`，核对 `snapshotSHA256`。工具的 `tools[].source` 从 GUGU Hub 根目录解析，单独安装 Skill 时在 `scripts/` 按文件名核对 `sha256`。
