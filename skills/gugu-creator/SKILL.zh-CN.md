# GUGU Creator

[English](SKILL.md) · 简体中文

用相机机身设计拍摄体验，用配方设计取景和成片效果。

## 适用版本

| 目标 App | 节点与配方 | 相机 |
| --- | --- | --- |
| [随附规则](references/builtin-validation.json) 的 `iosVersion` 对应的 GUGU iOS | G4 协议级别 2 | 相机级别 1 |
| GUGU iOS 1.0.0 | 首发格式，使用原版示例 | 不支持 |

这是本套示例的制作目标。实际安装、拍摄和保存需在目标版本确认。Android 请单独核对版本支持。

## 选择工作流

- **做或改相机**。定制取景框、皮肤、快门手势、镜头切换和收片动效，走 [G4C 相机制作](workflows/camera.md)。用随附的 `scripts/camera_package.py` 创建、预览和打包，需要 macOS、Python 3.11+ 和 Swift。检查与交付 `.g4c` 也走相机流程。
- **做或改配方**。风格有多种会明显影响成片的解读时，先[对齐画面预期](workflows/recipe.md#对齐画面预期)。选节点和路线前[核对目标 App](workflows/recipe.md#核对目标-app)，优先组合目标版本已有的节点、参数和材料。普通 `.cube` 或 PNG 3D LUT 直接用内置 LUT 节点，见[配方快速试拍](workflows/recipe.md#快速试拍内置节点配方)。
- **开发自制节点**。用户明确要节点，或已有节点缺少必要的处理或交互时，走[节点快速试拍](workflows/node.md#快速试拍自制节点)。想马上拍出效果时封装为 `.g4r`，只要节点时交付 `.g4n`。
- **设计节点封面**。新节点没有指定风格时，按[节点封面风格](workflows/node.md#节点封面风格)做炭黑底光学示意图。配方另用本版实际成片。
- **检查节点、配方或原始素材**。只查包结构时跑 `g4_check.py`，说明 `warnings` 和 `notChecked`。要判断画质、用途交付或性能时，走[质量复核](workflows/review.md)。
- **采集原始素材组**。用 GUGU App 采集和导出 `.g4o`，见[原始素材规范](references/original-guide.md#采集与导出)。

制作独立配方或相机自带配方时，按[完整实例参数](workflows/recipe.md#完整实例参数)核对准确版本。导出时写全默认值和材料引用，省略由节点按索引选择的材料。交付时分别报告参数检查范围、App 导入和实拍结果。

制作配方时，用户可[自选封面和作品信息](workflows/recipe.md#可选设置)，包括名称、语言、分类、快捷项与拍摄提示。已有选择直接沿用，用户交给你决定时按默认方案继续。

## 确定本轮交付

相机按[相机制作流程](workflows/camera.md)交付。以下步骤适用于节点、配方和原始素材。

- **快速试拍（默认）**。确认目标画面与关键调值，交付候选和试拍要点。分别说明[包结构、目标 App 导入、实拍交付](workflows/recipe.md#5-校验预览与手机试拍)的验证范围。有设备和本次授权时，用最终候选回验；缺少条件时标明待验证项。
- **正式精修或验收**。精修按[配方 SOP](workflows/recipe.md#1-风格合同与节点选择)或[节点 SOP](workflows/node.md#1-成熟实现与视觉基准先行)完成合同、校样与用途核验。改已有作品时，先用原参数复现问题，再按[本轮改动](references/review-evidence.md#按改动选择校样)检查坏例和已认可画面。验收按[质量复核](workflows/review.md)检查候选并记录结论。
- **公开发布**。按[节点交付清单](workflows/node.md#6-交付发版与下一步)或[配方交付清单](workflows/recipe.md#6-交付发版与复核)核对最终候选、封面、许可和摘要。`.g4o` 用 `g4_check.py --release` 检查，再用 `exiftool` 按[原始素材验收规则](references/original-guide.md#验收)复核原件隐私。按本次授权发布，向 GUGU Hub 提 PR 时按仓库的 `CONTRIBUTING.md` 提交源码、小素材和许可，成品包走 Release。

手机上的操作按本次任务授权执行。

## 工具与示例

在配方中[按用途绑定转换节点](references/recipe-guide.md#转换节点绑定)，用 `pack_g4.py --prepare` 封装。相机照片转换在目标 iOS App 中实拍核验。工作区转换在作品工作区用绑定的视频或 Live Photo 预览和保存。检查或封装 AAC-LC `.m4a` 材料需要 FFmpeg。

从 Skill 根目录运行以下命令，需要 Python 3.11+。WebGPU 预览只监听本机，扫码会在局域网临时共享指定的包。也可用文件或 AirDrop 导入。

| 工具 | 用法 |
| --- | --- |
| 相机 | [制作与导入相机](workflows/camera.md) |
| 检查节点、配方和原始素材 | `python3 scripts/g4_check.py <包>`。对目标版本全部内置节点[离线核对](workflows/recipe.md#完整实例参数)级别、实例参数、材料路径与转换接线。查看警告和未验项，在目标 App 确认实际可用性。 |
| 核对 Creator 版本 | `python3 scripts/g4_check.py --identity`。将发行清单、检查器和规则摘要与制包报告的 `creator` 对照。 |
| 添加内置节点实例 | `python3 scripts/pack_g4.py --instance tone light`。将输出加入 `nodes` 并在路线中引用 `light`。用 `--help` 查看可选模板。 |
| 从内置节点示例创建配方 | `python3 scripts/pack_g4.py --init-recipe last-train ../my-look`。也可选 `mms` 或 `silver`。见[电脑制作](workflows/recipe.md#电脑上从示例开始)。 |
| 封装 | `python3 scripts/pack_g4.py --prepare <草稿目录> <输出.g4n 或 .g4r>`。草稿结构见[节点源码](workflows/node.md#源码工程source目录结构)或[配方源码](workflows/recipe.md#4-封装文案与身份规则)。 |
| 单节点试拍与 WebGPU 预览 | 命令和调参步骤见[节点快速试拍](workflows/node.md#快速试拍自制节点)。 |
| 手机导入 | 文件、AirDrop 与扫码步骤见[手机导入](workflows/recipe.md#手机导入)。 |

开发包读取器或 GPU 后端时，可用 [GUGU Hub 一致性验证套件](https://github.com/oudelabs/gugu-hub/blob/main/conformance/README.zh-CN.md)比对固定样本和预期结果。制作和检查自己的作品无需下载套件。

字段与接口按需查 [G4 包格式](references/g4.md)、[配方规范](references/recipe-guide.md)、[节点规范](references/node-guide.md)及[节点运行接口](references/node-interface.md)。[来源清单](references/source-manifest.json)用 `source` 标识上游规范，公开副本用 `snapshot` 定位到 `references/`，核对 `snapshotSHA256`。工具的 `tools[].source` 从 GUGU Hub 根目录解析，单独安装 Skill 时去掉 `skills/gugu-creator/` 前缀后逐项核对 `sha256`。
