# 配方制作工作流

[English](recipe.en.md) · 简体中文

把用户的风格目标转化为可跨真实场景复用的完整 `.g4r` 配方。本工作流与规范不一致时以 [配方规范](../references/recipe-guide.md) 与 [G4 通用包格式](../references/g4.md) 为准。

## 对齐画面预期

- 风格词有多种解读，且会明显改变成片时，先调研有出处的作品。选少量区别明显的参考，把代表图直接给用户看，同时附原作链接。每个方向指出具体可见的区别，例如光从哪里漫开、暗部偏什么色、纹理有多清楚、画面会扭曲到什么程度。说明哪些观感来自选景、光线、构图或后期合成，哪些能在配方里实现。
- 一次请用户选最接近的参考，或指出想保留、减弱或避开的画面特征。参考仍难区分时，用同一张获准使用、符合目标题材的原片做轻量校样。等主要方向确认后，再定节点、调参数和打包。
- 用户已给出明确参考、具体画面要求或把方向交给制作者决定时，带着这些信息直接开始试拍。讨论参考作品时注明出处。用作校样输入、材料或封面时另核对授权。

## 可选设置

把选择放在第一次讨论画面时。只问会影响交付且用户尚未决定的内容，允许只选一项或全部交给你。修改已有作品时保留未要求变更的设置，效果变了要重新核对封面。

- **封面**可直接用用户有权使用的本版成片，或用获准的原图经过本版完整路线出图。可指定题材、人物姿态、背景和裁切重点。默认挑一张最能读出效果的本版成片。有多张候选且用户想挑时，并排给出两三张编号小图，保留选中原图，按同一构图裁成横向 4∶3。没有可用成片时，试装可用明确标注为临时的合规图片。正式交付应说明缺少的素材或授权。
- **作品信息**可指定名称、简介、语言、主分类与标签。默认用用户语言撰写，按成片与拍法推荐一个标准分类。可选未分类。署名和许可沿用已确认内容。
- **拍摄设置**可指定默认强度、取景快捷项及顺序、首次拍摄提示。默认只给关键可调参数提供快捷项，只有需要特别操作时才写提示。确认目标节点支持对应参数和用途。

例如用户说「叫晚风，封面用第二张，保留右边的人，快捷栏只放颗粒和柔光」。按这个选择制作，其余自行判断，在交付时简述实际使用的图、分类和快捷项。

App 的本机自动封面和相册替换图仅用于本机展示。导出后核对包内实际图片。完整配方在制作目录放入选定的 `media/cover.jpg`、来源作者及许可 `licenses/cover.txt`，更新语言文件、清单及文件表，再用 `pack_g4.py --prepare` 打包。只有单节点试装使用下例，省略 `--cover` 会生成试装占位图。

```sh
python3 scripts/pack_g4.py --wrap-recipe --title "晚风" --category color --cover chosen.jpg effect.g4n trial.g4r
```

单节点配方准备发布时，封装命令需带 `--cover chosen.jpg --license recipe-terms.txt --cover-notice cover-credit.txt`。两份 UTF-8 文件分别写自己贡献部分的许可和封面来源、作者与许可，原节点的署名与许可也要保留。`--release` 会拒绝封装器自动填写的试装声明。

保留用户选择的依据和候选图在制作目录之外。换图后重新校验包，确认没有把本机小图、占位图或未获许可的原图用于发布。

## 核对目标 App

