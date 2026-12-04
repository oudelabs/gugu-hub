<!-- 生成参考；源文件 docs/nodes.md；参考集版本 2026-12-04；请修改源文档后同步。命令从 Skill 根目录运行。 -->

# 节点规范

[English](node-guide.en.md) · 简体中文

版本：2026-12-04。本文规定节点的定义、执行模型、制作与验收要求，以及 `.g4n` 包格式。程序与 App 之间的调用、数据和事件见[节点运行接口规范](node-interface.md)，通用包格式、身份与版本见 [G4 通用包格式](g4.md)。

- 清单与控件见 [`manifest.json`](#manifestjson)、[参数与控件](#参数与控件)。
- 计划、各用途与性能相关约束见[执行阶段](#执行阶段)、[四种用途](#四种用途)、[分块](#分块)和 [CPU 与 GPU 分工](#cpu-与-gpu-分工)。
- 封装与样例见[节点包格式](#节点包格式)、[封面](#封面)、[示例附录](#示例附录)。

## 什么是节点

节点是 GUGU 最小的成像单元：接收一张图像（或一帧视频）和一组参数，输出处理后的图像。一个节点只做一件事，例如调整影调、加颗粒、做光晕或生成水面。

```text
输入图像 → [影调] → [颗粒] → [光晕] → 输出图像
              ↑         ↑        ↑
            参数      参数     参数、运行输入
```

- **配方**把多个节点按顺序连成处理链；同一个节点可以用在不同配方里。
- 每个节点只有**一个图像输入**。需要的其它图像以材料（`material` 参数）或运行输入（如人脸、蒙版、`recipe.input`）提供，不另设图像输入口。
- **节点包**自带程序、材料和描述，目录与清单格式见[节点包格式](#节点包格式)。App 只提供通用的调度、颜色管理和运行输入，不为某个效果写专门代码。
- 每个节点都必须能用于**照片、Live Photo、取景和视频**四种用途，见[四种用途](#四种用途)。

任何人都可以按本规范制作节点，以 `.g4n` 文件分享，在 App 中导入和使用，见[制作、分发与检查](g4.md#制作分发与检查)。

## 定义一个节点

### `manifest.json`

`manifest.json` 在所有平台上逐字节相同，它的 SHA-256 是节点的**包身份**。

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定为 `ai.oude.node` |
| `abi` | 是 | 格式与接口级别，当前为 `1`，见[版本与未知内容](g4.md#版本与未知内容)与[节点运行接口规范](node-interface.md#版本) |
| `id` | 是 | 节点 ID，由作者命名（`ai.oude.node.` 开头的保留给官方节点），更新版本时不变，见 [ID 格式](g4.md#id-格式) |
| `version` | 是 | 节点发布版本，见[节点版本号](g4.md#节点版本号) |
| `derivedFrom` | 否 | 派生链，见[派生](g4.md#派生) |
| `category` | 是 | 主分类键，见[节点分类](#身份与分类) |
| `author` | 是 | 作者，见[作者](g4.md#作者) |
| `defaultLanguage`、`title`、`description`、`localizations` | 是 | 默认语言、文案 key 与各语言文件，见[文案与多语言](#文案与多语言) |
| `parameters` | 是 | 参数与控件，可为空数组 |
| `programs`、`execution`、`variants` | 是 | 程序、执行计划与各用途的计划选择。GPU 程序的 `source` 用于按源码重建核对，见[程序与执行步骤](#程序与执行步骤) |
| `capabilities` | 否 | 需要的运行输入，见[节点运行接口规范](node-interface.md#节点的声明) |
| `inputPlane` | 否 | 各用途共用的[输入平面](node-interface.md#输入平面)。默认 `upright`，按保存方向摆正。需要在媒体存储方向上处理画面时选 `sensor`，各用途计划的几何只能是 `preserve` 或 `warp` |
| `passthroughWhenZero` | 否 | 列出的参数全为零时节点输出等于输入，只用于无状态节点，见[直通承诺](node-interface.md#直通承诺) |
| `colorDomain` | 否 | 节点对输入与输出颜色参考域的要求：固定写法 `{"input": "scene" \| "display" \| "any", "output": "scene" \| "display" \| "preserve"}`，或按选择参数分派 `{"byParameter": "<参数ID>", "cases": {"<选项值>": {"input": …, "output": …}}}`（`byParameter` 须引用带无条件控件、无 `visibleWhen` 的 `choice` 参数，`cases` 须恰好覆盖该参数的全部选项值）。宿主据此自动插入标准参考域桥接（见[recipes.md](recipe-guide.md#输入与输出)）：凡算法按 `[0, 1]` 显示参考标定的节点应显式声明 `{"input": "display", "output": "display"}`；第三方自定义显示变换节点只需声明 `{"input": "scene", "output": "display"}` 即可自动接管宿主正向桥接。省略时，带 `control.encodings` 的 `lut3d` 节点按所选输入／输出编码自动推导（Log 编码为 `scene`，Display P3／sRGB／Rec.709 编码为 `display`，`linear-rec2020` 为 `any`／`preserve`），其余节点默认为 `{"input": "any", "output": "preserve"}` |
| `offlineTrigger` | 否 | 纯交互触发型有状态节点的离线确定性触发声明：`{"kind": "tap" \| "swipe" \| "shake", "stillSeconds": [min, max], "videoIntervalSeconds": [min, max]}`（`0 < stillSeconds[0] <= stillSeconds[1] <= 10`，`0.5 <= videoIntervalSeconds[0] <= videoIntervalSeconds[1] <= 30`）。`tap`／`swipe` 须在 `video` 用途启用非 `reject` 的 `touch`，`shake` 须启用非 `reject` 的 `device.shake`。宿主仅在无实时交互的导入媒体与编辑器校样中据此按种子合成确定性事件，不影响相机实拍，见[有状态与动态效果](#有状态与动态效果) |
| `cover` | 是 | 固定为 `media/cover.jpg` |
| `license` | 是 | 许可文件路径 |
| `files` | 是 | 记录通用文件的 `bytes` 与 `sha256`。按 [G4 清单规则](g4.md#清单)排除根目录的 `manifest.json` 和各平台的 `builds/<target>/` 目录 |

下文定义各字段的含义与取值，完整示例见[示例附录](#示例附录)。

### 身份与分类

每个节点按自身最主要的作用选一个分类，不随所在配方改变。包内写英文键。App 按所选语言显示与[配方默认分组](recipe-guide.md#配方分类)共用的分类名称。

| 键 | 分类 | 范围 | 示例 |
| --- | --- | --- | --- |
| `adjust` | 色彩 | 亮度、影调、色彩 | 自动曝光、影调、曲线、HSL、LUT |
| `film` | 胶片 | 胶片响应、颗粒与损伤 | 胶片、胶片颗粒、胶片意外 |
| `optics` | 光学 | 镜头、滤镜或景深造成的变化 | 柔光、光晕、星芒、暗角 |
| `portrait` | 妆容 | 肤质、五官、妆容及人像构图 | 妆容、证件照 |
| `creative` | 创意 | 艺术化重构、叠合、场景与互动效果、旧设备画面 | 字符画、双重曝光、玻璃雨滴、水波、录像带、老屏幕 |
| `info` | 工具 | 裁剪、成片信息、装饰、版式及对比工具 | 裁剪、日期、边框、对比 |
| `other` | 其它 | 不适合前六类 | — |

### 文案与多语言

节点名称与说明、参数控件标题与说明、分组标题、选项名称均使用文案 key。语言文件与回退规则统一见 [G4 通用包格式](g4.md#文案与多语言)。

官方节点同时撰写英语和简体中文。名称优先使用可识别的功能或效果名，说明写实际可见的行为；控件和选项使用与节点描述一致的术语。名称、控件标题和选项键各自保持稳定，翻译不改变参数 ID、选项值或代码。英文的节点名称、控件标题、分组标题和选项名称用标题式大小写（Title Case），说明用句子；拼写用美式（Color、Gray）。控件标题尽量控制在 20 个字符以内，过长时 App 折成两行显示。

### 参数与控件

- `parameters` 是带稳定 `id` 的有序数组。数组顺序是面板显示顺序，与程序读取的顺序无关。
- 节点内的名称——参数 `id`、程序名、计划名、输出名、`temp` 与 `history` 的名字、运行输入别名——以小写字母开头，只含小写字母、数字和 `_`，不超过 64 个字符，在节点内互不重复。例外：`temp` 与 `history` 的名字只需在同一计划内互不重复，不同计划可以沿用同一名字，但不得与其它名称相同。
- 每个参数写明 `type`、`default`，按类型写下表的字段。默认值必须满足该参数自身的约束。
- `control` 写在参数内部，定义怎样显示和编辑：`type`（必有）为 `slider`（number、integer）、`toggle`（boolean）、`picker`（choice）、`color`、`point`（在画面上拖动）、`layout`（point 或 number，见[布局控件](#布局控件)）、`crop`（point，画面上的裁剪框，见[裁剪控件](#裁剪控件)）、`curve`（curve，见[曲线](#曲线)）、`textField`（text）或 `file`（material）；`title`（必有）与 `description`（可选）为文案 key；`group`（可选）为分组标题的文案 key，见[参数分组](#参数分组)。只有带 `control` 的参数可以在面板独立显示。
- 可选的 `control.visibleWhen` 形如 `{"parameter":"band","values":["red"]}`。`parameter` 须引用同一节点内另一个带无条件控件的 `choice` 参数，`values` 是非空且无重复的选项 `value` 数组。当前选择属于这个数组时显示控件。所有调值继续由配方保存和按声明交给程序，切换控件的显示状态不改动参数取值。
- `color` 控件可写 `control.presets`，为当前颜色参数提供快捷色，见[颜色预设](#颜色预设)。
- `kind: "lut3d"` 材料的 `file` 控件可选写 `control.encodings`，声明这张表两端编码由哪两个 `choice` 参数表示，导入时宿主据此填写建议值，见[LUT 编码声明](#lut-编码声明)。
- 控件和画面上的手势都直接写回参数值，不另存界面或手势状态。`control` 只决定显示与编辑方式，不改变参数取值的含义。`point`、`layout` 和 `crop` 可在画面上编辑。App 不认识的控件类型按该参数类型的默认控件显示。
- `step` 定义滑杆的调节步长。手势和配方可写入类型及范围允许的值，保存保留所写的值，执行时按 [ABI 参数规则](node-interface.md#参数)转换。

| `type` | 值 | 字段 |
| --- | --- | --- |
| `number` | 浮点数 | `min`、`max` 必填，转为 f32 后为有限值；`step`（正数）、`unit` 可选 |
| `integer` | 整数 | `min`、`max` 必填，在 −16 777 216…16 777 216 之内；`step`（正整数）、`unit` 可选 |
| `text` | 字符串 | `maxLength` 必填，1…256 个 Unicode 字符（码点）；只能用于 `text.raster` 模板，见[文字](node-interface.md#文字) |
| `boolean` | `true`／`false` | — |
| `choice` | 所选项的 `value` | `options` 必填 |
| `color` | `[r, g, b, a]`，扩展线性 Rec.2020，未预乘 | — |
| `point` | `[x, y]`，相对节点输入图像归一化，左上为原点 | — |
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

- `text` 的值是字符串，默认值与配方中的取值都按原文保存，不翻译，长度不超过 `maxLength`，不含换行与控制字符。它不进入 `params`，程序的 `parameters` 不得列出 `text` 参数，`whenNonzero` 也不能引用它。
- `choice` 的 `options` 是对象数组，每项为 `{"value": "<值>", "code": <整数>, "title": "<文案 key>"}`，可另写 `swatch`，见[选项色样](#选项色样)。`value` 由小写字母、数字和 `-` 组成；`code` 为 0…65 535 的整数；两者在该参数内唯一，发布后不再改变或复用。`default` 必须是其中一个 `value`。程序收到所选项的 `code`，因此调整选项顺序是兼容变化，删除选项是不兼容变化。
- 带 `control` 的 `kind: "image"` 材料是用户照片，默认值写 `"unselected"`。App 用系统相册单选，所选照片随配方保存。未选照片时，宿主默认直接交还节点输入，所有用途均不推进该节点状态。只有用户照片参数可声明布尔字段 `runWhenUnselected`。设为 `true` 时，未选也照常执行，节点可把当前输入作为照片的替代画面，见[材料](node-interface.md#材料)。这类照片的 `file` 控件可声明 `unselectedPhoto: {"summary":"<文案 key>","clearTitle":"<文案 key>"}`，分别用于未选图时的行尾和清除选图的菜单项。两项均须写入默认语言，省略整个对象时 App 使用「选择照片」和「清除照片」。节点封面所用的演示照片只用于制作封面。
- 其它 `material` 的默认值为节点包内的路径字符串（通常在 `materials/` 下）；`kind: "lut3d"` 的 PNG 必须写 `{"path":"materials/film.png","layout":"squareTiles"}`，四种取值及校验见[PNG LUT 排布](node-interface.md#png-lut-排布)。使用 PNG LUT 时 `accept` 必须包含 `.png`；`.cube` 与其它材料不写 `layout`。配方可以改用配方包或节点包内的其它文件，写法见[节点实例](recipe-guide.md#节点实例)。所选文件的扩展名必须在 `accept` 中。
- 多份 GPU 材料共用一个槽时，可用**索引材料**。例如 `{"id":"look","type":"material","kind":"lut3d","accept":[".cube"],"default":{"index":"selected","items":["materials/a.cube","materials/b.cube"]}}`。非空数组 `items` 的每项都按该种类的单份默认引用填写，可重复引用节点 `materials/` 下的同一文件。参数不带 `control` 或 `runWhenUnselected`，不用于 `font`。取值和绑定时序见[材料](node-interface.md#材料)。
- 各类型交给程序的数值见[参数](node-interface.md#参数)。

#### 参数分组

参数较多的节点可以把控件分组，例如妆容按「修容、底妆、眼眉、唇妆、腮红」：

```json
{"id": "lip_amount", "type": "number", "default": 0, "min": 0, "max": 1, "step": 0.01,
 "control": {"type": "slider", "title": "lip_amount.title", "group": "group.lips"}}
```

- `group` 写在 `control` 中，值是分组标题的文案 key；`group` 相同的控件属于同一组。
- 面板在组内第一个可见控件的位置显示一行分组标题，点按展开或收起。组内控件按 `parameters` 顺序显示，`visibleWhen` 照常生效；组内没有可见控件时不显示分组行。首次进入时各组收起，同时最多展开一组。
- 分组只影响显示，不改变参数取值，也不改变交给程序的数值。不写 `group` 的控件照常单独显示，可以与分组混排。

#### 颜色预设

`presets` 只用于 `color` 参数的 `color` 控件。它是一个非空的有序数组，填不重复的 sRGB 小写十六进制颜色，格式为 `#rrggbb`。下面是日期印记的颜色控件：

```json
{"type": "color", "title": "color.title", "presets": ["#ff943f", "#ffc170", "#d85343"]}
```

- 支持颜色控件的宿主按声明顺序显示色样。省略 `presets` 时直接提供自由选色。GUGU 的 iOS 编辑器支持颜色预设，Android 目前仅校验包字段。
- 每个颜色参数按自己的用途选色。优先参考相关的实际作品、实物色样或真实拍摄样张。日期印记可以分别照顾暗底和亮底，纸色与墨色各自考虑材质和印刷反差。数量由用途决定。需要快速回到默认颜色时，可以把默认 RGB 对应的 sRGB 色样放在首位。
- 用真实照片渲染候选色。优先保持其余参数的默认值，核对一个色样单独选中时的效果。颜色有意成对搭配时，加看代表性的组合。同组色样在选色栏和成片里都应有可见的区别。合并差异很小的候选色，去掉容易吞掉关键细节或缺少明确用途的选项。
- 点按色样把 sRGB 转换为扩展线性 Rec.2020，写入该参数的 RGB，保留当前 Alpha。默认颜色仍取 `default`。配方保存实际 RGBA，程序读取同样的 RGBA 参数。修改预设会改变节点包身份，因为预设属于 `manifest.json`。

#### 选项色样

`choice` 选项表示颜色时（色号、色系），可在每个选项写 `swatch`，App 在当前选项和展开的选项旁显示色样：

```json
{"value": "rose", "code": 0, "title": "lip_color.rose", "swatch": "#c72952"}
```

- `swatch` 为 `#` 加 6 位小写十六进制，按 sRGB 显示。同一参数的选项要么都写，要么都不写。
- 色样只是界面上的参考色，不交给程序，也不承诺与画面上的成像结果一致。

#### 曲线

- `curve` 的值是 2…16 个控制点 `[x, y]`，x、y 都在 0…1 之内；按 x 递增排列，相邻两点的 x 至少相差 0.01；第一个点的 x 为 0，最后一个点的 x 为 1，端点的 y 可取 0…1 的任意值。取值必须已经按此排好，导入时不排序、不去重，不符合即拒绝。恒等曲线写 `[[0, 0], [1, 1]]`。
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
- **编辑。** 裁剪入口集中编辑裁剪框及其引用的参数。用画幅选择器和角度滑杆调整 `aspect`、`angle`，用按钮转向与镜像；拖动框改中心，拖四角或双指缩放改大小，画面上也可转动以调整 `angle`。固定画幅时保持比例，裁剪框不超出视图中的输入图像。转向时控件按需把 `<宽>-<高>` 换成同一参数中的 `<高>-<宽>`。裁剪入口可见时，引用参数的独立标量行收进裁剪设置，独立的 `layout` 入口按声明保留。画幅选择器和角度滑杆沿用各自 `control` 的文案和 `visibleWhen`。
- 被引用的参数在节点内互不相同，也不能是带 `crop` 控件的参数本身。取值使裁剪框超出输入图像时（例如另行调了 `angle`），节点先把框等比缩小到放在图像中心时能放得下，再把框中心移到最近的可行位置。控件显示这一连续几何，像素对齐和整数输出尺寸由执行计划决定，见[数值输出转为整数](node-interface.md#数值输出转为整数)。
- 配方中的参数值不符合上述约束（越界、不是整数、不在 `options` 中、扩展名不在 `accept` 中）时，导入被拒绝。

#### 布局控件

`layout` 在同一个画面编辑页中调整相关参数。任何节点都可通过 `control.type: "layout"` 和 `control.layout` 选用，参数 ID 由节点自己定义。

| `layout.kind` | 主参数 | 其它字段 |
| --- | --- | --- |
| `overlay` | `point`，图层的移动和旋转支点 | `scale`、`angle` 至少一项。`scale` 为正 `number`，以输入短边为基准，`unit: "%"` 表示百分数，省略 `unit` 时为比例。`angle` 为顺时针角度，`unit: "°"`。可用正数 `aspect` 指定示意框宽高比，或用 `image` 引用一个 `kind: "image"` 的静态材料参数。使用 `image` 时 `scale` 表示图片长边，否则表示示意框高度。 |
| `region` | `point`，区域中心 | `range` 必填，`transition` 可选，均为输入短边的非负百分数，分别表示条带半宽或圆的半径，以及从边界向外的过渡宽度。可选 `angle` 表示条带的顺时针角度，`unit: "°"`。可选 `circleWhen` 使用与 `visibleWhen` 相同的选择条件格式，命中时画圆形并收起角度操作。 |
| `frame` | `number`，以输入宽和高为基准的居中框缩放百分数，`0 < min ≤ max ≤ 100` | 无。 |

`scale`、`angle`、`range`、`transition` 引用互不相同的同节点 `number` 参数。它们可省略控件，或声明无 `visibleWhen` 的滑杆。布局行可见时，由布局页统一提供这些参数的编辑入口。`image` 和 `circleWhen` 引用的材料、选择控件可以照常独立显示。画面坐标按节点输入计算，操作框用于引导，效果以节点实际渲染为准。

#### LUT 编码声明

3D LUT 的数值依赖两端编码：查表前把画面换到哪种编码，查表结果按哪种编码解码。节点用两个 `choice` 参数让用户选择两端编码时，可在 LUT 材料的 `file` 控件中写 `control.encodings` 指明这两个参数：

```json
{"id": "lookup_table", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
 "default": "materials/neutral.cube",
 "control": {"type": "file", "title": "lookup_table.title",
             "encodings": {"input": "input_encoding", "output": "output_encoding"}}}
```

- 只能写在 `kind: "lut3d"` 材料参数的 `file` 控件中。`input` 与 `output` 都必填，各引用同一节点内一个 `choice` 参数，两者不同，也不是材料参数本身。被引用的参数须带无条件显示的控件（不写 `visibleWhen`），以便用户核对和修改。
- 被引用参数的每个选项 `value` 都必须是下表的编码标识，选项可以只取其中一部分，`code` 与文案仍由节点自定。宿主只按 `value` 对应编码，不读取文案或 `code`。
- **宿主行为。** 用户把新文件导入为该材料时，宿主可以识别这张表两端的编码；识别方法由宿主决定。某端识别出的编码在对应参数的选项中时，把该参数设为这个选项，用户可再修改；识别不出或不在选项中的一端保持原值。从节点包或已有配方材料中改选文件不触发识别。识别结果只体现为两个参数的取值，不另存，也不写入包。不支持识别的宿主忽略这项声明。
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

配方决定节点之间的顺序；`programs`、`execution`、`variants` 决定一个节点内部怎样执行：

| 字段 | 作用 |
| --- | --- |
| `programs` | 节点的程序，键为程序名，字段见下表 |
| `execution` | 一份或多份执行计划，键为计划名，字段见下表 |
| `variants` | 取景 `preview`、照片 `photo`、视频 `video` 各用哪份计划（`plan`），以及该用途启用的运行输入别名（`capabilities`，必有，不用运行输入时为空数组）；相同实现共用一份计划。计划中引用的 `data.<别名>` 必须在该用途启用的别名中。照片还可声明 `hdr` |
| `capabilities` | 节点需要的运行输入，见[节点运行接口规范](node-interface.md#节点的声明) |

#### 源高光声明

`variants.photo.hdr` 是可选字符串，描述照片计划如何处理亮度大于 SDR 参考白（线性亮度 1）的输入高光，以及是否按 [`image.headroom`](node-interface.md#输出余量) 输出超过参考白的 HDR 高光。

| 值 | 含义 |
| --- | --- |
| `preserve` | 照片计划支持 HDR：保留源高光或按 `image.headroom` 映射出 HDR 高光，同时在 `image.headroom = 1` 时保持 SDR 成片一致，且不在非高光区制造伪高光或两遍结构偏移。 |
| `discard` | 不支持 HDR：执行时整幅源高光被限制在 SDR 范围内，或整幅被重绘／替换。压入 SDR 后仍可保留亮部层次；重绘自身产生的亮部不算源高光。 |

省略等同于 `discard`。字段存在时必须填写表内的一个字符串。App 按本拍实际执行的照片计划与有效参数逐节点判断，跳过已停用或已确认直通的节点；仅无状态且不含 `advance` 的照片计划可参与 HDR（含状态或 `advance` 的照片计划即使声明 `preserve`，宿主也按 SDR 交付并记为 `declared-discard`）。只要有一个实际执行的节点为 `discard`（或省略、或照片计划有状态／含 `advance`），本拍即按 SDR 交付，即使后续节点通过 `recipe.input` 重新读取原图。整条路线全部满足条件后，还须确认本拍原件具有可用高光信息（普通照片增益图或 RAW 场景高光），且最终成片在核验中保留超过参考白的有效亮度或饱和通道高光。

程序的字段：

| 字段 | 适用 | 必有 | 说明 |
| --- | --- | --- | --- |
| `type` | 全部 | 是 | `wgsl`（GPU 程序）或 `wasm`（CPU 程序） |
| `parameters` | 全部 | 是 | 要读取的值，顺序即读取顺序；不读取时为空数组 |
| `entry` | `wgsl` | 是 | 计算着色器的入口函数名；平台构建中的函数与它同名 |
| `source` | `wgsl` | 是 | `bytes` 与 `sha256` 分别记录拼入共用模块后的 WGSL 字节数和 SHA-256。计算范围截止于加入 ABI 布局文件之前，详见[GPU 程序](node-interface.md#gpu-程序) |
| `file` | `wasm` | 是 | 包内 `.wasm` 文件路径，通常在 `programs/` 下 |
| `outputs` | `wasm` | 否 | 按顺序列出的数值输出名；省略表示没有数值输出 |
| `buffers` | 用作 `advance` 或照片计划 WASM 步骤的 `wasm` | 否 | 缓冲输出，见下文 |

程序的 `parameters` 可以列作者参数的 `id`，也可以列前序阶段的输出名。输出名同样遵循上文节点内名称互不重复的规则；只能引用在使用该程序的每个步骤之前已完成的阶段。

`buffers` 是按声明顺序交付的 `{"id": "<名字>", "maximumBytes": <字节数>}` 对象数组。缓冲 `id` 遵循节点内名称及唯一性规则。每个程序最多 6 项；每项的 `maximumBytes` 是至少为 16 的整数，须为 16 的倍数，每个程序的合计不超过 16 MiB。上限只计有效数据，不含缓冲头。GPU 步骤可用 `advance.<id>` 只读访问本计划 `advance` 程序声明的缓冲：有状态照片有继承来源时读取检查点中的缓冲；确实没有继承来源时读取首次推进生成的缓冲。其余用途读取本帧推进的缓冲。照片计划中 WASM 步骤的程序声明的缓冲，其后的 GPU 步骤用 `analyze.<id>` 只读访问。见[推进缓冲](node-interface.md#推进缓冲)。

执行计划：

| 字段 | 必有 | 说明 |
| --- | --- | --- |
| `geometry` | 否 | 节点对画面几何的改变：`preserve`（默认）、`affine` 或 `warp`，见[几何](#几何) |
| `outputSize` | `affine` 时必有 | 节点输出 `[宽, 高]`；只有 `affine` 计划写，其它计划的输出等于输入尺寸 |
| `content` | `affine` 时必有 | 输入在输出中的矩形 `[x, y, 宽, 高]` |
| `rotation`、`mirror` | 否 | 仅 `affine`：输入放进 `content` 时绕其中心顺时针旋转的角度（°，默认 0），以及是否先左右镜像（0 或 1，默认 0），见[数值输出转为整数](node-interface.md#数值输出转为整数) |
| `prepare` | 否 | `{"program": "<WASM 程序>"}` |
| `advance` | 否 | `{"program": "<WASM 程序>", "stateBytes": 跨帧状态字节数, "inputs": ["data.<别名>", …]}`；`stateBytes` 为 0…16 777 216 的整数；`inputs` 可列不带贴图的数据，以及本计划声明的 `history`（合计不超过 131 072 像素，读到的是上一帧提交的内容，见[推进读取 history](node-interface.md#推进读取-history)） |
| `temp` | 否 | 中间图像：`{"<名字>": {"size" 或 "downscale", "format"}}`，均可省略 |
| `history` | 否 | 跨帧图像：`{"<名字>": {"size", "format"}}`，最多 8 项；`size` 必填，只能写整数 |
| `steps` | 是 | 按顺序执行的 1…64 个步骤，最后一步写 `output` |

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
- 有状态节点的各用途计划必须使用相同的 `advance` 程序、`stateBytes` 与 `history` 声明。状态、`history` 与可继承的 `advance` 数值和缓冲输出，其含义、结构和单位不得依赖用途或交付尺寸；尺寸相关数值由各用途自己的 `prepare` 计算。
- 照片读取快门检查点，不重新执行该检查点已有的有状态 `advance`，也不得写入 `history`；确实没有继承来源（如实例从未推进）时才从零开始，不能因交付尺寸不同就归零；开始新源流时的清零见[时间与随机种子](node-interface.md#时间与随机种子)。应继承的检查点缺失、损坏或不兼容时报错。在节点声明的输入平面上比较几何；不兼容的用途须分用不同的有状态实例，并在制作和验收报告中说明。完整规则见[运行上下文与继承](node-interface.md#运行上下文与继承)。
- 步骤写 `"repeat": <数值或 advance 输出名>` 时，在本帧重复执行该次数，子步序号见 `G4Frame.substep`。次数为 0 时本帧跳过该步，后续步骤读取本帧未写入的 `temp` 结果没有意义。写 `output` 的步骤不得写 `repeat`。
- 照片计划可在步骤中调用 WASM 程序（导出 `analyze`），读取以数值 `size` 声明、合计不超过 1 048 576 像素的 `temp`，按程序 `outputs` 输出数值、按程序 `buffers` 输出缓冲供后续步骤使用，例如自动曝光、测光等整图统计，或轮廓追踪、路径规划等整图分析。取景与视频计划不得使用，以免等待本帧的 GPU 回读；这类分析在取景与视频中改由 `advance` 读取上一帧的小 `history` 完成。
- 一份计划中，同一 WASM 程序最多用于一个阶段或步骤，以保证输出名不重复。

#### 资源命名

| 名字 | 含义 |
| --- | --- |
| `input` | 节点的输入图像 |
| `output` | 节点的输出图像，最后一步写入 |
| `temp.<名字>` | 本次执行内的中间图像，执行结束即丢弃 |
| `history.<名字>` | 所属运行上下文中的节点实例跨帧保留的图像，读写与重置规则见[状态时序](node-interface.md#状态时序) |
| `data.<别名>` | 运行输入的数据，别名在 `capabilities` 中声明 |
| `advance.<id>` | 本计划 `advance` 程序声明的输出缓冲，仅供 GPU 步骤只读使用 |
| `analyze.<id>` | 照片计划中 WASM 步骤的程序声明的输出缓冲，仅供其后的 GPU 步骤只读使用 |

`temp` 声明 `size`（`[宽, 高]`）或 `downscale`（1…64 的整数，见[数值输出转为整数](node-interface.md#数值输出转为整数)），都省略时与节点输出同尺寸。`history` 必须声明 `size`。写成数值的 `size` 各边为 1…16 384 的整数。`temp` 与 `history` 的 `format` 为 `rgba32float`（默认）、`rgba16float` 或 `r32float`。节点之间交换的 `input`、`output` 始终为 `rgba32float`。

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

App 可以把大图分成若干块执行，以控制内存。`reads` 决定一步能否分块：

- `"pixel"` 与 `{"radius": …}` 的步骤可以分块，前提是本步输出与每个按区域绑定的输入之间是恒等、`downscale` 比例或 `affine` 映射。按区域绑定的输入是 `input` 与未声明 `size` 的 `temp`；其余资源（`history`、声明了 `size` 的 `temp`、`data`、材料）一律整图绑定。
- 按区域绑定时，App 先在本步输出空间按半径外扩当前区域，再映射到该资源坐标（有旋转时取映射后的外接矩形）并向外取整，绑定它与整图的交集。交集为空时绑定 1×1、值为 0 的贴图。每个图像的区域原点与整图尺寸由 `regions` 给出，见[绑定](node-interface.md#绑定)。
- App 不填充越界部分，程序按整图坐标自行夹取或排除；读取超出 `reads` 声明范围的结果没有意义。
- `"whole"` 的步骤按整图执行。`dispatch` 为 `row`、需要整图统计，或输出与输入不是上述映射关系的步骤，必须写 `"whole"`。
- 像素 `(x, y)` 的中心为 `(x + 0.5, y + 0.5)`；归一化坐标 `uv = (整图像素坐标 + 0.5) / 整图尺寸`，左上为原点。
- 建议大半径的模糊、光晕先缩小再处理，可分离的模糊只在一个方向外扩。

#### 几何

| `geometry` | 含义 | 要求 |
| --- | --- | --- |
| `preserve` | 输出与输入逐像素对应 | 输出尺寸等于输入尺寸 |
| `affine` | 输入经缩放和平移（可另加旋转、镜像）放入输出画布，例如裁剪、加边框、拼图 | 声明 `outputSize` 与 `content`，需要时声明 `rotation`、`mirror`；映射公式见[节点运行接口规范](node-interface.md#affine-映射) |
| `warp` | 局部形变，例如瘦脸、妆容 | 输出尺寸等于输入尺寸 |

- App 按几何声明把运行输入（人脸、蒙版、触摸）映射到各节点自己的输入坐标。`warp` 之后的节点需要人脸、蒙版时，App 在形变后的图像上重新分析；触摸只按 `affine` 部分映射。
- 各用途计划的 `geometry` 必须相同；`affine` 节点各计划的输出四角对应的输入位置，以及 `rotation`、`mirror`，都必须相同，容差见[各用途构图一致](node-interface.md#各用途构图一致)。
- 几何声明同时约束运行输入缺失时的处理，见[直通限制](node-interface.md#不可用时的处理)。
- 输出尺寸与配方入口不同时，照片按实际画布交付；取景与视频按等比适配到用户设置的画幅，不裁切，留白为黑色。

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
materials/                    材料：图片、LUT、数值数据（如模型权重）、字体
localizations/                各语言文案
media/cover.jpg               必有。封面
licenses/                     许可与署名
```

- `localizations/` 与 `licenses/` 中至少有清单引用的文件；`programs/`、`materials/` 按需提供。
- `shaders/` 为每个 GPU 程序放一个文件，内容是拼入共用模块后的完整 WGSL，字节数与 SHA-256 等于该程序的 `source`，列入清单 `files`、计入包身份。包内不放 WASM 的 C／Rust 源码、构建脚本或其它工程文件。
- 节点必须带全部 GPU 程序的 `shaders/`；`builds/` 可以不带，App 不加载外部包里的平台构建。只有随 App 内置的[官方节点](g4.md#官方节点)可以不带 `shaders/`。App 怎样取得本平台程序见[GPU 程序编译](#gpu-程序编译)。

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
- App 只使用 `target` 与本平台一致、`requirements` 得到满足的构建。其它平台的构建只读取 `build.json` 中的文件列表，核对与目录内文件一一对应，不加载编译结果。`build.json` 的结构随节点的 `abi`，不另设版本。
- 平台构建只对随 App 内置的官方节点生效；外部导入的节点即使带 `builds/` 也不加载，一律从 `shaders/` 编译。

### 获取平台构建

App 只从本机取得本平台程序，不联网获取：官方节点使用 App 内置的构建，其它节点按 `shaders/` 编译，见[GPU 程序编译](#gpu-程序编译)。节点版本选取见[依赖与升级](recipe-guide.md#依赖与升级)。

### 在配方中

配方按 ID、版本与包身份引用节点：官方节点只引用、不随包，其它节点随包并带 `shaders/`，见[配方规范](recipe-guide.md#目录结构)。

## 制作与验收要求

### 四种用途

每个节点都必须支持照片、Live Photo、取景和视频四种用途：

| 用途 | 节点使用的计划 |
| --- | --- |
| 取景 | `variants.preview` |
| 照片 | `variants.photo` |
| Live Photo 静态照片 | 指定静态照片路线时用 `variants.photo`；省略时使用动态成片的关键帧 |
| Live Photo 动态片段 | `variants.video` |
| 视频录后成片 | `variants.video` |

- 视频录后执行成片计划，Live Photo 按自定义配对成片交付。采集和成片边界见[配方成片方式](recipe-guide.md#成片方式)。
- 每种用途都必须有实际可执行的实现：完整效果、简化效果或直通；效果不同必须如实说明。
- 简化或直通必须由节点自己的用途计划实现。由配方停用、绕过或换成别的节点，不算节点支持该用途。
- Live Photo 必须实际验证静态照片、动态片段和配对交付。
- 各用途效果相同时共用一份计划。取景和照片尺寸不同不是拆分计划的理由。

### 封面

每个节点包都必须带封面 `media/cover.jpg`，规格见[封面与样张](g4.md#封面与样张)：

- 展示该版本节点的真实效果；推荐左原图、右效果的对比样式，图中不加标题或水印。
- 使用有授权的素材，记录来源、作者与许可；不使用用户私人照片。
- 不用图标、占位图或生成的仿效果图代替。

### 不做生成式内容

节点的效果建立在拍下的真实画面上，不用学习得到的模型生成、补全或替换画面内容，例如换脸、生成或替换背景、补画缺失区域、生成式风格重绘，以及按模型推测补出细节的超分辨率。

- 程序化效果不受此限：按公式或算法绘制的颗粒、光晕、水面、粒子、边框与文字，以及 LUT、影调曲线等确定性调整。
- 包内的模型权重只用于分析画面、估计参数，例如分类、测光或求蒙版；分析结果控制节点自身的确定性处理，不直接作为画面内容输出。
- 无法判断是否属于生成式时，按生成式处理。

### 自包含与版本

- **自包含**：执行所需的程序、材料与文案全部在包内，不依赖其它节点、作者电脑路径或联网下载；本机程序按[获取平台构建](#获取平台构建)取得。
- **各平台一致**：同一包身份的各平台构建由同一份源码编译，必须分别验证。
- **版本**：按[节点版本号](g4.md#节点版本号)声明升版与验证范围。平台构建的重新发行见[平台构建](#平台构建)。

### 不含无用内容

节点只带执行和展示真正用到的内容。制包和导入时按下列规则检查，违反即拒绝：

- 每个程序至少被一份执行计划使用；`programs/` 下只放被程序引用的 WASM 文件。
- 每份执行计划至少被一种用途的 `variants` 引用。
- 同一计划中，`temp` 先写后读：每个被读取的 `temp` 在此前的步骤中写入，每个写入的 `temp` 在之后的步骤中被读取。每个 `temp` 只由一个步骤写入；需要多轮迭代时每轮写各自的 `temp`，或用 `history` 加 `repeat`。每个 `history` 至少在一份计划中被写入、在一份计划中被读取。
- `prepare`、`advance` 与 WASM 步骤的每个数值输出，都被程序参数或计划中的尺寸、矩形、半径、次数使用；`prepare`、`advance` 的数值输出也可以用作材料索引。每个 `advance` 与 WASM 步骤的缓冲输出至少被一个步骤读取。
- 每个参数至少被程序的 `parameters`、材料索引、文字模板、`font`／`fontSize`、`whenNonzero`、`control.visibleWhen`、`control.layout.circleWhen` 或 `colorDomain.byParameter` 使用。
- 每个运行输入至少在一种用途中启用；用途启用的数据须被该用途的计划读取，事件（`touch`、`device.shake`、`audio.onset`）由该计划的 `advance` 接收（`device.shake` 和 `audio.onset` 仅限有状态的取景或视频计划）。
- 同一内容不重复存放：除语言文件外，包内任意两个文件的内容不得相同。

材料可以不被参数默认值引用，例如供配方选用的多份 LUT；许可目录可以另带署名文件。这些文件用途须在说明或许可中写明。

以下要求无法静态检查，由制作者落实：

- 材料的格式、尺寸与精度和用途相称，不保存超出所需的精度或分辨率；能由参数或程序直接算出的数据不另存为材料。
- 程序源码没有死分支、重复实现、调试路径和旧版本兼容分支；公共计算复用同一函数，不复制粘贴；不做用不到的抽象与配置。

### GPU 程序编译

- **官方节点**的 GPU 程序由 OUDE 预编译为各平台程序，随 App 内置。App 只加载内置的、与本平台匹配的编译结果。
- **其它节点**由 App 在导入时用内置编译器把 `shaders/` 中的 WGSL 编译为本平台程序。编译前核对每个文件与 `source` 的字节数和 SHA-256，再解析并校验：入口与 `@workgroup_size` 与清单一致，绑定组与槽位符合[绑定](node-interface.md#绑定)规则和按清单推导的布局，只用本级别允许的特性，符合[上限](node-interface.md#上限)。核对、校验或编译任一失败即拒绝导入，报出具体程序与原因。编译遵循与制包相同的[平台构建](node-interface.md#平台构建)规则。
- 外部包中的平台构建，App 一律不加载其编译文件，以 `shaders/` 编译的结果为准。
- 编译结果保存在本机，不随系统清理存储而删除，也不进入备份。WGSL 只在导入时转译一次，App 更新一般不重新转译（仅当内置转译器的输出变化时重做）；系统更新或换 GPU 后，App 启动时在后台用已保存的转译结果重新生成本机 GPU 程序。编译结果不写回包，不改变包身份。正常切换与执行只读已编译的结果，不重复编译。
- 加载失败时直接报错，不降级执行。
- iOS 使用包内完整 WGSL 在本机编译。其它平台的源码编译支持以目标 App 为准。

### 颜色与精度

- 节点之间交换图像使用扩展线性 Rec.2020／D65、预乘 RGBA Float32。1.0 为 SDR 参考白；HDR 内容中 203 cd/m² 对应 1.0，更亮的部分大于 1。
- 节点收到的输入已按保存方向摆正，前置摄像头按保存时的镜像状态交付；节点可声明[输入平面](node-interface.md#输入平面)改为传感器方向。
- 数值含义随输入来源和显影方式而定，见[输入与输出](recipe-guide.md#输入与输出)。`system` 是显示参考，已含相机显示影调（普通单张照片请求 HDR 时按源增益图展开超白高光）。Log 和保持中性影调的自定义 RAW 可把场景亮度关系交给后续节点。需要不同处理的来源各写一条路线。
- 节点作者须在节点合同中说明照片计划面对亮度高于 SDR 参考白的输入高光时，哪些区域保留或按 [`image.headroom`](node-interface.md#输出余量) 映射高光、哪些区域保持在 SDR 范围内（如边框、文字、印章等非摄影叠层），并用 `variants.photo.hdr` 声明 `preserve` 或 `discard`（见[源高光声明](#源高光声明)）。
- 对于照片 HDR 交付，App 要求本拍实际执行的全部启用、非直通节点均为 `preserve`。生成 SDR 基图后，宿主在相同目标余量下分别执行含源高光的输入和去除源高光的输入，复用已冻结的分析、蒙版与照片 WASM 分析结果。两次执行的局部差额用于成片增益，并在实际编码文件中核验摄影高光与 SDR 基图。
- 现行 SDR 交付中，App 把 Alpha 合成到黑色，并按交付格式处理超出范围的值。进入交付色域后，范围内的颜色原样交付。超出范围的颜色保持该色域下的亮度与色相、降低饱和度收回。亮度不为正的为黑，亮度达到或超过 1 的为白。App 不加影调软肩，需要高光滚降或色域压缩风格的配方由节点完成。节点不得依赖某种交付编码。
- 节点内部可以换用其它颜色域，但必须正确转换回来。蒙版、统计值、曝光／密度等数据按自身含义处理，不当作普通 RGB。
- 降低精度、尺寸或采样密度必须明确声明并单独验证，不得根据负载自动切换。

### 空间尺度

颗粒、笔触、点格、光晕等决定风格大小的量，按输入画面的短边比例定义，或写明参考短边（例如 `ref px` 表示短边 960 时的像素）。同一画面和参数下，取景、照片、视频在同样的显示尺寸下应呈现相同的风格尺度，不得固定为输出像素。

### 有状态与动态效果

- 动态用途按真实的源帧时间推进，不按界面刷新次数推进。
- 有状态的效果（水面、粒子等）必须说明照片怎样使用快门时刻的状态、视频和取景怎样连续推进及恢复；无状态效果注明没有跨帧历史。
- **没有现场交互时也要成立。** 导入媒体的后期编辑没有现场触摸、摇晃、重力或加速度。通常，导入照片从零状态执行一次首次推进，导入视频从首帧零状态起推进。节点应给出有代表性的画面，例如雨雪可在首次推进时按稳态分布播种。
- 对轻点烧穿、摇晃散开等纯交互触发型效果，交互输入写 `missing: "omit"`。可声明 `offlineTrigger`，使宿主在导入媒体与无交互校样中按配方种子合成事件。照片推进至 `stillSeconds` 区间内的时刻，视频在首帧预热触发并按 `videoIntervalSeconds` 间隔触发。未声明时，无交互保持直通并在合同中写明。某用途启用的输入确实缺失且声明 `reject` 时，该用途无法交付。
- 导入视频使用素材自身的音轨，现场取景使用获准的声源。素材无音轨或现场声源不可用时按 `missing` 处理。采得的有效静音仍是就绪输入。声音驱动的效果应说明基础画面，以及声源中断后已有动作如何变化。`offlineTrigger` 的触发类型限于轻点、划动和摇晃。见[声音](node-interface.md#声音)。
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
| 适合大规模并行的计算 | GPU 步骤 |

- 每个 WASM 程序都应属于上表中的一类；能在 GPU 上逐像素完成的计算不放进 WASM；`advance` 不做逐像素处理，读取小 `history` 只为 GPU 做不好的整图分析。
- 小规模、分支多或前后依赖的逻辑放在 GPU 上反而更慢、更难写时，留在 WASM 是合理的；需要各平台逐位一致的状态推进同样适合 WASM。
- 逐帧运行的 `advance` 保持轻量，只做本帧必须的推进；只随参数变化的结果在 `prepare` 中准备一次并复用。
- 把阶段换到另一端，应在整条处理链上测得稳定的净收益，且不改变算法、精度、颜色、采样、随机序列或状态语义。

## 制作流程

从 [Creator Skill 的工具与示例](../SKILL.zh-CN.md#工具与示例)进入节点工作流，按流程完成设计、实现、试拍和复核。GUGU Hub 的 `nodes/spektranode` 提供可构建的取景与成片分计划范例。

**分发。** 作者导出 `.g4n` 自行分发，包内带 WGSL，由 App 导入时编译。节点 ID 不得以[官方节点](g4.md#官方节点)保留的 `ai.oude.node.` 开头。官方节点随 App 内置，不另行分发。分发与导入规则见[制作、分发与检查](g4.md#制作分发与检查)，检查工具用法见[工具](../SKILL.zh-CN.md#工具与示例)。私人影像、设备日志和密钥不得放进包或公开的源码仓库。

## 示例附录

下例展示成品清单。制作新节点时，请替换为自己的节点名称（不得以 `ai.oude.node.` 开头），草稿可省略 `files` 和 WGSL 程序的 `source`。运行 `python3 scripts/pack_g4.py --prepare <节点目录> <输出.g4n>`，工具会读取实际文件，将字节数和 SHA-256 写入包内清单。

### 影调节点

影调节点的 `manifest.json`，含一个 `choice` 参数：

```json
{
  "type": "ai.oude.node",
  "abi": 1,
  "id": "com.example.tone",
  "version": "1.0.0",
  "category": "adjust",
  "author": {"name": "Example Author"},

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
      "control": {"type": "slider", "title": "ev.title", "description": "ev.description"}
    },
    {
      "id": "curve",
      "type": "choice",
      "default": "soft",
      "options": [
        {"value": "soft", "code": 0, "title": "curve.soft"},
        {"value": "hard", "code": 1, "title": "curve.hard"}
      ],
      "control": {"type": "picker", "title": "curve.title"}
    }
  ],

  "programs": {
    "tone": {
      "type": "wgsl",
      "source": {"bytes": 0, "sha256": "<制包生成>"},
      "entry": "tone_apply",
      "parameters": ["ev", "curve"]
    }
  },

  "execution": {
    "main": {
      "steps": [
        {"program": "tone", "inputs": ["input"], "output": "output", "reads": "pixel"}
      ]
    }
  },

  "variants": {
    "preview": {"plan": "main", "capabilities": []},
    "photo": {"plan": "main", "capabilities": [], "hdr": "preserve"},
    "video": {"plan": "main", "capabilities": []}
  },

  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",

  "files": {
    "media/cover.jpg": {"bytes": 0, "sha256": "<制包生成>"},
    "licenses/license.txt": {"bytes": 0, "sha256": "<制包生成>"},
    "localizations/en.json": {"bytes": 0, "sha256": "<制包生成>"},
    "localizations/zh-hans.json": {"bytes": 0, "sha256": "<制包生成>"},
    "shaders/tone.wgsl": {"bytes": 0, "sha256": "<制包生成>"}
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
    "ripple_sim": {"type": "wasm", "file": "programs/ripple_sim.wasm", "outputs": ["substeps"], "parameters": ["viscosity"]},
    "ripple_step": {"type": "wgsl", "source": {"bytes": 0, "sha256": "<制包生成>"}, "entry": "ripple_step", "parameters": ["viscosity"]},
    "ripple_render": {"type": "wgsl", "source": {"bytes": 0, "sha256": "<制包生成>"}, "entry": "ripple_render", "parameters": ["refraction"]}
  },
  "capabilities": [
    {"alias": "touch", "semantic": "touch", "missing": "omit"}
  ],
  "execution": {
    "live": {
      "advance": {"program": "ripple_sim", "stateBytes": 4096, "inputs": []},
      "history": {"height": {"size": [512, 512], "format": "r32float"}},
      "steps": [
        {"program": "ripple_step", "inputs": ["history.height"], "output": "history.height", "reads": "whole", "repeat": "substeps"},
        {"program": "ripple_render", "inputs": ["input", "history.height"], "output": "output", "reads": "whole"}
      ]
    },
    "still": {
      "advance": {"program": "ripple_sim", "stateBytes": 4096, "inputs": []},
      "history": {"height": {"size": [512, 512], "format": "r32float"}},
      "steps": [
        {"program": "ripple_render", "inputs": ["input", "history.height"], "output": "output", "reads": "whole"}
      ]
    }
  },
  "variants": {
    "preview": {"plan": "live", "capabilities": ["touch"]},
    "photo": {"plan": "still", "capabilities": []},
    "video": {"plan": "live", "capabilities": ["touch"]}
  }
}
```

`substeps` 是 `ripple_sim` 输出的本帧子步数。首个 `ripple_step` 子步从帧前高度场开始，后续子步读取前一子步的结果。`ripple_render` 按高度场偏移采样源图，示例声明 `reads: "whole"`。`still` 声明同一个 `advance`，不启用 `touch`，也不写高度场。有快门检查点时直接读取其中的推进结果；确实没有继承来源时，以零状态、零高度场和 `deltaTime = 0` 执行首次推进。应继承的检查点缺失、损坏或不兼容时报错，见[照片与 Live Photo](node-interface.md#照片与-live-photo)。
