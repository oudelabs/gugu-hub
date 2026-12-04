# 配方制作工作流

[English](recipe.en.md) · 简体中文

把用户的风格目标转化为可跨真实场景复用的完整 `.g4r` 配方。本工作流与规范不一致时以 [配方规范](../references/recipe-guide.md) 与 [G4 通用包格式](../references/g4.md) 为准。

## 快速试拍内置节点配方

先确认想拍出的效果和关键调值，从[内置节点能力说明](../references/official-node-capabilities.md)选节点。标准 `.cube` 和 PNG 3D LUT 使用内置 LUT 节点。已有节点缺少必要的处理或交互时，再去[开发自制节点](node.md#快速试拍自制节点)。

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

手头只有 LUT 文件时，先走 App 制作路径。交付按[试拍清单](#6-交付发版与复核)收口。

## 1. 风格合同与节点选择

- **先写风格合同**：把明暗、高光过渡、黑位、肤色／中性色、饱和关系、细节与颗粒写成可观察目标，写清适用输入、可接受的损失与已知坏例。引用真实作者、作品或胶片时核对来源，创作解释如实标注；浏览参考不等于可将其用作测试输入。
- **确定分类**：按 [配方分类](../references/recipe-guide.md#配方分类) 依据整套成片的主要目标确定主分类 `category` 与补充标签，并记录归属理由。
- **优先组合已有节点**：按目标查 [GUGU 内置节点能力说明](../references/official-node-capabilities.md)，选定目标 App 可用的节点版本，核对颜色域、许可与用途支持。用 `.cube` 或 PNG 3D LUT 时先选内置 LUT 节点。手写配方时，按 [节点实例](../references/recipe-guide.md#节点实例) 为 PNG LUT 写齐 `layout`，并核对目标节点的 `accept`。
- **能力缺口转节点工作流**：优先通过配方实例参数设定想要的初始效果。现有节点、参数和材料无法完成必要的处理或交互时，转入 [节点开发工作流](node.md) 实现缺口，其余步骤仍可使用已有节点。
- **颜色预设只是编辑快捷方式**：配方保存的是实际 RGBA 调值，调校以最终成片为准。依赖节点的准确包身份变化后，按修订规则更新引用并重验。

## 2. 五场景覆盖、路线与取景性能设计

- **四种拍摄用途必须全部可执行、可交付**：按 [四种用途](../references/recipe-guide.md#四种用途) 为照片、Live Photo（动图）、取景与视频分别明确是完整效果、简化还是直通，并说明理由。允许某用途没有风格效果，但不允许缺路线、吞异常、返回旧帧或临时停用节点。Live Photo 须核对真实静动态配对，不由照片＋视频推定。
- **导入媒体后期编辑同样可用**：在媒体工作区对导入的照片、视频或 Live Photo 套用和编辑配方时，没有触摸、摇晃、重力和加速度，也没有快门检查点；确保选用节点的交互输入为 `missing: "omit"`（不用会 `reject` 的节点卡死编辑），且有状态／动态节点在零状态首次推进或从首帧起推进时画面成立；同时保证 `point`、`layout`、`crop` 与参数控件在编辑器校样中交互顺畅。
- **取景路线先定预算**。列出目标设备、规格与[帧率目标](../references/review-evidence.md#四用途真机与性能指标)。先利用节点已有的轻量 `preview` 计划。串联大半径滤波、粒子或分析后仍超预算时，用 `uses.<模式>.preview` 分线。比如[夜景光晕示例](../references/recipe-guide.md#配方清单示意)让取景保留相同影调，成片再加光晕。若光晕影响拍摄构图，取景中应保留[轻量光晕](node.md#先设计取景计划)。
  - 善用节点自带的 `passthroughWhenZero` 与 `requiredBy`（未使用的效果参数保持归零），避免为停用或不生效的参数白白触发人脸／蒙版分析。
- **用途字段映射**。按[用途字段](../references/recipe-guide.md#用途)绑定照片、Live Photo 和视频，各模式可独立选取景路线。使用多帧合成时同时核对采集方式与输入来源。
- **遵守规模上限**：最多 256 个节点实例（含停用与未接入）、1–8 条路线，每条路线按输入来源计含输入输出最多 16 个节点（默认序列与各 `bySource` 序列最多 14 个实例；RAW 显影不占名额）。
- **输入来源（`inputs[].sources`）选型原则**：
  - **默认只写 `["system"]`**：创意效果（描边、像素、CRT、水波、粒子等）、妆容、边框／工具、光学叠加及普通显示域调色，只声明 `["system"]`。只要写入 `linear-raw`／`raw`／`log`，App 会把拍照默认切到 RAW、取景优先切到 Log，对非重画质配方反而拖慢快门、增大体积和发热，且绕开普通照片的快捷管线。
  - **仅重画质／专业影调与胶片配方才加 RAW／Log**：只有真正需要场景线性宽容度、自定义 RAW 显影、胶片模拟或 Log LUT 调色的配方，才声明 `linear-raw`、`raw`、`log` 并配套配置 `inputs[].rawDevelopment`；停用显影时保留原设置并写 `"rawDevelopmentEnabled": false`（详见 [输入与输出](../references/recipe-guide.md#输入与输出)）。
- **共用与分线**：效果、参数和顺序相同的部分共用同一批节点实例，只有效果链、来源或输入几何不同时才分线；有状态节点建议同时放入对应拍摄模式的取景路线以提供快门检查点，规范化输入几何不兼容的用途不得共用同一个有状态实例，见 [状态时序](../references/node-interface.md#状态时序)。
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
    生成后以 `g4_check.py --release` 最终核验（同时会检查随包自制节点的封面）。
- **依赖都要能执行**：随包的自制节点保留全部 `shaders/<程序名>.wgsl` 及清单摘要，供 App 导入编译；App 不加载随包节点的 `builds/`，节点 ID 也不得以 `ai.oude.node.` 开头，否则整包被拒。引用内置官方节点时只在 `nodes[].node` 写 `id` 与 `version`，不写 `digest`，不随包放节点；导入时 App 核对所引用版本是否内置，没有时需要更高版本的 App，旧版 App 会提示更新。配方可无签名分享。见[依赖与升级](../references/recipe-guide.md#依赖与升级)与[配方包格式](../references/recipe-guide.md#配方包格式)。
- **多语言与首次取景提示**：名称与说明写文案 key，至少完整提供默认语言；按实际成片起名，不用厂商、品牌或胶卷全称（模拟某款胶卷时可沿用胶片节点的通用简称或片号，如 P400、5219）。需要引导取景动作或拍摄条件时，可选填 `firstUseHint`（单行纯文本，去首尾空白后 1–80 Unicode 标量；多帧照片配方仅在照片模式展示），见 [配方多语言](../references/recipe-guide.md#配方多语言) 与 [首次取景提示](../references/recipe-guide.md#首次取景提示)。
- **不混入临时或隐私数据**：本次拍摄的 EXIF、位置、人脸分析与触摸轨迹不回写配方；原始测试照片独立于配方，未授权公开时不随包附带。

## 5. 校验、预览与手机试拍

1. **静态校验**：对最终 `.g4r` 运行 `python3 scripts/g4_check.py <包>`，核对配方及每个随包节点的清单与摘要。逐条查看 `warnings`；提示保留 ID 或随包节点缺少 `shaders/` 时，修复依赖，更新配方引用，重新封装和校验。
2. **本地出图（可选）**：当前内置的 `scripts/preview_g4.py` 仅支持单个 `.g4n` 节点预览，尚不支持多节点 `.g4r` 配方整链预览。若自备能执行 `.g4r` 的环境，可批量渲染代表场景并输出对比图，核对风格目标、跨场景一致性与多画幅排版。
3. **手机真机试拍与编辑**：按[手机导入](#手机导入)打开同一个 `.g4r`，再核对：
   - 验证导入／导出往返保留全部路线、调值、停用节点与依赖；
   - 逐项核对取景（含流畅度与帧率）、照片、Live Photo（动图）、视频以及导入媒体后期编辑的真实执行、交付与画面；
   - 核对画面编辑控件（`point`、`layout`、`crop`）在编辑与任务占用期的行为（任务占用期不可修改配方，水面、粒子等实时交互照常可用）；
   - 如有依赖节点尚未通过独立复核，在交付记录中标明“依赖待节点复核”。

### 手机导入

用文件 App 或 AirDrop 打开 `.g4r`。手机与电脑在同一局域网时，也可从 Skill 根目录生成扫码导入码，需要 `qrencode` 或 macOS 的 Swift/CoreImage。

```sh
python3 scripts/serve_import_qr.py out.g4r --qr import.png --port 0
```

在 GUGU 取景时或用系统相机扫描 `import.png`，按导入提示操作。取景扫码或从系统打开会在配方入库后自动选用。若从配方管理页导入，入库后再手动选用。需要下载原文件时加 `--download-qr download.png`。工具会在局域网临时提供这一个包，传完用 Ctrl-C 停止。

## 6. 交付、发版与复核

- [ ] **快速试拍**。交付 `.g4r`、校验结果、关键调值、依赖和手机上要看的效果。缺设备或权限时标明「待试拍」。
- [ ] **正式验收**。对同一候选记录取景、照片、Live Photo、视频与导入媒体后期编辑的实测和未验范围。附静态校验报告、风格合同、用途实现说明、输入清单、准确的节点引用和随包节点摘要、来源许可与已知限制。按[质量复核工作流](review.md#3-配方g4r复核清单)判定。
- [ ] **公开发布**。只在本次授权范围内提交已复核的最终候选，按下列步骤核对实拍封面、许可与包摘要。

- **发布 GitHub Release 收口步骤**：
  1. 产出最终候选 `.g4r`（App 导出或经干净暂存目录 `pack_g4.py --prepare`），运行 `python3 scripts/g4_check.py --release <包.g4r>`，核验 **0 warning**、配方封面及随包节点封面均无残留元数据；
  2. 锁定该候选包身份，转入 [质量复核工作流](review.md) 做完整自检或交独立只读会话终审；若发现缺陷属于某节点本身，附证据转入 [节点开发工作流](node.md) 修复，节点更新后再更新配方引用与修订并重走第 1–2 步；
  3. 生成校验文件 `shasum -a 256 <包.g4r> > SHA256SUMS.txt`（Linux 可用 `sha256sum`），直接依据 `g4_check.py --release` 报告中的 `digest`、`sha256`、`bytes` 在 `README.md` 记录配方 ID、修订号、包身份、包文件 SHA-256 与体积；
  4. 将 `.g4r` 与 `SHA256SUMS.txt` 上传至 GitHub Release，不把 `.g4r` 提交进源码仓库（向 `gugu-hub` 提 PR 时另确认单文件 ≤ 1 MiB）。
