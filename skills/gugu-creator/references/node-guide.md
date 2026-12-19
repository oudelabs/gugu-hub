<!-- 生成参考；源文件 docs/nodes.md；参考集版本 2026-12-19；请修改源文档后同步。命令从 Skill 根目录运行。 -->

# 节点规范

[English](node-guide.en.md) · 简体中文

版本：2026-12-19。本文规定节点的定义、执行模型、制作与验收要求，以及 `.g4n` 包格式。程序与 App 之间的调用、数据和事件见[节点运行接口规范](node-interface.md)，通用包格式、身份与版本见 [G4 通用包格式](g4.md)。

**G4 协议级别 2 已随 GUGU iOS 1.1.0 发布。** 使用前请查阅[级别表](g4.md#级别表)，并确认所用工具和目标 App 支持所需功能。

- 清单与控件见 [`manifest.json`](#manifestjson)、[参数与控件](#参数与控件)。
- [转换节点](#转换节点)按输入媒体声明出口，详见[抽帧与累积](#抽帧与累积)、[视频时间映射](#视频时间映射)和[出口音轨](#出口音轨)。
- 计划、各用途与性能相关约束见[执行阶段](#执行阶段)、[四种用途](#四种用途)、[分块](#分块)和 [CPU 与 GPU 分工](#cpu-与-gpu-分工)。
- 封装与样例见[节点包格式](#节点包格式)、[封面](#封面)、[示例附录](#示例附录)。

## 什么是节点

G4 节点分为三类。[拍摄辅助](#拍摄辅助)（`assist`）提供取景参考或现场声音。处理节点（`processing`）处理画面或声音，其中处理画面的称为图像处理节点。[转换节点](#转换节点)（`conversion`）声明输入媒体类型和具名出口。宿主提供输入并交付最终产物。下图是一条只含图像处理的路线。

```text
输入图像 → [影调] → [颗粒] → [光晕] → 输出图像
              ↑         ↑        ↑
            参数      参数     参数、运行输入
```

- **配方**通过路线安排节点的处理顺序。路线可以为空，同一节点可用于多份配方。
- 每个图像处理节点只有**一个主图像输入**。需要的其它图像以材料（`material` 参数）或运行输入（如人脸、蒙版、`recipe.input`）提供，不另设图像输入口。
- **节点包**提供能力声明、描述及所需的程序和材料，目录与清单格式见[节点包格式](#节点包格式)。App 只提供通用的调度、颜色管理和运行输入，不为某个效果写专门代码。
- 图像处理节点必须支持[四种用途](#四种用途)。转换节点按输入媒体类型声明出口。Live Photo 和视频可以共用抽帧计划。每个出口的产物可继续接处理节点和下一层转换。

任何人都可以按本规范制作节点，以 `.g4n` 文件分享，在 App 中导入和使用，见[制作、分发与检查](g4.md#制作分发与检查)。

## 定义一个节点

### `manifest.json`

`manifest.json` 在所有平台上逐字节相同，它的 SHA-256 是节点的**包身份**。

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定为 `ai.oude.node` |
| `g4Level` | 是 | 读取并执行本节点所需的最低 G4 协议级别。按本规范填写整数 `2`。见 [G4 协议级别 2](g4.md#g4-协议级别-2)、[转换节点](#转换节点)和[节点运行接口](node-interface.md#版本)。 |
| `id` | 是 | 节点 ID，由作者命名（`ai.oude.node.` 开头的保留给官方节点），更新版本时不变，见 [ID 格式](g4.md#id-格式) |
| `version` | 是 | 节点发布版本，见[节点版本号](g4.md#节点版本号) |
| `derivedFrom` | 否 | 派生链，见[派生](g4.md#派生) |
| `category` | 是 | 主分类键，见[节点分类](#身份与分类) |
| `author` | 是 | 作者，见[作者](g4.md#作者) |
| `defaultLanguage`、`title`、`description`、`localizations` | 是 | 默认语言、文案键与各语言文件，见[文案与多语言](#文案与多语言) |
| `parameters` | 是 | 参数与控件，可为空数组 |
| `kind`、`definition` | 是 | 三种类型互斥，取 `assist`、`processing`、`conversion` 之一，`definition` 只写该类型的字段。 |
| `programs`、`execution` | 有执行计划时 | 程序与具名图像计划。两者须同时提供且非空。拍摄辅助、纯音频处理和全部出口均为同类直通的转换节点须省略两者及 `runtimeInputs`。 |
| `definition.variants` | 图像处理时 | 分别绑定取景、照片和视频的计划。Live Photo 按[四种用途](#四种用途)复用这些计划。 |
| `definition.inputs` | 转换节点必填 | 各输入媒体及作者命名的产物出口。见[转换输入与出口](#转换输入与出口)。 |
| `definition.audio` | 否 | 当前类型支持的事件外放或时间轴音轨。 |
| `runtimeInputs` | 否 | 顶层按别名声明语义和缺失策略。处理用途可在 `definition.variants.<用途>.runtimeInputs` 列出启用的别名。 |
| `inputPlane` | 否 | 各用途共用的[输入平面](node-interface.md#输入平面)。默认 `upright`，按保存方向摆正。需要在媒体存储方向上处理画面时选 `sensor`，各用途计划的几何只能是 `preserve` 或 `warp` |
| `bypassWhen` | 否 | 参数取值映射 `{"<参数ID>": <值>}`（需要 G4 协议级别 2）：列出的参数全部等于所写的值时节点输出等于输入，只用于无状态节点，见[直通承诺](node-interface.md#直通承诺)。 |
| `colorDomain` | 否 | 图像处理或带计划出口的转换节点对输入与输出颜色参考域的要求，宿主据此自动插入桥接，见[颜色参考域](#颜色参考域) |
| `cover` | 是 | 固定为 `media/cover.jpg` |
| `license` | 是 | 许可文件路径 |
| `files` | 是 | 记录通用文件的 `bytes` 与 `sha256`。按 [G4 清单规则](g4.md#清单)排除根目录的 `manifest.json` 和各平台的 `builds/<target>/` 目录 |

`definition` 只允许下列组合。空对象、无用途的字段与旧别名均拒收。

- `assist` 至少声明 `overlay` 和 `audio` 中的一项。其音频只允许事件外放。无图像计划、程序或运行输入。
- `processing` 至少声明 `variants` 和 `audio` 中的一项，声明 `variants` 时可选 `collage`。图像处理节点的 `variants` 必须同时声明 `preview`、`photo` 和 `video`，每项必填 `plan`，可选 `runtimeInputs`。仅 `photo` 可写 `hdr`。纯音频至少一条 `track`，省略 `variants`、`collage`、`programs`、`execution`、`runtimeInputs` 及其它图像相关字段。
- `conversion` 必填非空 `inputs`，可选 `audio` 和 `collage`（声明 `collage` 时须至少有一个出口声明 `samples`）。音频仅限由视频或 Live Photo 计划出口引用的 `track`。所有出口均为同类直通时，省略 `execution`、`programs`、`runtimeInputs` 和 `colorDomain`。时间表程序由出口直接引用。
- `inputPlane` 和 `bypassWhen` 用于图像处理，`colorDomain` 用于图像处理和带计划出口的转换节点。`bypassWhen` 只适用于无状态图像处理，图像直通不自动关闭音轨。转换节点中 `from: "input"` 的同类直通出口透传上游颜色参考域。

下文定义各字段的含义与取值，完整示例见[示例附录](#示例附录)。

### 身份与分类

节点库按用户要完成的任务设置七个正式分类，另设「其他节点」兜底。内置和第三方节点遵循同一规则。一个节点只进入一个主分类，归属不随配方、来源或已安装数量变化。即使库里只有一个妆容节点，也归「人像妆容」。

**作者填写。** 每个节点都须填写 `kind` 和一个 `category`。按主要功能从下表选英文键。名称由 App 本地化。与[配方](recipe-guide.md#配方分类)同名的分类各用自己的键。

| `category` | 处理节点的展示分类 | 范围 | 示例 |
| --- | --- | --- | --- |
| `film` | 复古胶片 | 胶片响应、颗粒、损伤和模拟胶片观感的扩散 | 胶片、胶片颗粒、胶片意外、柔光、光晕 |
| `adjust` | 色彩滤镜 | 亮度、影调、色彩和边缘明暗 | 自动曝光、白平衡、曲线、HSL、LUT、暗角 |
| `portrait` | 人像妆容 | 肤质、五官、妆容和人像构图 | 妆容、磨皮、证件照 |
| `creative` | 创意特效 | 画面合成、景深、折射、艺术渲染、场景和互动特效 | 双重曝光、移轴、星芒、玻璃、雨雪、油画、录像带、声动霓虹 |
| `info` | 工具装饰 | 裁剪、版式、成片信息、装饰、检查及添加声音 | 裁剪、拼图、日期、边框、文字、前后对照、配乐、音效 |
| `other` | 其他节点 | 仅用于以上功能都不适用的情形 | — |

**宿主归类。** 先看 `kind`，再决定是否用上表显示。分类只影响浏览，接线和执行仍以类型及其声明为准。

- `processing` 按上表展示。随声音变换画风的霓虹效果归「创意特效」。为成片添加配乐或音效的节点归「工具装饰」，填写 `info`。
- `conversion` 归「媒体转换」，包括长曝光、转场动画和视频拼图。即使出口带配乐，也只在「媒体转换」中归类。
- `assist` 归「拍摄辅助」，包括姿势引导、构图参考和现场提示音。逗拍用声音吸引被摄者看镜头，也归这一类。

转换和辅助节点仍按用途填表中的功能键，例如视频拼图用 `info`、人像姿势引导用 `portrait`。`category` 不填写 `conversion` 或 `assist`。节点库可隐藏没有可用节点的分类，隐藏不改变包内归属。

**兼容。** 旧处理节点的 `category: "audio"` 归入「工具装饰」，保留原包。检查器对这个旧分类键给出警告，新发布的配乐或音效节点须改用 `info` 才能通过 `--release`。音轨声明仍使用 `definition.audio`。无法识别的分类键按 [G4 回退规则](g4.md#版本与未知内容)处理。

### 文案与多语言

节点名称与说明、参数控件标题与说明、分组标题、选项名称均使用文案键。语言文件与回退规则统一见 [G4 通用包格式](g4.md#文案与多语言)。

建议用可识别的功能或效果命名，说明写清实际可见的变化。控件、选项与节点说明使用一致的术语。名称、标题和选项的文案键保持稳定，翻译不改变参数 ID、选项值或程序代码。控件标题尽量简短，以便在小屏幕上阅读。

### 参数与控件

- `parameters` 是带稳定 `id` 的有序数组。数组顺序是面板显示顺序，与程序读取的顺序无关。
- 节点内的名称——参数 `id`、程序名、计划名、程序输出名、程序 `buffers[].id`、`temp` 与 `history` 的名字、运行输入别名、`definition.audio[].id`——以 ASCII 小写字母开头，只含 ASCII 小写字母、数字和 `_`，不超过 64 个字符，在节点内互不重复。例外：`temp` 与 `history` 的名字只需在同一计划内互不重复，不同计划可以沿用同一名字，但不得与其它名称相同。[转换出口 ID](#转换输入与出口)单独按输入媒体类型命名，同一 ID 可以在不同输入下复用。
- 每个参数写明 `type`、`default`，按类型写下表的字段。默认值必须满足该参数自身的约束。
- `control` 写在参数内部，定义怎样显示和编辑：`type`（必有）为 `slider`（number、integer）、`toggle`（boolean）、`picker`（choice）、`color`、`layout`（point 或 number，见[布局控件](#布局控件)）、`mask`（point，见[渐变蒙版控件](#渐变蒙版控件)）、`crop`（point，画面上的裁剪框，见[裁剪控件](#裁剪控件)）、`collage`（point，多格拼图编辑页，见[拼图控件](#拼图控件)）、`curve`（curve，见[曲线](#曲线)）、`textField`（text）或 `file`（material）；`title`（必有）与 `description`（可选）为文案键；`group`（可选）为分组标题的文案键，见[参数分组](#参数分组)。只有带 `control` 的参数可以在面板独立显示。
- 可选 `control.visibleWhen` 引用同一节点的另一个选项或布尔开关控件。例如 `{"parameter":"band","values":["red"]}`，`values` 为非空且不重复的选项值。开关只接受 `[true]` 或 `[false]`。G4 协议级别 2 的父控件也可带显隐条件，整条链最多三级（两条引用），所有祖先条件均命中才显示。拒绝自引用、环、未知参数、非法取值和更深的链。祖先隐藏时保留后代参数值。
- `color` 控件可写 `control.presets`，为当前颜色参数提供快捷色，见[颜色预设](#颜色预设)。
- `choice` 参数也可使用 G4 协议级别 2 的 [`backdrop` 背景控件](#背景控件)。
- `lut3d` 材料参数可写 [`encodings`](#lut-编码声明)，独立于 `control`。
- 控件和画面上的手势都直接写回参数值，不另存界面或手势状态。`control` 只决定显示与编辑方式，不改变参数取值的含义。`layout`、`mask`、`crop` 和 `collage` 可在画面上编辑。App 不认识的控件类型按该参数类型的默认控件显示，`point` 参数按单点布局（`layout.kind: "point"`）显示。先校验原字段。没有新字段的未知控件按默认控件判断材料列表、来源、可见条件及快捷项，数值回退到 `slider`，材料回退到 `file`。保留原声明。缺少控件、已知控件与参数类型冲突或材料本身非法均不能借此回退。
- `step` 定义滑杆的调节步长。手势和配方可写入类型及范围允许的值，保存保留所写的值，执行时按 [运行接口的参数规则](node-interface.md#参数)转换。

| `type` | 值 | 字段 |
| --- | --- | --- |
| `number` | 浮点数 | `min`、`max` 必填（`min ≤ max`），`min`、`max`、`default` 与可选正数 `step` 转为 f32 后均须为有限值；`unit` 可选 |
| `integer` | 整数 | `min`、`max` 必填（`min ≤ max`），在 −16 777 216…16 777 216 之内；`step`（正整数）、`unit` 可选 |
| `text` | 字符串 | `maxLength` 必填，1…256 个 Unicode 字符（码点）；只能用于 `text.raster` 模板，见[文字](node-interface.md#文字) |
| `boolean` | `true`／`false` | — |
| `choice` | 所选项的 `value` | `options` 必填 |
| `color` | `[r, g, b, a]`，扩展线性 Rec.2020，未预乘，各分量转为 f32 后为有限值 | — |
| `point` | `[x, y]`，相对节点输入图像归一化，左上为原点，两坐标转为 f32 后为有限值 | — |
| `curve` | 控制点数组 `[[x, y], …]`，见[曲线](#曲线) | — |
| `material` | 文件引用 | `kind` 与 `accept` 必填；PNG LUT 还需 `layout`，见[材料](node-interface.md#材料) |

- `unit` 用于显示。布局控件按下节约定用单位换算操作框尺寸，交给程序的仍是原参数值。取值只能是下表之一，其它值导入时拒绝：

| `unit` | 含义 |
| --- | --- |
| `%` | 百分比，数值本身即百分数 |
| `°` | 角度（度） |
| `EV` | 曝光值 |
| `K` | 色温（开尔文） |
| `ref px` | 参考像素：输入短边为 960 时的像素，见[空间尺度](#空间尺度) |
| `×` | 倍数 |
| `s` | 秒 |

- `text` 的值是字符串，默认值与配方中的取值都按原文保存，不翻译，长度不超过 `maxLength`，不含换行（含 `U+2028`、`U+2029`）与 Unicode `Cc` 控制字符。它不进入 `params`，程序的 `parameters` 不得列出 `text` 参数，`bypassWhen` 与 `omitWhen` 也不能引用它。
- `choice` 的 `options` 是对象数组，每项为 `{"value": "<值>", "code": <整数>, "title": "<文案键>"}`，按控件规则可另写[色样 `swatch`](#选项色样)或[缩略图 `thumbnail`](#滑杆色轨与选项缩略图)。`value` 由 ASCII 小写字母、数字和 `-` 组成；`code` 为 0…65 535 的整数；两者在该参数内唯一，发布后不再改变或复用。`default` 必须是其中一个 `value`。配方保存所选项的 `value`，程序收到它的 `code`，两者都与显示顺序无关。只重排没有顺序语义的普通选项可发补丁。新增或删除选项须按[升级兼容性](g4.md#升级兼容性)判定。删除选项后，只有按[旧取值降级](recipe-guide.md#旧取值降级)回到默认值仍可交付，才允许升次版本。
- `image` 用 `"unselected"`、可清空列表或允许用户来源的声明标识可选图片。转换若有可选图片，必须设 `runWhenUnselected: true` 并提供未选时的合法输出，否则拒收。单份可选用户照片省略 `sources` 时默认值写 `"unselected"`，App 用系统相册单选，所选照片随配方保存；声明[材料列表](#材料列表)时省略 `sources` 的默认值为 `{"items": []}`，可加入多张并选用其中一张。未选照片时，宿主默认直接交还节点输入，所有用途均不推进该节点状态。只有用户照片参数可声明布尔字段 `runWhenUnselected`。设为 `true` 时，未选也照常执行，节点可把当前输入作为照片的替代画面，见[材料](node-interface.md#材料)。这类照片（声明 `runWhenUnselected: true`）的 `file` 控件可声明 `unselectedPhoto: {"summary":"<文案键>","clearTitle":"<文案键>"}`，分别用于未选图时的行尾和清除选图的菜单项。两项均须写入默认语言，省略整个对象时 App 使用「选择照片」和「清除照片」。节点封面所用的演示照片只用于制作封面。
- 其它 `material` 的默认值为节点包内的路径字符串（通常在 `materials/` 下）；`kind: "lut3d"` 的 PNG 必须写 `{"path":"materials/film.png","layout":"squareTiles"}`，四种取值及校验见[PNG LUT 排布](node-interface.md#png-lut-排布)。使用 PNG LUT 时 `accept` 必须包含 `.png`；`.cube` 与其它材料不写 `layout`。配方可以改用配方包或节点包内的其它文件，写法见[节点实例](recipe-guide.md#节点实例)。所选文件的扩展名必须在 `accept` 中。
- `kind: "font"` 的默认值也可以写系统字体 `{"system":"<字重>"}`，字重为 `regular`、`medium`、`semibold` 或 `bold`，需要 G4 协议级别 2。节点不带字体文件，由 App 用系统字体排版，用户和配方仍可改用字体文件，见[文字](node-interface.md#文字)。
- `kind: "audio"`（需要 G4 协议级别 2）用于声明音频材料，`accept` 只允许 `.wav`、`.m4a` 的非空子集；默认值可写节点包内文件路径，或字面量 `"none"` 表示静音／关闭。可用 `file` 控件替换音频。列表是否按[音轨时间线](#音轨时间线)执行取决于 `list.mode`。用户可从「文件」导入音频，也可从相册视频提取音轨，宿主统一转存为 `accept` 中的格式。它不进入 `params` 或 GPU 绑定槽，程序的 `parameters` 不得列出 `kind: "audio"` 参数，`bypassWhen` 与 `omitWhen` 也不能引用它，见[音频](#音频)与[音频输出](node-interface.md#音频输出)。
- 多份同类型材料共用一个槽时，可用**索引材料**。例如 `{"id":"look","type":"material","kind":"lut3d","accept":[".cube"],"default":{"index":"selected","items":["materials/a.cube","materials/b.cube"]}}`。非空数组 `items` 的每项都按该种类的单份默认引用填写（`kind: "audio"` 允许含 `"none"`），可重复引用节点 `materials/` 下的同一文件。参数不带 `control` 或 `runWhenUnselected`，不用于 `font`。取值和绑定时序见[材料](node-interface.md#材料)。候选由作者固定；要让用户自己增删和排序，用[材料列表](#材料列表)。
- 各类型交给程序的数值见[参数](node-interface.md#参数)。

#### 材料来源

G4 协议级别 2 的 `material` 参数可与 `kind` 同层写 `sources`。它是非空且不重复的来源数组，省略时沿用各材料原本的选择方式。拼图格子和背景图片可从 `photos`、`files`、`frame` 中指定所需来源。省略时保留原来的复合选择器，包括拼图原有的视频选段。

单选图片可在参数上与 `kind` 同层写 `media`，省略为 `image`。

| `media` | 选材与保存在配方中的结果 |
|---|---|
| `image` | 静态图直接使用。从 Live Photo 或视频取一帧，配方只保存该图。 |
| `motionPhoto` | 相册中的原生 Live Photo 使用完整动态部分。从时长至少 3 秒的视频中可选任意时长大于 0 且不超过 3 秒的片段。视频短于 3 秒时使用整段。保存首帧及无声动态片段。 |
| `video` | 只选视频，确认起止点后保存首帧及所选无声视频片段，可保留整段。 |

后两种用于图像处理节点，初始值为 `"unselected"`，从节点设置编辑。文件入口可选择影片，相册入口还能识别原生 Live Photo。省略 `media` 的声明沿用下表。

| 来源 | 范围与含义 |
|---|---|
| `node` | 使用本参数的内置默认材料、单份候选或默认列表。显式写来源时，存在内置项就必须列出 `node`，反之亦然。文件放在节点的 `materials/` 下，系统字体也计为内置项。配方不可借用其他参数的内置项。 |
| `photos` | 相册中的静态图片。允许 `image` 和接受 PNG 的 `lut3d`，PNG LUT 按原始数据校验。 |
| `files` | 系统文件选择器。按材料种类与 `accept` 校验。 |
| `frame` | 从视频或 Live Photo 取一帧。仅用于接受 JPEG 或 PNG 的 `image`，只保存确认后的静态图。 |

单份 `image` 或 `lut3d` 在来源含 `node` 时，可与 `default` 同层声明 `"included":[{"path":"materials/sky.png","title":"sky"}]`。提供 1 至 16 个不同的路径及本地化标题键，PNG LUT 还须写 `layout`。图片可以从 `"unselected"` 开始；若 `default` 不是 `"unselected"`，其路径（PNG LUT 含排布）必须包含在 `included` 中。任一时刻只选一项，用户导入会替换当前材料。需要保留多份用户材料时改用 `list`，两者互斥。

例如，下列图片槽使用内置纹理作为起点，允许追加相册、文件和视频单帧。三种用户来源都保存为配方材料，不写入外部地址。内置候选保留在列表里，计入 `list.max`。恢复默认选择保留用户追加项。单个槽始终只向程序绑定当前选择。

```json
{"id":"texture","type":"material","kind":"image","accept":[".png",".jpg"],"sources":["node","photos","files","frame"],"list":{"max":8},"default":{"items":[{"path":"materials/grain.png","title":"grain"}],"selected":0},"control":{"type":"file","title":"texture"}}
```

#### 材料列表

材料参数可声明 `list`。普通列表同时保存多项，程序只绑定所选一项。独立配乐按下文逐项判定。

```json
{"id": "meow", "type": "material", "kind": "audio", "accept": [".wav", ".m4a"],
 "list": {"max": 8},
 "default": {"items": [{"path": "materials/meow_soft.m4a", "title": "meow_soft.title"},
                       {"path": "materials/meow_loud.m4a", "title": "meow_loud.title"}],
             "selected": 0},
 "control": {"type": "file", "title": "meow.title"}}
```

- `max` 必填，普通列表 2…16。只有音频允许额外写 `mode: "timeline"`。以下单选规则适用于省略 `mode` 的普通列表。
- `default` 是对象 `{"items": […], "selected": <序号>}`，只含这两个字段。
- `items` 的每项按该种类的单份默认引用填写：节点包 `materials/` 下文件写 `{"path": …}`，PNG LUT 另写 `layout`；字体可写系统字体 `{"system": "<字重>"}`。每项还必须写 `title`，即默认语言文件中的文案键，用作该项的显示名称。同一列表内的引用互不重复，项数不超过 `max`。
- `selected` 是 `items` 的零基序号。`kind: "audio"` 和用户照片可以省略 `selected`，分别表示静音和未选照片。其余种类必须写 `selected`，`items` 不能为空。
- 列表项不写 `"none"` 或 `"unselected"`：音频静音、照片清除都用省略 `selected` 表示。
- 省略 `sources` 时，可选图片列表的默认值只能是 `{"items": []}`，照片由用户从相册加入。声明 `node` 后可填入带文案键的内置图片，并按需指定 `selected`。可以声明 `runWhenUnselected`，未选中任何项时按未选照片处理。
- 列表参数不与索引材料合用，也不能作为 `collage`、`backdrop`、`layout` 控件托管的参数。
- 配方中的取值写法见[节点实例](recipe-guide.md#节点实例)。用户导入的文件和输入的名称随配方保存。音频列表在事件外放时挑选哪一项，由音频项的 [`pick`](#音频) 决定。

#### 音轨时间线

音频列表写 `list.mode: "timeline"` 时对最终视频逐项计算混音。默认项沿用单份引用和 `title`，允许多项使用同一材料。控件只提供编辑入口。

```json
{"id": "tracks", "type": "material", "kind": "audio", "accept": [".m4a", ".wav"],
 "list": {"max": 8, "mode": "timeline"},
 "default": {"items": []},
 "control": {"type": "file", "title": "tracks.title"}}
```

- 逐项判断是否生效，默认值和配方取值都不写 `selected`。`list.max` 为 2…8。
- 每项除材料引用和 `name` 外，还保存入点、出点、位置、音量和循环，写法见[节点实例](recipe-guide.md#节点实例)。入点和出点是音频文件内的时间，位置是这一段在成片中开始发声的时间。节点默认项不写这些字段，宿主按入点 0、出点为文件末尾、位置 0、音量 100%、开启循环补齐。
- 引用此参数的音频项必须是 `kind: "track"`，不写 `pick` 和 `loop`。宿主逐项混音，规则见[音轨运行规则](node-interface.md#track-运行规则)。
- 相机受理时冻结已选音乐和参数，按最终视频时间[混音](node-interface.md#track-运行规则)。工作区可手动对齐。
- 对齐页上方显示成片片带，下方每条音轨一行，显示波形。拖动整条可调整位置，拖动两端可调整入点和出点。点按一条可调音量、开关循环或删除。另提供「添加音轨」入口。

#### 参数分组

参数较多的节点可以把控件分组，例如妆容按「修容、底妆、眼眉、唇妆、腮红」：

```json
{"id": "lip_amount", "type": "number", "default": 0, "min": 0, "max": 1, "step": 0.01,
 "control": {"type": "slider", "title": "lip_amount.title", "group": "group.lips"}}
```

- `group` 写在 `control` 中，值是分组标题的文案键；`group` 相同的控件属于同一组。
- 面板在组内第一个可见控件的位置显示一行分组标题，点按展开或收起。组内控件按 `parameters` 顺序显示，`visibleWhen` 照常生效；组内没有可见控件时不显示分组行。首次进入时各组收起，同时最多展开一组。
- 分组只影响显示，不改变参数取值，也不改变交给程序的数值。不写 `group` 的控件照常单独显示，可以与分组混排。

#### 颜色预设

`presets` 只用于 `color` 参数的 `color` 控件。它是一个非空的有序数组，填不重复的 sRGB 小写十六进制颜色，格式为 `#rrggbb`。下面是日期印记的颜色控件：

```json
{"type": "color", "title": "color.title", "presets": ["#ff943f", "#ffc170", "#d85343"]}
```

- 支持颜色预设的宿主按声明顺序显示色样。省略 `presets` 时直接提供自由选色。请在目标编辑器中核实色样的显示与选取，清单校验通过只说明字段有效。
- 每个颜色参数按自己的用途选色。优先参考相关的实际作品、实物色样或真实拍摄样张。日期印记可以分别照顾暗底和亮底，纸色与墨色各自考虑材质和印刷反差。数量由用途决定。需要快速回到默认颜色时，可以把默认 RGB 对应的 sRGB 色样放在首位。
- 用真实照片渲染候选色。优先保持其余参数的默认值，核对一个色样单独选中时的效果。颜色有意成对搭配时，加看代表性的组合。同组色样在选色栏和成片里都应有可见的区别。合并差异很小的候选色，去掉容易吞掉关键细节或缺少明确用途的选项。
- 点按色样把 sRGB 转换为扩展线性 Rec.2020，写入该参数的 RGB，保留当前 Alpha。默认颜色仍取 `default`。配方保存实际 RGBA，程序读取同样的 RGBA 参数。修改预设会改变节点包身份，因为预设属于 `manifest.json`。

#### 滑杆色轨与选项缩略图

G4 协议级别 2 的 `slider` 可声明 `"gradient": ["#236391", "#e0e0e0", "#ee8f42"]`。按从小到大的方向等距排列 2 至 16 个 sRGB 小写 `#rrggbb` 色标。颜色允许重复。渐变只改变轨道显示，参数范围、单位和取值不变。在 HSL 面板中，显式渐变优先于色带推导的渐变。

普通 `picker` 的选项可省略缩略图。若在 `title` 旁写 `"thumbnail": "materials/soft.png"`，同一参数的所有选项都须提供缩略图，此时最多 64 项，不与 `swatch` 或调色面板 `adjustment` 混用。引用随包提供的单帧 PNG，宽高各自不超过 256 像素，单张不超过 256 KiB，同节点去重后合计不超过 8 MiB。宿主按需显示缩略图，同时保留选项名称，节点程序仍只接收原来的选项编码。

#### 原色与组合调色面板

从 G4 协议级别 2 起，`color` 控件可以用 `"original": "keep_ink"` 引用同一节点中一个没有独立控件的 `boolean` 参数。每个颜色控件独占一个布尔参数。宿主在色样前显示「原色」，选中时只把该参数设为真，保留上次选用的 RGBA。再点「原色」恢复上一次固定色。选用色样或自定义色时同时写入颜色并关闭原色。作者的程序读取布尔值，在对应区域保留输入或素材每个像素原有的颜色。固定色的 Alpha 及任一特殊 RGB 值都不表示原色。

无条件显示的 `choice` 参数可在 `picker` 控件声明 `adjustment`。节点只声明该选择器与下列各组参数。每个子控件的 `visibleWhen` 引用选择器，`values` 只列所属选项。参数 ID 和选项值由作者定义。按 `options` 顺序确定色带或通道，色样可用 `swatch` 覆盖。同一主版本内，色带或通道的位置、选项 `value` 与 `code`、子参数 ID 及其职责的对应关系必须保持不变，HSL 组内三根滑杆的顺序也固定。只交换选项而使通道与实际调整对象错位的节点不合规。确需改变映射时须同步调整控件和程序，并升主版本。

- `"adjustment": "hsl"` 对应红、橙、黄、绿、青、蓝、紫、洋红八组。每组按参数声明顺序提供色相、饱和度和明度三个 `number` 滑杆，依次为 ±180、±100、±100，步长均为 1。面板读数统一为 ±100，色相每格对应节点的 1.8°。取景切轴只改变当前调节对象。
- `"adjustment": "rgbCurve"` 对应 RGB、红、绿、蓝四组，每组一个 `curve` 参数与同名控件类型。节点设置以输入图绘制直方图，单色通道考虑总曲线的映射。取景使用同样的控制点和插值，省略直方图，支持撤销最近一次修改。

#### 选项色样

`choice` 选项表示颜色时（色号、色系），可在每个选项写 `swatch`，App 在当前选项和展开的选项旁显示色样：

```json
{"value": "rose", "code": 0, "title": "lip_color.rose", "swatch": "#c72952"}
```

- `swatch` 为 `#` 加 6 位小写十六进制，按 sRGB 显示。同一参数的选项要么都写，要么都不写。
- 色样只是界面上的参考色，不交给程序，也不承诺与画面上的成像结果一致。

#### 曲线

- `curve` 的值是 2…16 个控制点 `[x, y]`，x、y 都在 0…1 之内；按 x 递增排列，相邻两点的 x 至少相差 0.01（按十进制精确比较，或在二进制浮点下允许 `1e-9` 舍入容差）；第一个点的 x 为 0，最后一个点的 x 为 1，端点的 y 可取 0…1 的任意值。取值必须已经按此排好，导入时不排序、不去重，不符合即拒绝。恒等曲线写 `[[0, 0], [1, 1]]`。
- `curve` 控件在面板上显示曲线：拖动控制点，点按空白处加点，双击中间的点删除；端点只能上下移动，控件保持相邻点间距与点数的限制。控件按 PCHIP（Fritsch–Butland 单调三次 Hermite，与 MATLAB `pchip`、SciPy `PchipInterpolator` 相同，端点用三点公式并限幅）在 0…1 内画线；用这个控件的节点按同一插值求值，画面才与所见曲线一致。0…1 之外怎样延伸、曲线作用在哪个颜色域由节点决定并写进说明。
- 没有 `control` 时，取值是节点或配方给定的固定曲线，照常交给程序。

#### 裁剪控件

`crop` 控件写在裁剪框中心的 `point` 参数上，中心的两个归一化坐标都须在 `0…1` 之内，含两端。`control.crop` 列出它一起编辑的其它参数：

| 字段 | 必有 | 引用的参数 |
| --- | --- | --- |
| `size` | 是 | `[宽, 高]`，两个 `number` 参数，`unit` 为 `%`，`min` 大于 0，`max` 不超过 100：裁剪框两边分别占输入宽、高的百分比 |
| `aspect` | 否 | `choice` 参数，每个选项的 `value` 为 `free`（不限）、`original`（转向后输入的宽高比）或 `<宽>-<高>`（两个 1…9999 的整数，不带前导 0，如 `4-3`）。省略时不限 |
| `turns` | 否 | `integer` 参数，`min` 0、`max` 3：顺时针转 90° 的次数。省略时为 0 |
| `angle` | 否 | `number` 参数，`unit` 为 `°`，范围在 −45…45 之内：转向之后再顺时针旋转的角度。省略时为 0 |
| `mirror` | 否 | `[水平, 垂直]`，两个 `boolean` 参数。省略时不镜像 |

- **几何。** 输入先按 `mirror` 左右、上下镜像，再顺时针转 `turns` × 90°，再顺时针转 `angle`，得到视图。裁剪框在视图中轴对齐，中心是 `point` 取值（输入归一化坐标）在视图中的位置；`size` 的宽是裁剪框沿输入 x 方向的边长，转向次数为奇数时它成为视图中的高。输出是视图中裁剪框内的画面，宽高比按 `aspect`，不放大。
- **编辑。** 裁剪入口集中编辑裁剪框及其引用的参数。用画幅选择器和角度滑杆调整 `aspect`、`angle`，用按钮转向与镜像；拖动框改中心，拖四角或双指缩放改大小，画面上也可转动以调整 `angle`。固定画幅时保持比例，裁剪框不超出视图中的输入图像。转向时控件按需把 `<宽>-<高>` 换成同一参数中的 `<高>-<宽>`。镜像按钮按屏幕方向翻转（转向次数为奇数时改写另一个镜像参数），并同时把 `angle` 取反，使成片恰为原成片的镜像，已拉直的画面保持水平。裁剪入口可见时，引用参数的独立标量行收进裁剪设置，独立的 `layout` 入口按声明保留。画幅选择器和角度滑杆沿用各自 `control` 的文案和 `visibleWhen`。
- 被引用的参数在节点内互不相同，也不能是带 `crop` 控件的参数本身。取值使裁剪框超出输入图像时（例如另行调了 `angle`），节点先把框等比缩小到放在图像中心时能放得下，再把框中心移到最近的可行位置。控件显示这一连续几何，像素对齐和整数输出尺寸由执行计划决定，见[数值输出转为整数](node-interface.md#数值输出转为整数)。
- 配方中的参数值不符合上述约束（越界、不是整数、不在 `options` 中、扩展名不在 `accept` 中）时，导入被拒绝。

#### 布局控件

`layout` 在同一个画面编辑页中调整相关参数。任何节点都可通过 `control.type: "layout"` 和 `control.layout` 选用，参数 ID 由节点自己定义。

| `layout.kind` | 主参数 | 其它字段 |
| --- | --- | --- |
| `point` | `point`，单个定位点 | G4 协议级别 2 起，无其它字段。只移动定位点，保留输入图像的归一化坐标。例如 `{"type":"layout","title":"center.title","layout":{"kind":"point"}}`。 |
| `overlay` | `point`，图层的移动和旋转支点 | `scale`、`angle` 至少一项。`scale` 为正 `number`，以输入短边为基准，`unit: "%"` 表示百分数，省略 `unit` 时为比例。`angle` 为顺时针角度，`unit: "°"`。可用正数 `aspect` 指定示意框宽高比，或用 `image` 引用一个静态单份 `kind: "image"` 材料参数（非索引、非列表）；`aspect` 与 `image` 互斥。使用 `image` 时 `scale` 表示图片长边，否则表示示意框高度。 |
| `frame` | `number`，`unit: "%"`，以输入宽和高为基准的居中框缩放百分数，`0 < min ≤ max ≤ 100` | 无。 |

`scale`、`angle`、`range`、`transition` 引用互不相同的同节点 `number` 参数。它们可省略控件，或声明无 `visibleWhen` 的滑杆。一个节点可以声明多个布局控件。各布局与蒙版的主参数和引用的参数（含 `shape`、`inverted`）不得重复，也不得与裁剪、拼图、背景控件的参数重复：同一参数最多由一个画面控件编辑。声明 `inputPlane: "sensor"` 的节点不得使用布局、蒙版、裁剪和拼图控件，这些控件的坐标按摆正后的节点输入理解。布局行可见时，由布局页统一提供这些参数的编辑入口。`image` 引用的材料控件可以照常独立显示。画面坐标按节点输入计算，操作框用于引导，效果以节点实际渲染为准。

#### 渐变蒙版控件

从 G4 协议级别 2 起，在一个 `point` 参数上声明独立的 `mask` 控件，引用字段写入 `control.mask`，例如 `{"type":"mask","title":"region.title","mask":{"shape":"style","range":"range","transition":"transition","angle":"angle"}}`。定位点用节点输入归一化坐标，左上为 `[0, 0]`，右下为 `[1, 1]`。节点默认值和配方取值的两个坐标均须在 `0…1` 之间，含两端。定位点有意不出画：边界要贴着画面边缘时，把定位点放在边上，例如从顶边开始的线性渐变取 `y = 0`。

| 字段 | 声明 |
| --- | --- |
| `shape` | 必填，引用 `choice` 参数。可提供任意非空子集的形状，选项代码固定为 `0`（双边条带）、`1`（圆形径向）、`2`（单边线性）。选项的 `value` 与文案由节点定义。 |
| `transition` | 必填，引用 `unit: "%"`、`min ≥ 0` 的 `number` 参数，表示从效果为零到效果全量的过渡宽度，单位为输入短边百分比。 |
| `range` | 提供双边条带或圆形径向时必填，仅提供单边线性时省略。引用 `unit: "%"`、`min ≥ 0` 的 `number` 参数，表示条带半宽或圆半径，单位为输入短边百分比。单边线性时不参与计算。 |
| `angle` | 可选，引用 `unit: "°"` 的 `number` 参数。以水平边界为 `0°`，顺时针为正，缺省为 `0°`。至少提供一种条带或线性形状时可声明，仅提供圆形径向时须省略；圆形时不参与计算。 |
| `inverted` | 可选，引用 `boolean` 参数，缺省为 `false`。开启后输出 `1 - weight`。 |

`shape` 提供两种以上形状时须带无 `visibleWhen` 的 `picker`，只提供一种形状时写成只有一个选项、不带 `control` 的 `choice`。`inverted` 可省略自己的 `control`，或提供无 `visibleWhen` 的 `toggle` 独立编辑；固定反转且不让用户切换时，`inverted` 写成默认 `true`、不带 `control` 的 `boolean`。两者照常交给程序。

角度是周期量：双边条带每 180° 重复，单边线性每 360° 重复。`angle` 参数的范围跨满 360° 时，画布旋转沿周期折回范围内；不足 360° 时停在端点。需要连续旋转时，无论条带还是线性，范围都写 `0…360` 或 `−180…180`。

画布按当前形状提供定位、范围、羽化和旋转手柄。过渡宽度大于零时，实线标出零权重侧的边界，虚线标出全权重侧的边界。

计算时，设输入宽高为 `W`、`H`，短边 `S = min(W, H)`，像素中心的归一化坐标为 `uv = ((x + 0.5) / W, (y + 0.5) / H)`，定位点为 `c`，角度为 `θ`，`range` 与 `transition` 换成短边比例 `r`、`f`（百分数乘 `0.01`）：

- `p = (uv − c) · (W, H) / S`，法线 `n = (−sin θ, cos θ)`，`0°` 时画面向下为正，`90°` 时向左为正。
- 单边线性 `d = p · n`；双边条带 `d = |p · n| − r`；圆形径向 `d = |p| − r`。
- `d ≤ 0` 时权重为 `0`，`d ≥ f` 时为 `1`，其间为 `t²(3 − 2t)`，`t = d / f`。`f = 0` 时 `d > 0` 即为 `1`。
- `inverted` 开启时输出 `1 − 权重`。

节点按权重控制自身效果，例如乘以散景半径或曝光调整量。程序可直接拼入 [WGSL 参考实现](g4-gradient-mask.wgsl)，调用 `gradient_mask_weight`，传入形状代码、输入尺寸和引用参数。宿主按布局声明提供编辑，节点程序按实际参数计算效果。

#### 拼图控件

每个拼图节点在 `definition.collage` 声明一次模板、槽位与执行参数。可在首个槽位偏移的 `point` 上使用 `control.type: "collage"`。可选的 `control.settings` 是非空、无重复的同节点附加参数 ID 数组，不得重复引用拼图已占用的参数。无控件时仍按相同的模板、画幅和槽位执行。

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `template` | 是 | 同节点内的 `choice` 参数（收进拼图编辑页顶部居中切换） |
| `templates` | 是 | 对象，键恰好覆盖 `template` 的全部选项 `value`；每项为 `{"aspect":[宽,高],"cells":[[x,y,w,h],…],"polygons"?:[[[x,y],…],…],"slant"?:...}`，`aspect` 为两个 1…99 正整数（声明了下文的 `aspect` 字段时省略），`cells` 为 `1…slots.length` 个归一化格子矩形（`0 ≤ x, y ≤ 1`、`w, h > 0`、`x + w ≤ 1`、`y + h ≤ 1`）；可选 `polygons` 声明与 `cells` 等长、顶点位于 `[0, 1]²` 且面积为正的屏幕坐标系（`y` 向下）顺时针归一化凸多边形（每格 3…8 顶点）；可选 `slant` 声明参数化斜切几何（`"duo"` 2 格、`"trio-v"` 3 格、`"trio-strip"` 3 格、`"quad-manga"` 4 格、`"quad-cross"` 4 格，格数须与 `cells` 一致，与 `polygons` 互斥） |
| `photos` | 处理节点必有 | 1…8 个同节点用户照片参数 ID（`kind: "image"`、默认值 `"unselected"`、`runWhenUnselected: true`，且不得声明 `media`）。转换节点省略，见[转换节点拼图](#转换节点拼图) |
| `slots` | 是 | 2…9 个槽位。每槽的 `offset` 引用 `point` 参数（默认值在 0…1），`zoom` 引用 `number` 参数（`min >= 1`）。处理节点还须用 `source` 引用 `integer` 参数，范围为 −1 到 `photos.length`，−1 表示空，0 表示主图，1…N 对应 `photos` 各项。转换节点省略 `source`。有拼图控件时仅可放在 `slots[0].offset` 所指的参数上 |
| `aspect` | 否 | 同节点内的 `choice` 参数，在拼图编辑页中与模板分开切换画幅 |
| `aspects` | 与 `aspect` 同时出现 | 对象，键恰好覆盖 `aspect` 的全部选项 `value`，每项为 `[宽,高]`，两个 1…99 正整数。声明后 `templates` 各项省略 `aspect` |
| `margin` | 否 | 画布四周外边距的 `number` 参数（`unit: "%"`，`min >= 0`），收进拼图编辑页底部设置区并同步画布预览；省略时宿主预览回退沿用 `gap` |
| `gap` | 否 | 格间缝隙的 `number` 参数（`unit: "%"`，`min >= 0`），收进拼图编辑页底部设置区并同步画布预览 |
| `cornerRadius` | 否 | 格子圆角的 `number` 参数（`unit: "%"`，`min >= 0`），收进拼图编辑页底部设置区并同步画布预览 |
| `innerShadow` | 否 | 格内卡纸压边阴影强度的 `number` 参数（`unit: "%"`，`min >= 0`），收进拼图编辑页底部设置区并同步画布预览 |
| `angle` | 否 | 斜切倾角的 `number` 参数（`unit: "°"`），收进拼图编辑页底部设置区并实时驱动 `slant` 模板预览（宿主预览按 `−60°…60°` 钳制，省略 `angle` 时默认 `30°`；可配 `visibleWhen` 仅在斜切模板下显示） |
| `background` | 否 | 背景色的 `color` 参数，收进拼图编辑页底部设置区并同步画布预览 |

- `photos` 与 `slots` 引用的参数在节点内互不重复，且不与 `template`、`aspect`、`margin`、`gap`、`cornerRadius`、`innerShadow`、`angle`、`background`、`control.settings` 的引用重合。
- 拼图入口行可见时，其余关联参数统一在拼图编辑页编辑，不在节点详情外层独立显示。
- 在拼图编辑页中，顶部居中切换模板，中间画布支持轻点空格添图、点选有图格换图／清空／复位、单指格内移动、双指缩放与长按拖动实时自动换位，底部直接调节边距、间距、圆角、内阴影、倾角、背景材质与颜色；点「完成」统一写回参数与所选照片，取消或关闭恢复本次打开前的状态。

- G4 协议级别 2 的拼图照片参数可以附带[动态片段](recipe-guide.md#节点实例)。照片用途只选单帧，Live Photo 用途可选单帧或 Live Photo，视频还可选视频。布局编辑与实时取景显示附加片段首帧，成片时宿主按时刻将对应帧绑定到原图片纹理，程序接口不变。可见格子中主输入与各动态材料各出现一次。每条动态路线最多一个改变时长的拼图。
- 视频并播时取最长片段时长，短片循环，全片静音。串播按格子顺序取时长之和，未轮到的格子停在首帧，播完停在尾帧，可开关逐段原声。空格和静态图片不占时长。Live Photo 保留配对窗口，串播按比例压入该窗口，同步换算[配对关键时刻](#动态产物与时长)。

##### 转换节点拼图

转换节点在 `definition.collage` 声明抽帧拼图，按[转换出口](#抽帧和交付)取帧。

- 省略 `photos`，槽位只写 `offset`、`zoom`。纯抽帧按 `input`、`conversion.1…N−1` 绑定。与逐帧累积组合时，`input` 保留当前帧，收尾按 `conversion.1…N` 取槽。
- 每格的内容由宿主在工作项中管理，可以是本层转换输入的某一帧、相册中的静态照片，或从其他视频、Live Photo 取的一帧，见[工作区手选](#抽帧和交付)。
- 声明了 `samples` 的出口须令 `samples` 等于 `slots` 的项数。宿主按当前模板的格数抽帧，其余槽绑定 1×1 透明图。
- 长按换位时，宿主交换两格的内容，并一并交换偏移和缩放。切换模板保留各槽内容，切回时恢复。
- 可用 `aspect` 和 `aspects` 独立选择画幅。矩形、多边形和斜切模板都按归一化坐标铺满所选画幅。节点在 `prepare` 中按画幅参数计算 `outputSize`。
- 转换节点拼图不附带动态片段，没有并播与串播。

#### 背景控件

`control.type: "backdrop"` 需要 G4 协议级别 2，声明在负责背景种类的 `choice` 参数上。该参数须有 `solid`、`pattern`、`image` 三个选项，可附加 `blur`。控件将关联参数收进同一编辑面板，节点程序按普通参数和材料绑定读取它们。

| `control.backdrop` 字段 | 必有 | 引用的参数 |
| --- | --- | --- |
| `pattern` | 是 | `choice`，选项恰好是[采集背景](recipe-guide.md#采集背景)列出的 16 个花纹键 |
| `color` | 是 | `color`，纯色、花纹和图片透明区域使用的底色 |
| `image` | 是 | 带控件的 `kind: "image"` 用户照片材料，默认 `"unselected"`，声明 `runWhenUnselected: true` |
| `colorMode` | 否 | `choice`，选项为 `fixed`、`adaptive-light`、`adaptive-dark` |
| `blurMood` | 取决于种类 | 种类含 `blur` 时必填，其余省略。`choice`，选项为 `natural`、`spotlight`、`airy` |

引用必须指向同节点内互不重复的其它参数。多个背景控件不能共享所托管的参数。拼图通过 `control.settings` 收入背景控件入口时，`definition.collage.background` 可与该背景控件的 `control.backdrop.color` 共用同一个 `color` 参数。

#### LUT 编码声明

`lut3d` 材料可直接引用两个编码参数。

```json
{"id": "lookup_table", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
 "default": "materials/neutral.cube",
 "encodings": {"input": "input_encoding", "output": "output_encoding"},
 "control": {"type": "file", "title": "lookup_table.title"}}
```

- `encodings.input` 和 `encodings.output` 都必填，各引用同一节点内不同的 `choice` 参数。
- 被引用参数的每个选项 `value` 都必须是下表的编码标识，选项可以只取其中一部分，`code` 与文案仍由节点自定。宿主只按 `value` 对应编码，不读取文案或 `code`。
- **宿主行为。** 用户把新文件导入为该材料时，宿主可以识别这张表两端的编码；识别方法由宿主决定。某端识别出的编码在对应参数的选项中时，把该参数设为这个选项，用户可再修改；识别不出或不在选项中的一端保持原值。从节点包或已有配方材料中改选文件不触发识别。识别结果只体现为两个参数的取值，不另存，也不写入包。不支持识别的宿主保留原值，仍须按所选编码核对可解码区间并推导[颜色参考域](#颜色参考域)。
- 这项声明不改变参数取值的含义，也不改变交给程序的数值；程序照常按所选 `code` 处理。
- **可解码区间。** 部分编码的逆曲线含指数段，表值过大时解码溢出。宿主装入材料时记录表值按 Float16 量化后的 RGB 极值，执行前按输出参数所选编码核对下表的可解码区间：极值超出区间时本次执行失败并报告材料、编码与区间，不写成片。区间按逆曲线的 exp／pow 中间值不超过 2^108 回推，向区间内取 Float16，留出插值、换基与 16 位交付量化的余量；写“—”的编码不限制，表值只须是 Float16 有限值。取景与视频绑定的重采样表落在原表凸包内，沿用原表极值。

| 编码标识 | 原色／传递函数 | 作输出时的可解码区间 |
| --- | --- | --- |
| `srgb` | BT.709／sRGB | — |
| `display-p3` | Display P3／sRGB | — |
| `linear-rec2020` | Rec.2020／线性 | — |
| `bt709-gamma22` | Rec.709／Gamma 2.2 | — |
| `bt709-gamma24` | Rec.709／Gamma 2.4 | — |
| `bt709-bt1886` | Rec.709／BT.1886（黑 0、白 1） | — |
| `rec2020-apple-log` | Rec.2020／Apple Log | ≤ 9.921875 |
| `apple-gamut-apple-log2` | Apple Gamut／Apple Log 2 | ≤ 9.921875 |
| `f-gamut-flog` | F-Gamut／F-Log | ≤ 11.9921875 |
| `f-gamut-flog2` | F-Gamut／F-Log2 | ≤ 8.3515625 |
| `f-gamut-c-flog2-c` | F-Gamut C／F-Log2 C | ≤ 8.3515625 |
| `s-gamut3-cine-slog3` | S-Gamut3.Cine／S-Log3 | ≤ 8.71875 |
| `s-gamut3-slog3` | S-Gamut3／S-Log3 | ≤ 8.71875 |
| `v-gamut-vlog` | V-Gamut／V-Log | ≤ 8.4453125 |
| `arri-wg3-logc3` | ARRI Wide Gamut 3／LogC3（EI 800） | ≤ 8.421875 |
| `arri-wg4-logc4` | ARRI Wide Gamut 4／LogC4 | ≤ 6.69921875 |
| `red-wg-log3g10` | REDWideGamutRGB／Log3G10 | ≤ 7.2890625 |
| `rec2020-nlog` | Rec.2020／N-Log | ≤ 11.578125 |
| `cinema-gamut-clog2` | Cinema Gamut／Canon Log 2 | −7.75390625 … 7.9375 |
| `cinema-gamut-clog3` | Cinema Gamut／Canon Log 3 | −11.8125 … 12.0625 |
| `rec2020-llog` | Rec.2020／Leica L-Log | ≤ 9.375 |
| `d-gamut-dlog` | D-Gamut／DJI D-Log | ≤ 8.921875 |
| `davinci-wide-gamut-intermediate` | DaVinci Wide Gamut／DaVinci Intermediate | ≤ 8.421875 |

### 程序与执行步骤

配方决定节点之间的顺序。以下字段定义节点程序、计划及其绑定。转换节点的计划通过 [`definition.inputs`](#转换输入与出口)引用。

| 字段 | 作用 |
| --- | --- |
| `programs` | 节点的程序，键为程序名，字段见下表 |
| `execution` | 一份或多份执行计划，键为计划名，字段见下表 |
| `definition.variants` | 每种处理用途指定计划及启用的运行输入别名。 |
| `runtimeInputs` | 顶层按别名声明语义和缺失策略。处理用途可在 `definition.variants.<用途>.runtimeInputs` 列出启用的别名。 |

#### 源高光声明

`definition.variants.photo.hdr` 是可选字符串，描述照片计划如何处理亮度大于 SDR 参考白（线性亮度 1）的输入高光，以及是否按 [`image.headroom`](node-interface.md#输出余量) 输出超过参考白的 HDR 高光。

| 值 | 含义 |
| --- | --- |
| `preserve` | 照片计划支持 HDR：保留源高光或按 `image.headroom` 映射出 HDR 高光，同时在 `image.headroom = 1` 时保持 SDR 成片一致，且不在非高光区制造伪高光或两遍结构偏移。 |
| `discard` | 不支持 HDR：执行时整幅源高光被限制在 SDR 范围内，或整幅被重绘／替换。压入 SDR 后仍可保留亮部层次；重绘自身产生的亮部不算源高光。 |

照片计划省略 `hdr` 时按 `discard` 处理。没有图像计划的节点不参与此判定，保留上游的 HDR 能力和颜色参考域。字段存在时必须填写表内的一个字符串。App 按本拍每条交付路径实际执行的照片计划与有效参数逐节点判断，跳过已停用或已确认直通的节点。转换节点按出口独立判断：`from: "input"` 同类直通出口继承上游的 HDR 能力和颜色参考域；在 G4 协议级别 2 中，执行转换计划的出口按 `discard`（SDR）交付，不影响并列直通照片出口保留 HDR，后续 `after` 处理继续沿各自路径判断。颜色参考域与 HDR 交付独立判定（例如长曝光可在 `scene` 线性域完成累积，最终再映射为 SDR）。有状态或含 `advance` 的照片计划即使声明 `preserve` 也按 `discard` 处理。只要该路径上有一个实际执行的节点或计划出口按 `discard` 处理，该路径即按 SDR 交付，后续节点通过 `recipe.input` 重新读取原图也不改变这一点。全部为 `preserve` 时，是否实际交付 HDR 还取决于本拍原件有无可用的源高光，由 App 判定。

#### 颜色参考域

`colorDomain` 声明图像处理节点或带计划出口的转换节点对输入与输出颜色参考域的要求，宿主据此在节点之间自动插入[标准参考域桥接](node-interface.md#宿主标准参考域桥接)，见[输入与输出](recipe-guide.md#输入与输出)。

- 固定写法 `{"input": "scene" | "display" | "any", "output": "scene" | "display" | "preserve"}`。
- 按选择参数分派：`{"byParameter": "<参数ID>", "cases": {"<选项值>": {"input": …, "output": …}}}`。`byParameter` 须引用本节点的 `choice` 参数，`cases` 须恰好覆盖其全部选项值。按参数实际值选取分支。省略或隐藏控件不影响校验和分派。
- 算法按 `[0, 1]` 显示参考标定的节点应声明 `{"input": "display", "output": "display"}`。自定义显示变换节点声明 `{"input": "scene", "output": "display"}`，即由它代替宿主的正向桥接。
- 显式 `colorDomain` 决定整个节点的输入和输出（对转换节点统一作用于其全部计划出口）。省略时，没有 `encodings` 的节点取 `{"input": "any", "output": "preserve"}`。每份 `encodings` 按所选编码分别推导两端。`srgb`、`display-p3` 和三种 `bt709-*` 对应 `display`。`linear-rec2020` 对应输入 `any`、输出 `preserve`。表中其余编码均对应 `scene`。
- 转换节点中 `from: "input"` 的同类直通出口不经过节点 `colorDomain`，直接透传上游颜色参考域。计划出口若声明 `secondary: "reference"`，其参考图 `conversion.1` 与该出口输入参考域不同时，宿主在绑定前按同一标准桥接对齐。
- 多份 `encodings` 仅在所有合法参数组合下都推导出相同的输入域和相同的输出域时可省略 `colorDomain`。否则制包和导入时拒于缺失的 `colorDomain`，指出冲突材料。共享同一参数的引用使用同一选值。不得按材料顺序选取参考域。
- 按 `bypassWhen` 直通的节点不参与推导，参考域保持不变。

程序的字段：

| 字段 | 适用 | 必有 | 说明 |
| --- | --- | --- | --- |
| `type` | 全部 | 是 | `wgsl`（GPU 程序）或 `wasm`（CPU 程序） |
| `parameters` | 全部 | 是 | 要读取的值，顺序即读取顺序；不读取时为空数组 |
| `entry` | `wgsl` | 是 | 计算着色器的入口函数名；平台构建中的函数与它同名 |
| `source` | `wgsl` | 是 | `bytes` 与 `sha256` 分别记录拼入共用模块后的 WGSL 字节数和 SHA-256。计算范围截止于加入逐帧布局文件之前，详见[GPU 程序](node-interface.md#gpu-程序) |
| `file` | `wasm` | 是 | 包内 `.wasm` 文件路径，通常在 `programs/` 下 |
| `outputs` | 除时间表外的 `wasm` | 否 | 按顺序列出的数值输出名；省略表示没有数值输出。时间表程序不得声明 |
| `buffers` | 用作 `advance` 或照片计划 WASM 步骤的 `wasm` | 否 | 缓冲输出，见下文。时间表程序不得声明 |

程序的 `parameters` 可以列作者参数的 `id`，也可以列前序阶段的输出名。任何程序的 `parameters` 均不得列出 `text` 或 `kind: "audio"` 参数；WASM 程序还不得列出未声明 `runWhenUnselected: true` 的 `material` 参数。输出名同样遵循上文节点内名称互不重复的规则；只能引用在使用该程序的每个步骤之前已完成的阶段。由转换出口 `timeline` 引用的[时间表程序](node-interface.md#时间表程序)必须是专用的 `wasm` 程序：不得同时用作任何计划的 `prepare`、`advance` 或照片 WASM 步骤，不得声明 `outputs` 或 `buffers`，其 `parameters` 只能列出本节点可数值编码的作者参数（不含前序阶段输出、`text`、`audio` 或非 `runWhenUnselected` 材料）。

`buffers` 是按声明顺序交付的 `{"id": "<名字>", "maximumBytes": <字节数>}` 对象数组。缓冲 `id` 遵循节点内名称及唯一性规则。每个程序最多 6 项；每项的 `maximumBytes` 是至少为 16 的整数，须为 16 的倍数，每个程序的合计不超过 16 MiB。上限只计有效数据，不含缓冲头。GPU 步骤可用 `advance.<id>` 只读访问本计划 `advance` 程序声明的缓冲：有状态照片有继承来源时读取检查点中的缓冲；确实没有继承来源时读取首次推进生成的缓冲。其余用途读取本帧推进的缓冲。照片计划中 WASM 步骤的程序声明的缓冲，其后的 GPU 步骤用 `analyze.<id>` 只读访问。见[推进缓冲](node-interface.md#推进缓冲)。

执行计划：

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `geometry` | 否 | 节点对画面几何的改变：`preserve`（默认）、`affine` 或 `warp`，见[几何](#几何) |
| `outputSize` | `affine` 时必有 | 节点输出 `[宽, 高]`；只有 `affine` 计划写，其它计划的输出等于输入尺寸 |
| `content` | `affine` 时必有 | 输入在输出中的矩形 `[x, y, 宽, 高]`，`x`、`y` 为有限值，`宽`、`高` 为正有限值 |
| `rotation`、`mirror` | 否 | 仅 `affine`：输入放进 `content` 时绕其中心顺时针旋转的角度（°，默认 0），以及是否先左右镜像（0 或 1，默认 0），见[数值输出转为整数](node-interface.md#数值输出转为整数) |
| `tileable` | 否 | 照片计划支持分块的布尔承诺，默认关闭，见[分块](#分块) |
| `prepare` | 否 | `{"program": "<WASM 程序>"}` |
| `advance` | 否 | `{"program": "<WASM 程序>", "stateBytes": 跨帧状态字节数, "inputs": ["data.<别名>", …]}`；`program` 必填。`stateBytes` 为 0…16 777 216 的整数，省略时为 0。`inputs` 省略时为空数组，须互不重复，可列不带贴图的数据，以及本计划声明的 `history`（合计不超过 131 072 像素，读到的是上一帧提交的内容，见[推进读取 history](node-interface.md#推进读取-history)）。事件通过 `events_ptr` 交付，事件别名不得写入 `inputs`；无 `advance` 的计划不得在对应用途中启用事件 |
| `temp` | 否 | 中间图像：`{"<名字>": {"size" 或 "downscale", "format"}}`，均可省略 |
| `history` | 否 | 跨帧图像：`{"<名字>": {"size", "format"}}`，最多 8 项；尺寸使用固定整数。逐帧转换的 GPU 历史槽可省略 `size` 以跟随输出，供 CPU 读取的槽须有固定尺寸 |
| `steps` | 是 | 按顺序执行的 1…64 个步骤，最后一步写 `output`。禁止 `steps: []`。无需图像计划时按[清单](#manifestjson)省略整个计划 |

`outputSize`、`content`、`rotation`、`mirror`、`temp.size` 与 `reads` 的半径只能写数值或 `prepare` 输出名，因此输出尺寸与分块方式不随帧变化；`repeat` 还可以写 `advance` 输出名。这些值转为整数的规则见[节点运行接口规范](node-interface.md#数值输出转为整数)。

#### 执行阶段

| 阶段 | 运行时机 | 作用 |
| --- | --- | --- |
| `prepare`（CPU） | 参数、输入尺寸或允许的最大输出尺寸变化时；结果被缓存 | 由参数推导数值，例如输出尺寸、内容矩形、模糊半径 |
| `advance`（CPU，逐帧推进） | 各运行上下文中，每个被处理的源帧推进一次；相同输入的成功结果可供重绘、重试复用 | 读取上一帧状态（可含上一帧提交的小 `history`）、本帧事件与运行输入，更新状态，输出本帧数值和缓冲 |
| `steps` | 每次执行，按顺序 | GPU 步骤处理图像；照片计划中可含读取小图的 CPU 步骤 |

- `prepare` 只能依赖参数、输入尺寸与允许的最大输出尺寸，不得读取图像、时间或运行输入，同样的输入总得到同样的结果。
- `stateBytes > 0` 或 `history` 非空即为有状态节点；仅当 `stateBytes` 为 0（或未声明）且 `history` 为空（或未声明）时才是无状态节点。无状态 `advance` 可按各用途的真实输入分别计算，包括 `capture.*`，例如按时间产生随机事件。
- 状态归属宿主派生的运行上下文中的节点实例；取景、录像与 Live Photo 任务可以各自维护进度。只有实际输入相同时才复用成功的 `advance` 结果，不跨用途无条件共享，详见[状态时序](node-interface.md#状态时序)。
- 有状态处理节点的各用途计划须使用相同的 `advance` 程序、`stateBytes`、按序排列的 `advance.inputs` 与 `history` 声明。比较时使用各字段声明的默认值。转换节点按各出口的计划执行。状态、`history` 与可继承的 `advance` 数值和缓冲输出，其含义、结构和单位不得依赖用途或交付尺寸；尺寸相关数值由各用途自己的 `prepare` 计算。
- 照片读取快门检查点，不重新执行该检查点已有的有状态 `advance`，也不得写入 `history`；确实没有继承来源（如实例从未推进）时才从零开始，不能因交付尺寸不同就归零；开始新源流时的清零见[时间与随机种子](node-interface.md#时间与随机种子)。应继承的检查点缺失、损坏或不兼容时报错。在节点声明的输入平面上比较几何；不兼容的用途须分用不同的有状态实例，并在使用说明中写明哪些用途需要分开。完整规则见[运行上下文与继承](node-interface.md#运行上下文与继承)。
- 步骤写 `"repeat": <数值或 advance 输出名>` 时，在本帧重复执行该次数，子步序号见 `G4Frame.substep`。次数为 0 时本帧跳过该步。若后续实际执行的步骤要读取本帧尚未写入的 `temp`，宿主须在读取前报告该步骤及 `temp` 名称，本帧失败且不提交。写 `output` 的步骤不得写 `repeat`。
- 照片计划可在步骤中调用 WASM 程序（导出 `analyze`），读取以数值 `size` 声明、合计不超过 1 048 576 像素的 `temp`，按程序 `outputs` 输出数值、按程序 `buffers` 输出缓冲供后续步骤使用，例如自动曝光、测光等整图统计，或轮廓追踪、路径规划等整图分析。取景、视频和转换计划均不得使用，以免等待本帧的 GPU 回读；这类分析在取景与视频中改由 `advance` 读取上一帧的小 `history` 完成。
- 一份计划中，同一 WASM 程序最多用于一个阶段或步骤，以保证输出名不重复。

#### 资源命名

| 名字 | 含义 |
| --- | --- |
| `input` | 节点的输入图像 |
| `output` | 节点的输出图像，最后一步写入 |
| `temp.<名字>` | 本次执行内的中间图像，执行结束即丢弃 |
| `history.<名字>` | 所属运行上下文中的节点实例跨帧保留的图像，读写与重置规则见[状态时序](node-interface.md#状态时序) |
| `data.<别名>` | 运行输入的数据，别名在 `runtimeInputs` 中声明 |
| `advance.<id>` | 本计划 `advance` 程序声明的输出缓冲，仅供 GPU 步骤只读使用 |
| `analyze.<id>` | 照片计划中 WASM 步骤的程序声明的输出缓冲，仅供其后的 GPU 步骤只读使用 |

`temp` 声明 `size`（`[宽, 高]`）或 `downscale`（1…64 的整数，见[数值输出转为整数](node-interface.md#数值输出转为整数)），都省略时与节点输出同尺寸。逐帧转换的 GPU 历史槽可跟随输出尺寸，其余 `history` 槽须写固定 `size`。写成数值的 `size` 各边为 1…16 384 的整数。`temp` 与 `history` 的 `format` 为 `rgba16float`（默认）、`rgba32float` 或 `r32float`；多帧累积、跨帧物理或粒子状态、坐标、排序键、统计值、查找表等需要高精度或非颜色数据的槽应显式声明 `rgba32float` 或 `r32float`。节点之间交换的 `input`、`output` 始终为 `rgba16float`。

#### 步骤

```json
{"program": "blur_h", "inputs": ["input"], "output": "temp.h", "reads": {"radius": [16, 0]}}
```

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `program` | 是 | 程序名 |
| `inputs` | 是 | 读取的资源名，按顺序绑定 |
| `output` | GPU 步骤必有 | 写入的一个资源名 |
| `reads` | GPU 步骤必有 | 读取范围：`"pixel"`、`{"radius": R}` 或 `{"radius": [RX, RY]}`、`"whole"`，半径单位为本步输出像素 |
| `dispatch` | 否 | 仅 GPU 步骤。`"pixel"`（默认，每次调用写一个像素）或 `"row"`（每次调用顺序写完整一行） |
| `repeat` | 否 | 仅 GPU 步骤。本帧重复次数 |

WASM 步骤只写 `program` 与 `inputs`，见[执行阶段](#执行阶段)。

同一 GPU `program` 在全部步骤与用途中的绑定布局必须一致，包括各组槽位的数量、顺序、资源绑定类型与数据结构、输出格式。资源名、输入图像尺寸与兼容的采样格式可以不同；制包和导入必须拒绝布局不一致的用法，详见[绑定](node-interface.md#绑定)。

#### 分块

GUGU 在 iOS 上默认按 12 MP 单拍。用户可在支持的配方中选择 48 MP。自动选源按优先级检查已开启的照片来源，遇到常规照片即停止。排在常规照片之后的 RAW 分支不影响 48 MP 选项是否可用。实际采集和处理尺寸取决于本拍选中的照片路线、设备与内存。工作区导出已有照片不套用新拍的采集限制。

内置和外部处理节点都可以通过声明支持照片分块，或使用单步逐像素调色计划，参与高分辨率单拍（常规照片或 RAW）。单步调色计划保持画布，只有一个不重复的逐像素 GPU 步骤，从 `input` 读当前位置并写入 `output`，声明 `reads: "pixel"`。允许参数、`prepare`、`lut3d` 和 `image.headroom`，不使用其他运行输入、其他材料、临时图、`advance` 或 `history`。App 还支持部分采用其他处理计划的内置节点。

G4 协议级别 2 的处理节点可以在 `definition.variants.photo.plan` 指向的计划里写 `"tileable": true`，承诺分块与整图逐像素结果一致。该字段只允许声明在 `preserve` 几何、无 `advance` 与 `history`、`steps` 非空且全为 GPU 步骤的照片计划中；不满足上述条件的计划无论写 `true` 还是 `false` 均拒收。允许用 `prepare` 计算尺寸与半径。省略或写 `false` 时始终整图执行。取景与视频即使复用同一计划也按整图执行。

App 可以按内存预算选择整图，或将连续的同画布、逐像素、无 `repeat` 的步骤分块。分块保留整图输入和最终输出，只缩小段内临时贴图。`reads: "whole"`、按行调度、重复执行、输出有显式 `size` 或 `downscale > 1` 的步骤整图执行。整图步骤可以与分块步骤共用一份计划，后续段还需要的结果会拼回整图。

`reads` 指明每步对像素对齐输入的读取范围。显式指定尺寸的网格、整图统计结果等始终整图绑定。

- `"pixel"` 只读当前位置。
- `{"radius": R}` 或 `{"radius": [RX, RY]}` 按本步输出像素声明实际读取的最大半径，含插值邻点。半径取 0…1024 的整数或对应的 `prepare` 输出名。宿主从下游向上游推算每步写入区域，串联半径相加，多个分支取并集。例如纵向步骤从横向中间图取上下各 12 像素，纵向步骤写 `{"radius":[0,12]}`，宿主为横向步骤多算上下边界。
- `"whole"` 必须用于以下步骤：按行调度（`dispatch: "row"`）、写入 `history.*`、读取 `conversion.*`（抽帧槽或 `secondary: "reference"`）、输出为显式 `size` 的 `temp` 且输入含 `input` 或无显式 `size` 的 `temp`，以及整图统计、任意位置采样或不能保证上述范围的步骤。超出所声明的邻域读取，结果未定义。

计算坐标与随机数用整图像素 `vec2<u32>(frame.outputOrigin) + id.xy` 和同一逻辑帧的种子。逐帧变化的噪声用 `seed`；每次拍摄各不相同、同一次拍摄内不变的结果（如漏光位置、花纹排布）用 `capture.random`，编辑器会为它提供「再来一次」。用 `frame.outputExtent` 判断本次调度边界，以局部 `id.xy` 写贴图。按整图坐标调用 `g4_load` 和 `g4_bilinear`，直接 `textureLoad` 时先减对应的 `regions[i].origin`。整图边缘自行夹取或排除，不能把块边缘当作图像边缘。像素中心为 `(x + 0.5, y + 0.5)`，整图归一化坐标用像素中心除以整图尺寸，左上为原点。见[调度与绑定](node-interface.md#调度)。

#### 几何

| `geometry` | 含义 | 要求 |
| --- | --- | --- |
| `preserve` | 输出与输入逐像素对应 | 输出尺寸等于输入尺寸 |
| `affine` | 输入经缩放和平移（可另加旋转、镜像）放入输出画布，例如裁剪、加边框、拼图 | 声明 `outputSize` 与 `content`，需要时声明 `rotation`、`mirror`；映射公式见[节点运行接口规范](node-interface.md#affine-映射) |
| `warp` | 局部形变，例如瘦脸、妆容 | 输出尺寸等于输入尺寸 |

- App 按几何声明把运行输入（人脸、蒙版、触摸）映射到各节点自己的输入坐标。`warp` 之后的节点需要人脸、蒙版时，App 在形变后的图像上重新分析；触摸只按 `affine` 部分映射。
- 处理节点各用途计划的 `geometry` 必须相同；同一实例的参数和输入宽高比相同时，`affine` 节点各用途须分别核对输出宽高比、四角映射、`rotation` 和 `mirror`，容差见[各用途构图一致](node-interface.md#各用途构图一致)。
- 几何声明同时约束运行输入缺失时的处理，见[直通限制](node-interface.md#不可用时的处理)。
- **G4 协议级别 2 画幅规则。** 例如边框可以用普通 `choice` 选择跟随输入或固定 4:5。配方实例保存选值，校样、取景、拍摄和工作区执行该实例时都使用当前值。宿主不能因节点身份、参数名或控件显隐把它换回默认值。下游按[实际输出画布](node-interface.md#输出画布)继续处理。

### 拍摄辅助

拍摄辅助在相机中只作用于取景路线。参考图只叠加在取景界面，现场声音只在本机播放，二者均不写入成片。配方把它挂在取景路线的 [`assist`](recipe-guide.md#路线) 上，每条取景路线最多一个，不进入节点序列。

G4 协议级别 2 的静态取景叠层使用 `kind: "assist"`。在 `definition.overlay.items` 按展示顺序列出 1…64 项。每项引用一张独立的包内透明 PNG 和本地化标题。宿主把选中的参考图适配到取景区域，处理方向、镜像、选择和透明度。包内 `opacity` 表示不透明度，默认 65。界面显示「透明度」时按 `100 − opacity` 换算，默认显示 35%。拍摄和导出只使用叠层下方的影像。

```json
{
  "kind": "assist",
  "parameters": [],
  "definition": {
    "overlay": {
      "opacity": 65,
      "items": [
        {"title": "guide.side", "image": "materials/side.png"},
        {"title": "guide.front", "image": "materials/front.png"}
      ]
    }
  }
}
```

按顺序提供 1…64 个条目，首项默认选中。`title` 是默认语言中的文案键。`image` 是包内 `materials/` 下不同的单帧透明 PNG 路径，使用小写 `.png` 后缀、每通道 8 位 RGBA，长边最多 2048 像素，每张最多 4 MiB，合计最多 16 MiB。`opacity` 可省略，默认 65，整数 0…100，0 完全透明。

纯静态叠层省略 `programs`、`execution` 和 `runtimeInputs`。构图线、姿势轮廓和建筑对齐图都可用此结构。制作叠层素材时，建议使用纯白或浅色抗锯齿线条（宿主叠加时自带轻暗影以兼顾亮景与暗景可读性）；人像轮廓建议采用 3:4 竖幅画布（如 900×1200），半身或特写线条可自然延展至画幅底沿，避免在画面下方悬空截断。

### 转换节点

转换节点接收一份媒体输入，按[配方接线](recipe-guide.md#转换节点绑定)生成一个或多个具名产物。第一次转换使用主路线的结果。后续转换使用上一层出口经过 `after` 处理后的产物。每一层都按本层输入的实际媒体类型选择出口。

输入 → 主路线 → 转换 → 各所选出口分别执行可选的 `after` → 可选的 `next` → 交付各最终产物。

宿主按各产物的媒体类型完成编码、Live Photo 配对、水印和相册交付。取景路线不接转换节点。

#### 转换输入与出口

节点写 `kind: "conversion"`。在 `definition.inputs` 下以 `photo`、`motionPhoto`、`video` 为键。每种声明的输入媒体类型都须有非空的 `outputs` 对象。出口 ID 在同一输入下唯一，由作者命名并保持稳定，匹配 `[a-z][a-zA-Z0-9_]{0,63}`，多个出口可交付同一种媒体。编辑器从节点语言文件读取 `title` 展示名称，按 `media` 判断后续可接的处理节点和转换节点。

每个出口都必须写 `title` 和 `media`，并且从以下两种方式中选一种。

- `from: "input"` 只允许同类直通。出口只能写 `title`、`media` 和 `from`。
- `plan` 引用 `execution` 中的计划。同一计划用于多个输入或出口时，每处引用都要满足计划的全部绑定。图像、音轨和时间均按实际路径确定。

计划出口可声明以下输入。

- `secondary: "reference"` 将本段入口的参考图绑定到 `conversion.1`。本段上游有效处理节点须保持 `preserve` 几何（不含 `affine` 与 `warp`），以保证参考图与主图的几何对应关系。存在 `timeline` 时，每个产物帧的 `conversion.1` 按同一 `sourceIndex` 取本段入口对应源帧。参考图与转换节点输入参考域不同时，宿主在绑定前按[标准桥接](node-interface.md#宿主标准参考域桥接)对齐。该字段与 `samples` 互斥。
- `runtimeInputs` 列出该计划启用的顶层别名。只允许使用 `capture.datetime`。`missing` 省略时取 `omit`，显式填写也只能为 `omit`。不得写 `omitWhen`。

下例的 Live Photo 和视频共用四格计划。

```json
{
  "kind": "conversion",
  "definition": {
    "inputs": {
      "photo": {
        "outputs": {
          "clip": {
            "title": "out.clip",
            "media": "video",
            "plan": "animate",
            "durationSeconds": 3,
            "fps": 30
          },
          "original": {
            "title": "out.original",
            "media": "photo",
            "from": "input"
          }
        }
      },
      "motionPhoto": {
        "outputs": {
          "grid": {
            "title": "out.grid",
            "media": "photo",
            "plan": "compose",
            "samples": 4
          }
        }
      },
      "video": {
        "outputs": {
          "grid": {
            "title": "out.grid",
            "media": "photo",
            "plan": "compose",
            "samples": 4
          }
        }
      }
    }
  }
}
```

`from: "input"` 出口沿用本层输入的媒体类型和时间线。对已有配对的 Live Photo，继承本层已映射的关键时刻，再执行该出口选定的后续线。两件产物即使媒体类型相同，也按各自的出口 ID 接线和交付。

真实配对的源关键时刻使用应用轨道编辑和偏移后的容器显示时间。取起点包含、终点不含的显示区间内覆盖该时刻的帧。串播拼图保留源关键画面，成片时刻为 `(主格在串播中的起点 + 源关键时刻) × 配对窗口时长 / 串播总时长`。例如两段各 2 秒，主格在后且关键时刻为 1 秒，压到 2 秒后写入 1.5 秒。标记按输出时基就近取整，不得跨越对应帧。缺失、冲突、越界或无法可靠映射时停止该配对交付。

#### 照片输入

照片输入的计划必须省略 `advance` 和 `history`。静帧按 `stillSeconds` 求值（0…60 秒，默认 0）。转动态须写 `durationSeconds`（0.5…60 秒），`fps` 为 1…60 的整数，默认 30。帧起点为 `i / fps`，小于指定时长，最后一帧止于指定时长。

照片输入生成的静帧使用本层照片输入的浮点画面和处理尺寸。该画面与同源参考图不经过中间 JPEG，后续效果在最终加印和编码之前执行。在当前 GUGU iOS 宿主中，合成静帧交付 SDR JPEG，长边最多 8192 像素（受原件、画布与内存预算约束），照片生成的视频或 Live Photo 沿用长边 1600 像素的动态画布；其它宿主按自身设备预算与个人交付设置处理。

#### 动态输入转照片

按冻结的时间线和所选出口执行。拍摄时宿主按模板自动抽帧。合法的单帧视频可重复填满所有有效格。逐帧累积只推进一次，交付一张照片。零帧、损坏或不能满足真实配对要求的片段不能按合法短片交付。录制中断按[封存与校验规则](recipe-guide.md#成片方式)处理。

动态输入转照片的逐帧累积（省略 `samples`，或 `samples` 与 `advance`／非空 `history` 组合的连续流计划）可声明 `alignment: {"reference":"first"}`；纯抽帧计划不得声明。宿主把本层输入配准到首个实际显示帧，未覆盖区域透明，并要求本段上游有效处理节点保持 `preserve` 几何（不含 `affine` 与 `warp`）。可选的 `alignment.sparseRecoveryWhen` 含 `parameter` 和 `values`，引用本节点的 `choice` 参数和非空、无重复的合法选项值列表；命中时提示宿主在低纹理或稀疏亮点场景（如夜拍光轨）启用稀疏特征配准恢复策略，未命中或省略时仅使用常规配准，具体配准算法由宿主实现。历史图省略 `size` 时跟随输出尺寸，CPU 读取仍要求显式受限尺寸。

#### 抽帧与累积

动态输入转照片时可用 `samples` 选择 2…9 帧。节点声明了[拼图定义](#转换节点拼图)时，实际抽帧数等于当前模板的格数。只抽帧的计划省略 `advance`，`history` 为空或省略。这种计划的第一格绑定 `input`，其余格依次绑定到 `conversion.1` 至 `conversion.(samples - 1)`。读取附加图像的步骤须声明整图读取。

动态输入转照片时，出口省略 `samples` 会按实际显示时间读完整段，再交付最后一次求值的画面。

动态输入转照片时，`samples: N` 可与同一计划的 `advance` 或非空 `history` 组合。此时 `input` 始终绑定本层的当前输入帧，所选的 N 格依次绑定到 `conversion.1` 至 `conversion.N`。宿主按显示时间对每帧推进一次，执行写入历史所需的步骤。写历史的步骤须仅依赖当时可用的输入。读取抽帧槽的临时图也只能供收尾步骤使用。末帧在同一次执行中完成推进、历史写入和最终输出，此时全部抽帧槽可读。例如四格合成可同时读取整段累积的背景和四个指定时刻的人物。

手选、重复或更换某一格只改变该槽的图像。组合计划可用 `alignment`，取帧槽保留本层配准前的输入画面。槽画布与本层输入同画幅，可以具有不同分辨率。着色器按输出中的归一化坐标，用各自纹理的实际尺寸取样。在当前 GUGU iOS 宿主的工作区中，连续帧输入长边上限是 2560 像素，取帧槽长边上限是 1600 像素。实际可执行尺寸还受设备内存预算和计划所需纹理的约束，超出预算时导出报错。`samples` 与 `secondary` 互斥。

#### 动态产物与时长

动态输入转视频默认保留时长和帧间隔，不得声明 `durationSeconds` 或 `fps`。动态输入转 Live Photo 时可声明静态 `durationSeconds`（0.5…60 秒）从本段起点截取，省略时使用整段；运行期实际产物时长取声明时长与本段可用时长的较小值，不用 0.5 秒下限拒绝实际拍到的更短有效素材。新生成 Live Photo 的 `keyFrameSeconds` 须为 `0…60` 秒内的有限数（同出口声明静态 `durationSeconds` 时还须不超过该值）；省略时取实际产物时长的中点，运行期若超出实际产物时长则取末帧，否则取覆盖该时刻的帧（恰在片尾取末帧）。直通保留配对时刻。只有照片转视频或 Live Photo 时可指定帧率。

#### 视频时间映射

动态输入转视频可用 `timeline` 引用一个专用 WASM [时间表程序](node-interface.md#时间表程序)（声明限制见[程序与执行步骤](#程序与执行步骤)），与 `from`、`samples`、`fps`、`durationSeconds` 互斥，可与 `secondary: "reference"` 共存（参考图与主图按同一 `sourceIndex` 取本段入口源帧）。图像计划不得有 `advance` 或非空 `history`。程序决定输出时序，重排移除源主音轨、全部辅轨和源定时元数据。没有 `timeline` 时沿用本段仍可交付的原声。节点音轨按[最终时间线](node-interface.md#track-运行规则)单独混音。每段以冻结的输入、选段和参数生成一份表，预览、定位、导出和恢复共用。上游按[分段时钟](node-interface.md#分段时钟)处理时序依赖。

例如源帧 0、1、2 各带一个事件，输出索引 `0, 2, 2, 1`，累计结束刻度 `60000, 120000, 180000, 240000`。上游按 0、1、2 各推进一次。再次请求 2 和 1 复用已算结果。下游四帧各推进一次，整段 0.4 秒。

#### 出口音轨

只有生成视频或 Live Photo 的计划出口可用 `audioTracks` 列出本节点的不同 `track` ID；省略或为空数组表示无本节点音轨。`media: "motionPhoto"` 出口不得引用[音轨时间线](#音轨时间线)（`list.mode: "timeline"` 仅作用于最终视频）。所有出口引用的并集须覆盖该节点的音轨。沿路径在最终时间线上[混音一次](node-interface.md#track-运行规则)。

#### 抽帧和交付

**取帧范围。** 默认抽帧与工作区手选都使用[本层转换输入](#转换节点)的画面和显示时间线。首层取主路线结果，后续层取上一级出口完成 `after` 后的结果。按本层实际显示顺序区分帧，即使两个产物帧引用同一源帧，也分别保留各自的上游效果。照片生成的视频同样按生成后的时间线取帧。

**默认时间点。** 单格只取首帧。两格及以上时，首格取第一张实际显示帧，末格取最后一张。其余格在这两个显示时间之间均分，取距离目标时刻最近的实际帧，等距时取较早者。三格位于首、中、尾，四格位于 0、1/3、2/3 和末尾。可变帧率素材也按时间均分。短片可以在多格使用同一帧。

**工作区手选。** 对已选且声明了 `samples` 的照片出口，宿主可逐格选择本层输入的实际显示帧，允许乱序和重复。按时间定位时取显示起点最近的帧，等距时取较早者。若从主路线动态拼图的原件时间定位，先按主格的起点和播放速率换算，在主格区间取最近的实际显示帧，并播使用主格第一轮。该换算只用于首层，后续转换按本层时间线定位。

外部静帧可取自相册照片或其它视频、Live Photo 的一帧，直接替换目标槽，不经过本层之前的处理与转换。声明拼图定义时按下文「槽尺寸」规则按目标格适配；否则纯抽帧时适配第一格尺寸，逐帧累积时适配取帧槽画布。其余格保留原选择或默认时间点。格号按上述绑定顺序，槽数按声明保留，拼图按当前模板格数取帧。工作项按[完整出口路径](recipe-guide.md#转换节点绑定)和格号保留所选的本层输入帧或外部静帧。配方分享不带工作项专属时间、相册标识或仅由手选引用的媒体。

**槽尺寸。** 纯抽帧计划的各槽（含 `input`）按成片所需尺寸提供；声明拼图定义时，每格取它在成片中的像素尺寸乘以格内缩放，再按该槽画面等比铺满（在当前 GUGU iOS 宿主中，各槽长边上限为 1600 像素）。可独立求值时只处理选中帧。依赖历史、事件、声音分析、跟踪或运动矢量时按源序推进，重复或逆序引用复用对应帧的结果。

工作区生成可核验的成片预览资源。预览条件一致时，保存向相册提交同一组资源。抽帧与动态转照片出口交付 SDR 照片，未声明 `timeline` 的动态转视频出口沿用本段视频时间线和仍可交付的音轨（含主路线混音）；在当前 GUGU iOS 宿主中，抽帧与动态转照片交付短边不超过 1080 像素的 SDR JPEG（超出时等比缩小），未声明 `timeline` 的动态转视频出口交付 H.264 视频，其它宿主按设备预算与个人交付设置处理。原件身份、时间与帧序号、编码、水印、相册事务及回执由宿主负责。

### 音频

节点可以在 `definition.audio` 声明可选数组（需要 G4 协议级别 2），将包内或用户选定的 `kind: "audio"` 材料绑定到宿主外放或成片音轨。音频声明完全由宿主执行，不改动 GPU／WASM 二进制布局。

- `audio` 须为含 1…4 项的非空数组；每项必须有满足节点内名称唯一规则的 `id`、判别类型 `kind`（`"event"` 或 `"track"`）以及引用的音频材料参数名 `material`（须为同节点的 `kind: "audio"` 参数）。
- `gain`（可选，默认 `1.0`）：接受 `0…1` 的有限数值常数，或参数绑定对象 `{"parameter": "<参数ID>", "scale": <可选 0…1 有限数值，默认 1.0>}`（对象形式中 `parameter` 必填）。引用的参数须为同节点的 `number` 参数，且要么不带 `unit`（满足 `0 ≤ min ≤ max ≤ 1`），要么 `unit` 为 `"%"`（满足 `0 ≤ min ≤ max ≤ 100`，宿主按 `值 / 100` 归一）。最终增益为归一值乘以 `scale` 并钳制到 `0…1`；为 `0` 时跳过播放与混音。
- `when` 可选，`parameter` 引用一个 `choice`，`values` 是非空、不重复的合法选项值数组。当前值不在其中时，此项不生效。
- `pick`（可选，默认 `"selected"`）：引用的参数为[材料列表](#材料列表)时，决定由 `capture`、`recordStop` 或快捷栏播放键触发的事件外放挑哪一项。
  - `"selected"`：放当前选中项。
  - `"cycle"`：首次放选中项，之后每次触发依次放下一项，末项之后回到首项。
  - `"random"`：每次随机放一项；列表多于一项时不连续重复同一项。

  `"cycle"` 和 `"random"` 只用于引用普通材料列表的 `event`。每个事件项独立记录本次运行的轮换位置或上次随机结果，不写入配方。点按列表项直接试听该项，不推进轮换或随机状态。

  - 普通音频列表的所有引用都采用 `"cycle"` 或 `"random"` 时，列表是候选池。面板和快捷栏都不突出选中项，点按列表项不改选，单独控制静音。有选中项即启用，面板说明播放方式。
  - 拍摄辅助节点（`assist`）的普通音频列表仅供逐项点播时，所有引用都是 `on: ["control"]` 的事件，且 `pick` 省略或为 `"selected"`。展开列表不播放。点按条目时从头播放该声音，打断同一事件的上一次播放。宿主只在本次触发时使用点到的条目，不改变已保存的选中项。录像时列表只读，仍可点播。
  - 其它普通音频列表使用单选，包括有 `"selected"` 事件或 `track` 引用的列表。点按即选中并试听，重复点按仅试听。普通 `track` 未选时不生效。
  - [音轨时间线](#音轨时间线)按项混音，不写 `pick` 或 `selected`。

两种 `kind` 互斥，字段如下：

| `kind` | 含义 | 专属字段 |
| --- | --- | --- |
| `event` | 离散事件触发的本机单次外放；永不循环，永不混入成片音轨 | `on`（必填）：非空、无重复的事件名数组，取值限于 `"control"`、`"capture"`、`"recordStop"` |
| `track` | 混入成片的时间轴音轨。普通材料从成片 `t = 0` 开始，音轨时间线按各项位置开始 | 可选布尔 `loop`，默认 `true`，引用音轨时间线时不写。可选 `original` |

设 `loop: false` 时从成片起点单次播放。

`original` 是每条 `track` 对整段原声的增益，写法与 `gain` 相同，`0` 表示去掉原声。仅生效的轨道参与取最小值。引用时间线的轨道至少有一项实际参与混音才生效。判定顺序及边界见[音轨运行规则](node-interface.md#track-运行规则)。转换节点按[出口音轨](#出口音轨)声明各产物使用的轨。

纯音频节点省略图像用途、程序和执行计划。只做事件外放时使用 `assist`，混入时间轴音轨时使用 `processing`。停用实例时同时停用其音频。

事件触发时机、系统快门音抑制、解码格式与时长上限、以及混音规则见[音频输出](node-interface.md#音频输出)；配方路线的静态音频项上限与取景快捷项重播见[配方规范](recipe-guide.md#路线)。

```json
{
  "kind": "assist",
  "definition": {
    "audio": [
      {
        "id": "attention_sound",
        "kind": "event",
        "material": "sound_clip",
        "on": [
          "control"
        ]
      }
    ]
  }
}
```

## 节点包格式

节点以 `.g4n` 分发。文件封装、路径与摘要规则见 [G4 通用包格式](g4.md)。

### 目录结构

节点包由各平台相同的通用定义，与可选的平台构建组成：

```text
manifest.json                 必有。通用定义：身份、文案、参数与控件、程序、执行步骤、用途、文件清单
shaders/<程序名>.wgsl         GPU 程序的完整 WGSL，App 据此编译本机程序
builds/<target>/build.json    平台构建：目标平台与 GPU 程序的编译结果清单
builds/<target>/…             该平台的 GPU 编译文件
programs/                     WASM 程序
materials/                    材料：图片、LUT、数值数据（如模型权重）、字体、音频
localizations/                各语言文案
media/cover.jpg               必有。封面
licenses/                     许可与署名
```

- `localizations/` 与 `licenses/` 中至少有清单引用的文件；`programs/`、`materials/` 按需提供。
- `shaders/` 为每个 GPU 程序放一个文件，内容是拼入共用模块后的完整 WGSL，字节数与 SHA-256 等于该程序的 `source`，列入清单 `files`、计入包身份。包内不放 WASM 的 C／Rust 源码、构建脚本或其它工程文件。
- 没有 GPU 程序时省略 `shaders/` 与 `builds/`，不得用空目录或占位文件补齐。只有随 App 内置的[官方节点](g4.md#官方节点)可省略已声明 GPU 程序的源码。有 GPU 程序时 `builds/` 可省略，App 校验外部包内的[平台构建](#平台构建)，不加载其编译结果。见[GPU 程序编译](#gpu-程序编译)。

### 平台构建

`builds/<target>/build.json`：

```json
{
  "node": "<包身份>",
  "target": "metal-ios",
  "requirements": {"os": "17.0"},
  "toolchain": {"compiler": "<编译器与版本>", "abi": "<规范化布局文件的 SHA-256>"},
  "programs": {
    "tone": {
      "file": "builds/metal-ios/tone.metallib", "bytes": 0, "sha256": "<制包生成>",
      "workgroupSize": [8, 8, 1], "storageLengthSlots": [1, 2]
    }
  }
}
```

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `node` | 是 | 所属节点的包身份，必须等于 `manifest.json` 的 SHA-256 |
| `target` | 是 | 目标平台，与目录名相同：`metal-ios`、`metal-macos`、`vulkan`，见[平台构建](node-interface.md#平台构建) |
| `requirements` | 是 | Metal 的最低系统版本 `os` 是两段或三段 ASCII 十进制数字组成的字符串，以点分隔，如 `"18.0"` 或 `"18.0.1"`。省略补丁号时按 0 比较。Vulkan 的最低要求由 `api`（如 `"1.1"`）和 `androidApi`（整数）指定 |
| `toolchain` | 是 | 编译器名称与版本，以及拼接的布局文件规范化后的 SHA-256，见[平台构建](node-interface.md#平台构建) |
| `programs` | 是 | `manifest.json` 中每个 GPU 程序在该平台的编译文件，不得缺少也不得多出 |

- 每项程序写 `file`、`bytes`、`sha256` 及 `workgroupSize`。后者为 WGSL 入口的 `@workgroup_size` 三个正整数 `[x, y, z]`，须符合[运行接口上限](node-interface.md#上限)和每个使用该程序的步骤的[调度要求](node-interface.md#调度)。制包和源码重建核对时，三维大小必须与所编译的入口一致。
- Metal 程序另写编译器生成的 `storageLengthSlots` 与可选的 `threadgroupMemoryLengths`。`storageLengthSlots` 是按私有长度表布局排列的 Metal 缓冲槽号数组，无长度表时为空数组；使用工作组共享内存（`var<workgroup>`）时另写 `threadgroupMemoryLengths`，按参数顺序记录每个 `threadgroup` 槽位向上 16 字节对齐后的字节数，未使用时省略。具体绑定见[平台构建](node-interface.md#平台构建)。
- `build.json` 的 SHA-256 是**构建身份**。`builds/<target>/` 下的文件必须与该 `build.json` 本身及其 `programs` 一一对应。
- **校验。** 上表列出本级别的已知目标。检查器和宿主对每个已知目标核验 `build.json` 结构、所属节点身份、目录与目标、程序清单、文件大小和摘要，并按节点的 `g4Level` 核对[布局摘要](node-interface.md#平台构建) `toolchain.abi`。异平台和配方随包构建也适用。任一不符则整包拒收。只有[未知目标](g4.md#版本与未知内容)限于核对文件列表。`build.json` 不另设版本。
- **加载。** App 只加载内置官方节点中 `target` 与本平台一致且满足 `requirements` 的构建。外部节点即使带 `builds/` 也只从 `shaders/` 编译。

### 获取平台构建

App 只从本机取得 GPU 程序。官方节点使用 App 内置的构建，其它节点按 `shaders/` 编译，见[GPU 程序编译](#gpu-程序编译)。节点版本选取见[依赖与升级](recipe-guide.md#依赖与升级)。

[任务](recipe-guide.md#依赖与升级)锁定的是实际执行的构建。官方 GPU 节点用内置构建身份。第三方 GPU 节点按校验过的节点、目标平台、布局、编译设置和编译产物识别本机构建，不能用未加载的附件代替。没有 GPU 程序的节点无需 GPU 构建，仍须核对定义、程序和材料。

### 在配方中

配方只按 ID 和版本引用官方节点。其它节点须同时记录包身份并随配方提供，有 GPU 程序时须带 `shaders/`。见[配方规范](recipe-guide.md#目录结构)。

## 制作与验收要求

### 四种用途

每个图像处理节点都必须支持照片、Live Photo、取景和视频四种用途：

| 用途 | 节点使用的计划 |
| --- | --- |
| 取景 | `definition.variants.preview` |
| 照片 | `definition.variants.photo` |
| Live Photo 关键照片 | 新拍复用动态关键帧。导入配对的高清静图复用关键时刻状态，按照片计划求值 |
| Live Photo 动态片段 | `definition.variants.video` |
| 视频成片 | `definition.variants.video` |

- 视频实时与录后路径使用同一计划。详见[成片方式](recipe-guide.md#成片方式)。
- 每种用途都必须有实际可执行的实现：完整效果、简化效果或直通；效果不同必须如实说明。
- 简化或直通必须由节点自己的用途计划实现。由配方停用、绕过或换成别的节点，不算节点支持该用途。
- Live Photo 必须实际验证静态照片、动态片段和配对交付。
- 各用途效果相同时共用一份计划。取景和照片尺寸不同不是拆分计划的理由。

### 封面

每个节点包都必须带封面 `media/cover.jpg`，规格见[封面与样张](g4.md#封面与样张)：

- 封面让人一眼看出节点做什么。可以是节点的真实输出，也可以是表达节点主题的示意图，例如胶片节点画一卷胶片或一条胶片条。图中不加标题或水印，不用他人的商标、包装或品牌标识。
- 用真实输出时按默认参数渲染即可，推荐左输入、右输出的对比样式。输入可以是有授权的照片，也可以是程序生成的测试图，例如色相渐变、灰阶或色卡。
- 照片须记录来源、作者与许可，不使用用户私人照片。程序生成的测试图或示意图在 `licenses/cover.txt` 写明生成方式。

### 不做生成式内容

节点的效果建立在拍下的真实画面上，不用学习得到的模型生成、补全或替换画面内容，例如换脸、生成或替换背景、补画缺失区域、生成式风格重绘，以及按模型推测补出细节的超分辨率。

- 程序化效果不受此限：按公式或算法绘制的颗粒、光晕、水面、粒子、边框与文字，以及 LUT、影调曲线等确定性调整。
- 包内的模型权重只用于分析画面、估计参数，例如分类、测光或求蒙版；分析结果控制节点自身的确定性处理，不直接作为画面内容输出。
- 无法判断是否属于生成式时，按生成式处理。

### 自包含与版本

- **自包含**：执行所需的程序、作者材料与文案全部在包内，不依赖其它节点、作者电脑路径或联网下载。本机程序按[获取平台构建](#获取平台构建)取得。转换所需的用户素材按[转换节点绑定](recipe-guide.md#转换节点绑定)从本机绑定。
- **各平台一致**：同一包身份的各平台构建由同一份源码编译，必须分别验证。
- **版本**：按[节点版本号](g4.md#节点版本号)声明升版与验证范围。平台构建的重新发行见[平台构建](#平台构建)。

### 不含无用内容

节点只带执行和展示真正用到的内容。制包和导入时按下列规则检查，违反即拒绝：

- 程序必须被计划或出口的 `timeline` 引用。仅保留被引用的 WASM。拒收空 `programs`、空 `execution` 或空 `steps`。
- 图像处理节点的每份执行计划至少被一个 `variants` 条目引用。转换节点的每份计划至少被一个 `definition.inputs.<media>.outputs` 条目引用。
- 同一计划中，`temp` 先写后读：每个被读取的 `temp` 在此前的步骤中写入，每个写入的 `temp` 在之后的步骤中被读取。每个 `temp` 只由一个步骤写入；需要多轮迭代时每轮写各自的 `temp`，或用 `history` 加 `repeat`。处理节点的每个 `history` 至少在一份计划中被写入、在一份计划中被读取；转换节点的每个 `history` 须在所属同一计划内既有写入也有读取。
- `prepare`、`advance` 与 WASM 步骤的每个数值输出，都被程序参数或计划中的尺寸、矩形、半径、次数使用；`prepare`、`advance` 的数值输出也可以用作材料索引。每个 `advance` 与 WASM 步骤的缓冲输出至少被一个步骤读取。
- 每个参数至少被程序的 `parameters`、材料索引、文字模板、`font`／`fontSize`、`omitWhen`、`control.visibleWhen`、`definition.collage`、`encodings`、`alignment.sparseRecoveryWhen`、`colorDomain.byParameter`、`definition.audio[].material`、`definition.audio[].gain.parameter`、`definition.audio[].original.parameter` 或 `definition.audio[].when.parameter` 使用；每个 `kind: "audio"` 参数须至少被一项 `definition.audio[]` 引用。
- 每个运行输入至少在一种处理用途或一个转换计划出口中启用，数据须由相应计划读取。事件（`touch`、`device.shake`、`audio.onset`）由该计划的 `advance` 接收（`device.shake` 和 `audio.onset` 仅限有状态的取景或视频计划）。
- 同一内容不重复存放：`files` 所列的通用文件中，除 `localizations/` 下的语言文件外，任意两个文件的内容不得相同（`builds/` 下的平台构建不计入此检查）。

材料可以不被参数默认值引用，例如供配方选用的多份 LUT；许可目录可以另带署名文件。这些文件用途须在说明或许可中写明。

以下要求无法静态检查，由制作者落实：

- 材料的格式、尺寸与精度和用途相称，不保存超出所需的精度或分辨率；能由参数或程序直接算出的数据不另存为材料。
- 只保留实现所声明效果需要的程序逻辑。移除无用分支、重复实现、调试路径和已停用的兼容代码。

### GPU 程序编译

- **官方节点**使用 GUGU 随应用提供的对应平台程序。
- **其它节点的 GPU 程序**由 App 在导入时用内置编译器把 `shaders/` 中的 WGSL 编译为本平台程序。编译前核对每个文件与 `source` 的字节数和 SHA-256，再解析并校验：入口函数名与清单的 `entry` 一致，源码中的 `@workgroup_size` 满足各引用步骤的 [`dispatch` 规则](node-interface.md#gpu-程序)与接口上限，绑定组与槽位符合[绑定](node-interface.md#绑定)规则和按清单推导的布局，只用[本级别 WGSL 基线](node-interface.md#gpu-程序)允许的特性，符合[上限](node-interface.md#上限)。核对、校验或编译任一失败即拒绝导入，报出具体程序与原因。编译遵循与制包相同的[平台构建](node-interface.md#平台构建)规则。
- 外部包中的平台构建，App 一律不加载其编译文件，以 `shaders/` 编译的结果为准。
- 编译结果只在本机使用，不能写回包或改变包身份。切换和执行节点时复用已编译的程序。
- 加载失败时直接报错，不降级执行。
- iOS 使用包内完整 WGSL 在本机编译。其它平台的源码编译支持以目标 App 为准。

### 颜色与精度

- 节点之间交换图像使用扩展线性 Rec.2020／D65、预乘 RGBA Float16（`rgba16float`）存储，着色器内以 Float32（`f32`）运算。1.0 为 SDR 参考白；HDR 内容中 203 cd/m² 对应 1.0，更亮的部分大于 1。写出 `rgba16float` 前须保证数值落在 Float16 有限范围内（±65 504 以内），避免极小 Alpha 反预乘或极端运算溢出为无穷大或 NaN；节点内部需要高精度存储的中间图或跨帧历史可显式声明 `rgba32float` 或 `r32float`。
- 节点收到的输入已按保存方向摆正，前置摄像头按保存时的镜像状态交付；节点可声明[输入平面](node-interface.md#输入平面)改为传感器方向。
- 数值含义随输入来源和显影方式而定，见[输入与输出](recipe-guide.md#输入与输出)。`system` 是显示参考，已含相机显示影调（普通单张照片请求 HDR 时按源增益图展开超白高光）。Log 和保持中性影调的自定义 RAW 可把场景亮度关系交给后续节点。需要不同处理的来源各写一条路线。
- 图像处理节点的作者须在节点说明中写明照片计划面对亮度高于 SDR 参考白的输入高光时，哪些区域保留或按 [`image.headroom`](node-interface.md#输出余量) 映射高光、哪些区域保持在 SDR 范围内（如边框、文字、印章等非摄影叠层）。如需显式声明，`definition.variants.photo.hdr` 只能写 `preserve` 或 `discard`。省略时按[源高光声明](#源高光声明)处理。
- 声明 `preserve` 的照片计划在同一拍可能执行多遍：先以 `image.headroom = 1` 生成 SDR 基图，再在相同的目标余量下分别执行含源高光与去除源高光的两份输入，以两次的局部差额作为成片增益。各遍复用同一份分析、蒙版，以及 `image.headroom = 1` 那遍产生的照片 WASM 分析结果。对照遍和 SDR 基图遍使用同一份去除源高光的输入。核对余量变化时比较这两遍，核对成片增益时比较相同目标余量下的两遍。显示参考源的真实超白可延展低于 0.80 的印相结果，详见[输出余量](node-interface.md#输出余量)。
- 光晕、柔光、星芒等把亮度扩散到周围的节点，若直接扩散超白输入，两次执行的差额会落在高光周围，形成伪高光。两次执行的输入只在非透明且未预乘峰值超过 0.8（即 `A > 0` 且 `max(R, G, B) > 0.8 * A`）的像素上不同，亮度与色度都可能不同。声明 `preserve` 时，可在 `image.headroom > 1` 的执行中，把扩散源里满足 `A > 0 && max(R, G, B) > 0.8 * A` 的像素换成中性 0.8（预乘 `(0.8A, 0.8A, 0.8A, A)`），余量为 1 时不换。两次执行的扩散输入因此逐位相同，成片的扩散光（含颜色）沿用 SDR 遍，超白高光本身仍由原图直通。只等比压低亮度、保留色度时，两次执行的扩散光仍随高光色度不同。
- SDR 交付中，App 把 Alpha 合成到黑色，并按交付格式处理超出范围的值。进入交付色域后，范围内的颜色原样交付。超出范围的颜色保持该色域下的亮度与色相、降低饱和度收回。亮度不为正的为黑，亮度达到或超过 1 的为白。App 不加影调软肩，需要高光滚降或色域压缩风格的配方由节点完成。节点不得依赖某种交付编码。
- 节点内部可以换用其它颜色域，但必须正确转换回来。蒙版、统计值、曝光／密度等数据按自身含义处理，不当作普通 RGB。
- 降低精度、尺寸或采样密度必须明确声明并单独验证，不得根据负载自动切换。

### 空间尺度

颗粒、笔触、点格、光晕等决定风格大小的量，按输入画面的短边比例定义，或写明参考短边（例如 `ref px` 表示短边 960 时的像素）。同一画面和参数下，取景、照片、视频在同样的显示尺寸下应呈现相同的风格尺度，不得固定为输出像素。

### 有状态与动态效果

- 动态用途按真实的源帧时间推进，不按界面刷新次数推进。
- 有状态的效果（水面、粒子等）必须说明照片怎样使用快门时刻的状态、视频和取景怎样连续推进及恢复；无状态效果注明没有跨帧历史。
- **没有现场交互时也要成立。** 工作区按已有记录重放交互。触摸、摇晃、重力或加速度没有对应记录时，按[不可用时的处理](node-interface.md#不可用时的处理)执行。通常，导入照片从零状态执行一次首次推进，导入视频从首帧零状态起推进。节点应给出有代表性的画面，例如雨雪可在首次推进时按稳态分布播种。
- 轻点、划动和摇晃等交互来自现场输入，编辑导出按工作项记录的事件和源时间重放。纯交互效果用 `missing: "omit"`，无事件时呈现初始画面。辅助数据缺失时提供默认表现或安全直通，见[不可用时的处理](node-interface.md#不可用时的处理)。
- 视频与 Live Photo 按工作项已应用的交互录音和原声选择确定声源，未应用录音时使用素材所选音轨。现场取景使用获准的声源。没有可用声源时按 `missing` 处理。采得的有效静音仍是就绪输入。声音驱动的效果应说明基础画面，以及声源中断后已有动作如何变化。见[声音](node-interface.md#声音)。
- 本次拍摄的 EXIF、日期、位置、人脸分析和触摸轨迹只用于本次执行，不写回节点包或配方。

### CPU 与 GPU 分工

像素与大块数据一律交给 GPU；WASM 只承担 GPU 做不了或做不好的部分。WASM 在部分平台上解释执行，逐帧运行的部分还处在每帧的关键路径上，因此不为“容易写”把计算放进 WASM。

| 工作 | 放在哪里 |
| --- | --- |
| 逐像素处理、大块中间数据 | GPU 步骤 |
| 决定调度的数值：输出尺寸、内容矩形、读取半径、重复次数 | `prepare`（只随参数与尺寸变化）或 `advance`（逐帧变化） |
| 触摸事件，以及前后依赖的跨帧状态，例如粒子生成与运动、物理模拟 | `advance`，只推进状态，结果交给 GPU 步骤使用 |
| 只在参数变化时运行的复杂准备，以及忠实移植的上游 CPU 算法 | `prepare` |
| 照片的整图统计，例如测光 | 照片计划中的 WASM 步骤 |
| 像素量小、但前后依赖、分支多的整图分析，例如轮廓追踪、路径规划 | 取景与视频：GPU 写入小 `history`，下一帧由 `advance` 读取；照片：照片计划中的 WASM 步骤 |
| 生成转换出口的时间表 | 独立 WASM [时间表程序](node-interface.md#时间表程序)，不参与逐帧推进 |
| 适合大规模并行的计算 | GPU 步骤 |

- 每个 WASM 程序都应属于上表中的一类；能在 GPU 上逐像素完成的计算不放进 WASM；`advance` 不做逐像素处理，读取小 `history` 只为 GPU 做不好的整图分析。
- 小规模、分支多或前后依赖的逻辑放在 GPU 上反而更慢、更难写时，留在 WASM 是合理的；需要各平台逐位一致的状态推进同样适合 WASM。
- 逐帧运行的 `advance` 保持轻量，只做本帧必须的推进；只随参数变化的结果在 `prepare` 中准备一次并复用。
- 把阶段换到另一端，应在整条处理链上测得稳定的净收益，且不改变算法、精度、颜色、采样、随机序列或状态语义。

## 制作流程

从 [Creator Skill 的工具与示例](../SKILL.zh-CN.md#工具与示例)进入节点工作流，按流程完成设计、实现、试拍和复核。GUGU Hub 的 `nodes/spektranode` 提供可构建的取景与成片分计划范例。

**分发。** 作者导出 `.g4n` 自行分发。每个 GPU 程序须带 WGSL，由 App 导入时编译。节点 ID 不得以[官方节点](g4.md#官方节点)保留的 `ai.oude.node.` 开头。官方节点随 App 内置，不另行分发。分发与导入规则见[制作、分发与检查](g4.md#制作分发与检查)，检查工具用法见[工具](../SKILL.zh-CN.md#工具与示例)。私人影像、设备日志和密钥不得放进包或公开的源码仓库。

## 示例附录

下例展示成品清单。制作新节点时，请替换为自己的节点 ID（不得以 `ai.oude.node.` 开头）。草稿可省略 `files` 和 WGSL 程序的 `source`。在创作 Skill 根目录运行 `python3 scripts/pack_g4.py --prepare package/ out.g4n`，其中 `package/` 是节点目录，工具会读取实际文件，将字节数和 SHA-256 写入包内清单。

### 影调节点

影调节点的 `manifest.json`，含一个 `choice` 参数：

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.tone",
  "version": "1.0.0",
  "category": "adjust",
  "author": {
    "name": "Example Author"
  },
  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json",
    "zh-Hans": "localizations/zh-hans.json"
  },
  "parameters": [
    {
      "id": "ev",
      "type": "number",
      "default": 0,
      "min": -4,
      "max": 4,
      "unit": "EV",
      "control": {
        "type": "slider",
        "title": "ev.title",
        "description": "ev.description"
      }
    },
    {
      "id": "curve",
      "type": "choice",
      "default": "soft",
      "options": [
        {
          "value": "soft",
          "code": 0,
          "title": "curve.soft"
        },
        {
          "value": "hard",
          "code": 1,
          "title": "curve.hard"
        }
      ],
      "control": {
        "type": "picker",
        "title": "curve.title"
      }
    }
  ],
  "programs": {
    "tone": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<制包生成>"
      },
      "entry": "tone_apply",
      "parameters": [
        "ev",
        "curve"
      ]
    }
  },
  "execution": {
    "main": {
      "steps": [
        {
          "program": "tone",
          "inputs": [
            "input"
          ],
          "output": "output",
          "reads": "pixel"
        }
      ]
    }
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "localizations/zh-hans.json": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "shaders/tone.wgsl": {
      "bytes": 0,
      "sha256": "<制包生成>"
    }
  },
  "kind": "processing",
  "definition": {
    "variants": {
      "preview": {
        "plan": "main",
        "runtimeInputs": []
      },
      "photo": {
        "plan": "main",
        "hdr": "preserve",
        "runtimeInputs": []
      },
      "video": {
        "plan": "main",
        "runtimeInputs": []
      }
    }
  }
}
```

`localizations/en.json`（其它语言使用相同 key）：

```json
{
  "node.title": "Tone",
  "node.description": "Adjust exposure and tonal balance.",
  "ev.title": "Exposure",
  "ev.description": "Adjust overall exposure.",
  "curve.title": "Curve",
  "curve.soft": "Soft",
  "curve.hard": "Hard"
}
```

### 有状态节点

下面截取水面节点的程序、运行输入和计划。触摸驱动水面推进，状态与高度场跨帧保留。照片计划只读高度场。

```json
{
  "programs": {
    "ripple_sim": {
      "type": "wasm",
      "file": "programs/ripple_sim.wasm",
      "outputs": [
        "substeps"
      ],
      "parameters": [
        "viscosity"
      ]
    },
    "ripple_step": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<制包生成>"
      },
      "entry": "ripple_step",
      "parameters": [
        "viscosity"
      ]
    },
    "ripple_render": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<制包生成>"
      },
      "entry": "ripple_render",
      "parameters": [
        "refraction"
      ]
    }
  },
  "execution": {
    "live": {
      "advance": {
        "program": "ripple_sim",
        "stateBytes": 4096,
        "inputs": []
      },
      "history": {
        "height": {
          "size": [
            512,
            512
          ],
          "format": "r32float"
        }
      },
      "steps": [
        {
          "program": "ripple_step",
          "inputs": [
            "history.height"
          ],
          "output": "history.height",
          "reads": "whole",
          "repeat": "substeps"
        },
        {
          "program": "ripple_render",
          "inputs": [
            "input",
            "history.height"
          ],
          "output": "output",
          "reads": "whole"
        }
      ]
    },
    "still": {
      "advance": {
        "program": "ripple_sim",
        "stateBytes": 4096,
        "inputs": []
      },
      "history": {
        "height": {
          "size": [
            512,
            512
          ],
          "format": "r32float"
        }
      },
      "steps": [
        {
          "program": "ripple_render",
          "inputs": [
            "input",
            "history.height"
          ],
          "output": "output",
          "reads": "whole"
        }
      ]
    }
  },
  "kind": "processing",
  "definition": {
    "variants": {
      "preview": {
        "plan": "live",
        "runtimeInputs": [
          "touch"
        ]
      },
      "photo": {
        "plan": "still",
        "runtimeInputs": []
      },
      "video": {
        "plan": "live",
        "runtimeInputs": [
          "touch"
        ]
      }
    }
  },
  "runtimeInputs": [
    {
      "alias": "touch",
      "semantic": "touch",
      "missing": "omit"
    }
  ]
}
```

`substeps` 是 `ripple_sim` 输出的本帧子步数。首个 `ripple_step` 子步从帧前高度场开始，后续子步读取前一子步的结果。`ripple_render` 按高度场偏移采样源图，示例声明 `reads: "whole"`。`still` 声明同一个 `advance`，不启用 `touch`，也不写高度场。有快门检查点时直接读取其中的推进结果；确实没有继承来源时，以零状态、零高度场和 `deltaTime = 0` 执行首次推进。应继承的检查点缺失、损坏或不兼容时报错，见[照片与 Live Photo](node-interface.md#照片与-live-photo)。

### 拍摄辅助节点

下例演示静态取景参考叠层与现场逗拍提示音的完整 `assist` 清单（省略 `programs`、`execution`、`runtimeInputs` 和 `shaders/`）：

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.pose-guide",
  "version": "1.0.0",
  "category": "portrait",
  "author": {
    "name": "Example Author"
  },
  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json"
  },
  "parameters": [
    {
      "id": "cue",
      "type": "material",
      "kind": "audio",
      "accept": [
        ".m4a",
        ".wav"
      ],
      "default": "materials/cue.m4a",
      "control": {
        "type": "file",
        "title": "cue.title"
      }
    }
  ],
  "kind": "assist",
  "definition": {
    "overlay": {
      "opacity": 65,
      "items": [
        {
          "title": "pose.front",
          "image": "materials/front.png"
        },
        {
          "title": "pose.side",
          "image": "materials/side.png"
        }
      ]
    },
    "audio": [
      {
        "id": "cue_sound",
        "kind": "event",
        "material": "cue",
        "on": [
          "control"
        ]
      }
    ]
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "materials/front.png": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "materials/side.png": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "materials/cue.m4a": {
      "bytes": 0,
      "sha256": "<制包生成>"
    }
  }
}
```

### 转换节点（含时间映射）

下例演示带 `timeline` 重排出口与并列 `from: "input"` 直通出口的完整 `conversion` 清单。专用时间表 WASM 程序 `retime_map` 不声明 `outputs` 或 `buffers`，图像透传计划 `copy_plan` 无状态、无历史：

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.retime",
  "version": "1.0.0",
  "category": "creative",
  "author": {
    "name": "Example Author"
  },
  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json"
  },
  "parameters": [
    {
      "id": "mode",
      "type": "choice",
      "default": "half",
      "options": [
        {
          "value": "half",
          "code": 0,
          "title": "mode.half"
        },
        {
          "value": "reverse",
          "code": 1,
          "title": "mode.reverse"
        }
      ],
      "control": {
        "type": "picker",
        "title": "mode.title"
      }
    }
  ],
  "programs": {
    "retime_map": {
      "type": "wasm",
      "file": "programs/retime_map.wasm",
      "parameters": [
        "mode"
      ]
    },
    "copy": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<制包生成>"
      },
      "entry": "copy_frame",
      "parameters": []
    }
  },
  "execution": {
    "copy_plan": {
      "steps": [
        {
          "program": "copy",
          "inputs": [
            "input"
          ],
          "output": "output",
          "reads": "pixel"
        }
      ]
    }
  },
  "kind": "conversion",
  "definition": {
    "inputs": {
      "video": {
        "outputs": {
          "retimed": {
            "title": "out.retimed",
            "media": "video",
            "plan": "copy_plan",
            "timeline": "retime_map"
          },
          "original": {
            "title": "out.original",
            "media": "video",
            "from": "input"
          }
        }
      }
    }
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "programs/retime_map.wasm": {
      "bytes": 0,
      "sha256": "<制包生成>"
    },
    "shaders/copy.wgsl": {
      "bytes": 0,
      "sha256": "<制包生成>"
    }
  }
}
```
