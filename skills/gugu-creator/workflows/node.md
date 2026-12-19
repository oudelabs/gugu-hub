# 节点开发工作流

[English](node.en.md) · 简体中文

把效果意图变成符合公开规范、可重建、可验证的完整 `.g4n` 节点包。本工作流与规范不一致时以 [节点规范](../references/node-guide.md) 与 [节点运行接口规范](../references/node-interface.md) 为准。

## 快速试拍自制节点

先按[节点封面风格](#节点封面风格)选图。节点与配方同时交付时，分别准备两张封面。

用 **Node cover** 和 **Recipe cover** 导出时，预览器会在下载前清除 JPEG 元数据。如果压缩后仍超过 512 KiB，预览器会提示错误并停止下载。请换一帧导出，发布前按原尺寸检查画质。

制作[转换节点](../references/node-guide.md#转换输入与出口)时，用 `pack_g4.py --prepare` 封装 `.g4n`。按[配方接线](../references/recipe-guide.md#转换节点绑定)绑定输入、出口和后续转换，再用 `--prepare` 封装 `.g4r`。在支持该配置的宿主上分别核对拍摄默认结果和工作区导出。下列快速试拍步骤适用于普通成像节点、纯音频节点和[拍摄辅助节点](../references/node-guide.md#拍摄辅助)。

1. 确定目标画面与关键调值。为已有配方补节点时，写明现有节点做不到的处理或交互。先决定[取景是否需要轻量计划](#先设计取景计划)，再按[规范定义与实现](#3-按规范定义与实现)起草干净的 `package/`，按需要[选择控件](#画面控件选型)。纯 WGSL 优先。有动态准备或跨帧 CPU 状态需求时用 WASM（需支持 `wasm32` 的 LLVM/Clang，可复用 [WASM 头文件](../references/g4_node.h)）。
2. 按需[在浏览器预览与调参](#电脑预览与调参)。想直接抬手试拍时，从 Skill 根目录把这个第三方节点封装成四用途单节点配方：

   ```sh
   python3 scripts/pack_g4.py --wrap-recipe /path/to/package out.g4r
   python3 scripts/g4_check.py out.g4r
   ```

   `--wrap-recipe` 生成 G4 协议级别 2 配方，试拍使用支持 G4 协议级别 2 的目标 App。复现已有样例时，`--prepare` 沿用样例清单声明的级别。

   已有预览导出的参数与封面时，可加 `--params params.json --cover recipe-cover.jpg`。省略 `--params` 时沿用节点默认值。缺封面时封装器会补试拍用过渡封面。公开发布前用真实效果图，并在 `licenses/cover.txt` 写明封面作者、来源和许可。用 `--author` 署名。发布时追加 `--license recipe-terms.txt --cover-notice cover-credit.txt`，两份 UTF-8 文件分别写配方许可和封面来源、作者与许可。保留原节点的署名与许可。发布检查会拒绝试装占位声明。
3. 查看静态报告的 `warnings` 和 `notChecked`，把同一个 `.g4r` [导入手机](recipe.md#手机导入)。只交节点时，改用 `python3 scripts/pack_g4.py --prepare /path/to/package out.g4n`，再运行 `python3 scripts/g4_check.py out.g4n`。按[交付清单](#6-交付发版与下一步)收口。

iOS 支持导入完整 WGSL 源码包。面向 Android 交付时，先核对目标 App 版本对第三方 WGSL 源码的支持。

### 电脑预览与调参

```sh
python3 scripts/preview_g4.py /path/to/package --image test.jpg
```

使用支持 WebGPU 的浏览器，在同一张图上查看编译报错、调参和对比原图。目录模式下保存源码可热重载。预览和制包都拒绝 WGSL `override` 常量。照片使用原始 3D LUT，取景和视频把大于 33³ 的表按[四面体插值](../references/node-interface.md#3d-lut)重采样到 33³。

单帧预览运行 `prepare`，对 `advance` 和照片 WASM 分析的输出填零。因此 `advance` 控制的材料索引取 0，控制的 `repeat` 也取 0，跳过该步骤。后续实际执行的步骤若读取本帧未写入的 `temp`，预览会报出步骤和资源名。请在 GUGU 中核对真实输入、动态状态和完整配方。

点 **Copy parameters** 复制参数，保存为 `params.json`。选了静态叠加图时，用 **Export parameters and overlays** 导出参数与图片。需要视频或 Live Photo 的材料槽保持未选，导入后在 GUGU 中选择。预览能代表当前效果时，用 **Node cover** 下载 640×480 的 `cover.jpg` 并放进草稿的 `media/`，或用 **Recipe cover** 下载 1280×960 的 `recipe-cover.jpg`。

无图像计划的节点保留输入画面。姿势引导挂在取景路线的 `assist` 上，在目标 App 核验入口、停用和成片隔离。事件外放与成片音轨也在 App 核验。

## 节点封面风格

节点封面帮助人从一排小图里认出工具。新节点未指定风格时，默认画一张炭黑底的光学示意图，独立分发的节点也适用。尊重作者选定的画面和已有封面。作者也可以选用准确表现功能的真实输出。只看试稿时单独出图，保留现有包。

1. **选一个动作。** 用一句话说出节点改变了什么，再选最容易看懂的形状。光晕让亮环向外溢光，折射让圆盘的明暗交界错开，孔版套印用两片错位的蓝粉网点圆盘，叠处呈深紫。多帧效果可用同一主体的连续位置表示。
2. **统一构图。** 横向 4:3，炭黑底带轻微颗粒，中心略亮。可从边缘 `#131418`、中心 `#202126` 起笔。主体居中，优先圆盘、圆环或 45° 斜切，整体高度约占画高六成。上方两角给界面按钮留空。波形、曲线和画框按功能取形。
3. **靠材质区分。** 规则网点、随机颗粒、透光叠印要能一眼分开。颜色服务于功能，避免统一加辉光。省去标题、角标、水印、装饰边框和前后对比拼图。字符或日期本身是功能时可作为主体。
4. **先看小图。** 可在 1280×960 绘制后缩到 640×480。与相近节点并排，隐藏名称看 64×48 的轮廓和主要变化，再看原尺寸的细线、颗粒和叠色。小图混淆时先改形状和明暗。按[节点封面规格](../references/node-guide.md#封面)交付，在 `licenses/cover.txt` 记录来源、作者、许可及绘制方式。

示意图只表达功能。用本版真实渲染的样张判断成像，配方封面另选该配方的实际成片。

## 1. 成熟实现与视觉基准先行

1. **选能复现的机制**。按摄影、光学、印刷或信号处理机制找实现。比较实际画面、源代码完整性、参数、跨场景行为、资源预算和许可。光源位置特效与从照片亮点生成效果是不同能力，自建几何或套用框架时注明实际来源。
2. **锁定原版**。记录提交或版本、依赖、素材、预处理、参数和许可。核对代码、示例、纹理与模型的实际权利，分别确认使用及分发授权。原版依赖本轮无法使用的深度、模型或状态时，先判定是否适用，或写明可验证的适配范围。
3. **用同一原件对照**。按阶段呈现原图、当前版本、原版和候选的真实输出。配平方向、裁切、尺寸、颜色、用途、随机种子和模拟暖起，单列无法配平的预设、编码或色调映射差异。先跑原预设或有依据的参数，再选默认值。同一模式跨场景用同一组参数，保留难例和原版失效的样本。
4. **明确移植边界**。先把原计算阶段映射到节点，核对颜色域、alpha、采样、尺度、顺序、材料和必要状态。删减、固定相位、缩小尺寸、轻量取景或替换场景都记录原因、同图差异和损失。性能改进另行对照。
5. **保留可复核材料**。保存实际命令、运行身份、原件摘要和未修饰的输出。拼图仅作索引。原版无法运行时说明缺口，自研节点按创作目标、真实参照和独立公式校样。任务只要求比较时，在隔离环境试跑。

## 2. 建立节点合同

设计记录留在工程里，供实现和验收引用。

补充现有设计记录即可。注明本轮是新效果、原版移植、算法修正还是等价优化，并按[版本规则](../references/g4.md#节点版本号)处理。

| 方面 | 写清楚的内容 |
| --- | --- |
| 效果与身份 | 可观察目标、适用输入、参数用法、已知坏例，原模型版本或自研依据，节点 ID、版本、[功能分类](../references/node-guide.md#身份与分类)、作者、派生来源和适用 `g4Level` |
| 各用途 | 取景、照片、Live Photo、视频分别采用的计划及完整、简化或直通方式。Live Photo 核对静动态配对。把导入照片、视频与 Live Photo 在无传感器、无快门检查点时的效果单列，核对初始画面及工作项真实事件的回放。见[四种用途](../references/node-guide.md#四种用途) |
| 参数与材料 | 稳定 ID、默认与重置、范围与单位、选项编码、文字长度、材料类型、程序编码换算、色样用途和组合效果 |
| 执行与资源 | WGSL 入口、绑定、调度、`reads` 和分块，`prepare`、`advance`、步骤和 WASM 分工，`temp`／`history` 格式、尺寸与持久性、循环和读取上限、中间资源的峰值及帧率目标 |
| 运行输入与状态 | 各用途实际输入与事件、缺失策略、空结果与取景时效、`requiredBy`、方向／裁切与几何映射、`inputPlane`、检查点与转屏接续、`time`、`deltaTime` 和 `seed`。缺失、损坏和提供者失败按各自规则记录 |
| 空间与许可 | 短边相关的尺度、精度目标、包与重建链、WGSL 源、封面、样张、材料和上游的实际来源与许可 |

照片核对本拍原件，设备能力以实际执行为准，运行输入依任务权限提供。拍摄日期、位置、EXIF 和人脸分析仅用于本次执行，测试照片留在校样记录。节点包与配方只保存作品的实际依赖和设计材料。

### 先设计取景计划

1. 写下目标设备、镜头、取景规格和[帧率目标](../references/review-evidence.md#四用途真机与性能指标)。估算常驻 `history`、同时存活的中间图和每帧的采样、迭代与分析开销。轻量方案满足预算时可共用同一计划。
2. 预算吃紧时先单设 `definition.variants.preview`。例如光晕用更小的内部工作图或更少的抽样，合成时保留底图尺寸和按画面短边计算的光晕尺度。`definition.variants.photo` 保留精细算法，Live Photo 动态片段和视频成片使用 `definition.variants.video`。可构建的参照是 GUGU Hub 的 `nodes/spektranode`，它用独立的取景计划计算光晕与其它成像阶段。
3. 记录取景可牺牲的细节与必须保住的观感。预先选定亮点、暗部和人物等校样，固定参数对照光晕尺度、影调、构图与动态行为。有状态节点按[执行阶段](../references/node-guide.md#执行阶段)共用推进逻辑和状态布局。若整条配方仍过重，再[调整配方取景路线](recipe.md#2-五场景覆盖路线与取景性能设计)。

### 颜色、精度与验证

- 沿来源和解码、计算和累加、中间存储和采样、最终编码逐层登记格式、位深、数值范围和类型转换。颜色参数说明原色、白点、传递函数、参照域和 alpha，非 RGB 数据说明单位与范围。分别核对 LUT 编码、DOMAIN、插值与表精度，蒙版以及胶片曝光或密度按各自数值语义处理。
- 节点间交换图像与默认 `temp`／`history` 采用 `rgba16float` 存储、着色器内以 Float32（`f32`）运算；`rgba16float` 的存储舍入无法靠后续 f32 恢复，写出前须保证有限值落在 ±65 504 以内。多帧累积、物理状态、坐标、排序键等需要高精度或非颜色数据的内部槽显式声明 `rgba32float` 或 `r32float`。降低中间精度、尺寸或采样密度前，记录最坏中间量并与 f32 及独立参考对照，单列计算、量化和编码误差，核对串联漂移和资源收益。见[颜色与精度](../references/node-guide.md#颜色与精度)。
- 先定误差公式、门槛和依据。按风险覆盖除零、近零归一化、`log`／`sqrt`、非有限值、阈值和量化，以及近黑、负值、超白、渐变或透明边缘。记录最终文件及原像素问题区，核对默认、边界、枚举、重置和合同约定的零值透传。
- 对照源码重建、实际包与摘要及导入导出往返。用目标设备、系统、App、输入输出规格、效果配置与持续时长定义实拍和性能验收。缺少必需输入、执行器或设备时，记录可验证范围和仍缺的证据。 [校样与复核证据](../references/review-evidence.md)

## 3. 按规范定义与实现

### 源码工程（Source）目录结构

源码仓库只提交源码、小素材、许可与文档；`.g4n` 成品、`.wasm` 编译产物、构建缓存与临时输出放进 `.gitignore`（若向 `gugu-hub` 仓库提 PR，另须遵守单文件 ≤ 1 MiB 门禁，大素材由离线脚本生成或随 Release 分发）。注意 `pack_g4.py --prepare` 会打包目录内全部文件并拒绝隐藏文件或多余工程文件，务必保持包草稿目录干净。按是否需要编译步骤选用下面两种结构：

- **纯 WGSL 节点（推荐默认，零编译器依赖）**：将包内文件隔离在独立草稿目录（如 `package/`），修改后即可热重载预览和直接打包：
  ```text
  my-node/
  ├── README.md                  # 节点说明、参数表、重建命令、Release 包身份与 SHA-256
  ├── LICENSE                    # 节点源码许可全文
  ├── .gitignore                 # 忽略 *.g4n、release-out/、__pycache__/
  └── package/                   # 仅放包内文件，直接传给 preview_g4.py 与 pack_g4.py --prepare
      ├── manifest.json          # 草稿可省略 files 与 WGSL 的 source
      ├── shaders/<程序名>.wgsl   # 每个 GPU 程序的完整 WGSL（不含 ABI 布局头）
      ├── localizations/en.json  # 至少完整提供 defaultLanguage
      ├── materials/             # 按需存放素材（LUT、纹理、数据等）
      ├── media/cover.jpg        # 640×480 无元数据 JPEG 封面
      └── licenses/
          ├── license.txt        # 随包许可全文
          └── cover.txt          # 封面来源、作者与许可说明
  ```
- **带 WASM、共用 WGSL 拼合或离线烘焙的节点**：将工程源码放在 `sources/`，通过 `sources/build.py` 编译 WASM、拼合共用 WGSL 并组装干净临时目录产出 `.g4n`（C／Rust 源码、构建脚本与原始测试素材不打进 `.g4n`）：
  ```text
  my-node/
  ├── README.md
  ├── LICENSE
  ├── cover.jpg                  # 640×480 无元数据封面图
  ├── cover-notice.txt           # 封面来源与许可（构建时写入包内 licenses/cover.txt）
  ├── .gitignore                 # 忽略 *.g4n、*.wasm、release-out/、bake-out/、__pycache__/
  └── sources/
      ├── shaders/               # 可拆 common.wgsl + 各程序着色器，由 build.py 拼成完整 WGSL
      ├── prepare.c              # WASM C 源码（#include "g4_node.h"）
      ├── bake.py                # 可选：离线数据／LUT 烘焙脚本
      └── build.py               # 编译 WASM、组装干净草稿并调用 pack_g4.py --prepare 或产出 .g4n
  ```

### 清单与身份

- 按 [manifest.json](../references/node-guide.md#manifestjson) 写齐必有字段；ID、版本、分类、作者与派生分别见 [ID 格式](../references/g4.md#id-格式)、[节点版本号](../references/g4.md#节点版本号)、[身份与分类](../references/node-guide.md#身份与分类) 和 [派生](../references/g4.md#派生)。
- 节点 ID 不得以 `ai.oude.node.` 开头：这个前缀保留给随 GUGU App 内置的官方节点，外部 `.g4n` 或配方随包节点使用它时 App 整包拒绝。建议用自己的反向域名开头，如 `com.example.film-tone`。
- `.g4n` 无需签名即可自用、试拍和分享；同 ID 的较高版本由接收者手动替换或另存。见[导入时的版本替换](../references/g4.md#导入时的版本替换)。
- 升版按 [升级兼容性](../references/g4.md#升级兼容性) 判断：只改颜色预设及不改变原成片观感的修复／等效优化按补丁；修改参数默认值、调整观感或兼容新增按次版本；参数含义、类型、几何或用途不兼容按主版本。
- 名称、说明、控件标题与选项名称写文案 key，至少提供完整默认语言，见 [文案与多语言](../references/g4.md#文案与多语言)。定名体现实际效果；英文名称、控件、分组与选项用 Title Case、美式拼写，控件标题尽量不超过 20 个字符。

### 参数与控件

- 按 [参数与控件](../references/node-guide.md#参数与控件) 定义：每个参数有稳定 `id`、合法默认值，数值写 `min`／`max` 与 `step`（App 按步长推算读数位数；未写时滑杆连续、读数两位），`unit` 只用规定单位表。
- `choice` 的 `value` 与 `code` 发布后不再改变或复用；配方存 `value`、程序收 `code`，只调整选项顺序属补丁，新增或删除选项属次版本（失效取值由 App 回退为默认值）。
- 用户输入的文字用 `text` 参数，只经 `text.raster` 模板的 `{parameter.<id>}` 使用，不进入程序，见 [文字](../references/node-interface.md#文字)。
- 材料按 `kind` 声明绑定方式，PNG LUT 引用必须写 `layout`，见 [材料](../references/node-interface.md#材料) 与 [PNG LUT 排布](../references/node-interface.md#png-lut-排布)。3D LUT 节点用两个 `choice` 参数选两端编码时，在参数上写 `encodings` 并核对可解码区间，见 [LUT 编码声明](../references/node-guide.md#lut-编码声明)。
- 带 `control` 的 `kind: "image"` 材料为用户照片，默认值写 `"unselected"`；未选也需执行时声明 `runWhenUnselected: true`，可用 `control.unselectedPhoto` 自定义未选提示与清除文案。
- 要在画面上直接移动、缩放或调整作用范围时，先按[画面控件选型](#画面控件选型)选用现有组件。
- 作品需要取景操作时，订阅 `touch`，在 `advance` 中按 `pointer` 跟踪每根手指从按下到结束或取消的轨迹。最多同时五指，只需单指的效果可自行选定活动触点。取景操作层与命中检测共用画面坐标，照片和视频只绘制应交付的内容。核对手势与相机对焦是否冲突，以及有状态照片按 SDR 交付是否符合目标。见[公共事件目录](../references/node-interface.md#公共事件目录)与[源高光声明](../references/node-guide.md#源高光声明)。
- 跨启动要保留的设置使用已有配方参数控件。本次取景的触摸状态会随源流重置，节点无法把它直接写回参数。若作品需要系统键盘或访问 App 资源库，先核对宿主提供的接口，再决定交互方式。见[时间与随机种子](../references/node-interface.md#时间与随机种子)。
- 依赖某选择才起作用的控件写 `visibleWhen`；参数较多时用 `control.group` 分组；颜色类选项写 `swatch` 色样。界面所需组织与参考色都写进清单，不指望宿主特殊处理。
- 可自由取色的参数按 [颜色预设](../references/node-guide.md#颜色预设) 决定是否提供 `control.presets`：先找同类作品、实体色样或原设备样张并记录来源及每个色样用途，在真实照片上先单独切换当前颜色、再检查搭配组合与相邻色样区分度。
- 参数声明、界面、持久化和程序收到的编码值保持一致，见 [参数编码](../references/node-interface.md#参数)。

#### 画面控件选型

按用户需要做的手势选择组件，再根据节点实际怎样处理像素声明执行几何。

| 用户操作 | 清单声明 |
| --- | --- |
| 在完整画面上移动一个对象，并等比缩放或旋转（取景小窗、贴图、文字、水印） | `layout` 的 `overlay`。用中心 `point` 引用 `scale`、`angle` 中需要编辑的参数。 |
| 从输入画面中选取要保留的区域 | `crop`。在中心 `point` 上通过 `control.crop.size` 引用宽、高百分比。裁剪界面围绕选区调整编辑视图。 |
| 在画面局部应用效果，调整单边线性、双边条带或圆形径向的渐变范围与羽化 | 独立的 [`mask` 控件](../references/node-guide.md#渐变蒙版控件)。在定位 `point` 参数上引用形状和过渡宽度，按形状声明范围和角度；多于一种形状时形状参数带 `picker`。节点程序使用同一套 `0–1` 权重。 |
| 从画面中央等比调整框的大小 | `layout` 的 `frame`。用一个宽高共用的百分比。 |
| 在画面上移动一个锚点 | `point`。只写回位置。 |

[裁剪控件](../references/node-guide.md#裁剪控件) · [布局控件](../references/node-guide.md#布局控件) · [全部参数控件](../references/node-guide.md#参数与控件)

下面的参数为固定 4:3 小窗提供「布局」入口。将 `layout.title` 加入本地化文件。大小由布局页统一编辑，`size` 是小窗高度占输入短边的百分比。圆角和背景色可各自保留独立控件。

```json
[
  {
    "id": "position", "type": "point", "default": [0.5, 0.5],
    "control": {
      "type": "layout", "title": "layout.title",
      "layout": {"kind": "overlay", "scale": "size", "aspect": 1.3333333333333333}
    }
  },
  {"id": "size", "type": "number", "default": 72, "min": 5, "max": 100, "unit": "%"}
]
```

`overlay` 的大小手势写回一个 `scale`，由固定 `aspect` 或静态图片确定示意框比例。若用户需要独立编辑摆放对象的宽、高，可以用 `point` 拖位置，加两个数值控件分别调宽高。

把输入缩放、平移到画布上时，按 [affine 映射](../references/node-interface.md#affine-映射)用 `prepare` 提供输出画布尺寸和图像所在的 `content`。小窗完整显示源帧时，将图像居中等比内接。用户要求以原始像素尺寸为上限时，缩放系数最多为 1。

打包后用 `g4_check.py` 核对控件声明和引用。在目标 App 中检查用户需要的手势、边界行为和保存后重开的值，并核对实际渲染。电脑预览用于确认指定参数下的布局效果。交付时说明实际验证过的环境和操作。

### GPU（WGSL）与 CPU（WASM）程序

- **纯 WGSL 优先（零编译器依赖）**：不需要动态准备网格/查找表（`prepare`）也不需要跨帧 CPU 状态/事件处理（`advance`）的效果（例如大多数色彩、影调、暗角、颗粒、扫描线、单遍/多遍滤镜），直接省略 WASM；只写 WGSL 着色器并用 `pack_g4.py --prepare` 即可生成 `.g4n`，全程无需安装 LLVM/Clang。最简 `pixel` 节点 WGSL 绑定与写回骨架（ABI 布局 `G4Frame`/`G4Region`/`g4_load` 由 App 与预览器自动拼在前）：
  ```wgsl
  @group(0) @binding(0) var<uniform> frame: G4Frame;
  @group(0) @binding(1) var<storage, read> params: array<f32>;
  @group(0) @binding(2) var outputTexture: texture_storage_2d<rgba16float, write>;
  @group(1) @binding(0) var<storage, read> regions: array<G4Region>;
  @group(1) @binding(1) var inputTexture: texture_2d<f32>;

  @compute @workgroup_size(8, 8, 1)
  fn apply(@builtin(global_invocation_id) id: vec3<u32>) {
      if any(id.xy >= vec2<u32>(frame.outputExtent)) { return; }
      let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
      let src = g4_load(inputTexture, regions[0], vec2<i32>(pixel));
      let a = clamp(src.a, 0.0, 1.0);
      let rgb = select(vec3<f32>(0.0), src.rgb / max(a, 1e-6), a > 1e-6);
      let out_rgb = rgb * exp2(params[0]); // 例：params[0] 为 EV
      textureStore(outputTexture, id.xy, vec4<f32>(out_rgb * a, a));
  }
  ```
- **自制节点内的 LUT 采样**。普通 LUT 调色走[内置 LUT 配方](recipe.md#快速试拍内置节点配方)。用户明确需要把查表封装进自制节点，或算法需要内置 LUT 节点无法提供的采样逻辑时，可将 `.cube` 或 PNG LUT 放入 `materials/`，声明 `type: "material", kind: "lut3d"` 和 `strength`。WGSL 的线性采样器用 `@group(0) @binding(4)`（`3` 为最近邻），3D LUT 可用 `@group(2) @binding(0) var lut: texture_3d<f32>;`。用 `vec3<f32>(textureDimensions(lut))` 取实际边长，按 `(clamp(encoded, 0.0, 1.0) * (dim - 1.0) + 0.5) / dim` 取半纹素中心。取景或视频中大于 33³ 的表会被重采样到 33³。若节点输入输出为预乘扩展线性 Rec.2020、LUT 两端是 sRGB，采样前转换到 sRGB，采样后转回线性 Rec.2020，再按 `strength` 混合。
- **常见速配：纯 WGSL 多遍低频光晕／柔光／模糊模式（免 WASM、零全尺寸中间图）**：
  1. 节点交换的 `input` 为 `rgba16float`：非分块步骤或 `reads: "whole"` 时整图绑定，可用 `@group(0) @binding(4)` 做硬件线性过滤（`textureSampleLevel`）；分块步骤中按区域绑定的输入须先按 `regions` 换算局部坐标或用 `g4_bilinear` 采样（降采提取高光可配合 Karis 亮度加权防视频高光闪烁）；
  2. 声明固定 `size`（如 `[320, 320]` / `[128, 128]`）的 `rgba16float` 中间贴图（`temp`）：这类 `temp` **一律整图绑定且支持硬件线性过滤**（`@group(0) @binding(4)`），可直接用 `textureSampleLevel` 写分离高斯 `blur_h` + `blur_v`；
  3. 避免对省略 `size` 的同画布动态 `temp` 做全图 UV 采样（[分块](../references/node-guide.md#分块)时这类 `temp` 按区域绑定，直接用 UV 会错位），且固定正方形 `temp` 须按输入短边做各向异性步长补偿（例如水平步长乘 `short_side / in_w`、垂直乘 `short_side / in_h`），确保横竖拍与 48MP／1080p 光晕均为正圆且物理尺度一致；
  4. 最后一步全分辨率合成同时读取 `input` 与固定 `size` 光晕 `temp`，保持 `reads: "pixel"`；全尺寸贴图只有输入与输出，48MP 照片的峰值显存也很低。
- GPU 程序为 WGSL 计算着色器，按[程序字段](../references/node-guide.md#程序与执行步骤)写 `entry` 与 `source`。包内 WGSL 包含作者选用的共用模块，`pack_g4.py --prepare` 对这些源码计算摘要。App 导入编译和电脑预览时在源码前拼入 ABI 布局。作者定义的标识符不得以 `G4`／`g4_`／`G4_` 开头，`@workgroup_size` 写字面量，枚举值用布局文件的 `G4_*` 常量。见[GPU 程序](../references/node-interface.md#gpu-程序)。
- 绑定槽位按 [绑定](../references/node-interface.md#绑定) 固定；同一程序在所有步骤与用途中的绑定布局必须一致，需要不同布局时定义不同程序。`@workgroup_size` 只写字面量，模块内不得使用 `override` 声明。
- `pixel` 调度先检查 `id.xy < outputExtent`，写当前贴图用局部坐标 `id.xy`，读图和计算位置用整图坐标 `outputOrigin + id.xy`，`@workgroup_size` 的 z 为 1；`row` 调度为 `(N, 1, 1)` 并检查行号，见 [调度](../references/node-interface.md#调度)。整图预览原点为零，无法暴露分块时重复加偏移的问题。
- **`row` 调度陷阱**：每行仅一个调用顺序扫完整行，耗时由最慢的那一行决定。只把真正前后依赖的递推（如 IIR、按行事件流）放进 `row` 步骤；位移、噪声、解调等逐像素可算工作（哪怕只在少数几行）拆到 `pixel` 步骤。行内读取成块预取，块内循环不写 `break`、下标为常量，便于展开与寄存器驻留。
- **分辨率分层与步骤合并**：全分辨率步骤只做必须在全分辨率完成的工作（如放大、与原图混合），相邻且不依赖邻域的 `"pixel"` 步骤尽量合并，减少全分辨率读写带宽与命令编码开销；颜色转换、模糊、光晕与低频信号放在内部低分辨率层完成，已降采到极低频的图层不必升回全尺寸或首级尺寸，止步在低一级 `rgba16float` 由合成步硬件双线性采样，既省 Pass 又压低高分辨率层并发存活张数。
- **无原子操作的粒子方案**：可采用“排序分格 + 逐像素收集”：以粒子所在格子为键做归并排序（merge path 二分定位），每格下界二分求区间，逐像素只看周围一圈格子，用顺序无关覆盖率 1 − Π(1 − wᵢ) 合成。
- **常见边界坑**：
  - 使用工作组共享内存（`var<workgroup>`，最多 31 个变量、逐变量向上 16 字节对齐后总计 ≤ 16 384 字节）并配合 `workgroupBarrier()` 时，**不得在任何 `workgroupBarrier()` 之前对越界线程提前 `return`**（须先让整个工作组共同到达屏障，再在 `textureStore` 前判断边界），否则图像尺寸非工作组整数倍时会在手机 GPU 死锁超时；共享内存按需申请，避免无谓开满 16 KiB 拉低驻留并行度或放大零初始化开销。
  - `smoothstep(e0, e1, x)` 严格要求 `e0 < e1`，相等或反写时后端未定义；反向过渡写 `1.0 - smoothstep(e0, e1, x)`。
  - 循环必须有由合法参数保证的最坏上限；索引与尺寸显式防越界和溢出；复杂公式与常量注明来源、单位和边界。热循环中只求覆盖率／遮罩的路径与完整法线／光学路径拆开，包围盒外缘贡献趋零或覆盖率饱和时早退，格索引等循环不变量提至循环外。
  - 从 UNORM8 纹理（如 WebGL `RGBA8`）移植到浮点 `history`（尤其是复用负值记录状态）时，须显式保留上限截断（如 `min(..., 1.0)`），避免长时运行数值无限累积导致擦除或衰减失效；固定尺寸 `history` 的有效区外也应明确写 `0`，防止检查点携带未初始化显存。
  - 扫描线、纹路、下落方向按 [输入平面](../references/node-interface.md#输入平面) 设计（横向扫描线用默认 `upright`，转屏需延续状态的雨滴／水面／粒子选 `sensor` 并按需声明 `image.presentation`），不在源码里按宽高比或设备方向私自旋转坐标轴。
  - 格网、条带、单元类效果以画面中心或固定参考按短边比例定格网（不按输出像素取整），使取景与成片同一格网，画边窄格并入相邻格；比例／数量参数增大时只追加单元不重排，选取顺序在 `prepare` 按固定序列算一次交给着色器。
- **CPU／GPU 分工**：逐像素计算和大块数据放 GPU。WASM 负责调度、状态与事件推进、复杂准备、照片整图统计分析（照片计划 WASM 步骤读取数值 `size` 的 `temp` 合计 ≤ 1 048 576 像素），以及 `advance` 对上一帧已提交小 `history` 的串行追踪分析（合计 ≤ 131 072 像素，须说明首帧零值与一帧延迟）。见 [CPU 与 GPU 分工](../references/node-guide.md#cpu-与-gpu-分工) 与 [推进读取 history](../references/node-interface.md#推进读取-history)。
- WASM 模块满足 [模块要求](../references/node-interface.md#模块要求)（无导入、无 start 函数、导出声明上限且 ≤ 1024 页的 `memory`、不依赖 NaN 位模式），按 [导出与调用顺序](../references/node-interface.md#导出与调用顺序) 导出函数，缓冲输出按 [推进缓冲](../references/node-interface.md#推进缓冲) 写头部与有效长度；C 语言实现可直接复用 [WASM 头文件 `g4_node.h`](../references/g4_node.h)（MIT 许可）。`prepare`／`advance` 须显式校验指针、参数与尺寸的有限性和范围，二维空间网格按行列分别判界（不靠一维展平下标防越界导致跨行串格），写回固定 `stateBytes` 时清零尾部旧载荷残留。
- **WASM 编译命令参考**（需带 `wasm32` 目标的 LLVM/Clang 与 `wasm-ld`；macOS 可用 `brew install llvm lld` 后调用 `$(brew --prefix llvm)/bin/clang`；`-I` 指向 Skill 的 `references` 目录以包含 `g4_node.h`；输出目录须先创建，`.wasm` 不提交进 Git）：
  ```sh
  clang --target=wasm32 -O2 -ffreestanding -nostdlib -ffp-contract=off \
    -I <skill根目录>/references -DNL_HEAP_BYTES=4096 \
    -Wl,--no-entry -Wl,--export-memory -Wl,-z,stack-size=16384 \
    -Wl,--initial-memory=65536 -Wl,--max-memory=65536 -Wl,--strip-all \
    sources/prepare.c -o <构建目录>/programs/prepare.wasm
  ```
  - **内存与堆预算**：`g4_node.h` 默认线性堆 `NL_HEAP_BYTES` 为 1 MiB（`1 << 20`）；用 1 页内存（`65536`）时须通过 `-DNL_HEAP_BYTES=<字节>` 或在 `#include "g4_node.h"` 前重定义更小的堆（如 `256`–`16384`），保证 `stack-size + 静态数据 + NL_HEAP_BYTES ≤ --initial-memory`。若沿用默认 1 MiB 堆，`--initial-memory` 与 `--max-memory` 至少须设为 `1114112`（17 页；读 `audio.samples` 时按头文件要求将 `NL_HEAP_BYTES` 至少设为 2 MiB 并同步增大内存）。两项均须为 64 KiB 整数倍，上限 ≤ 1024 页（64 MiB）且必须显式声明 `--max-memory`。
  - **导出符号**：使用 `g4_node.h` 的 `NL_EXPORT_*` 与 `NL_STAGE(...)` 宏会自动通过 `export_name` 导出所需函数，无需另加 `-Wl,--export=`；不使用该头文件时须自行精确标定导出，不导出多余函数。

### 执行计划、资源、五场景覆盖与取景性能

- `prepare` 只依赖参数、输入尺寸与最大输出尺寸；`advance` 每个源帧推进一次；步骤按序执行，最后一步写 `output`，见 [执行阶段](../references/node-guide.md#执行阶段)。每个 `temp` 在一份计划中只由一个步骤写入（多轮迭代各用独立 `temp` 或用 `history` 加 `repeat`）。
- `reads` 如实声明读取范围（高分辨率照片计划按[分块](../references/node-guide.md#分块)规则可声明 `"tileable": true`）；写 `history`、`row` 调度、读取 `conversion.*`、整图统计，以及输出与输入非恒等／缩放／`affine` 映射的步骤必须写 `"whole"`。`affine` 计划须同时声明 `outputSize` 与 `content`，见 [几何](../references/node-guide.md#几何)。
- 严控全尺寸中间图同时存活数量（48MP 下每张默认 `rgba16float` 约 390 MB、`rgba32float` 约 780 MB）：同规格 `temp` 在最后读取后可复用；默认 `rgba16float` 须核对有限范围（±65 504）及最小累加增量相对 `fp16` ULP 不引入漂移，确实需要全精度或存放非颜色数据时再显式声明 `rgba32float`／`r32float`。`repeat = 0` 仅适用于写 `history` 或无下游读者的步骤，不可用于跳过仍有下游读取的 `temp`（否则宿主因输入未生成报错）；当某参数归零（如雾度、光晕为 0）无需整条中间链路时，由 `prepare` 把相关 `temp` 尺寸退化为 `1×1`（首步对 `1×1` 早退写 0）以安全省去显存与算力。节点不自行降低成片尺寸。
- 遵守各项 [上限](../references/node-interface.md#上限)：每份图像计划含 1…64 步。拍摄辅助、纯音频处理和所有出口均同类直通的转换节点按[节点清单](../references/node-guide.md#manifestjson)省略 `programs`、`execution` 和 `runtimeInputs`，不放 `shaders/`。`history` 8 项、`stateBytes` 16 MiB、每程序缓冲输出 6 项合计 16 MiB、`advance` 读 `history` ≤ 131 072 像素、照片 WASM 读 `temp` ≤ 1 048 576 像素、每步 storage buffer ≤ 8 与采样贴图 ≤ 16。`temp` 与 `history` 不重名。
- **取景、照片、Live Photo、视频全覆盖**：图像处理节点的 `definition.variants` 必须齐全 `preview`、`photo`、`video` 三项；Live Photo 动态片段走 `video` 计划，静态照片走 `photo` 计划或关键帧，见 [四种用途](../references/node-guide.md#四种用途)。
- **导入媒体后期编辑也要成立**：用单张照片检查零状态首次推进的基础画面，再用视频看从首帧开始的变化。纯交互效果在首个真实事件前交付初始画面。用工作项实际录制的轻点、划动或摇晃核对事件回放，照片取用户选定时刻。对各用途实际缺失的输入，写明节点怎样处理。见[有状态与动态效果](../references/node-guide.md#有状态与动态效果)。
- **取景链路性能实现**。按[取景设计](#先设计取景计划)落实已选计划与预算。
  - 有状态节点做数百步冷启动预热时，CPU 物理仍应走满步数以保持最终状态一致，向 GPU 提交的历史微步可在前段适度合并（`stride > 1`）、末段保持逐帧（`stride = 1`），显著压缩首帧缓冲体积与 GPU 缓存抖动，稳态仍逐帧推进。
  - 编译与材料解码由工具或 App 准备，静态查找表可随包提供。仅依赖参数与尺寸的程序计算放在 `prepare`，低频效果在允许的画质差异内使用较低分辨率工作图。
  - WASM 在移动端按解释器执行，逐帧 `advance` 须严控耗时与 `history` 读取量；重像素分析绝不放进 WASM。
  - 合理声明 `maximumAgeMilliseconds`（取景中可复用近期人脸／蒙版／深度结果）、`omitWhen`、`requiredBy` 与 `bypassWhen`，参数处于不起作用的取值或未启用某能力时跳过无谓分析与渲染。
- 按完整照片计划的输出声明 `definition.variants.photo.hdr`。例如，同样经过有界的印相曲线，最终以纸白封顶的计划写 `discard`（省略也按此处理）；若计划无状态且无 `advance`，在印相后仍能依据真实源高光按目标余量延展，可在验证后写 `preserve`。用带源高光的原片检查 SDR 基图、真实亮部与无高光对照，核对文字等自绘区域保持原亮度。见[源高光声明](../references/node-guide.md#源高光声明)。

### 运行输入、事件与状态时序

- 需要的数据在顶层 `runtimeInputs` 声明并在各用途的 `definition.variants.<用途>.runtimeInputs` 启用，见 [节点的声明](../references/node-interface.md#节点的声明)。
- `requiredBy` 列出依赖该输入的参数 ID，须为本项 `omitWhen` 所列参数的子集。`omitWhen` 与 `bypassWhen` 使用参数取值映射，选项写 `value`。无状态处理节点在所列有效参数均命中时逐像素等于输入，才可声明 `bypassWhen`。见[直通承诺](../references/node-interface.md#直通承诺)。
- `missing` 默认 `omit`，仅可安全直通的 `preserve` 处理计划可用 `bypass`。事件只用 `omit`。分析项的 `maximumAgeMilliseconds` 只控制取景时效。区分已确认缺失、正在计算、空结果和失败，见[不可用时的处理](../references/node-interface.md#不可用时的处理)。
- 不混用不同语义的蒙版或点位（人物／前景／皮肤／天空／人脸各归其位）；宿主未提供时如实走缺失逻辑，不在节点里加启发式掩盖宿主问题。
- 声音驱动的效果按需要选输入。响度或频段驱动读 `audio.levels`，逐个消费本批短窗；需要在声响开始时触发动作的有状态取景或视频计划可订阅 `audio.onset`；需要原始波形时再读 `audio.samples`。若同时用电平突升和稍后确认的起音驱动同一动作，按源时刻关联，避免一次轻拍触发两次。已采得的静音是有效输入。导入视频无音轨或取景时麦克风未获授权，各按 `missing` 处理。见[声音](../references/node-interface.md#声音)。
- 先分清一次冲量、整段拖动的位移和按秒持续的作用。一帧内收到多段事件或积分多个物理子步时，一次按下的总冲量只施加一次。固定步长模拟可累积 `deltaTime` 并保留不足一步的余量，使发射、运动和衰减共用源时间。`deltaTime` 最多为 0.25 秒，长时间缺帧后按设计检查恢复过程。
- 事件只交给 `advance`，收到结束／取消／`reset` 须停止持续效果；划动速度用 `startTime`／`endTime`，摇晃强度读 `magnitude`；照片用途不含事件。二维重力／加速度在节点输入平面内（x 右、y 下，镜像时 x 取反）；三维姿态／角速度在相机空间，经 `camera.state.cameraToImage` 投影。
- 有状态节点（`stateBytes > 0` 或声明 `history`）：各用途共用同一 `advance`、`stateBytes` 与 `history`；有快门检查点时照片读取已提交结果（确无继承来源时才从零状态与零 `history` 首次推进）且照片计划不写 `history`；视频与 Live 从冻结检查点逐帧推进；应继承的检查点缺失、损坏或不兼容时必须报错，不得以归零代替；动态按源帧 `time`／`deltaTime` 推进，随机用规定 `seed` 保证同帧分块／重绘可复现，见 [状态时序](../references/node-interface.md#状态时序) 与 [时间与随机种子](../references/node-interface.md#时间与随机种子)。

### 颜色、精度、空间尺度与包

- 节点间交换扩展线性 Rec.2020／D65、预乘 RGBA Float16（`rgba16float`）存储、着色器内以 Float32（`f32`）运算（写出前保持在 ±65 504 有限范围内）；内部可换色域但须正确换回，非 RGB 或高精度中间数据显式声明 `rgba32float`／`r32float`，见 [颜色与精度](../references/node-guide.md#颜色与精度)。计算默认 f32，数值验证以 f32 路径及原模型／独立公式为基准：
  - 降采样前先确定要平均的量。缩小彩色影像时先在线性预乘空间平均，再做显示编码。若低分辨率图存的是由每个样本的曝光经非线性曲线算出的胶片抑制量，应先求各样本的响应再平均；用亮暗硬边检查更换次序造成的亮边或暗边。
  - 阴影、颗粒、锐化等加性负偏移须防止把暗部非负通道拉成非法负光值（避免经符号对称解码污染串联下游），但不要粗暴 `max(rgb, 0.0)` 裁掉广色域在目标基色下原有的合法负通道（负偏移时用 `max(shaded, min(orig, 0.0))` 保护）。
  - 常数偏置、反光或底雾叠加须乘以对应 `alpha`，保证全透明区域保持零值不泛灰。
- 颗粒、笔触、点格、光晕等风格大小按输入短边比例或参考短边定义，见 [空间尺度](../references/node-guide.md#空间尺度)。
- 带 GPU 程序的节点为每个程序放入 `shaders/<程序名>.wgsl`。文件包含已拼入的共用模块，截止于添加 ABI 布局之前。其字节数与 SHA-256 对应程序的 `source`，文件列入清单 `files`。App 在导入时本机编译，包可跨平台；App 不加载第三方包里的 `builds/`，不必随附。WASM 随包放编译后的模块，生成脚本与 C／Rust 工程源码留在工程中。解开后 ≤ 256 MiB、文件数 ≤ 10 000。见[节点包格式](../references/node-guide.md#节点包格式)与[GPU 程序编译](../references/node-guide.md#gpu-程序编译)。
- 封面 `media/cover.jpg`：JPEG、横向 4:3、640×480、≤ 512 KiB、无标题或水印、剥离 EXIF/XMP/IPTC/非空注释/APP11（含 C2PA）/MPF/内嵌缩略图与尾载，使用当前版本的真实输出或准确表达功能的主题示意图，素材具备合规授权并在 `licenses/` 注明来源，见 [封面](../references/node-guide.md#封面)。首轮上机试拍前没有真实成片时，可先用一张合规的 640×480 无 EXIF 过渡图通过 `pack_g4.py`，发布前换成真实输出或符合规范的主题示意图。
  - **导出与清理元数据**：单帧预览能代表默认效果时，直接用 `preview_g4.py` 界面一键导出 `640×480` 无 EXIF 封面；若使用手机实拍图或手工拼接的左右对比图，务必**重新编码像素**（仅删 EXIF 往往会残留 APP11／MPF／缩略图或注释段），同时保留合法的 `ICC_PROFILE` 避免 Display P3 实拍图偏色：
    ```sh
    # ImageMagick（推荐：剥离非 ICC 元数据，保留 Display P3/sRGB ICC，并限制体积 ≤ 500 KiB）
    magick raw-cover.jpg -auto-orient -alpha remove -alpha off \
      -resize '640x480^' -gravity center -extent 640x480 \
      +profile '!icc,*' -define jpeg:extent=500kb -quality 88 media/cover.jpg
    # 或 ffmpeg（仅适用于已是 sRGB 的输入；会忽略 Display P3 ICC；须加 bitexact 避免写 Lavc 注释段）
    ffmpeg -y -i raw-cover.jpg -vf "scale=640:480:force_original_aspect_ratio=increase,crop=640:480" \
      -map_metadata -1 -fflags +bitexact -flags:v +bitexact -frames:v 1 -update 1 -q:v 4 media/cover.jpg
    ```
    （Python Pillow 需先从原 `Image` 取出 `icc = img.info.get("icc_profile")`，再经 `ImageOps.exif_transpose(img).convert("RGB")` 与 `ImageOps.fit(..., (640, 480))` 后 `save("media/cover.jpg", "JPEG", quality=88, icc_profile=icc)` 保留色彩配置。）生成后以 `g4_check.py --release` 最终验真。

## 4. 代码与资源简洁审查

交付前按 [不含无用内容](../references/node-guide.md#不含无用内容) 做一次全量自查：

1. **沿正式入口查可达性**：从三个 `variants` 出发，覆盖各用途、每个 `choice` 的 `code`、布尔开关与跨帧状态，确认所有计划、步骤与代码分支可达。
2. **从输出反查依赖**：从 `output` 和下一帧会读的 `history` 倒推，删掉无读者的中间结果。检查全覆盖像素是否还读底图、空蒙版是否仍跑整条合成链。给空闲帧加提前返回时，核对下帧所需的状态与活动范围外的纹理值仍按合同写入。
3. **资源紧凑**：按最细有效纹理确定中间图大小。例如，平滑位移场可给短边设上限、保持宽高比，合成时仍从全尺寸原图取色。比较改动前后同时存活的纹理与最后一次读取的位置，核对换格式后能否继续复用存储。材料、公共计算及必要的备用资源各保留一份。
4. 记录审查结论（删了什么、为何保留 `g4_check.py` 警告的备用材料）。

## 5. 校验、预览与试拍自检

1. **静态校验**：每次生成 `.g4n` 后执行 `python3 scripts/g4_check.py <包>`，查看报告中的 `warnings` 和 `notChecked`。报告提示保留 ID、已声明的 GPU 程序缺少源码或带有 `builds/` 时，先修正并重打包，再交付手机试拍。
2. **尺寸与方向检查**：用实际 `prepare` 输出核对横拍、竖拍与极端宽高比（避免把“短边”误写成“高度”），动态视频输入至少包含一段带旋转矩阵（`preferredTransform` 非单位）的实拍片段。
3. **电脑 WebGPU 预览与排错**：按[电脑预览步骤](#电脑预览与调参)查 WGSL 编译、调参和对比图。依赖推进、运行输入或照片分析的画面用完整执行器或手机核对。见[预览范围](../references/g4.md#制作分发与检查)。
4. **手机真机试拍与编辑（扫码或文件导入）**：看效果以手机为准。用 `scripts/serve_import_qr.py` 生成导入码，或用文件、AirDrop 把校验过的 `.g4n` 发到手机，核对导入编译成功，再实测：
   - 五场景覆盖：取景、照片、Live Photo（动图）、视频，以及导入照片／视频／Live Photo 的后期编辑（无传感器／无快门检查点时画面成立且调参正常）；
   - 竖持、左横、右横持握及待机／录中转屏时的方向与状态接续；
   - 节点声明的每项真实运行输入（声音、触摸、摇晃、移动主体蒙版对齐等），按改动选择[校样方法](../references/review-evidence.md#按改动选择校样)；
   - 真机取景帧率、各用途耗时和持续使用后的发热。用同一设备、来源与规格比较改动前后。
5. **如实记录**：缺执行器或无法上机时标为未验，不编造渲染、帧率或画面结果；保留失败轮次与失败图，不为通过放宽门槛或删除失败样本。

## 6. 交付、发版与下一步

- [ ] **快速试拍**。交付可试拍的 `.g4r`（只要节点时交 `.g4n`）、校验结果、关键调值和手机上要看的效果。缺设备或权限时标明「待试拍」。
- [ ] **正式验收**。交付 `.g4n`、静态校验报告、合同、代码与资源自检结论、源码与重建命令、来源许可、已知问题。对同一候选记录取景、照片、Live Photo、视频和导入媒体后期编辑的实测及未验范围，按[节点复核清单](review.md#2-节点g4n复核清单)判定。
- [ ] **公开发布**。只在本次授权范围内提交已复核的最终候选，按下列步骤核对节点封面、许可与包摘要。

- **发布 GitHub Release 收口步骤**：
  1. 从干净源码构建最终候选 `.g4n`（`pack_g4.py --prepare` 或 `sources/build.py`，不含 `builds/` 与临时文件），运行 `python3 scripts/g4_check.py --release <包.g4n>`，确认 **0 warning** 与封面合规；
  2. 锁定该候选包身份，转入 [质量复核工作流](review.md) 做完整自检或交独立只读会话终审（如有修改，修复后重走第 1–2 步，确保待发布包与终审包身份一致）；
  3. 生成校验文件 `shasum -a 256 <包.g4n> > SHA256SUMS.txt`（Linux 可用 `sha256sum`），直接依据 `g4_check.py --release` 报告中的 `digest`、`sha256`、`bytes` 在工程 `README.md` 登记节点 ID、版本、包身份、包文件 SHA-256 与体积；
  4. 确认源码库未提交 `.g4n`／`.wasm`（若提 PR 到 `gugu-hub`，另确认单文件 ≤ 1 MiB）后打 tag，将 `.g4n` 与 `SHA256SUMS.txt` 上传至 GitHub Release；分发方式见 [制作、分发与检查](../references/g4.md#制作分发与检查)。
