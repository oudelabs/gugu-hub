# GUGU 光谱胶片节点 Spektranode

[English](README.md) · 简体中文

Spektranode（`ai.oudelabs.node.spektranode`，G4 协议级别 2，分类 `film`）用物理光谱数据模拟胶片与暗房印放，从 [Spektrafilm](https://github.com/andreavolpato/spektrafilm) 移植。上游版本为 `v0.3.4`，提交为 `3bb2c2d2801ff68b92019cf1dbcbb133d60832bc`。

## 许可与署名

- `bake.py`、`build.py`、`prepare.c` 和 WGSL 源码采用 [GPL-3.0-only](LICENSE)。WGSL 辅助函数是独立的 GPL 实现。仅构建时使用的 [G4 WASM 头文件](../../skills/gugu-creator/references/g4_node.h)采用 MIT。
- Andrea Volpato／Spektrafilm 的光谱胶卷与相纸配置，以及由其派生的 `materials/stocks.f32`，采用 [CC BY-SA 4.0](SPEKTRAFILM_LICENSE.txt)。OUDE 将 8 款配置烘焙为 192×192×3 光谱表、256×3 密度及 DIR 曲线和 33³×3 印放及扫描 LUT。详见 [CHANGELOG.txt](CHANGELOG.txt)，包内对应 `licenses/changelog.txt`。
- 上游胶卷名的商标归各权利方。界面使用下表短码。项目与胶卷厂商无隶属或背书关系。
- 封面采用 CC BY-SA 4.0，基于 Basile Morin 的首尔街景照片裁切成 4:3（640×480，去除 EXIF），左侧为原图，右侧应用 Spektranode `1.0.0` 的 P400。见[来源与许可](cover-notice.txt)。

## 成品包

当前源码构建 `2.0.0`，成品摘要见[英文登记表](README.md#release-package)。此前的包见 [1.0.1 源码及摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/spektranode)。

## 参数

| 参数 | 类型 | 范围或选项 | 默认值 | 用途 |
| --- | --- | --- | --- | --- |
| `film` | `choice` | 下表八项 | P400（`portra-400`） | 胶卷以及匹配的暗房印放或幻灯片扫描 |
| `exposure` | `number` | −2.0…+2.0 EV，步长 0.1 | 0.0 EV | 入射曝光补偿，倍率 `2^EV` |
| `halation` | `number` | 0.0…2.0×，步长 0.05 | 1.0× | 多次散射光晕强度，0 关闭 |
| `grain` | `number` | 0.0…2.0×，步长 0.05 | 1.0× | 物理稀化泊松模型的银盐颗粒强度 |

| 代码 | 值 | 短码 | 上游胶卷配置 | 上游相纸或扫描 | 参考光源 |
| --- | --- | --- | --- | --- | --- |
| 0 | `portra-400` | P400 | `kodak_portra_400` | `kodak_portra_endura` | D55 |
| 1 | `gold-200` | G200 | `kodak_gold_200` | `kodak_endura_premier` | D55 |
| 2 | `ektar-100` | EK100 | `kodak_ektar_100` | `kodak_endura_premier` | D55 |
| 3 | `vision3-250d` | 250D | `kodak_vision3_250d` | `kodak_2383` | D55 |
| 4 | `vision3-500t` | 500T | `kodak_vision3_500t` | `kodak_2383` | 钨丝灯 |
| 5 | `pro-400h` | 400H | `fujifilm_pro_400h` | `fujifilm_crystal_archive_typeii` | D55 |
| 6 | `velvia-100` | V100 | `fujifilm_velvia_100` | 直接扫描幻灯片 | D55 |
| 7 | `kodachrome-64` | K64 | `kodak_kodachrome_64` | 直接扫描幻灯片 | D55 |

## 从源码构建

烘焙使用 Python 3.13，安装 `numpy`、`scipy`、`colour-science`、`opt-einsum`、`pillow`、`scikit-image` 和 `numba`。Spektrafilm 须检出到上文固定的提交。已有烘焙数据时，制包只需要 Python 3.11+、带 `wasm32` 目标的 LLVM `clang` 和 `wasm-ld`。macOS 使用 Homebrew 时可运行 `brew install llvm lld`。

```bash
# 1. Bake spectral tables, characteristic curves, and print/scan 3D LUTs from upstream
python3 sources/bake.py \
  --upstream /path/to/spektrafilm \
  --output bake-out

# 2. Build the portable unsigned G4 node package (reads local LICENSE / cover.jpg / cover-notice.txt by default)
python3 sources/build.py \
  --bake bake-out \
  --output release-out

# 3. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/spektranode.g4n

# 4. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/spektranode.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/spektranode.g4n --qr import.png --port 0
```

输出 `release-out/spektranode.g4n` 可经文件或局域网二维码导入 GUGU。

## 实现与用途

- **颜色参考域。** 预乘扩展线性 Rec.2020／D65，`colorDomain` 声明从 `any` 到 `display`。配方可对照片采用自定义场景线性 RAW 显影与自动曝光，取景和视频则用 Apple Log／Log 2。
- **照片。** 运行完整九步 `film_plan`。相纸和幻灯片片基的峰值反射或透射率为 0.60…0.77，故 `hdr: "discard"`。
- **视频与 Live Photo。** 动态帧运行 `film_plan`。颗粒按帧种子变化，独立于跨帧状态。
- **取景。** `realtime_plan` 使用相同九步成像，网格步长至少为 2，最大 σ 为 3.2／3.0，半径至多 8 格，覆盖 2.5σ。`prepare_rt` 仅绑定 `film` 和 `halation`，`exposure` 与 `grain` 的修改无需重复准备或分配中间贴图。
- **导入素材。** 节点无状态且无运行输入依赖。
- **尺度与内存。** 以 35 mm 画幅短边 24 mm 为准，`pixel_size_um = 24000 / min(w, h)`。宽度超过 4096 像素时统一限制网格步长。正式计划的网格步长至少 2，最大 σ 为 4.0，半径至多 12 格，覆盖 3.0σ。在步骤 5 同时占用两张全尺寸 `rgba16float`（`temp.raw` 和 `temp.log_raw`）。当前计划按整图执行。若要开启分块，须先将相应步骤改为按局部坐标写出，再与整图逐像素对照。

## 与上游实现的差异

- 停用全局自动曝光、扫描锐化和随机眩光，以保证取景和视频稳定。
- `exposure` 直接应用曝光补偿，不使用放大机印放曝光补偿。
- 省略约 2 μm 的乳剂内微散射。高反差微边缘略锐，颗粒为 0 时同图 sRGB MAE 约为 1.1…1.9／255。
- 多跳光晕与 DIR 扩散用等效宽度的可分离高斯近似。`dir_down` 先逐像素查非线性曲线、再盒式平均，避免对数域的硬边伪影。
- 用 PCG 和 Irwin–Hall(4) 近似产生噪声，结合稀化泊松标准差及 σ = 0.65 的 3×3 高斯相关核。归一化后与上游单层颗粒的 RMS 一致，分块不改变种子，也无需额外全尺寸噪声贴图。
