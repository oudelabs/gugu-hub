<!-- 生成参考；源文件 docs/originals.md；参考集版本 2026-12-04；请修改源文档后同步。命令从 Skill 根目录运行。 -->

# 原始素材规范

[English](original-guide.en.md) · 简体中文

版本：2026-12-04。本文规定什么是原始素材、怎样采集、核实与授权，以及 `.g4o` 包的目录与清单。原始素材是处理前的真实输入，用于节点校样、配方复现和问题定位，App 中称“素材库”。通用包格式、身份与版本见 [G4 通用包格式](g4.md)。

## 什么是原始素材

- 处理前的真实输入：照片（含 RAW）、视频，以及真实配对的 Live Photo。
- 本机保存采集到的 DNG、HEIC、MOV 等原件。导出 `.g4o` 时，带定位的文件使用已清除定位元数据的副本，保留原始格式和画质。见[采集与导出](#采集与导出)。
- 成片、缩略图、效果对比图和参考作品不是原始素材。普通照片加一段无关视频不是 Live Photo。

## 采集与导出

原始素材仅通过手机 App 采集并导出。原件信息、文件清单与摘要由 App 自动生成。

1. **确认素材与授权**：只采集本次愿意分享且有权分享的内容，写明再分发许可；含可识别人物的必须取得本人同意。
2. **采集与成组**：在手机 App 中采集所需原件，一组对应一个场景，如逆光人像、夜景、高光、饱和色、运动。缺少 RAW、Log、视频或 Live Photo 时如实说明，不得以改名或合成替代缺少的类型。
3. **核实信息**：App 根据实际采集方式与原件解码结果记录类型、来源、尺寸、方向、时长与颜色；未能确认的信息保持未知，不按扩展名或外观推定。字段含义、配对与冲突的处理见[原件优先](#原件优先)。
4. **检查隐私**：核对人物与设备信息。App 采集时不写入定位。若原件带有 EXIF GPS、XMP 地点或视频位置元数据，导出时在副本中清除并复核，再把副本写入包。本机原件保持不变。无定位的原件可直接入包，同一修订重复导出应得到相同的包身份。相机序列号、拍摄者等其他元数据可能保留，分享前须自行核对。
5. **导出素材包**：在手机 App 素材库中选择已采集的素材组，导出 `.g4o`。素材组在采集成组时按[归属](g4.md#归属)生成 ID；修改自己的素材组时修订号加 1，见[配方与原始素材的修订](g4.md#配方与原始素材的修订)。

## 原始素材包格式

### 目录结构

```text
manifest.json            必有。身份、作者、原件描述、文件清单
originals/               实际交付的照片和视频，已去除定位元数据
media/cover.jpg          可选。由原件生成的封面
licenses/                许可与署名
```

- 清除定位仅处理导出副本的元数据，保留原始影像编码、静动态配对、方向、时序与解读颜色所需的信息。`files` 记录实际入包文件的大小与摘要。见[采集与导出](#采集与导出)。
- 封面与缩略图属于派生内容，不得标为原件。
- `originals/` 下的每个文件恰好被一项 `assets` 引用。

### `manifest.json`

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定为 `ai.oude.original` |
| `abi` | 是 | 格式与接口级别，当前为 `1`，见[版本与未知内容](g4.md#版本与未知内容) |
| `id` | 是 | 素材组 ID，创建时随机生成的小写 UUIDv4，见[ID 格式](g4.md#id-格式) |
| `version` | 是 | 修订号，见[配方与原始素材的修订](g4.md#配方与原始素材的修订) |
| `title` | 否 | 素材组名称或场景，如“逆光人像” |
| `author` | 否 | 拍摄者或提供者，见[作者](g4.md#作者) |
| `assets` | 是 | 原件列表，1…32 项 |
| `cover` | 否 | 固定为 `media/cover.jpg` |
| `license` | 是 | 许可文件路径 |
| `files` | 是 | 记录包内文件的 `bytes` 与 `sha256`，排除根目录的 `manifest.json`，见 [G4 清单规则](g4.md#清单) |

`title` 与 `assets[].source` 直接写文字，保留原文，不做本地化。

`assets` 的每一项：

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `file` | 是 | 原件路径，位于 `originals/` 下 |
| `kind` | 是 | `photo`（照片，含 RAW）、`video`（视频）或 `embeddedMotionPhoto`（照片内嵌动态片段的单个文件，如 Android 的动态照片） |
| `inputSource` | 否 | App 根据实际采集方式记录的配方输入来源：`system`、`raw`、`linear-raw` 或 `log`，含义见[输入与输出](recipe-guide.md#输入与输出)；导入时按下文[原件优先](#原件优先)核实，不认识的取值见 [G4 通用包格式](g4.md#版本与未知内容) |
| `source` | 是 | 真实来源的文字说明，如设备与拍摄方式；未知时写明未知 |
| `group` | 否 | 成组关系 `{"id": …, "role": …}`。`id` 由小写字母、数字和 `-` 组成；`role` 为 `still`（静态照片）或 `motion`（动态片段） |
| `width`、`height` | 否 | 宽高（像素），取值来源见下表 |
| `orientation` | 否 | `photo` 和 `embeddedMotionPhoto` 按静态图填写 EXIF 方向值 1…8；`video` 为显示时的顺时针旋转角 0、90、180 或 270 |
| `duration` | 否 | 仅 `video` 和 `embeddedMotionPhoto` 可填写视频轨时长，单位为秒，须为有限正数。`photo` 必须省略此字段，包括双文件动态照片中的静态照片 |

### 原件优先

原件解码得到的信息是事实依据，清单中的字段只是声明。

| 字段 | 事实来源 |
| --- | --- |
| `width`、`height` | DNG 为 `DefaultCropSize`；HEIF 为主图的 `ispe`；JPEG、PNG 为图像尺寸；视频为视频轨的编码尺寸。均为应用方向之前的值 |
| `orientation` | JPEG、DNG 为 EXIF 方向；HEIF 为 `irot`／`imir`，忽略 EXIF 方向；视频为轨道变换矩阵中的旋转，带镜像的视频不填 |
| `duration` | 视频轨时长，与声明相差不超过一帧即视为一致 |
| `inputSource` | 带 CFA 的 DNG 为 `raw`，线性 DNG 为 `linear-raw`，能从元数据确定 Log 曲线的视频为 `log`，能确认可按普通图像或视频正确解码的为 `system`；无法确认解码方式时保持未知 |

- 原件能确定的信息与受支持的声明冲突时，整包拒绝导入。
- 原件不能确定的信息采用受支持的声明；两者都没有时保持未知，不按文件名、扩展名或文字说明推定。
- `inputSource` 先采用原件能确定的来源，再采用受支持的声明。缺少或不认识的声明不覆盖原件判定；只有原件能确认可按普通图像或视频正确解码时，才按 `system` 使用。仍无法确定来源时，App 标为来源未确认，该原件不可选作配方输入。
- 因解码器能力不同，一方能确定、另一方不能确定，不算冲突。
- 原件只能用于与最终确定的来源相符的配方输入；路线的 `bySource` 据此选择。来源声明不代替解码所需的信息与能力；无法按该来源正确解码时，该原件不可用于相应路线。

### 动态照片

- 由两个文件组成的动态照片（如 Live Photo），两项使用相同的 `group.id`，`role` 分别为 `still` 与 `motion`，每个 `group.id` 恰好对应这两项。
- 单个文件的动态照片用 `kind: "embeddedMotionPhoto"`，不写 `group`。
- 清单中的成组关系只是声明。App 必须从原件自身的配对信息（例如 Apple 的内容标识、Android 动态照片的 XMP 描述）核实；缺件、重复、原件中没有配对信息或与声明冲突时，整包拒绝导入。

### 原件要求

- 每份原件都是处理前的真实输入；动态照片必须是真实的配对。
- 只放有权分享的素材，许可写明再分发范围；不放他人私人影像。
- 大小上限见 [G4 通用包格式](g4.md#大小)。

### 导入后

App 将原件登记到素材库，可在配方编辑中选作输入；素材不会成为配方的一部分。导入的他人素材组只读，见[配方与原始素材的修订](g4.md#配方与原始素材的修订)；同一 ID＋修订、包身份不同的素材组按包身份并存。更高修订按[导入时的版本替换](g4.md#导入时的版本替换)处理，已被选作校样的原件仍按原引用读取。

## 验收

分享前核对：原件可解码；类型、尺寸、方向、颜色与来源的描述正确；Live Photo 配对真实；许可与授权范围清楚。缺失信息与未验证项目如实记录。原始素材可以单独分享，也可以随配方一起分享。

公开发布时，先对最终 `.g4o` 执行 `g4_check.py --release`。再把同一个包解到临时目录，使用下面的 ExifTool 命令只读检查入包原件，包括 Live Photo 的静态与动态文件。

```sh
exiftool -r -a -G1 -s -ee /path/to/unpacked/originals/
```

- 对照 `assets[].file` 确认每份原件都有输出，核对 EXIF GPS、XMP 地点、QuickTime 位置以及相机或镜头序列号。拍摄者、备注等自填字段只能包含已授权公开的信息。被跳过或无法读取的原件记为未验。
- 发现待移除的字段时，修正导出副本，重新导出并复核最终包。确认方向、颜色描述、影像时序与 Live Photo 配对仍可读取。

## 示例

```json
{
  "type": "ai.oude.original",
  "abi": 1,
  "id": "7c1e4b2a-5d3f-4e8a-b6c9-2f0a1d3e5b77",
  "version": 1,
  "title": "逆光人像",
  "author": {"name": "示例作者"},
  "assets": [
    {"file": "originals/portrait.dng", "kind": "photo", "inputSource": "linear-raw",
     "source": "iPhone 15 Pro，ProRAW 48MP", "width": 8064, "height": 6048, "orientation": 6},
    {"file": "originals/live.heic", "kind": "photo", "inputSource": "system",
     "source": "iPhone 15 Pro，Live Photo 静态照片", "group": {"id": "walk-1", "role": "still"}},
    {"file": "originals/live.mov", "kind": "video", "inputSource": "system",
     "source": "iPhone 15 Pro，Live Photo 动态片段", "group": {"id": "walk-1", "role": "motion"}, "duration": 3.0}
  ],
  "license": "licenses/license.txt",
  "files": {
    "originals/portrait.dng": {"bytes": 0, "sha256": "<制包生成>"},
    "originals/live.heic": {"bytes": 0, "sha256": "<制包生成>"},
    "originals/live.mov": {"bytes": 0, "sha256": "<制包生成>"},
    "licenses/license.txt": {"bytes": 0, "sha256": "<制包生成>"}
  }
}
```
