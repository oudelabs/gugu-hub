<!-- 生成参考；源文件 docs/node-interface.md；参考集版本 2026-12-04；请修改源文档后同步。命令从 Skill 根目录运行。 -->

# 节点运行接口规范

[English](node-interface.en.md) · 简体中文

版本：2026-12-04。本文规定节点程序与 App 之间的运行接口：接口级别、参数与帧信息、运行数据与事件、GPU／WASM 调用、时间与随机种子、状态时序和资源上限。节点的定义、执行模型与包格式见[节点规范](node-guide.md)，通用用语见 [G4 通用包格式](g4.md#规范用语)。

二进制布局只在 [`g4-abi-1.wgsl`](g4-abi-1.wgsl) 中定义，GPU 与 WASM 共用（C 头文件见 [`g4_node.h`](g4_node.h)）；本文不重复字段偏移。

## 版本

节点清单的 `abi` 是三类包共用的[格式与接口级别](g4.md#版本与未知内容)（正整数），节点写自己需要的最低级别。当前节点运行接口为 ABI `1`；ABI `2` 新增配方功能，沿用 ABI 1 的节点布局。

- 在运行接口一侧，级别覆盖布局文件、绑定规则、数值约定、时序、WASM 导出，以及节点可用的词汇——运行输入与事件类型、参数类型、材料种类、`geometry`、`reads`、`dispatch` 等取值。ABI 1 以首发时公布的布局与词汇为基准。首发后新增其中任何一项都提高级别。
- App 支持某个级别，即支持它之前的全部级别。节点的 `abi` 高于 App 支持的级别时，App 拒绝导入并提示需要更新 App。
- ABI 1 已有结构的字段偏移、大小、数组步长及包头长度全部冻结，包括含运行时尾数组的结构。新布局使用显式选用的新结构、输入或绑定，并提高 `abi`；App 继续按旧声明提供旧布局。事件的 `eventSize` 与数据的 `byteLength` 用于跨项读取，不允许据此改变既有结构。
- 唯一例外：带 `present` 位掩码的结构，可以在更高的 `abi` 中用新的 `present` 位启用它的保留字段。旧节点不认识新位，照常把这些字段当作保留字段忽略；已有字段与位的含义不变。
- 已发布的行为不再改变。确需新行为时，作为节点显式选用的新取值加入；公共函数修正时使用新的函数名。

## 用语

- **用途**：取景、照片、视频与 Live Photo，各用途对应的执行计划见[配方规范](recipe-guide.md#四种用途)。
- **源流**：一次连续的取景，或一个导入的视频或动态片段；边界见[时间与随机种子](#时间与随机种子)。
- **源帧**：源流中的一帧，按显示顺序编号为 `frameIndex`。
- **运行上下文**：一次取景、录制或媒体处理任务中节点状态的归属边界，见[运行上下文与继承](#运行上下文与继承)。
- **逻辑帧**：运行上下文处理的一个源帧。同一源帧的重绘、重试、分块与子步仍属同一逻辑帧，最多推进和提交一次。
- **几何锚点**：配方入口图像，或其后最近一个 `warp` 节点的输出；人脸与蒙版在这里分析，再映射到各节点的输入坐标。
- **相机空间**：右手系，x、y 分别指向配方入口图像（按保存方向摆正、未镜像）的右方和上方，z 朝镜头，相机沿 −z 观察；保存方向改变时随之转动 90° 的倍数；声明 `inputPlane: "sensor"` 的节点改为相对其[输入平面](#输入平面)。人脸变换与三维运动数据都用它，同一源帧的各项数据使用同一相机空间；前序有 `warp` 节点时，人脸变换只保证与它所分析的[几何锚点](#用语)画面一致。

## 帧信息

`G4Frame` 的字段：

| 字段 | 含义 |
| --- | --- |
| `inputSize` | 节点 `input` 的整图宽高 |
| `outputSize` | 本步输出资源的整图宽高 |
| `outputOrigin`、`outputExtent` | 本次写入区域的左上角与宽高；不分块时为 0 与 `outputSize` |
| `maximumOutputSize` | App 按设备与用途允许的最大输出宽高 |
| `time`、`deltaTime`、`frameIndex`、`seed` | 见[时间与随机种子](#时间与随机种子)；`frameIndex` 只交付源帧序号的低 32 位 |
| `takeTime` | 距本次录像或动态片段首帧的秒数；取景与普通照片为 0，Live Photo 静态照片取对应动态帧的值。`advance` 中恒为 0 |
| `substep` | 本帧第几次子步，从 0 开始 |

`prepare` 中只有 `inputSize` 与 `maximumOutputSize` 有效，其余为 0；`advance` 与 WASM 步骤中 `outputSize`、`outputOrigin`、`outputExtent` 为 0。

- **用途不进入帧信息。** 取景、照片、视频由 `variants` 选择各自的计划；各用途与计划的对应见[配方规范](recipe-guide.md#四种用途)。Live Photo 的静态照片与动态片段共用同一组本次拍摄的事实。
- `frameIndex` 用于标识帧，`time` 用于计算时间；不得用序号差推算时间。
- 主图的颜色与 Alpha 遵循[颜色与精度](node-guide.md#颜色与精度)；数值蒙版和网格不套用图片的颜色管理。

## 输入平面

节点可以在清单顶层声明 `inputPlane`，决定输入画面的方向。物理、交互类效果（雨滴、水面、粒子等）希望转动手机时状态连续，可以选 `sensor`：

| 取值 | 节点输入 |
| --- | --- |
| `upright`（默认） | 按保存方向摆正、按保存镜像交付。取景的保存方向改变时，有状态实例按[运行上下文与继承](#运行上下文与继承)重新开始 |
| `sensor` | 媒体的存储方向、未镜像：实拍为相机传感器方向，导入媒体为未应用方向元数据的像素方向。拍摄方向改变不影响节点输入，状态照常接续 |

- 声明 `sensor` 的节点，各用途的计划几何只能是 `preserve` 或 `warp`（输出尺寸等于输入），不能是 `affine`；宿主在节点前后做方向与镜像换算，交付时按保存方向摆正。
- 本节点的运行数据与事件按其输入平面交付：重力、加速度与触摸在该平面内表示，蒙版、人脸、深度与运动矢量映射到该平面，相机空间与 `cameraToImage` 也相对该平面。
- 有状态实例在各用途之间按同一平面继承检查点。

## 参数

| 类型 | `params` 中的值 |
| --- | --- |
| `number` | 1 个 f32 |
| `integer` | 1 个 f32，取值为整数；`min`、`max` 在 −16 777 216…16 777 216 之内 |
| `boolean` | 1 个 f32：0 或 1 |
| `choice` | 1 个 f32：所选项的 `code` |
| `color` | 4 个 f32：r、g、b、a，扩展线性 Rec.2020，未预乘 |
| `point` | 2 个 f32：x、y，节点输入归一化坐标 |
| `curve` | 33 个 f32：控制点个数 n，随后 16 组 x、y；前 n 组为控制点，其余为 0 |
| `text` | 不进入 `params`；只能经 `text.raster` 模板使用，见[文字](#文字) |
| `material` | 仅 `runWhenUnselected: true` 的用户照片占 1 个 f32，未选为 0、已选为 1 |

前序阶段的输出名作为参数时为 1 个 f32。JSON 中的数值按十进制直接正确舍入为 f32。

## 数值输出转为整数

`prepare`、`advance` 的输出用于尺寸、半径或次数时，必须恰好是整数，并在下列范围内，否则本次执行失败：

| 用途 | 范围 |
| --- | --- |
| `outputSize`、`temp.size` | 1…16 384，且 `outputSize` 不超过 `maximumOutputSize` |
| `reads` 半径 | 0…1 024 |
| `repeat` | 0…64 |

`content`、`rotation` 可以是非整数，`mirror` 必须是 0 或 1。

`temp` 的 `downscale: n`（1…64 的整数）表示尺寸为 `ceil(节点输出宽 / n) × ceil(节点输出高 / n)`；分块时按实际宽高之比映射区域。

WASM 程序输出的任一数值为 NaN 或无穷时，本次执行失败。

### affine 映射

`affine` 节点中，输出像素中心 `p = (x + 0.5, y + 0.5)` 对应的输入像素坐标为

```text
(输入宽 / 2, 输入高 / 2) + diag(输入宽 / cw, 输入高 / ch) · M · R(−r) · (p − (cx + cw / 2, cy + ch / 2))
```

其中 `[cx, cy, cw, ch]` 为 `content`，`r` 为 `rotation`；`R(θ) = [[cos θ, −sin θ], [sin θ, cos θ]]` 在左上原点、y 向下的坐标中表示顺时针旋转 θ；`mirror` 为 1 时 `M = diag(−1, 1)`，否则为单位矩阵。不写 `rotation`、`mirror` 时公式化为 `((x + 0.5 − cx) × 输入宽 / cw, (y + 0.5 − cy) × 输入高 / ch)`。上下镜像写成 `mirror` 为 1、`rotation` 加 180°。

### 各用途构图一致

输入宽高比相同时，各用途计划必须描述同一构图：输出四角按上式对应的输入位置，按输入宽高归一化后相差换算到较小一份输入不超过 2 个像素；`rotation` 相差不超过 0.01°，`mirror` 相同。四角位置已确定画面范围与宽高比，不另比较输出宽高比。各用途独立把尺寸和位置取整到像素：位置与边长各最多差半个像素，固定宽高比时短边按比例取整再多差半个像素，四角每份最多偏 1 个像素，因此容差为 2 个像素。App 在同一源流中执行另一用途的计划时核对，不满足时执行失败。

## 运行数据与事件

### 概览

**节点声明需求 → 配方执行器按当前路线、用途和参数汇总 → App 按需准备 → 随源帧交给节点。**

节点每次执行收到图像、帧信息和数据，`advance` 另外收到事件。没有节点声明的数据，App 不准备。作者参数、包内 LUT／模型／字体／静态图片和节点内部的历史状态由节点自己管理，不属于运行输入。

示例：一个字符画节点，“只处理主体”开启时需要前景蒙版。

```json
{
  "capabilities": [
    {
      "alias": "foreground",
      "semantic": "foreground.mask",
      "missing": "reject",
      "empty": "allow",
      "maximumAgeMilliseconds": 250,
      "whenNonzero": ["subject_only"]
    }
  ],
  "variants": {
    "preview": {"plan": "main", "capabilities": ["foreground"]},
    "photo": {"plan": "main", "capabilities": ["foreground"]},
    "video": {"plan": "main", "capabilities": ["foreground"]}
  }
}
```

- `subject_only` 为 0 时不准备蒙版。
- 取景时蒙版可以复用 250 毫秒内的结果。
- 画面里没有主体是合法的空结果，节点照常执行。
- 蒙版服务不可用时节点报错，App 不用黑图顶替。

### 节点的声明

节点在 `capabilities` 中逐项声明，再在 `variants.<用途>.capabilities` 列出该用途启用的别名。配方不另存一份需求表。

| 字段 | 必有 | 含义 |
| --- | --- | --- |
| `alias` | 是 | 节点内的引用名，格式见[参数与控件](node-guide.md#参数与控件)。同一类型可以用不同别名声明多次 |
| `semantic` | 是 | 类型标识，见[公共数据目录](#公共数据目录)与[公共事件目录](#公共事件目录) |
| `missing` | 是 | 未就绪时怎样处理：`reject` 报错、`omit` 交付 `available=0` 后照常执行、`bypass` 直通。见[不可用时的处理](#不可用时的处理) |
| `empty` | 否 | 就绪但没有内容时怎样处理：`allow`（默认）交付空结果，`reject` 报错。只用于 `face.*`、`*.mask`、`depth.map` 与 `text.raster` |
| `maximumAgeMilliseconds` | 否 | 取景时结果的最大年龄，0…120 000，默认 0，即必须来自同一源帧；能接受跨帧结果时声明大于 0 的值。取景时分析可能晚于当前帧，尚无可用结果时按 `missing` 处理。只用于 `face.*`、`*.mask` 与 `depth.map` |
| `maximumResults` | 否 | 最多交付的结果数，1…32，默认 1；只用于人脸 |
| `whenNonzero` | 否 | 列出的任一参数非零时才启用这项需求；只能列 `number`、`integer`、`boolean`、`choice` 参数，`choice` 按所选项的 `code` 判断 |
| `requiredBy` | 否 | `whenNonzero` 的子集，列出离开这项数据就没有效果的参数；同项 `whenNonzero` 中其余参数不得依赖这项数据，见[直通承诺](#直通承诺) |
| `topology` | `face.mesh` 必有 | 网格拓扑，目前只有 `mediapipe-478` |
| `text`、`font`、`fontSize`、`locale` | `text.raster` 用 | 见[文字](#文字) |
| `depthKind` | 否 | 只用于 `depth.map`，见[深度](#深度) |

- 数据以 `data.<别名>` 写在执行步骤或 `advance` 的 `inputs` 中，必须在该用途启用的别名中；事件只交给 `advance`。
- 不带贴图的数据都可以列入 `advance.inputs`，按实际执行用途绑定；有状态照片读取检查点的规则见[状态时序](#状态时序)，不因照片绑定了新拍摄信息而重新推进。
- 某项在本次执行中没有启用（`whenNonzero` 条件不满足）或按 `omit` 缺失时，App 仍按其布局绑定：数据的逻辑长度为定长头，`available` 为 0。GPU 存储缓冲按尾数组的最小绑定长度补齐。带贴图的项绑定一张值为 0 的 1×1 贴图。
- 年龄按源帧时间计算。照片、视频、Live Photo 成片及导入媒体处理中需要分析结果时，等待并使用同一源帧的结果。`maximumAgeMilliseconds` 只用于取景。
- 取景复用较早源帧的蒙版时，交付的蒙版已与本帧画面对齐；无法可靠对齐时该项按未就绪处理。节点按本帧画面在蒙版范围内取色时，可以依赖蒙版与画面一致。
- 人脸结果不做运动对齐。取景复用较早源帧的人脸时按原位置交付，位置最多滞后 `maximumAgeMilliseconds`；需要与本帧画面严格一致时声明 0。
- 人脸与蒙版分析的是最近的[几何锚点](#用语)图像，再按几何映射到本节点的输入坐标；前序节点对颜色、影调的改变不影响分析结果。

#### 直通承诺

作者可以分别声明一项运行数据何时可以省略，以及整个节点何时可以直通。宿主按下面的条件使用这两项承诺。

- 需求的 `requiredBy` 列出离开这项数据就没有效果的参数，必须是同项 `whenNonzero` 的子集。同项 `whenNonzero` 中不在 `requiredBy` 里的参数不得依赖这项数据：拿不到它时，这些参数的效果不变。
- 清单顶层的 `passthroughWhenZero` 列出参数，只能列 `number`、`integer`、`boolean`、`choice` 参数，不重复；只允许无状态节点声明。列出的参数全为零时，节点输出等于输入。
- 明确声明了 `requiredBy` 且列出的参数全为零时，这项数据对效果没有作用：App 可以不准备它，按未启用交付（`available` 为 0，不按 `missing` 处理）。
- 判断 `passthroughWhenZero` 列出的参数是否全为零时，`requiredBy` 所在的需求在本次执行中未启用、未就绪或就绪但为空（例如没有人脸），其中的参数按零计。这一规则只用于直通判断；判定为直通时 App 可以不执行节点，此时不再按 `missing` 或 `empty` 报错。

```json
{
  "passthroughWhenZero": ["lip_amount", "brightening"],
  "capabilities": [
    {"alias": "mesh", "semantic": "face.mesh", "topology": "mediapipe-478", "missing": "omit",
     "whenNonzero": ["lip_amount", "brightening"], "requiredBy": ["lip_amount"]},
    {"alias": "skin", "semantic": "skin.mask", "missing": "omit", "whenNonzero": ["lip_amount", "brightening"]}
  ]
}
```

- 两个参数都为 0 时，App 可以不执行该节点，也不准备人脸与皮肤。
- 只开提亮时，提亮不依赖网格：取景可以不检测人脸；画面中没有人脸时节点照常执行。
- 只开唇彩而画面中没有人脸时，App 可以不执行该节点。

验证 `requiredBy` 时，把依赖该数据的参数置零，同时保持待验证的独立效果开启，在相同输入上，对照准备与省略数据的结果。例如只开提亮，两次执行都应保留相同的提亮效果。验证 `passthroughWhenZero` 时，按上述规则计算有效参数值；全为零才要求照常执行的结果与输入逐像素相同。运行数据缺失触发 `missing: "bypass"` 时，有状态节点另按[推进与提交](#推进与提交)处理。

#### 不可用时的处理

| 状态 | 结果 |
| --- | --- |
| 就绪，有内容 | 交付 |
| 就绪，无内容（例如没有人脸） | `empty` 为 `reject` 时报错，否则交付空结果 |
| 未就绪：已过期、设备不支持、无权限、暂不可用 | 按 `missing` 处理 |
| 失败：提供者执行出错或数据损坏 | 报错，不当作缺失 |

- `bypass` 只允许由几何为 `preserve` 的计划启用。制包和导入时校验此条件。`affine`、`warp` 计划使用 `omit` 时，节点程序仍按声明的画布与几何执行。直通时的跨帧行为见[推进与提交](#推进与提交)。
- 同一次执行中多项需求都未就绪时，任一项为 `reject` 即报错；否则任一项为 `bypass` 即直通；其余按 `omit` 交付。
- 报错指该节点本次执行失败并如实上报。App 不得替作者停用节点或补默认值。设备按自身能力提供目录中的数据和事件。

### 标识的命名

`semantic` 用小写英文，按来源分段，段内多词用驼峰（如 `rawExposure`、`rotationRate`）：

| 类别 | 写法 | 例子 |
| --- | --- | --- |
| 拍摄事实 | `capture.<项>` | `capture.datetime`、`capture.exif` |
| 设备传感 | `device.<项>` | `device.gravity`、`device.acceleration` |
| 相机 | `camera.<项>` | `camera.state` |
| 节点画面 | `image.<项>` | `image.presentation`、`image.inputDomain`、`image.headroom` |
| 配方 | `recipe.<项>` | `recipe.input`、`recipe.rawExposure` |
| 声音 | `audio.<项>` | `audio.samples`、`audio.levels`、`audio.onset` |
| 分析结果 | `<对象>.<形式>` | `face.mesh`、`person.mask`、`text.raster`、`depth.map` |
| 事件 | 按输入来源 | `touch`（屏幕）、`device.shake`（设备运动）、`audio.onset`（起音） |

- 同一对象的不同形式共用对象名（`face.landmarks`、`face.mesh`），同一形式的不同对象共用形式名（各种 `*.mask`）。
- 布局结构名由各段首字母大写拼接（`capture.datetime` → `G4CaptureDatetime`）；分析得到的贴图数据以 `Data` 结尾，同一形式的不同对象共用一个结构（各种蒙版共用 `G4MaskData`）。
- 字段用驼峰，带单位的数值把单位写在末尾（`exposureSeconds`、`focalLengthMM`、`accuracyMeters`、`compensationEV`）；可能缺失的字段用 `present` 位掩码标明。

### 公共数据目录

各项的结构见下表和布局文件。首个字为 `available`：未就绪或未启用时为 0；就绪时为 1，结果为空以计数为 0 或内容全零表示。字段缺失与合法的零值分开表示。

| 标识 | 布局 | 贴图 | 内容 |
| --- | --- | --- | --- |
| `capture.datetime` | `G4CaptureDatetime` | — | 拍摄时刻：Unix 秒与纳秒、UTC 偏移，以及由 App 按公历算好的本地年月日、时分秒与星期 |
| `capture.random` | `G4CaptureRandom` | — | 4 个 `[0, 1)` 的随机数，一次拍摄内不变，与逐帧 `seed` 分开 |
| `capture.exif` | `G4CaptureExif` | — | `iso`、`exposureSeconds`、`fNumber`、`focalLengthMM`、`focalLength35mmMM`，以及实际闪光标记 `flashFired`，各字段可以缺失 |
| `capture.exposure` | `G4CaptureExposure` | — | 拍摄者的曝光意图：画面比相机测光亮多少档（EV）；照片 RAW 另附相机自己渲染的显示亮度中位数，见[曝光意图](#曝光意图) |
| `capture.source` | `G4CaptureSource` | — | 配方入口画面的来源：SDR 显示参考、HDR 显示参考或场景参考，来源原色，以及来源截顶处的线性值，见[画面来源](#画面来源) |
| `capture.location` | `G4CaptureLocation` | — | WGS84 纬度、经度（度）、精度（米）与定位时刻距拍摄时刻的秒数，可带海拔与垂直精度 |
| `audio.samples` | `G4AudioSamples` | — | 所选音源的连续 PCM、实际采样率、声道布局及源时刻 |
| `audio.levels` | `G4AudioLevels` | — | 按时间顺序排列的短窗电平、峰值和 64 带能量 |
| `device.heading` | `G4DeviceHeading` | — | 设备自然竖屏参考方向在水平面上的罗盘方位（平放取顶部投影，竖持平滑过渡至机背法向投影），真北、磁北各自可用，单位为度 |
| `camera.state` | `G4CameraState` | — | 相机的实时状态：机位、相机投影、对焦兴趣点、变焦、曝光参数与白平衡，见[相机状态](#相机状态) |
| `image.presentation` | `G4ImagePresentation` | — | 最终画面的下方向在本节点输入平面内的单位向量，见[画面方向](#画面方向) |
| `image.inputDomain` | `G4ImageInputDomain` | — | 当前节点实际收到的颜色参考域，见[画面来源](#画面来源) |
| `image.headroom` | `G4ImageHeadroom` | — | 本次渲染的目标线性峰值相对 SDR 参考白（1.0 为 SDR，> 1.0 为 HDR 目标余量），见[输出余量](#输出余量) |
| `device.gravity` | `G4DeviceGravity` | — | 本节点输入画面平面内指向下方的单位向量，x 向右、y 向下，画面水平镜像时 x 取反；重力在画面平面内的分量小于 0.25 g（手机接近平放）或不可测时不可用 |
| `device.acceleration` | `G4DeviceAcceleration` | — | 已去除重力的加速度，单位 g。x、y 与 `device.gravity` 同在本节点输入画面平面内，x 向右、y 向下，画面水平镜像时 x 取反；z 垂直屏幕、指向屏幕外，不随镜像变化。需要三维方向时用姿态与角速度 |
| `device.rotationRate` | `G4DeviceRotationRate` | — | 设备角速度，见[设备转动](#设备转动) |
| `device.attitude` | `G4DeviceAttitude` | — | 设备姿态四元数，见[设备转动](#设备转动) |
| `face.landmarks` | `G4FaceLandmarks` | — | 最多 32 张脸的外框、姿态与变换矩阵，见[人脸](#人脸) |
| `face.mesh` | `G4FaceMesh` | — | 在 `face.landmarks` 之外，每张脸按 `topology` 的全部点 |
| `person.mask` | `G4MaskData` | `texture_2d<f32>`，r16float，可线性过滤；r 为线性覆盖率 | 合并检出的人物整体，包括头发与衣物 |
| `foreground.mask` | `G4MaskData` | 同上 | 合并检出的前景实例，可包含人物与非人物，不只取最大实例 |
| `skin.mask` | `G4MaskData` | `texture_2d<f32>`，rg16float，可线性过滤；r 为面部与身体皮肤合计的线性覆盖率，g 为其中的面部皮肤 | 面部与身体皮肤覆盖；面部单独一份，可区分挡在脸前的手等身体皮肤 |
| `sky.mask` | `G4MaskData` | `texture_2d<f32>`，r16float，可线性过滤；r 为线性覆盖率 | 天空覆盖，见[天空蒙版](#天空蒙版) |
| `depth.map` | `G4DepthData` | `texture_2d<f32>`，rg16float，可线性过滤；r 为深度值，g 为置信度 | 景物深度，见[深度](#深度) |
| `motion.vectors` | `G4MotionData` | `texture_2d<f32>`，rgba16float，可线性过滤；r、g 为位移，b 为置信度 | 画面中各处相对上一帧的运动，见[运动矢量](#运动矢量) |
| `text.raster` | `G4TextRaster` | `texture_2d<f32>`，r16float，可线性过滤；r 为线性覆盖率 | 排版好的单行文字，颜色由节点程序决定 |
| `recipe.input` | `G4RecipeInput` | `texture_2d<f32>`，rgba32float，不可线性过滤 | 本次执行的配方入口图像 |
| `recipe.rawExposure` | `G4RecipeRawExposure` | — | 照片 RAW 实际应用的显影曝光偏移（EV） |

- 图像中的二维位置相对本节点输入归一化，左上为原点，x 向右、y 向下；角度为弧度。各种蒙版的覆盖目标不同，不得互换。
- 带贴图的数据只能用于 GPU 步骤，不得列入 `advance.inputs`；`advance` 需要图像时读取小 `history`，见[推进读取 history](#推进读取-history)。
- 枚举值在布局文件中有 `G4_*` 常量；可能缺失的字段由 `present` 位掩码标明。蒙版、深度、运动矢量与配方入口的贴图尺寸用 `textureDimensions` 取得。
- 蒙版、深度与运动矢量贴图经各自的仿射变换（`imageToMask`、`imageToDepth`、`imageToMotion`）映射到 `[0, 1]²` 之外时视为无覆盖或无效；公共采样器为边缘夹取，节点须自行检查范围。

#### 各用途的可用性

**GUGU 当前 iOS 版的可用范围。** `camera.state` 按源帧提供已知机位、曝光（ISO／快门／光圈）、白平衡（相关色温与 Duv）与灯光字段（照片用途的曝光字段取实际 EXIF）；`cameraToImage`、`focusPoint` 与 `zoomFactor` 尚未开放。`device.rotationRate`、`device.attitude`、`depth.map`、`sky.mask`、`motion.vectors` 已在 ABI 1 定义，真实数据尚未开放。节点可以声明这些标识。各用途启用这些输入时均按未就绪处理，执行节点声明的 [`missing` 策略](#不可用时的处理)。

下表规定宿主接入相应数据后的来源。“—”表示该用途不提供。设备不支持、无权限或数据暂不可用时也按 `missing` 处理。

| 标识 | 取景 | 照片（含 Live Photo 静态照片） | 视频与 Live Photo 动态片段 | 导入媒体 |
| --- | --- | --- | --- | --- |
| `capture.datetime`、`capture.random`、`capture.location` | 见[拍摄时间与位置](#拍摄时间与位置) | 同左 | 同左 | 同左 |
| `capture.exposure` | 见[曝光意图](#曝光意图) | 同左 | 同左 | 同左 |
| `capture.source` | 各用途按实际来源，见[画面来源](#画面来源) | 同左 | 同左 | 同左 |
| `capture.exif` | — | 源照片文件的 EXIF；没有源照片文件时为 — | — | 照片取文件的 EXIF，视频为 — |
| `camera.state` | 当前源帧 | 照片的实际拍摄参数，投影与对焦点按照片画面 | 采集时逐帧冻结 | 由文件元数据可得的字段 |
| `image.presentation` | 当前拍摄方向与镜像 | 快门冻结方向与镜像 | 采集受理时冻结方向与镜像 | 已知的输出方向 |
| `image.inputDomain` | 每一节点实际输入的参考域 | 同左 | 同左 | 同左 |
| `image.headroom` | 1.0（SDR） | SDR 遍为 1.0；照片 HDR 备选遍为本拍目标余量（> 1.0） | 1.0（SDR） | 1.0（SDR） |
| `audio.samples`、`audio.levels` | 所选声源 | 快门帧已冻结的数据 | 按源帧冻结 | 视频用素材音轨，单图或无轨按缺失 |
| `audio.onset` | 有状态计划 | 不可启用，读快门检查点 | 有状态计划，按源帧冻结 | 有声素材按同一时序计算 |
| `device.gravity`、`device.acceleration`、`device.rotationRate`、`device.attitude`、`device.heading` | 当前源帧 | 快门源帧记录的值 | 采集时随源帧冻结 | 没有传感器记录时为 — |
| `face.*`、`*.mask`、`depth.map` | 可按 `maximumAgeMilliseconds` 复用较早源帧 | 同一源帧 | 同一源帧 | 同一源帧 |
| `motion.vectors` | 当前源帧 | 快门源帧 | 当前源帧 | 视频为当前源帧，照片为 — |
| `text.raster`、`recipe.input` | 提供 | 提供 | 提供 | 提供 |
| `recipe.rawExposure` | — | 源为 RAW 且应用了显影时提供 | — | 同照片 |
| `touch` | 实时 | 视为就绪，不含事件 | 采集时冻结的事件 | 后期编辑没有触摸通道 |
| `device.shake` | 仅有状态计划 | 不可启用 | 仅有状态计划，沿用采集时冻结的事件 | 没有传感器记录时为 — |

#### 声音

同一音源、时间线及分析配置共享一次采集或解码和分析。各执行上下文独立消费不可变的帧输入。同一帧重绘或重试使用原批次。没有订阅时释放效果所需资源，录像按自身设置收音。采集端只有获准的声音源可以驱动节点，导入媒体使用素材自身的所选音轨。未另行选轨时优先使用容器标记为默认或启用的音轨；有多条候选时取它们在源文件中的第一条，均未标记时取第一条音轨。缺少音轨、权限或可用采样按 `missing` 处理。已采得的全零 PCM 是有效静音，可对应零电平和零个事件。关掉素材播放音量不影响已选音轨的分析。静音实况采集遵循该用途的麦克风开关。

- **采样**。头部 64 字节，`firstSampleLow/High` 为首个样本帧在本连续段内的 64 位无符号序号。`sourceTimeNanosLow/High` 为首样本在源媒体时钟上的有符号 64 位纳秒。`frameZeroSourceNanosLow/High` 是本节点逻辑零秒对应的源媒体纳秒；先求两个 64 位时间的差，再转秒，可避免长时间取景时丢失精度。实际采样率由 `sampleRateLow/High` 完整保存 IEEE 754 binary64 位模式（低字在前），并同时在 `sampleRate` 提供 f32 近似值供 GPU 直接使用。样本序号与实际采样率共同定位其余样本。随后是原顺序的每声道一个 u32 标签（WAVE 扬声器掩码位号加一，常用：1 左前、2 右前、3 中置／单声道、4 低频效果、5 左后、6 右后，未知为 0；容器未提供显式布局时单声道默认 3、立体声默认 1 与 2），再按采样帧交错存放有限、有符号、数字满刻度作参考的 f32 PCM。一帧包含每个声道各一个样本。有效 PCM 字节数为 `4 × frameCount × channelCount`。已就绪但样本数为零时仍交付全部声道标签，逻辑长度为 `64 + 4 × channelCount` 字节；未就绪时为 64 字节全零头。每批 PCM 负载最多 1 MiB，超出时只保留最新的连续整采样帧，标明缺口。读者按有效长度读取，忽略对齐填充，禁止在 WGSL 中用 `arrayLength()` 替代 `channelCount`/`frameCount`。WGSL 对 `words` 的样本字使用 `bitcast<f32>`。消费 `audio.samples` 的 WASM 程序使用 `g4_node.h` 时，须将 `NL_HEAP_BYTES` 至少设为 2 MiB（默认 1 MiB 不足以容纳满批 PCM 与其它输入）。
- **连续性**。两个声音数据头的 `flags` 最低位（掩码 1）表示该项本批开始新段或出现缺口，掩码 2 表示麦克风。余位写零。每个样本只归属一个源帧区间，采样率、声道布局、换源或跳时变化时开始新段。后续缓冲有界，无法补齐的历史标明缺口。仅 PCM 超过字节上限时，缺口只记在 `audio.samples` 头上，已算出的电平和起音仍按各自时间交付。音频晚到按源时序交付，已提交帧的快照不回写。
- **电平**。头部 16 字节，`count` 为本次推进间已结束的观测数，`stride` 在 ABI 1 中固定为 272（供读端校验，不用于改变结构大小）。观测的 `time` 是窗口结束时刻，与 `G4Frame.time` 同一时基（当 `G4Frame.time` 接近 0 时，此前窗口的相对时刻可为负）。短窗按 `round((w + 1) × sampleRate × 0.01)` 的无漂移累积边界切分（约 10 ms）。每声道独立用一阶低通估计直流，系数为 `1 − exp(−2π × 25 / sampleRate)`，段首估计置零。更新估计后，用本样本减去估计得到去直流样本。RMS 以去直流样本各声道均方取平均后开方，峰值取原始 PCM 各声道窗内最大绝对值。频谱取截至同一时刻的 2,048 个原始 PCM 样本，段首零填充，使用周期 Hann 窗。逐声道计算单边功率谱，以 `N × Σw²` 归一化，除 DC 和 Nyquist 外乘二。各声道功率平均后，按频点 `k` 的代表区间 `[(k − 0.5)·fs/N, (k + 0.5)·fs/N] ∩ [0, fs/2]` 与频带的重叠比例累加。65 个频带边界依次为 0 和 `40 × 500^((j − 1) / 63)` Hz（j 从 1 到 64，覆盖 0–20 kHz），Nyquist 以上能量为零。零观测的逻辑长度为 16 字节；声源就绪时 stride 为 272，未就绪时头部全零。GPU 存储绑定为尾数组预留至少一个元素，`samples` 至少 80 B，`levels` 至少 288 B，填充不计入样本或观测数，禁止在 WGSL 中用 `arrayLength()` 替代 `count`。一个频带值表示线性均方功率，作者可按需转换成 dB。
- **起音**。见[公共事件目录](#公共事件目录)。平台按时序检测实际声响的起音，总强度和低、中、高频贡献均为 0…1。多段可同时贡献，总强度至少等于各频段强度的最大值。此项不提供拍号、速度或乐器分类。只订阅起音时允许使用时域滤波器，毋须为未订阅的频谱另外做 FFT。

#### 人脸

- **拓扑**：`mediapipe-478` 为 MediaPipe Face Landmarker 的 478 点拓扑（前 468 点为面部，后 10 点为虹膜），点序与上游一致。
- **外框** `bounds`：前 468 个点在节点输入中的最小外接矩形。
- **变换** `transform`：把规范人脸模型坐标（厘米）变换到未镜像的右手相机空间，x 向右、y 向上、相机沿 −z 观察。矩阵按行保存、作用于列向量，`p_camera = M × [x,y,z,1]ᵀ`；`M = [sR,t; 0,0,0,1]`，`s > 0` 为均匀缩放，`R` 为纯旋转。坐标与变换来源见 [MediaPipe Face Geometry](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_geometry/protos/face_geometry.proto)。
- **镜像**：`bounds` 与网格点位按本节点输入图像映射；水平镜像时点位 `x′ = 1 − x`，外框 `x′ = 1 − x − width`，深度不变。`transform` 与 `pose` 始终保持未镜像相机空间，不把二维反射写入旋转矩阵。
- **姿态** `pose`：下式是本接口约定，`Rx`、`Ry`、`Rz` 为标准右手主动旋转矩阵，作用顺序从右到左。正 roll 为未镜像画面顺时针，正 yaw 为面朝画面右侧，正 pitch 为抬头。
- **与相机投影一致**：`cameraToImage` 存在时，人脸 `transform` 所在的相机空间与它一致。把规范人脸模型的点经 `transform` 变换、再按 `cameraToImage` 投影，应在刚体拟合的残差内与 `bounds` 和网格点对齐（表情造成的偏差不计）。
- **排序**：按外框面积从大到小，第一张即面积最大的脸；超过 `maximumResults` 的不交付。
- **网格点**：`face.mesh` 每点为 x、y、z、0。x、y 是本节点输入的归一化坐标；z 是相对深度，以头部中心为 0，与 x 同尺度（按输入宽度归一化），越靠近镜头越小。z 沿用 MediaPipe 的约定，方向与相机空间的 z 相反。

```text
R = Rz(−roll) × Rx(−pitch) × Ry(yaw)
A = M 左上 3×3，s = sqrt(Σ A[i,j]² / 3)，R = A / s
c = sqrt(R[2,0]² + R[2,2]²)                       // 下标从 0 开始
c > 10⁻⁶：
  pitch = atan2(−R[2,1], c)
  roll  = atan2(R[0,1], R[1,1])
  yaw   = atan2(−R[2,0], R[2,2])
c ≤ 10⁻⁶：
  pitch = sign(−R[2,1]) × π/2
  yaw   = 0
  roll  = atan2(−R[1,0], R[0,0])
```

`roll`、`yaw` 归一化到 `[−π, π)`，`pitch` 在 `[−π/2, π/2]`。提取姿态时去掉均匀缩放，`transform` 本身保留它；不得交付非均匀缩放、切变或反射矩阵。

#### 文字

声明 `text.raster` 时另写：

| 字段 | 含义 |
| --- | --- |
| `text` | 文字模板，不超过 256 个 Unicode 字符（码点）。可含占位 `{parameter.<id>}`、`{capture.datetime:<LDML 日期格式>}`、`{capture.exif.<字段>}`、`{capture.exif.camera}`、`{capture.location.altitude}`、`{capture.address.city}`、`{capture.address.text}` |
| `font` | 字体 `material` 参数的 `id` |
| `fontSize` | 参数 `id` 或数值：字号（em）占节点输入短边的比例 |
| `locale` | 日期格式与地址名称所用的 BCP 47 语言标签，默认 `en`；拍摄参数的数字不随语言变化 |

- App 用指定字体排一行文字，不换行、不回退到其它字体，字体缺少的字形显示为该字体的缺字符号。贴图宽为排版前进宽度，高为字体的上升高度加下降高度；`G4TextRaster.baseline` 为基线位置。

占位的输出格式如下。数字一律用 ASCII 数字和 `.`，不带单位，单位由模板自行书写，例如 `ISO {capture.exif.iso}`、`{capture.exif.focalLength35mmMM}mm`。

| 占位 | 输出 | 示例 |
| --- | --- | --- |
| `{parameter.<id>}` | 本节点 `text` 参数的当前取值，原样插入；其中的 `{`、`}` 不再解释为占位 | `{parameter.caption}` → `周末出游` |
| `{capture.datetime:<格式>}` | 按 Unicode CLDR 的 LDML 规则与 `locale` 格式化 | `yyyy.MM.dd` → `2026.11.18` |
| `{capture.location.altitude}` | 平均海平面以上海拔，按米四舍五入，允许负值，单位由模板填写 | `−12`（ASCII 字符串为 `-12`） |
| `{capture.exif.iso}` | 四舍五入的整数 | `100` |
| `{capture.exif.exposureSeconds}` | 不超过 0.25 秒时写 `1/N`，`N` 为秒数倒数四舍五入的整数；否则写秒数，最多一位小数，去掉末尾的 `.0` | `1/125`、`0.5`、`2` |
| `{capture.exif.fNumber}` | 一位小数 | `1.8` |
| `{capture.exif.focalLengthMM}`、`{capture.exif.focalLength35mmMM}` | 四舍五入的整数毫米 | `24` |
| `{capture.exif.camera}` | 厂商与型号；型号已含厂商名，或 Apple 设备（如 iPhone、iPad）只写型号 | `iPhone 15 Pro` |
| `{capture.address.city}` | 城市；没有城市时用最近的上级行政区 | `杭州市`、`Hangzhou` |
| `{capture.address.text}` | 区县与城市。`locale` 为中文或日文时按“城市区县”连写，其它语言写成“区县, 城市”；没有区县时只写城市 | `杭州市西湖区`、`Xihu, Hangzhou` |

- 地址由 App 用设备系统的反向地理编码从 `capture.location` 求得，名称语言按 `locale`。每次拍摄只求一次，随拍摄保留，重绘和重试不重新查询。定位不可用或反向地理编码失败时，整项按 `missing` 处理。
- `{{` 与 `}}` 表示字面的 `{` 与 `}`。占位所需的拍摄数据由 App 按模板准备，不需另外声明 `capture.*`。排版结果为空字符串时，该项为就绪的空结果：`size` 为 0，贴图为 1×1、值为 0。
- 模板中不认识的占位导入时拒绝；`{parameter.<id>}` 必须指向本节点的 `text` 参数。参数取值的修改按普通参数生效，从下一帧重新排版。
- 占位所需的数据拿不到时，整项按 `missing` 处理。相机型号与地址只能通过占位使用，不单独交给程序。

#### 拍摄时间与位置

**时间。** 各用途绑定的时刻不同，重绘和重试保持已绑定的值：

| 用途 | `capture.datetime` | `capture.random` |
| --- | --- | --- |
| 取景 | 每帧取当前时钟 | 进入取景时生成；每次受理拍摄后换一组新值 |
| 照片 | 按下快门的时刻 | 沿用快门受理时取景的值，照片与取景所见一致 |
| 导入媒体 | 媒体自带的时间，缺失时不补当前时钟；只有本地时间时，`present` 标明偏移未知；只有绝对时刻、没有偏移时，本地历法字段按 UTC 计算，`utcOffsetSeconds` 为 0，`present` 只标明绝对时刻已知 | 导入时生成一次并保存 |
| 视频 | 录制起点，全程不变 | 沿用录制开始时取景的值，全程不变 |
| Live Photo | 按下快门的时刻；静态照片和动态片段共用 | 沿用快门受理时取景的值，两者共用 |

**位置。** 只在用户已启用且权限允许时提供，节点声明本身不触发权限申请。拿不到时该项为未就绪，节点按 `missing` 处理。

#### 曝光意图

`capture.exposure` 的 `compensationEV` 是拍摄者有意让画面比相机测光亮的档数，负值为更暗。这档曝光已经在像素里。自带测光的节点（例如胶片节点的自动曝光）应只从测光统计中扣除这档曝光，不再把它拉回中灰，使用户调的亮度留在成片中。

| 拍摄方式 | `compensationEV` |
| --- | --- |
| 自动曝光 | 曝光补偿 |
| 手动曝光或曝光锁定 | 当前曝光相对相机测光的偏离（含曝光补偿） |

| 用途 | 取值 |
| --- | --- |
| 取景 | 当前相机状态，随帧更新 |
| 照片、Live Photo | 按下快门时冻结；多帧照片内部切换的曝光不计入 |
| 视频 | 录制起点冻结，录制中途的调整不计入 |
| 导入媒体 | 媒体 EXIF 的曝光补偿；缺失时为未就绪 |

`renderedLuminance` 是相机自己渲染的同一张照片在**配方入口对应的取景范围**内的显示亮度中位数：线性 Display P3 亮度，范围 0…1。相机渲染按实际曝光进行，已含拍摄者的曝光意图与系统影调。只在照片用途、源文件为 RAW 且可以对应取景范围时提供（`present` 含 2）。`compensationEV` 和 `renderedLuminance` 都缺时，`capture.exposure` 未就绪。

自带测光的节点可用它把成片亮度对齐相机渲染。相机渲染已经包含曝光意图。有这项参考时按像素实际记录的拍摄曝光测量，缺少时从测光值中扣除 `compensationEV`。

`recipe.rawExposure` 是当前照片 RAW 的显影曝光相对解码器原始值的实际偏移。`renderedLuminance` 不含这项配方调值。节点有意保留显影时的曝光调整时，可从场景线性测光统计中扣除这项 EV，再把求得的自动曝光增益应用到已显影的原像素。显影停用或当前执行来自系统照片或动态来源时，该数据未就绪。

#### 画面来源

`capture.source` 描述配方入口画面来自什么来源，供需要分辨“截顶的白”与“真实高光”的节点使用，例如把系统画面里截在白点的光源还原为更亮的光源。进入配方后，前序节点可能改变亮度、色域或截顶位置。

`image.inputDomain` 描述本节点执行时实际收到的画面。宿主在前序节点和自动参考域桥接完成后填入，直通的节点维持上一步的域。WGSL 与 C 头文件共用具名结构 `G4ImageInputDomain`（`available` 为就绪标记，`sceneReferred` 为场景参考标记：1 场景参考，0 显示参考，后两字保留）。需根据当前像素选择测光或高光公式的节点读这一项。入口来源的原色、截顶电平仍可供处理原始显示画面时参考。

| 字段 | 取值 |
| --- | --- |
| `signal` | 1：SDR 显示参考，颜色在来源原色中截在 `whiteLevel`（`system` 照片，sRGB、P3 取景与视频）。2：HDR 显示参考，截在 `whiteLevel`（预留给后续 HDR 视频来源）。3：场景参考，没有已知的截顶电平（RAW、Log） |
| `primaries` | 来源原色：0 未知，1 BT.709／sRGB，2 Display P3，3 BT.2020。场景参考为 0 |
| `whiteLevel` | 来源截顶处在工作空间中的线性值：SDR 为 1；场景参考为 0；HDR 显示参考来源按标称峰值相对 SDR 参考白填写 |

- 取景按当前帧的实际来源；照片、Live Photo、视频按本次执行的实际来源；导入媒体按已核验的原件来源。
- SDR 来源的原色以实际原件为准：普通照片读嵌入的色彩配置，读不出时为 0。原色为 0 时，节点应按同时能识别 sRGB 与 P3 截顶的方式判断，例如换到 BT.709 原色后看最大通道是否达到 `whiteLevel`：P3 截顶的颜色在 BT.709 中至少有一个通道不低于 1。转换矩阵各行之和为 1，截顶颜色转换后可能恰好落在 1 附近，比较时应留出约 10⁻⁴ 的相对容差。

#### 画面方向

`image.presentation` 给出观看方向的下向量，由宿主用摆正画面的正交变换映射到本节点输入平面。它独立于配方后续节点的效果。动态取景使用当前拍摄方向，录像与 Live Photo 使用采集受理时冻结的输出方向和镜像，导入媒体使用已知的输出方向。方向未知时按未就绪交付。

就绪时 `down` 为恰沿一条输入画面轴的单位向量，x 向右、y 向下；输入已摆正时为 `(0, 1)`，不可用时 `available` 为 0。它随帧交付，变化不重置传感器平面的节点状态。

#### 输出余量

`image.headroom` 给出本次渲染的目标线性峰值相对 SDR 参考白（`1.0`）的倍率，供宿主标准参考域桥接、胶片、LUT 等需要知道目标动态范围上限的变换与节点使用。

- SDR 渲染（取景、视频、Live Photo、导入媒体以及照片的 SDR 基图遍）交付 `available = 1`、`headroom = 1.0`。
- 照片 HDR 备选遍交付 `available = 1`、`headroom > 1.0`（为本拍选定的目标余量，上限不超过宿主交付上限）。
- `available = 0` 或 `headroom <= 1.0` 时，节点必须按 SDR（`1.0`）执行，与未声明该输入时保持一致。
- 在 `headroom > 1.0` 时，节点在 `headroom = 1.0` 下的结果线性峰值不超过 `0.80` 的像素，输出必须与 `headroom = 1.0` 逐位相同。其余像素可向目标余量延展，结果对输入连续、单调，不超过 `headroom`。
- 延展量只能来自输入中真实超出 SDR 的高光：显示参考输入看超过参考白的部分，场景参考输入看高于场景白的亮度。输入在 SDR 范围内的显示参考像素不得被推高。
- 官方节点的做法可供参照：先照常算出 SDR 结果，再乘一个高光增益。增益在结果峰值 0.8 至 1.0 之间按 smoothstep 渐入。显示参考输入的增益取输入峰值超过参考白的倍率；场景参考输入的增益从中灰之上 4.5 档起，每档场景亮度对应 0.6 档输出，起点处以 1 档宽的二次过渡平滑接入。乘积超过 `(1 + headroom) / 2` 后以 C¹ 软上限渐近 `headroom`。各节点采用同一条规律时，逆向与正向变换在 HDR 备选遍里互逆，串接后保持源图自己的高光余量。

#### 方位与海拔

`device.heading` 为设备自然竖屏参考方向在水平面上的罗盘方位（与系统竖屏罗盘一致：平放时取顶部投影，竖持拍摄时平滑过渡为机背法向投影），顺时针为正，真北与磁北的角度范围为 [0, 360)，精度为非负的角误差估计（度）。各自按 `present` 给出。只有有效的真北或磁北方向才使整项可用，缺失的真北不能用磁北代替。镜像、相机前后置和画面旋转不改变此物理参考方向。实拍按源帧冻结，素材没有记录时按缺失处理。`capture.location.altitudeMeters` 以平均海平面为基准，允许负值。只有已知这一垂直基准和相应字段时才置位；定位的水平与垂直精度分别记录。

#### 相机状态

`camera.state` 是拍摄时宿主所知的相机状态，各用途都可提供；`capture.exif` 只是照片文件记录的拍摄参数。照片用途的曝光类字段取照片的实际拍摄参数，与 `capture.exif` 一致。`present` 标明哪些字段存在，`position` 为机位（`G4_CAMERA_*`）；机位为 `G4_CAMERA_UNKNOWN` 且 `present` 为 0 时整项按未就绪交付。

- `flashMode` 是拍照闪光的已知设置（0 关闭、1 开启、2 自动），`torchActive` 是这一帧持续照明是否实际亮起（0／1）。照片文件的 `capture.exif.flashFired` 取 EXIF Flash 的 bit 0，缺少 EXIF 标记时该字段缺失。
- `zoomFactor` 为等效变焦倍数：同一机位广角主摄的全幅视场与本节点输入视场之比（按线性尺寸），已含镜头切换、采集裁切与软件变焦，与 `cameraToImage` 推出的视场一致；没有 `cameraToImage` 时仍可存在。`iso`、`exposureSeconds`、`fNumber` 为实际曝光参数。
- **白平衡** `whiteBalanceKelvin`、`whiteBalanceTint`：相机白平衡所校正的光源，用相关色温（K）与 Duv（CIE 1960 UCS 中到普朗克轨迹的有符号距离，正值偏绿）表示。App 由相机实际使用的白平衡增益求出该光源的 CIE 1931 xy 色度，再按 Ohno（2014）的方法换算为相关色温与 Duv；相机界面上的「色调」读数不是 Duv，不直接填入。白平衡说明相机按什么光源校正了画面，供胶片等需要还原场景光源的效果使用。
- **相机投影** `cameraToImage`：相机空间中镜头前方的点 `(x, y, z)`（z < 0）先取针孔坐标 `(X, Y) = (x / −z, y / −z)`，再按 `u = r0.x·X + r0.y·Y + r0.z`、`v = r1.x·X + r1.y·Y + r1.z` 得到本节点输入的归一化坐标。它已计入镜头内参、采集裁切、软件变焦、画面镜像及前序节点的 `affine` 几何；视场角可由它推出。图像 v 向下、相机 Y 向上，因此未镜像时线性部分的行列式为负，为正表示画面经过镜像。投影按已校正畸变的画面描述，不计入镜头畸变。
  - 来源：有逐帧镜头内参时按内参给出；照片没有内参时，App 可按 35 mm 等效焦距推出焦距、以画面中心为主点给出近似投影，误差与按等效焦距估算视场相当。
  - 不存在的情况：前序有 `warp` 节点；采集开启了防抖（防抖逐帧变换画面，等同 `warp`）；既没有内参也没有等效焦距。
- **对焦兴趣点** `focusPoint`：用户点按对焦的位置；未点按时为相机默认的兴趣点，通常是画面中心。移轴、虚化、暗角等效果可用它定中心。经裁切后可能落在 0…1 之外。前序有 `warp` 节点时不存在。
- 相机不提供可靠的对焦距离（镜头位置读数不对应物理距离，且因机型而异），本结构不含对焦距离；需要合焦平面的效果用 `focusPoint` 处的 `depth.map` 取值。
- 视频与动态片段逐帧记录，录制中的变焦、对焦、曝光与白平衡变化如实反映。

#### 设备转动

三维量都在[相机空间](#用语)中表示，不随画面镜像；投影到本节点输入画面时用 `camera.state` 的 `cameraToImage`，镜像已含在其中。二维的 `device.gravity` 与 `device.acceleration` 仍按画面平面表示。

- 姿态的参考坐标系：z 竖直向上，x、y 水平；x 的朝向在同一源流内固定，但不指定。节点不得跨源流比较姿态。
- 向量按 `v_相机 = q · v_参考 · q⁻¹` 换算。相机空间中的三维重力方向为 `q · (0, 0, −1) · q⁻¹`，手机平放时仍然有效。
- 角速度与姿态是设备的物理转动，不随采集防抖变化；开启防抖时，画面内容的运动比设备转动小，需要画面中实际运动的效果用 `motion.vectors`。

#### 深度

- **度量深度**（`kind` 为 `G4_DEPTH_METRIC`）：r 为景物沿相机光轴到相机的距离，单位米。
- **相对逆深度**（`kind` 为 `G4_DEPTH_RELATIVE`）：r 在 0…1 之间，越大越近；只保证同一结果内的远近次序，不同帧之间尺度可以不同。
- g 为置信度，0…1，提供者不给出时为 1；在头发、透明物体等边缘偏低，供虚化等效果减轻边缘错误。无效像素的 r 与 g 都为 0。
- 声明时可写 `depthKind`，只用于 `depth.map`，可选：`metric` 只接受度量深度，拿不到时按 `missing` 处理；`any`（默认）两种都接受，节点按 `kind` 分别处理；其它取值拒绝制包与导入。全部像素无效（r、g 都为 0）时为空结果，按 `empty` 处理。
- 深度与蒙版一样在几何锚点上分析并映射到本节点输入，取景复用较早源帧时同样先对齐到本帧。获取方式由宿主按设备能力决定，不进入数据。

#### 天空蒙版

- r 为天空的线性覆盖率，包括云、太阳和天空中的光晕；挡在天空前的建筑、树木、电线等，以及水面、玻璃幕墙、车窗等镜面反射中的天空倒影均不计入，枝叶缝隙按透出的天空给出部分覆盖。
- 布局、坐标映射与取景对齐规则同其它蒙版；与人物、前景、皮肤蒙版的覆盖目标不同，不得互换。

#### 运动矢量

- 参照帧是同一源流中前一个已处理的源帧；照片用途为快门源帧之前最近一个已处理的取景帧；动态片段首帧没有可用参照帧时为未就绪。r、g 为本帧该处的景物在参照帧中的位置减去其在本帧中的位置，两者都按本帧的前序几何换算到本节点输入的归一化坐标：本帧坐标加上位移即为参照帧中的采样位置，速度为 `−位移 / deltaSeconds`。
- 位移是配方入口画面上的总运动，包含手持或转动相机造成的运动和景物自身的运动。采集开启防抖时，按防抖后的画面计算，手持抖动大部分已被抵消。
- b 为置信度，0…1，提供者不给出时为 1；遮挡、新出现的区域与无纹理区域偏低。a 为 0。
- 运动矢量在几何锚点上计算，只来自本帧与参照帧，不复用较早源帧的结果，`maximumAgeMilliseconds` 对它不适用。源流首帧或没有参照帧时为未就绪。

### 公共事件目录

事件只交给 `advance`。节点在 `capabilities` 中声明 `touch`、`device.shake` 或 `audio.onset`，通常写 `missing: "omit"`。只交付当前用途启用的事件类型。这些事件共用 `G4EventHeader` 和 `G4Event` 数组，每条 48 字节，读取方按 `eventSize` 跨到下一条，跳过不认识的 `kind`。每条事件带起止时刻 `startTime`、`endTime`，与帧信息的 `time` 同一时基。

`touch` 的 `kind` 为 `G4_EVENT_TOUCH`，最多同时交付五个真实触点。开始时取得一个 0…4 的空闲 `pointer`，到同一触点的结束或取消前保持不变。超过五指的额外按下忽略到该指抬起。只有一次新的真实按下才可复用空槽。坐标相对该节点的输入图像归一化，左上为原点，x 向右、y 向下。显示留白、方向、镜像、裁切以及从本节点起（含本节点）各节点的 `affine` 几何已由 App 逆映射；这些节点中 `warp` 的形变不参与映射。映射后落在节点输入范围外的触点（例如落在其后节点加的边框上）照常交付，坐标可小于 0 或大于 1，由节点自行处理。

录像与 Live Photo 采集时，App 按触点在取景画面中相对路线输出的归一化坐标冻结事件。成片时，按成片路线中从本节点起各节点的 `affine` 几何重新映射；成片路线中声明 `touch` 的每个实例都使用这批冻结事件，包括不在取景路线中的实例。导入媒体后，视频与 Live Photo 动态路线的 `touch` 按缺失策略执行；照片路线交付就绪的空事件列表。

`touch` 的每条事件是一段轨迹，包含阶段（开始、移动、结束、取消）、触点编号、压力与起止坐标。开始事件的起点与终点都是按下位置；结束与取消事件的起点与终点都是最后位置，压力为 0。压力为 0…1，设备不提供压力时按住期间为 1。开始、结束与取消事件的起止时刻相同；移动事件的起止时刻可用于计算划动速度。`reset` 为 1 时，先结束所有旧触点。节点收到结束或取消时必须停止对应的持续效果。

`audio.onset` 的 `kind` 为 `G4_EVENT_AUDIO_ONSET`（3）。`startTime` 是起音时刻，`endTime` 是确认时刻，按确认时刻绑定到首个适用源帧。`magnitude` 为总强度，`start.x`、`start.y`、`end.x` 分别是低、中、高频强度。其余字段写零。每个可区分的起音交付一次，同一帧可包含多条；无起音时事件数为零。只供有状态的取景和视频计划声明，照片读取已提交的运动状态。

`device.shake` 的 `kind` 为 `G4_EVENT_SHAKE`；`startTime`、`endTime` 为识别窗口，`magnitude` 为窗口内去重力加速度模长的峰值（g），其余字段为 0，节点可按 `magnitude` 自定更高的触发门槛。仅有状态的取景或视频计划可启用，用于需要保留触发帧和后续状态的效果。宿主按真实传感器采样时间识别明显的摇晃，一次连续摇晃只识别一次，各平台识别标准一致。每次识别绑定到下一张适用的真实源帧，宿主优先处理该帧，不因跳帧丢失事件。录像与 Live Photo 沿用源帧上冻结的事件。没有传感器记录的导入素材按缺失策略执行。程序可以按自身状态选择是否接受事件。

触摸需求被关闭、触摸通道失效或重新启用时，每个受影响的活动运行上下文在下一次 `advance` 收到 `reset = 1`，先结束旧按住；尚不执行时保留此标记，直到恢复或上下文结束。停用期间的事件不补发，重新启用后等待新的真实开始。声音单独中断时，缺口由声音输入标记，已交付的触点继续按各自的生命周期推进。

照片用途可以启用 `touch`，不能启用 `device.shake` 或 `audio.onset`。照片用途的 `touch` 视为就绪、不按 `missing` 处理，但不含事件：照片计划执行 `advance` 时，事件头的 `count` 恒为 0。

编辑控件和编辑手势写回作者参数，不作为事件再发一次。

## 宿主标准参考域桥接

宿主按[颜色参考域与宿主自动桥接](recipe-guide.md#输入与输出)隐式插入 `scene ↔ display` 桥接。各平台采用同一公式逐像素计算。输入和输出均为扩展线性 Rec.2020／D65 预乘 RGBA Float32。Alpha ≤ 0 时输出全 0。计算在线性 Display P3／D65 中进行，结果再换回 Rec.2020。

- **色域压缩（正向）／解压缩（逆向）**：ACES 1.3 Reference Gamut Compression，阈值 `(0.8, 0.8, 0.8)`、上限 `(1.3266, 1.0619, 1.0183)`、幂 `1.2`（逆向距离比夹在 `[0, 0.999]`）。
- **正向（`scene → display`）**：曲线参数 `(k·grey, q, s, white·grey) = (0.32434242963790894, 1.710465908050537, 1.048638105392456, 11.520000457763672)`（中灰 0.18、中灰对数斜率 1.1、白点 +6 EV）。先做 RGC，再以 P3 最大通道 `n` 为范数算 $y = \min(s \cdot (n/(n + k \cdot \text{grey}))^q, 1)$（$n \ge \text{white}\cdot\text{grey}$ 取 1，$n \le 0$ 取 0），同比缩放后对 $y > 0.75$ 以 $m = ((y - 0.75)/0.25)^2$ 向中性灰 `(y, y, y)` 混合；照片 HDR 备选遍（`headroom > 1`）按[输出余量](#输出余量)的场景高光增益与软上限公式延展至目标余量。
- **逆向（`display → scene`）**：曲线参数 `(0.3980770409107208, 1.597391128540039, 1.1606245040893555, 4.072935104370117)`（中灰 0.18、斜率 1.1、白点 +4.5 EV = 场景高光增益起点 `4.072935`）。输入夹在 `[0, headroom]`，范数 $n \le 10^{-7}$ 归零；$n \le 1$ 或 `headroom <= 1` 时按曲线解析求逆（SDR 与 HDR 两遍逐位一致）；`headroom > 1` 且 $n > 1$ 时以 O(1) 闭式解析逆反解上述软上限与场景高光增益（场景上限中灰之上 12.5 档），同比缩放后做 RGC 解析逆。
- 宿主应优先将相邻的隐式桥接步与颜色节点融合执行；隐式桥接不计入路线节点数上限。

## GPU 程序

GPU 程序是 WGSL 计算着色器的入口函数。`@workgroup_size` 由程序以字面量指定，不得使用 `override`。

- 节点清单的 `programs.<程序名>.source` 按每个 GPU 程序分别计算。制包时先把该程序选用的共用 WGSL 模块按制包顺序拼在节点自己的 WGSL 前面。对所得完整 UTF-8 字节串取长度和 SHA-256，分别写入 `bytes` 和 `sha256`。注释、空白和拼接时加入的换行都计入。未使用共用模块时，直接对该程序的 WGSL 源码字节计算。
- 计算完 `source` 后，编译时才在上述字节串前加上对应级别的 ABI 布局文件和分隔换行。第三方节点包保存作者的 WGSL，由 App 导入时拼接并编译。布局文件的摘要单独记录在平台构建的 `toolchain.abi` 中。
- 作者源码中的标识符不得以 `G4`、`g4_` 或 `G4_` 开头。
- 源码按下文[绑定](#绑定)声明用到的资源；未使用的槽位可以不声明，槽位编号不因此改变。

### 调度

- 输出贴图一律按整图绑定。`dispatch` 为 `"pixel"` 时，`@workgroup_size` 的 z 必须为 1；App 按本次写入区域 `outputExtent` 向上取整调度；程序写入 `outputOrigin + global_invocation_id.xy`，并且必须检查 `global_invocation_id.xy < outputExtent`。使用 `var<workgroup>` 与 `workgroupBarrier()` 时，**不得在任何 `workgroupBarrier()` 之前对越界线程提前 `return`**，须让整个工作组共同到达屏障后再在写出前做边界判断，以免图像尺寸不是工作组整数倍时引发 GPU 死锁。
- `dispatch` 为 `"row"` 时，`@workgroup_size` 必须为 `(N, 1, 1)`；App 调度 `ceil(输出高度 / N) × 1 × 1`，行号为 `global_invocation_id.x`，程序必须检查行号小于输出高度。按行步骤只有输出高度个调用，耗时由最慢的一行决定，只用于前后依赖的递推；逐像素可算的工作放在 `pixel` 步骤。

### 绑定

绑定槽位由清单决定，不随源码是否声明而变化：

| 组 | 绑定 |
| --- | --- |
| `@group(0)` | `0` `var<uniform> frame: G4Frame`；`1` `var<storage, read> params: array<f32>`；`2` 输出 `texture_storage_2d<格式, write>`；`3` 最近邻、边缘夹取的 `sampler`；`4` 线性、边缘夹取的 `sampler`。`5` 及以上留给以后的级别 |
| `@group(1)` | `0` `var<storage, read> regions: array<G4Region>`；从 `1` 起依次为步骤 `inputs` 中的图像（`input`、`temp.*`、`history.*`），`texture_2d<f32>` |
| `@group(2)` | 从 `0` 起依次为程序 `parameters` 中的 `material`；字体不占槽位 |
| `@group(3)` | 按步骤 `inputs` 中的 `data.*`、`advance.*` 和 `analyze.*` 统一计序，第 k 项（从 0 起）在 `@binding(2k)` 绑定其 `var<storage, read>` 缓冲。只有带贴图的 `data.*` 占用 `@binding(2k + 1)` |

- `regions` 为步骤 `inputs` 中的每个图像各提供一项：所绑定贴图在该资源整图中的原点与整图尺寸。整图绑定的图像原点为 0。材料与 data 贴图没有对应项，需要时用 `g4_whole` 构造。
- `params` 按程序 `parameters` 的顺序排列有数值表示的参数，编码见[参数](#参数)。
- 缓冲至少绑定 16 字节，多出部分为 0；没有参数或图像时也照此绑定。
- 节点之间交换的图像（`input`）与 `rgba32float`、`r32float` 的 `temp`、`history` 不可线性过滤，需要插值时使用 `g4_bilinear`。`rgba16float` 的 `temp` 与 `history` 可使用 `@group(0) @binding(4)` 的线性采样器做硬件线性过滤（`textureSampleLevel`）：整图绑定的资源（`history`、声明了 `size` 的 `temp`，以及 `reads` 为 `"whole"` 的步骤）可直接使用整图归一化坐标；按区域绑定的 `temp`（未声明 `size` 且步骤可分块）须先按对应 `regions` 项换算到所绑定贴图的局部归一化坐标并在 `reads` 范围内采样，否则改用 `g4_bilinear`。在某槽位上使用线性采样的 GPU 程序，其所有步骤与用途绑定到该槽位的贴图都必须可线性过滤。
- 同一 GPU 程序在所有步骤与用途中的绑定布局必须一致，各组槽位的数量、顺序、资源绑定类型、缓冲结构及输出存储格式相同。资源名称、输入图像尺寸及兼容的采样贴图像素格式可以不同。制包和导入时拒绝不一致的布局。需要不同布局时定义不同程序。

### 材料

`material` 参数用 `kind` 声明绑定方式，`accept` 是该种类允许的扩展名：

| `kind` | 扩展名 | 绑定 | 解码 |
| --- | --- | --- | --- |
| `image` | `.png`、`.jpg`、`.jpeg`、`.webp` | `texture_2d<f32>`，rgba16float，可线性过滤 | 应用方向；按嵌入的 ICC 或 cICP 转换到工作颜色域，没有时按 sRGB；Alpha 预乘 |
| `numericImage` | `.png` | `texture_2d<f32>`，rgba32float，纯灰度也可用 r32float，不可线性过滤 | 不应用方向与颜色转换；按 `值 / (2^位深 − 1)` 归一化。灰度写入 r，灰度加 Alpha 写入 r 与 a，RGB／RGBA 按通道写入；缺少的颜色通道为 0、Alpha 为 1；不接受调色板图 |
| `lut3d` | `.cube`、`.png` | `texture_3d<f32>`，rgba16float，可线性过滤 | 3D LUT，网格边长 `N` 为 2…65；解码及 PNG 排布规则见下文 |
| `buffer` | `.f32` | `var<storage, read> array<f32>` | 小端 f32 原始数组，长度为 4 的倍数，不超过 64 MiB |
| `font` | `.ttf`、`.otf` | 不绑定 | 供 `text.raster` 排版；不支持字体集合 |

WASM 程序的 `parameters` 可以列出声明 `runWhenUnselected: true` 的用户照片，收到的只有是否选图的标记。

[索引材料](node-guide.md#参数与控件)占用一个同类型的 GPU 材料槽。在使用该槽的每个 GPU 步骤，宿主读取 `default.index` 所指的数值，只解码、上传并绑定 `items[index]`，沿用该用途的材料解码规则。节点导入时核对全部候选引用。普通切换复用已登记的文件和可用的 GPU 资源。索引来自同节点的 `choice`（取 `code`）、`integer`，或本计划的 `prepare`／`advance` 标量输出。参数的全部可取值须落在零基索引范围内。运行时索引须为有限整数且满足 `0 ≤ index < items.length`；非法值使本帧执行失败。照片继承快门检查点已有的 `advance` 输出。无检查点的导入媒体从零状态推进，见[状态时序](#状态时序)。

用户照片参数的 `"unselected"` 取值由宿主处理。任一未选照片未声明 `runWhenUnselected: true` 时，宿主直接交还节点输入，不调用 prepare、advance 或 GPU 程序。声明为 `true` 的未选照片按参数顺序传标记 0 给程序，GPU 材料槽绑定全零的 1×1 RGBA16F 占位贴图。程序应按标记或推进结果使用当前输入等实际来源。选图后正常绑定材料，标记为 1，已选引用失效或解码失败仍报错。

#### 3D LUT

- 照片用途绑定原网格。取景、视频（含 Live Photo 动态段及由视频派生的关键照片）用途中 `N` 大于 33 的表由宿主按四面体插值重采样为 33³ 后绑定；`N − 1` 为 32 的倍数时（如 65³）结果就是原格点的抽取。程序须按 `textureDimensions` 取实际边长，不得假定绑定尺寸等于原表 `N`。半精度有限范围检查与样本极值始终按原表计算，各用途结论一致。
- `.cube` 只接受 3D 表，`LUT_3D_SIZE` 为 `N`；不支持 1D 表或非默认的 `DOMAIN_MIN`／`DOMAIN_MAX`。
- `.png` 按文件引用中的 `layout` 解码。节点参数的默认值为 `{"path":"materials/film.png","layout":"squareTiles"}`；配方参数值为 `{"package":"recipe","path":"materials/film.png","layout":"squareTiles"}`，也可以引用 `package: "node"`。
- `layout` 仅在 `kind: "lut3d"` 且引用 `.png` 时必填，取值见下表；缺失、未知或与尺寸不符均拒绝制包和导入。替换文件必须重新声明，不继承默认值的排布。`.cube` 和其它材料不得写 `layout`。
- 两种文件都还原为 `N³` 个 RGB 数值样本：输入网格坐标为 `(r,g,b)/(N−1)`，贴图坐标 `x=r`、`y=g`、`z=b`，Alpha 为 1，r 变化最快。解码时拒绝量化到 `rgba16float` 后成为非有限值的样本。输入输出颜色域及实际采样由节点程序负责。

#### PNG LUT 排布

`r`、`g`、`b` 是输入网格的整数索引，范围为 `0…N−1`，不是 PNG 像素中保存的 RGB 值。`W`、`H` 为 PNG 原始宽高；左上角为 `(0,0)`，x 向右、y 向下。`mod` 为余数，`floor` 为向下取整。

| `layout` | 网格与图片尺寸 | 对应样本的像素 `(x,y)` |
| --- | --- | --- |
| `horizontalStrip` | `N=2…65`；`W=N²`、`H=N` | `(bN+r, g)` |
| `verticalStrip` | `N=2…65`；`W=N`、`H=N²` | `(r, bN+g)` |
| `hald` | 整数 `L=2…8`；`N=L²`、`W=H=L³` | `i=r+Ng+N²b`；`(i mod W, floor(i/W))` |
| `squareTiles` | 同上，切片列数 `C=L` | `((b mod C)N+r, floor(b/C)N+g)` |

Hald 将整张颜色表按 r 最快的顺序连续铺入图片；方形切片把每个 b 层按 r 横、g 纵放成方块，再逐行排列。`512×512` 同时符合 `hald` 与 `squareTiles`，两者都是 `64³` 网格但像素顺序不同；不得依据尺寸、文件名或外观猜测排布。

#### PNG LUT 校验

- 必须是有效的静态 PNG，原始 IHDR 位深为 8 或 16、颜色类型为 RGB（2）或 RGBA（6）。不接受灰度、调色板、`tRNS` 透明键或 APNG 动画块；不得先转 RGB 后再通过校验。
- 按声明的排布核对原始尺寸，必须恰好容纳 `N³` 个样本。RGBA 的每个 Alpha 样本必须是该位深最大值，不允许透明或半透明。
- 保留源位深的整数样本，RGB 按 `v/(2^d−1)` 归一化为 f32，`d` 为原始位深；不得先把 16 位降为 8 位。随后按绑定格式 rgba16float 保存到 3D 贴图，此时按 f16 舍入；16 位 PNG 的精度高于 f16，保留源位深只保证不经过 8 位量化。
- 忽略 ICC、sRGB、gAMA、cICP 及方向等显示元数据，不做颜色转换、Gamma 变换、预乘、翻转、旋转或重采样。损坏或无法原样解码的文件报错，不换用其它排布或默认 LUT。

节点 `lut3d` 参数默认值与配方中四种 PNG 排布的引用写法示意：

```jsonc
// 节点参数定义（default 选 hald 为例）
{
  "id": "lut", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
  "default": {"path": "materials/hald.png", "layout": "hald"},
  "control": {"type": "file", "title": "lut.title"}
}

// 配方参数值：按图片实际排布填写 layout（horizontalStrip / verticalStrip / hald / squareTiles）
{"package": "recipe", "path": "materials/film.png", "layout": "squareTiles"}
```

### 平台构建

GPU 程序的编译结果放在节点包的 `builds/<target>/` 中，见[平台构建](node-guide.md#平台构建)。平台构建由制包工具从 WGSL 生成并核对；外部导入的节点由 App 在导入时从包内 `shaders/` 编译，见[GPU 程序编译](node-guide.md#gpu-程序编译)。两者遵循本节的同一套规则，作者只写 WGSL，不手写各平台的编译结果或绑定映射。

| `target` | 编译结果 |
| --- | --- |
| `metal-ios`、`metal-macos` | metallib，函数名与 WGSL 入口同名 |
| `vulkan` | SPIR-V 1.3（Vulkan 1.1），入口与 WGSL 同名 |

- 制包工具与 App 的编译都关闭快速数学（fast math），保留 IEEE 754 的无穷与 NaN 行为。GPU 结果在不同设备间不保证逐位一致。
- 构建的 `toolchain.abi` 记录布局文件规范化文本的 SHA-256。计算时把每段注释替换为一个空格，连续空白合并为一个空格，再去掉首尾空白。增删标点旁的空格也可能改变摘要。App 只加载该值与自己所支持级别一致的构建。
- Metal 平台保留私有缓冲槽 `30`，供编译器生成的运行时尾数组长度表使用。`build.json` 中每个 Metal 程序的 `storageLengthSlots` 按长度表编码顺序列出对应的 Metal 缓冲槽号（互不重复的整数，0…29，最多 8 项）；App 在该槽绑定与数组等长的小端 `u32` 数组，逐项填入对应槽位实际绑定范围的字节数。`storageLengthSlots` 为空数组时无需绑定私有槽；作者 WGSL 不声明该槽。使用 `var<workgroup>` 的 Metal 程序另在 `build.json` 记录可选字段 `threadgroupMemoryLengths`（最多 31 项，每项为正的 16 字节倍数，总和不超过 16 384 字节），App 按序调用 `setThreadgroupMemoryLength` 绑定各 `threadgroup` 槽位。

### 上限

每一步：

| 项目 | 上限 |
| --- | --- |
| 每个 workgroup 的调用数 | 256。x、y 各不超过 256，z 不超过 64 |
| 工作组共享内存（`var<workgroup>`） | 最多 31 个变量；各变量按平台尺寸向上对齐至 16 字节后总计不超过 16 384 字节（16 KiB） |
| storage buffer（含 `params`、`regions`、`buffer` 材料、`data.*`、`advance.*` 与 `analyze.*` 缓冲） | 8 |
| 采样贴图（图像、材料、data 贴图） | 16 |
| 输出 | 1 |

制包工具静态检查以上上限。App 只在满足这些上限的设备上运行节点。Android 仅支持 Vulkan 1.1 及以上。

每个节点：

| 项目 | 上限 |
| --- | --- |
| 每份执行计划的步骤 | 1…64 |
| `history` | 8 项 |
| `stateBytes` | 16 MiB |
| `advance`／`analyze` 缓冲输出 | 每个程序 6 项，有效数据合计 16 MiB |
| `advance` 读取的 `history` | 合计 131 072 像素 |
| 照片 WASM 步骤（`analyze`）读取的 `temp` | 合计 1 048 576 像素 |
| WASM 线性内存 | 1024 页（64 MiB），见[模块要求](#模块要求) |

`maximumOutputSize` 与 WASM 执行预算由 App 按设备与用途给出，节点按当前调用的 `maximumOutputSize` 适配输出尺寸。ABI 1 未规定跨设备的最低输出尺寸或 WASM 执行预算。

App 按实际用途与尺寸，在执行前检查设备能力与内存预算。超出时按路线执行失败处理，保留已提交状态。分块或作者声明的简化路线仍按各自的尺寸、精度和效果约定执行。

## WASM 程序

### 模块要求

- WebAssembly 2.0 核心特性，不使用线程与原子操作、relaxed SIMD、异常处理、尾调用、memory64、多内存与 GC。
- 不得有任何导入，不得有 start 函数。
- 导出 `memory`，声明上限且不超过 1024 页（64 MiB）；模块通过 `memory.grow` 自行管理用量。
- 一次执行（分配缓冲、写入输入、调用、读取输出）必须使用同一个实例；两次执行之间，App 可以重新实例化模块。跨帧保留的数据只能放在状态缓冲中；状态缓冲初始全为 0。
- 程序不得依赖 NaN 的符号或载荷位，例如不对可能为 NaN 的值做位重解释（`reinterpret`）或 `copysign`。

满足以上要求时，同样的输入在各平台得到逐位相同的结果。WebAssembly 中 NaN 的位模式本身不确定，见 [WebAssembly 数值规则](https://webassembly.github.io/spec/core/exec/numerics.html#nan-propagation)，因此上一条是这一结论的前提。

### 导出与调用顺序

| 导出 | 签名 | 用于 | 说明 |
| --- | --- | --- | --- |
| `frame_ptr` | `(i32) -> i32` | 全部 | 返回可写入 `G4Frame` 的地址 |
| `params_ptr` | `(i32) -> i32` | 全部 | 返回可写入参数的地址，排列与 GPU `params` 相同 |
| `state_ptr` | `(i32) -> i32` | `advance` | 跨帧状态，长度为 `stateBytes` |
| `events_ptr` | `(i32) -> i32` | `advance` | 本帧事件：`G4EventHeader` 加事件；没有事件时 `count` 为 0 |
| `data_ptr` | `(i32) -> i32` | `advance` | `advance.inputs` 中的各项依次写入，各项起点 16 字节对齐，`byteLength` 不含补齐的字节：每项前有 `G4DataItemHeader`；`history` 项随后每像素按其格式的通道数写 f32，行优先，见[推进读取 history](#推进读取-history) |
| `input_ptr` | `(i32) -> i32` | WASM 步骤 | 按 `inputs` 顺序依次写入各图：每像素按其格式的通道数写 f32，行优先，各图起点 16 字节对齐 |
| `output_ptr` | `(i32) -> i32` | 全部 | 返回输出地址；程序按 `outputs` 的顺序每个写一个 f32 |
| `buffer_ptr` | `(i32, i32) -> i32` | 声明 `buffers` 的 `advance` 与 `analyze` | 按声明顺序取得缓冲地址。第一个参数为从 0 起的索引，第二个参数为 `16 + maximumBytes` |
| `prepare`、`advance`、`analyze` | `() -> i32` | 对应阶段；`analyze` 用于照片计划的 WASM 步骤 | 返回 0 表示成功 |

- 必需的导出：每个阶段都要有阶段函数、`frame_ptr` 与 `params_ptr`，声明了 `outputs` 时要有 `output_ptr`；`advance` 在 `stateBytes > 0` 时要有 `state_ptr`，`advance.inputs` 非空时要有 `data_ptr`，该 `advance` 所在计划在任一用途启用了事件时要有 `events_ptr`；WASM 步骤要有 `input_ptr`；声明了 `buffers` 的 `advance` 与 `analyze` 要有 `buffer_ptr`。用不到的导出可以没有；多个计划共用同一个导出了 `events_ptr` 的 `advance` 模块时，在未启用事件的计划中宿主仍须调用 `events_ptr` 并交付合法空头（`count = 0`、`eventSize = 48`、`reset = 0`）。App 按上表从上到下的顺序调用用到的 `*_ptr`。除 `buffer_ptr` 按表传参外，参数为 `max(所需字节数, 16)`。模块返回可容纳请求大小、16 字节对齐的地址，返回 0 表示失败。调用阶段函数后再读取输出，`advance` 返回后从 `state_ptr` 返回的同一地址读回状态。
- App 为一次阶段执行设置可终止的执行预算。其指针导出与阶段函数共用这次预算，额度由宿主按用途确定。耗尽时终止执行，丢弃该阶段未提交的输出与状态。
- 阶段函数返回非 0、触发 trap 或用尽执行预算时，本次执行失败。App 如实报错，并按[推进与提交](#推进与提交)处理本帧。

### 推进缓冲

- `advance` 与 `analyze` 在每个 `buffer_ptr` 返回的位置写完整的 16 字节 `G4AdvanceBufferHeader` 和紧跟的有效数据，保留字段写 0。`byteLength` 为 0 或 16 的倍数，且不超过该项声明的 `maximumBytes`。零长度是一次有效的空输出。
- 宿主检查地址、请求范围和有效长度。越界、对齐或长度错误按该阶段执行失败处理。`analyze` 的缓冲由其后的 GPU 步骤以 `analyze.<id>` 读取，布局与读取方式同下。成功后把头部和有效数据交给 GPU。有效数据按 16 字节分块，节点自定内容布局。WGSL 用 `G4AdvanceBufferHeader` 加 `array<vec4<f32>>` 或 `array<vec4<u32>>` 读取，访问范围以 `byteLength` 为准，超出部分的内容不作保证。
- 同一逻辑帧的步骤、分块、子步、重绘和重试读到的是同一份缓冲内容。

### 推进读取 history

`advance` 可以读取本计划声明的 `history`，用于像素量小、但前后依赖、分支多，GPU 做不好的整图分析，例如轮廓追踪与路径规划。GPU 步骤把分析所需的小图写进 `history`，下一帧由 `advance` 读取并把结果写进缓冲交回 GPU。

- 在 `advance.inputs` 中写 `history.<名字>`，与 `data.<别名>` 可以混排，按列出顺序写入 `data_ptr`。所列 `history` 的像素合计不超过 131 072。
- 读到的是**本运行上下文上一帧提交的内容**，与本帧 GPU 步骤开始时读到的一致；无检查点的首帧为全 0。从检查点接续时读取检查点中的内容。延迟固定为一帧，不可配置。
- 每项先写 `G4DataItemHeader`，`byteLength` 为其后数据的字节数（不含补齐），保留字段为 0；下一项从 16 字节对齐处开始；随后每像素按通道写 f32，行优先。宽高即计划中声明的 `size`，通道数由 `format` 决定：`r32float` 为 1，其余为 4。`rgba16float` 按 IEEE 规则展开为 f32。
- 这不是新状态：`history` 已属于跨帧状态，读取不改变继承、检查点、复用与清零规则。有状态照片有继承来源时读取检查点的 `history`。确实没有来源时首次推进读零 `history`，应继承的检查点缺失时报错。要分析当前照片的小图，可用照片计划中的 WASM 步骤。见[照片与 Live Photo](#照片与-live-photo)。

## 时间与随机种子

**源流**是一次连续的取景，或一个导入的视频或动态片段；导入的静态照片没有源流。切换摄像头、切换拍摄模式、更换配方、改变取景分辨率、App 进入后台后恢复，都开始新的源流；开始或结束录制、修改配方中的参数、转动手机改变拍摄方向不开始新的源流，转屏时各输入平面的状态行为见[运行上下文与继承](#运行上下文与继承)。新源流的 `time`、`frameIndex` 从 0 开始，状态与 `history` 清零，第一批事件的 `reset` 为 1。

- **`time`**：源帧显示时间减去源流首帧显示时间，单位秒；先以精确的有理数计算差值，再按最近舍入转为 f32。导入视频按应用编辑列表（edit list）后的显示顺序计时。
- **`frameIndex`**：源帧在源流中按显示顺序的序号，从 0 开始；未处理的源帧也计数，因此可以不连续。
- **`advance` 只在当前运行上下文处理的源帧上运行。** `deltaTime` 为距本上下文上一次已提交推进的秒数，超过 0.25 时按 0.25 交付；有继承检查点时从检查点的源帧时刻起算，否则首次为 0。建立录制或 Live Photo 任务不重新编号源帧，也不重置 `time` 与 `seed`。
- **`seed`**：取 SHA-256(`配方 seed` 的 4 字节小端 ‖ 节点实例 `id` 的 UTF-8 ‖ 0x00 ‖ `frameIndex` 的 8 字节小端) 的前 4 字节，按小端解释为 u32。同一源帧的分块、步骤、重绘与重试相同。
- **普通照片的快门源帧**按传感器曝光时间戳选取，使用时间不晚于快门时刻的最近一个已处理取景帧。照片使用它的 `time`、`frameIndex` 与 `seed`。
- **导入照片与静态校样**默认使用第 0 帧，`time` 与 `frameIndex` 为 0。声明了 [`offlineTrigger`](node-guide.md#有状态与动态效果) 的节点先在独立时间线上模拟触发。照片计划读取预演末帧的状态，并沿用该帧的 `time`、`frameIndex` 与 `seed`，重绘时 `deltaTime` 为 0。配方中其他节点仍按各自的来源取帧。

## 状态时序

`advance` 是逐帧推进。`stateBytes > 0` 或 `history` 非空即为有状态节点。`stateBytes` 为 0（或未声明）且 `history` 为空（或未声明）时为无状态节点，其 `advance` 只计算本帧输出。

### 运行上下文与继承

- **状态归属。** 运行上下文是一次取景、录制或媒体处理任务的状态边界，由 App 管理，不写入包。相同节点实例可被多个上下文使用，各自持有状态，互不影响。
- **取景的保存方向改变。** 同一源流中，`time`、`frameIndex` 与逐帧 `seed` 按原时间线延续。有状态实例按其[输入平面](#输入平面)处理这次转向。

  - `upright` 的输入随保存方向转动。实例在新方向的第一帧从零状态与零 `history` 开始，`deltaTime = 0`，第一批事件的 `reset = 1`。
  - `sensor` 的输入保持传感器方向。实例从上一帧已提交的状态与 `history` 继续推进，`deltaTime` 照常计算。单纯转动手机不会触发事件重置。

- **检查点。** 记录某个源帧执行成功后的状态、`history`、`advance` 数值与缓冲输出及源帧时刻和序号。视频和 Live Photo 在采集受理时为成片冻结可继承的起点，即同一源流、同一实例在源片段首帧前最近的检查点。成片在自己的上下文中推进，现场取景状态独立持有。不同交付尺寸不导致归零。
- **跨用途语义。** 有状态节点的状态、`history` 及被其他用途读取的 `advance` 数值与缓冲输出，含义、单位和内容布局必须与用途、交付尺寸无关；尺寸相关数值由各用途自己的 `prepare` 计算。跨用途继承检查点时，在该实例声明的[输入平面](#输入平面)上比较规范化输入几何。在同一方向下，两份输入的镜像状态相同、宽高比相差不超过较小一份的半个像素，即可兼容。几何不兼容的用途须分用不同的有状态实例。执行中遇到不兼容的继承时报错。
- **结果复用。** 宿主可以复用已有的执行结果，但复用不改变结果：节点看到的效果与按本次实际输入重新执行相同。

### 推进与提交

- 每个运行上下文对每个被处理的源帧先运行一次 `advance`（如有），再执行步骤。成功的推进结果连同下一状态暂存；重绘与重试复用它，不再次消费事件。推进本身失败时不产生可复用结果。
- `history` 在一帧开始时读取该上下文上一帧提交的内容；无检查点的初始内容为 0。写入 `history` 的步骤必须是 `"whole"`；同一步读写同一 `history` 时，每次执行（含 `repeat` 的每个子步）读本次执行前的内容，由 App 双缓冲。因此每个子步读上一子步的结果，首个子步读本步之前的内容；后续步骤读取本帧最近一次写入。
- 整帧成功后，一并提交下一状态、`history`、数值与缓冲输出及推进时刻。失败或重绘、重试时，丢弃本帧图像写入，从帧前检查点重做步骤，保留成功的本帧推进缓存。下一帧从已提交状态推进。同一逻辑帧最多提交一次，已提交帧的重绘不改变上下文后续状态。
- `missing: "bypass"` 时输出沿用上游的像素和颜色参考域。宿主从这个实际域安排后续节点和交付所需的桥接。逐帧执行的 `advance` 照常运行，成功后提交推进状态，`history` 沿用上一帧；读取已有检查点的照片仍复用其中的推进结果。若放弃失败帧，其缓存不移给下一帧；下一次推进以 `reset = 1` 结束被中断的交互。

### 照片与 Live Photo

- **有状态照片**读取快门源帧提交后的检查点，不重算其中的 `advance`。照片计划只读该检查点的状态、`history` 及用途无关的 `advance` 数值与缓冲输出，并用自己的 `prepare` 处理照片尺寸；不得写入 `history`。无状态节点则按照片的真实输入计算。
- **确实没有继承来源时**，例如实例从未被推进，才以零状态与零 `history` 执行首次 `advance`，`deltaTime = 0`。导入照片或静态校样中需要 `offlineTrigger` 的节点从零开始预演，再将末帧检查点交给照片计划。其余节点须在首次推进中给出有代表性的画面，见[有状态与动态效果](node-guide.md#有状态与动态效果)。任务应继承的检查点缺失、损坏或不兼容时报错。
- **视频与 Live Photo 的方向**在采集受理时冻结。采集期间的取景与本次成片沿用受理时的保存方向和镜像，各节点仍在各自声明的输入平面执行。期间转动手机不会触发上述取景方向重置。
- **视频与 Live Photo 的动态成片**在采集完成后开始。App 按真实帧序、时间及冻结的起点状态逐帧执行 `advance` 和视频计划。即时设备数据与触摸事件在采集时随源帧冻结；分析结果按同一源帧提供，与采集时的画面一致。新拍 Live Photo 的源片段从快门受理时开始，见[配方成片方式](recipe-guide.md#成片方式)。
- **Live Photo 静态照片**读取动态片段推进到关键帧后提交的检查点。关键帧在新拍时为源片段的首个实际源帧，导入时为原配对素材记录的关键时刻，见[配方成片方式](recipe-guide.md#成片方式)。采集或导入的片段确实没有可继承状态时，从零状态逐帧执行；照片不另起一套动态状态。配方指定了独立的静态照片路线时，该路线中不在动态片段路线里的节点实例没有动态片段的检查点，按上文有状态照片的规则读取快门源帧检查点；没有快门源帧时（如导入素材）从零开始。

### App 的保证

以下由 App 负责，节点无需实现，可以依赖其结果。

- **中断后可接续。** 任务恢复时还原最近提交的检查点及本帧成功的推进缓存，继续原逻辑帧，不重复推进。
- **数据可以复用。** 时间、位置在有效期内复用；分析结果的复用见[节点的声明](#节点的声明)。
- **事件绑定到下一帧。** 每条交付的事件在每个订阅运行上下文的逻辑源帧中消费一次；首次任务重放使用冻结事件，同帧重绘、多步骤和重试不重复消费。每帧最多 128 条事件，触摸优先保留按原顺序排列的开始、结束和取消。每个触点编号每帧最多交付 8 段移动；连续移动可合并，剩余名额不足时可省略移动，不跨按下与抬起合并轨迹。若开始、结束和取消本身已超过本帧剩余名额，或消费方已落后于保留的输入窗口，App 用 `reset` 结束旧触点，从新的真实按下继续。节点按头部的 `count` 读取。
- **推进读到的 history 与 GPU 一致。** `advance` 读取的 `history` 与本帧 GPU 步骤开始时读到的是同一份提交内容，逐像素一致（`rgba16float` 按 IEEE 规则展开为 f32）。
- **结果可复现。** 一次拍摄的时间、随机数、位置、所用运行数据和已受理事件会被保留，或保留能准确重建它们的来源；重绘、重试和任务恢复用原值，不重新查询。配方在任务期间保持只读。