- 选节点和路线前，明确接收方使用的平台、GUGU 版本和关键用途。优先依据该版本导出的可用配方、节点库和有版本范围的说明。版本未知时，注明采用的目标基准。有关键能力依赖具体版本且无法从现有证据判断时，再向用户确认版本。画面校样可以先做。
- 对照所选版本核对 G4 协议级别 `g4Level`、[内置节点 ID／版本与调值](../references/official-node-capabilities.md)、自制节点的源码编译与运行输入，以及四种用途的路线、输入来源和可选字段。公开格式描述字段的含义。功能能否导入和执行，以目标 App 的实现为准。
- 从目标版本能导入的最简单路线起步。G4 协议级别 2 用 `uses.motionPhoto.route` 绑定动图主路线，按[成片方式](../references/recipe-guide.md#成片方式)核对配对时刻。首发版的 `uses.motionPhoto.motion` 属于旧格式，不能混入新版清单。
- 新用到的编译能力或路线没有可靠依据、且有设备与本次授权时，先在目标 App 导入一份保留该能力的最小配方，再继续精调。修订已有配方时优先沿用确认过的路线和依赖，复查本次改变的能力。

## 快速试拍内置节点配方

先确认想拍出的效果和关键调值，从[内置节点能力说明](../references/official-node-capabilities.md)选节点。标准 `.cube` 和 PNG 3D LUT 使用内置 LUT 节点。已有节点缺少必要的处理或交互时，再去[开发自制节点](node.md#快速试拍自制节点)。

### 电脑上从示例开始

只需解压后的 Creator 和 Python 3.11+。在 Skill 根目录运行。第一步只做一次，第二步前修改新目录，后续重打包从第二步开始。输出包放在草稿目录之外。

```sh
python3 scripts/pack_g4.py --init-recipe last-train ../my-look
python3 scripts/pack_g4.py --prepare ../my-look ../my-look.g4r
python3 scripts/g4_check.py --release ../my-look.g4r
```

选择 `last-train`（末班电车，曲线与柔光）、`mms`（彩信，影调、色散与颗粒）或 `silver`（银影，黑白胶片）。工具复制可编辑的配方，分配新 ID、修订 1，记录 `derivedFrom` 并保留署名与许可。编辑两份语言文件和 `manifest.json`，记录改动。试作时可沿用示例封面，分发前换成本版成片，更新封面来源和许可。

**添加一个节点。** 运行 `python3 scripts/pack_g4.py --instance tone light`，第一个参数是节点短名，第二个是配方内唯一的实例 ID。命令只输出一个完整的 JSON 对象。模板使用独立编写的示例调值，保留已安装配方的设置时以原实例为准。用 `--help` 查看全部短名。常用的有 `curve`、`fotufilm`、`grain`、`border`、`text` 和 `collage`。使用拼图时，在 App 中为留空的格子选图。

例如给末班电车添加曝光滑杆，默认 +0.1 EV，把下面的实例追加到 `nodes`，把 `routes[0].nodes` 改成 `["light","dusk","haze"]`。在根清单加 `"quickSettings":[{"instance":"light","parameter":"ev"},{"instance":"haze","property":"enabled"}]`，就能在取景时调亮度、开关柔光。改曲线时保留端点，控制点按横坐标递增。

```json
{"id":"light","node":{"id":"ai.oude.node.tone","version":"1.0.1"},"parameters":{"ev":0.1,"contrast":0,"highlights":0,"shadows":0,"whites":0,"blacks":0}}
```

**换成自己的 LUT。** 对于输入和输出都是 sRGB 的 `.cube`，将获授权的文件放进 `../my-look/materials/look.cube`，用下面的实例替换 `nodes` 的全部元素，令 `routes[0].nodes` 为 `["grade"]`。删除旧快捷项或改成 `[{"instance":"grade","parameter":"amount"}]`。强度范围 0–100。颜色编码按实际 LUT 选择。PNG 还需在材料引用中填写 `layout`。

```json
{"id":"grade","node":{"id":"ai.oude.node.lut","version":"1.0.1"},"parameters":{"lookup_table":{"package":"recipe","path":"materials/look.cube"},"amount":80,"input_encoding":"srgb","output_encoding":"srgb","interpolation":"tetrahedral"}}
```

**检查材料。** 制包和预览共用 3D LUT 解码。512×512 的 PNG 可按实际排布声明 `squareTiles` 或 `hald`，填 `horizontalStrip` 会报错。核对切片次序，尺寸相同也可能有不同的颜色映射。`.cube` 只接受默认定义域的 3D 表，整表必须能转成有限的半精度数值。

**清理分享副本。** 将未引用文件移出 `materials/`。对照片副本先应用拍摄方向，再清理 EXIF、XMP 和注释，保留所需的色彩配置。旧包可查看报告里的 `materialIssues`。制包、扫码分享和 `--release` 都会拦截这些问题。请另行检查画面里的隐私和授权。不要覆盖原件。

**复核工具版本。** `python3 scripts/g4_check.py --identity` 可单独查看报告的 `creator` 字段。`releaseSHA256` 标识本次发行的来源清单，涵盖脚本、参考、入口、工作流和示例。`checkerSHA256` 和 `rulesSHA256` 对应实际检查器和规则文件。即使目标 `iosVersion` 和参考日期相同，排查差异时也要对比这三项。它们只用于报告，无需写入作品清单。

**离线核对范围。** [内置节点校验规则](../references/builtin-validation.json)的 `iosVersion` 标明目标 GUGU iOS 版本。规则覆盖该版全部内置节点。配方与相机使用同一份规则，按引用的精确版本检查协议级别、实例参数、材料路径和转换接线。报告的 `levelSource` 标明依据的 App 版本，`builtin` 是规则解析出的兼容版本。没有精确声明时，即使有兼容版本也会警告并阻止 `--release`。请核对目标 App 和安装的 Creator 版本。离线检查不会查询手机。

校验表中的 `audioEntryCount` 是每个处理或辅助节点的声明数。每段路线最多 4 项，停用实例仍计入，转换按出口的音轨数另计。音轨时间线可以多次引用同一文件，每项保留独立时间设置。按输入来源检查 `bySource` 的警告，确认 RAW 分支用于照片成片，Log 分支用于取景、录像或动图。

### 完整实例参数

`nodes[].parameters` 要写出所引用版本的[全部实例参数](../references/recipe-guide.md#节点实例)，包括未调整的默认值。简写的调值表只记录改动项。优先从同版本 App 导出的配方取得完整实例，再修改目标值。内置材料引用使用 `package: "node"` 和准确路径。保留选择材料的参数，省略节点按索引选出的材料。`--prepare` 更新文件表和摘要，不会代填缺少的参数。

例如「列维坦」使用 `ai.oude.node.oil-painting` 1.1.1。只写配乐 `score` 会缺少字样图和笔刷。完整实例保留以下三项，节点根据 `score` 选择的 `score_file` 不写入配方。

```json
{"letters":{"package":"node","path":"materials/lettering.png"},"brushes":{"package":"node","path":"materials/brushes.png"},"score":"shore"}
```

查看每个 `officialNodes[].parameterCheck`。`values` 表示已静态核对参数名、取值和材料路径，`unverified` 表示缺少准确版本的参数声明。内置节点校验表中的 `quickSetting: false` 表示不能将该参数直接绑定为快捷项，例如由复合控件代管的子参数。这个标记只供离线检查，不写入配方或节点包。旧校验表缺少标记时，仍须在 App 核实。按报错中的实例和参数名修正草稿并重新制包。查看 `notChecked`，在目标 App 核实快捷项和运行效果。

### 在 GUGU App 里制作

1. 在配方编辑器里把所需节点加到线路上。用 LUT 时，添加内置 LUT 节点，点材料行的「选择文件」→「从文件选择」，选 `.cube` 或 PNG 3D LUT。
2. 按 LUT 来源说明核对输入和输出色彩空间，调整强度与节点顺序。App 会初填颜色设置并识别 PNG 排布。来源不明确时，写下用于试拍的颜色设置和待核实项。
3. 保存配方并试拍。叠加重效果时先核对取景观感和流畅度，按[路线设计](#2-五场景覆盖路线与取景性能设计)判断是否需要分线。用本版代表画面设封面，再导出 `.g4r`。有电脑时按[静态校验](#5-校验预览与手机试拍)检查导出的包。

### 在电脑上改已有的 LUT 配方

1. 从自己的 GUGU 导出一份已在目标 App 使用内置 LUT 节点的 `.g4r`，解包到干净的 `package/` 目录，沿用已确认的节点 ID、版本、参数名和路线。新作品或现有作品修订按[身份规则](#4-封装文案与身份规则)填写 ID 和修订号。
2. 把新的 LUT 放进 `materials/`，更新该节点的材料引用和颜色设置。按[节点实例规则](../references/recipe-guide.md#节点实例)填写引用。PNG 写入准确的 `layout`，`.cube` 只写材料的包内路径与归属。移除已无引用的旧材料。
3. 从 Skill 根目录封装并校验，再把同一个候选[导入手机](#手机导入)。内置节点的实际版本和效果以目标 App 回验为准。

   ```sh
   python3 scripts/pack_g4.py --prepare /path/to/package out.g4r
   python3 scripts/g4_check.py out.g4r
   ```

手头只有 LUT 文件时，也可按[电脑示例](#电脑上从示例开始)制作。交付按[试拍清单](#6-交付发版与复核)收口。

## 1. 风格合同与节点选择

- **先写风格合同**：把明暗、高光过渡、黑位、肤色／中性色、饱和关系、细节与颗粒写成可观察目标，写清适用输入、可接受的损失与已知坏例。引用真实作者、作品或胶片时核对来源，创作解释如实标注；浏览参考不等于可将其用作测试输入。
- **确定分类**：按 [配方分类](../references/recipe-guide.md#配方分类) 依据整套成片的主要目标确定主分类 `category` 与补充标签，并记录归属理由。
- **优先组合已有节点**：按目标查 [GUGU 内置节点能力说明](../references/official-node-capabilities.md)，选定目标 App 可用的节点版本，核对颜色域、许可与用途支持。用 `.cube` 或 PNG 3D LUT 时先选内置 LUT 节点。手写配方时，按 [节点实例](../references/recipe-guide.md#节点实例) 为 PNG LUT 写齐 `layout`，并核对目标节点的 `accept`。
- **能力缺口转节点工作流**：优先通过配方实例参数设定想要的初始效果。现有节点、参数和材料无法完成必要的处理或交互时，转入 [节点开发工作流](node.md) 实现缺口，其余步骤仍可使用已有节点。
- **颜色预设只是编辑快捷方式**：配方保存的是实际 RGBA 调值，调校以最终成片为准。依赖节点的准确包身份变化后，按修订规则更新引用并重验。

## 2. 五场景覆盖、路线与取景性能设计

- **转换节点**按[输入媒体与出口](../references/node-guide.md#转换输入与出口)选择计划。照片、动图、视频各按[用途绑定](../references/recipe-guide.md#转换节点绑定)选择出口，可用 `after` 接处理、`next` 继续转换。核对实拍的默认结果和工作区选定的末端，检查预览、保存、回执与作品数量。
- **核对启用线路与取景。** 三条成片线路都写 `enabled` 和 `route`，至少开启一条。按[四种用途](../references/recipe-guide.md#四种用途)核对可拍档位的取景、采集和全部选定产物，记录完整效果、简化或直通的依据。禁止吞异常、返回旧帧或临时停用节点。停用线路仍须保留合法接线。Live Photo 须核实真实配对。
- **核对可用原件。** 按原件同类线路、真实来源和配对要求选方。作品工作区按[运行输入可用性](../references/node-interface.md#运行数据与事件)提供交互录制的触摸、摇晃、重力和加速度。无录制时按节点的缺失策略执行，导入原件也没有拍摄时的快门检查点。核对有无录制时的画面、状态推进和 `point`、`layout`、`crop` 等编辑控件。
- **取景路线先定预算**。列出目标设备、规格与[帧率目标](../references/review-evidence.md#四用途真机与性能指标)。先利用节点已有的轻量 `preview` 计划。串联大半径滤波、粒子或分析后仍超预算时，用 `uses.<模式>.preview` 分线。比如[夜景光晕示例](../references/recipe-guide.md#配方清单示意)让取景保留相同影调，成片再加光晕。若光晕影响拍摄构图，取景中应保留[轻量光晕](node.md#先设计取景计划)。
  - 善用节点自带的 `bypassWhen`、`omitWhen` 与 `requiredBy`（未使用的效果参数保持在节点声明的不起作用取值），避免为停用或不生效的参数白白触发人脸／蒙版分析。
- **用途字段映射**。按[用途字段](../references/recipe-guide.md#用途)绑定照片、Live Photo 和视频。独立来源和快捷项目标需要目标 App 支持 G4 协议级别 2，可从[完整配方示例](../references/recipe-guide.md#配方清单示意)起步。各模式可独立选取景路线。制作多帧配方时只声明 `system` 输入，省略 RAW 显影和来源分线，并按用途核验常规 SDR 交付。
- **遵守规模上限**：最多 256 个节点实例（含停用与未接入）、1–8 条路线，每条路线按输入来源计最多 16 个节点实例（默认序列与各 `bySource` 序列分别计；输入、输出与 RAW 显影不占名额）。
- **输入来源（`uses.<用途>.sources`）选型原则**：
  - **默认只写 `["system"]`**：创意效果（描边、像素、CRT、水波、粒子等）、妆容、边框／工具、光学叠加及普通显示域调色，只声明 `["system"]`。声明 `linear-raw`／`raw` 会让支持的照片输入优先考虑 RAW。动图与录像分别按各自的 `sources` 顺序选源，省略 `sources` 时默认为 `["system"]`。
  - **仅重画质／专业影调与胶片配方才加 RAW／Log**：只有真正需要场景线性宽容度、自定义 RAW 显影、胶片模拟或 Log LUT 调色的配方，才为所需用途声明相应的 `linear-raw`、`raw`、`log`。需要自定义 RAW 显影时配置 `uses.photo.rawDevelopment`；停用显影时保留原设置并写 `"rawDevelopmentEnabled": false`（详见 [输入与输出](../references/recipe-guide.md#输入与输出)）。
- **共用与分线**：动图和录像需要独立编辑时，为各自路线提供独立实例，可继续引用同一节点包。取景快捷项可按模式绑定同一节点版本的不同实例。有状态节点可同时放入本模式的取景和成片路线以继承快门检查点。见 [用途](../references/recipe-guide.md#用途) 与 [状态时序](../references/node-interface.md#状态时序)。
- **颜色参考域自动桥接**：宿主按节点 `colorDomain` 自动桥接颜色参考域，配方中不手动放显示变换胶水节点或为 `system` 另建逆向分支；Log→Display LUT、胶片节点或自定义 ODT 声明 `scene → display` 时自动接管正向桥接。

## 3. 真实输入、校样与跨场景调校

- **代表性输入覆盖**：在合法授权范围内选取覆盖目标光线（日光、阴天、室内、夜景、混合光）、肤色、高光暗部与纹理的真实输入；分别记录文件数与独立场景数，RAW／Log 身份由真实解码确认，并标注哪些输入参与了调校、保留部分未参与调校的输入防过拟合。
- **同一候选跨图比较**：每轮只提出少量有明确目的的完整候选。同一候选跨图共用节点、顺序、参数和材料（仅声明的自动机制允许随输入变化）；比较随机效果时固定 `seed` 与时间。校样期间锁定节点准确版本与包身份，不中途替换节点。
- **真实渲染与看原图**：以锁定版本在手机 App 中导入后的实际成片为准（自备本地执行器时可先批量出图，探索可缩图、最终按正式规格回跑）；打开最终文件看完整构图，并在高光、暗部、肤色、纹理等风险区看 100% 局部像素。联系表和统计只作索引。
- **保留坏例与取舍**：依据多图共性问题调公共参数，保存每轮候选、变化理由与失败图，不逐图换参数或剔除坏例制造通过。只有单图、覆盖不足或缺执行器时明确标为原型，不宣称跨场景或真机通过。

## 4. 封装、文案与身份规则

- **快速出包**。组合内置节点可从 [App 配方编辑器导出](#在-gugu-app-里制作)。在 App 中使用自制节点时，先导入 `.g4n` 再连线。电脑端只有一个自制节点时，也可按[节点快拍流程](node.md#快速试拍自制节点)直接封装单节点配方。
- **源码工程（Source）+ `pack_g4.py --prepare`**。适合开源仓库复现、版本控制与向 `gugu-hub` 提 PR 收录（不提交 `.g4r` 成品与外部 `.g4n` 二进制，向 `gugu-hub` 提 PR 须遵守单文件 ≤ 1 MiB 门禁）。工具只接收包内文件，`README.md`、`.gitignore`、`build.py` 和 `.DS_Store` 放在草稿目录之外。按节点来源选择以下方式：
    - **仅引用内置官方节点（无构建脚本）**：把包内文件放进独立 `package/` 子目录（含 `manifest.json`、`localizations/`、`media/cover.jpg`、`licenses/license.txt`、`licenses/cover.txt` 及可选 `materials/`），外层放 `README.md` 与 `.gitignore`，直接运行 `python3 scripts/pack_g4.py --prepare package/ out.g4r`。
    - **平铺工程目录或依赖自制 `.g4n`（推荐用 `build.py` 暂存封装）**：避免把自制 `.g4n` 副本重复提交进 Git，结构如下：
      ```text
      my-recipe/
      ├── README.md                  # 管线说明、重建命令、Release 包身份与 SHA-256
      ├── .gitignore                 # 忽略 *.g4r、release-out/
      ├── manifest.json              # 草稿可省略 files 与随包节点的 digest（官方节点只写 id 与 version）
      ├── localizations/en.json      # 至少完整提供 defaultLanguage
      ├── media/cover.jpg            # 1280×960 无元数据 JPEG 封面
      ├── materials/                 # 可选：配方自带 LUT 或素材
      ├── licenses/
      │   ├── license.txt            # 配方许可全文
      │   └── cover.txt              # 封面来源、作者与许可说明
      └── build.py                   # 复制包内文件（并按需解包外部 .g4n）到临时目录，再调 pack_g4.py --prepare
      ```
      `build.py` 在临时暂存目录仅复制 `manifest.json`、`localizations/`、`media/`、`licenses/` 及可选 `materials/`，再将传入的外部 `.g4n` 中除 `builds/` 外的全部文件解压到 `nodes/<id>/<version>/`，最后调用 `pack_g4.py --prepare <暂存目录> <输出.g4r>`（自动回填 `files` 与随包节点 `digest`，并清理官方节点引用中的 `digest`）。注意：`pack_g4.py --prepare` 对配方不会替 `nodes/` 内的子清单补全 `files` 或 `source`，随包节点须先单独用 `pack_g4.py --prepare` 打出完整 `.g4n` 再解包放入；另外包内除语言文件外不允许两个文件内容完全相同，配方和随包节点各自的 `licenses/license.txt` 须写明各自资源说明，不要放逐字节相同的副本。
    - 首轮上机前无真实成片时，可先放合规的 `1280×960` 无 EXIF 过渡封面扫进手机试拍，定稿后再换真实成片封面。
- **ID 与修订**。继续自己的分享项目时沿用 ID，有实质改动时递增修订号。修改导入的配方直接保存到原库条目，首次修改为其分配独立分享 ID、修订 1，并记录原包派生来源。见[配方与原始素材的修订](../references/g4.md#配方与原始素材的修订)。
- **封面与随包内容**：`.g4r` 须保留全部路线、来源分支、停用节点、作者调值与准确依赖，随包提供自己制作的依赖节点、材料与许可；内置官方节点只写引用，不随包。封面为 `media/cover.jpg`：JPEG、横向 4:3、1280×960、≤ 512 KiB、无标题或水印、剥离 EXIF/XMP/IPTC/非空注释/APP11（含 C2PA）/MPF/内嵌缩略图与尾载，真实展示当前版本效果。包内解开后 ≤ 256 MiB、文件数 ≤ 10 000。
  - **实拍封面清理元数据**：手机实拍或相册导出图常带 EXIF、XMP、MPF（多图/景深）或 APP11（C2PA），须重新编码像素后再入包，同时保留合法的 `ICC_PROFILE` 避免 Display P3 实拍图偏色：
    ```sh
    # ImageMagick（推荐：剥离非 ICC 元数据，保留 Display P3/sRGB ICC，并限制体积 ≤ 500 KiB）
    magick raw-cover.jpg -auto-orient -alpha remove -alpha off \
      -resize '1280x960^' -gravity center -extent 1280x960 \
      +profile '!icc,*' -define jpeg:extent=500kb -quality 88 media/cover.jpg
    # 或 ffmpeg（仅适用于已是 sRGB 的输入；会忽略 Display P3 ICC；须加 bitexact；超 512 KiB 时调大 -q:v）
    ffmpeg -y -i raw-cover.jpg -vf "scale=1280:960:force_original_aspect_ratio=increase,crop=1280:960" \
      -map_metadata -1 -fflags +bitexact -flags:v +bitexact -frames:v 1 -update 1 -q:v 4 media/cover.jpg
    ```
    生成后先用 `g4_check.py` 核验。检查器按随附规则核对内置节点，实际安装与运行效果还要在目标 App 中确认。
- **依赖都要能执行**：随包的自制节点保留全部 `shaders/<程序名>.wgsl` 及清单摘要，供 App 导入编译；App 不加载随包节点的 `builds/`，节点 ID 也不得以 `ai.oude.node.` 开头，否则整包被拒。引用内置官方节点时只在 `nodes[].node` 写 `id` 与 `version`，不写 `digest`，不随包放节点；导入时 App 核对所引用版本是否内置，没有时需要更高版本的 App，旧版 App 会提示更新。配方可无签名分享。见[依赖与升级](../references/recipe-guide.md#依赖与升级)与[配方包格式](../references/recipe-guide.md#配方包格式)。
- **多语言与首次取景提示**：名称与说明写文案 key，至少完整提供默认语言；按实际成片起名，不用厂商、品牌或胶卷全称（模拟某款胶卷时可沿用胶片节点的通用简称或片号，如 P400、5219）。需要引导取景动作或拍摄条件时，可选填 `firstUseHint`（单行纯文本，去首尾空白后 1–80 Unicode 标量；多帧照片配方仅在照片模式展示），见 [配方多语言](../references/recipe-guide.md#配方多语言) 与 [首次取景提示](../references/recipe-guide.md#首次取景提示)。
- **不混入临时或隐私数据**：本次拍摄的 EXIF、位置、人脸分析与触摸轨迹不回写配方；原始测试照片独立于配方，未授权公开时不随包附带。

## 5. 校验、预览与手机试拍

1. **包结构**。对最终 `.g4r` 运行 `python3 scripts/g4_check.py <包>`，核对配方及每个随包节点的清单与摘要，逐条查看 `warnings` 和 `notChecked`。按[目标 App](#核对目标-app)再检查包内实际使用的 `g4Level`、依赖和路线。发现问题时修正草稿、重新封装并校验成品。
2. **本地出图（可选）**。`scripts/preview_g4.py` 作单个 `.g4n` 的浏览器预览。有整链执行环境时，用代表场景核对风格、跨场景一致性和多画幅排版。记录出图环境。
3. **目标 App 导入**。有设备和本次授权时，按[手机导入](#手机导入)打开将要交付的 `.g4r`，核对导入完成并能选用。登记平台、App 版本（可取得时含构建号）、候选修订与文件 SHA-256、实际结果。只完成包检查或电脑渲染时，将目标 App 导入标为待验证。
4. **真机试拍与编辑**。确认导入后，用该候选完成以下核验。
   - 验证导入／导出往返保留全部路线、调值、停用节点与依赖；
   - 按启用线路与实际可用入口核对取景（含流畅度与帧率）、照片、Live Photo（动图）、视频与工作区的执行、交付与画面；
   - 核对画面编辑控件（`point`、`layout`、`crop`）在编辑与任务占用期的行为（任务占用期不可修改配方，水面、粒子等实时交互照常可用）；
   - 如有依赖节点尚未通过独立复核，在交付记录中标明“依赖待节点复核”。

导入失败时，记录 App 版本、提示和报错文件的摘要。通用「暂不支持」提示可能对应不同能力。按目标版本已有的证据逐项查 `g4Level`、节点及参数、随包源码编译和路线字段，有诊断时先用诊断定位。用有效的最小配方隔离疑点，修正后用完整新包重复导入，并复验受影响的用途。

### 手机导入

用文件 App 或 AirDrop 打开 `.g4r`。手机与电脑在同一可信局域网时，也可从 Skill 根目录生成扫码导入码，需要 `qrencode` 或 macOS 的 Swift/CoreImage。

```sh
python3 scripts/serve_import_qr.py out.g4r --qr import.png --port 0
```

在 GUGU 取景时或用系统相机扫描 `import.png`，按导入提示操作。取景扫码或从系统打开会在配方入库后自动选用。若从配方管理页导入，入库后再手动选用。需要下载原文件时加 `--download-qr download.png`。工具会在局域网临时提供这一个包，传完用 Ctrl-C 停止。

## 6. 交付、发版与复核

- [ ] **快速试拍**。交付 `.g4r`、关键调值、依赖和手机上要看的效果。列明目标 App、最终包结构校验、目标 App 导入和实拍交付各自的结果或待验证项。
- [ ] **正式验收**。对同一候选记录取景、照片、Live Photo、视频与导入媒体后期编辑的实测和未验范围。附静态校验报告、风格合同、用途实现说明、输入清单、准确的节点引用和随包节点摘要、来源许可与已知限制。按[质量复核工作流](review.md#3-配方g4r复核清单)判定。
- [ ] **公开发布**。只在本次授权范围内提交已复核的最终候选，按下列步骤核对实拍封面、许可与包摘要。

- **发布 GitHub Release 收口步骤**：
  1. 产出最终候选 `.g4r`（App 导出或经干净暂存目录 `pack_g4.py --prepare`），运行 `python3 scripts/g4_check.py --release <包.g4r>`。维护者发布前另用匹配的内置节点目录复核。核验 **0 warning**、配方封面及随包节点封面均无残留元数据；
  2. 锁定该候选包身份，转入 [质量复核工作流](review.md) 做完整自检或交独立只读会话终审；若发现缺陷属于某节点本身，附证据转入 [节点开发工作流](node.md) 修复，节点更新后再更新配方引用与修订并重走第 1–2 步；
  3. 生成校验文件 `shasum -a 256 <包.g4r> > SHA256SUMS.txt`（Linux 可用 `sha256sum`），直接依据 `g4_check.py --release` 报告中的 `digest`、`sha256`、`bytes` 在 `README.md` 记录配方 ID、修订号、包身份、包文件 SHA-256 与体积；
  4. 将 `.g4r` 与 `SHA256SUMS.txt` 上传至 GitHub Release，不把 `.g4r` 提交进源码仓库（向 `gugu-hub` 提 PR 时另确认单文件 ≤ 1 MiB）。
