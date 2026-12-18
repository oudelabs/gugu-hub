# 智能拼图（Smart Collage）

[English](README.md) · 简体中文

一个面向 GUGU 后期编辑与配方创作的多图智能拼图节点（`ai.oudelabs.node.collage`）：在管线当前主图（照片 1）基础上，动态添加 1 至 8 张相册照片，根据实际已选张数（1–9 张）自动匹配合适版式，支持 6 大版式（加镜像共 12 种构图）、7 种画幅、首格指定、留白与圆角、色样预设及每张照片独立构图微调。

## 交互流程

1. **添加照片（自动识别张数）**
   - 管线当前输入画面自动作为「照片 1（主图）」。
   - 面板顶部外露「照片 2」「照片 3」「照片 4」，「更多照片（5–9）」折叠收纳在分组内。
   - 点击任意空位打开系统相册选图；已选后显示缩略图，可随时更换或移除。
   - 无论选择哪几个槽位，WASM `prepare` 自动把有效照片紧凑收拢为 `N` 张（1–9），立即重排为对应张数的最优布局，不留空洞。
2. **版式与画幅**
   - **版式**：均衡网格 / 左主右副 / 上主下副 / 横向连张 / 纵向长图 / 错落拼贴。
   - **画幅**：自动（按张数、版式与主图方向自动选摄影整数比）或固定 `1:1`、`4:5`、`3:4`、`4:3`、`9:16`、`16:9`。
   - **主格占比**：在左主右副、上主下副、错落拼贴下动态显示（40%–75%），调节主副区域分割比例。
   - **镜像版式**：一键左右或上下翻转版式（左主变右主、上主变下主）。
   - **首格照片**：一键将指定照片提拔至第 1 格（C 位大图）。
3. **样式与边框（折叠组）**
   - 填充方式（裁切填满 / 完整保留）、格间缝隙、外边距、抗锯齿圆角、背景色（含纯白、暖纸白、浅暖灰、柔沙、深炭、纯黑预设）。
4. **单图构图微调（折叠组）**
   - 通过「微调照片」选择器切换 `照片 1`–`照片 9`：
     - **照片 1（主图）**：支持原生 `point` 浮层直接拖动取景中心 + 缩放（1.0×–2.5×）。
     - **照片 2–9**：支持水平偏移、垂直偏移与缩放（1.0×–2.5×），裁切填满模式下自动限幅防露边。

## 节点身份与重建

| 字段 | 值 |
| --- | --- |
| 节点 ID | `ai.oudelabs.node.collage` |
| 版本 | `1.0.0` |
| 分类 | `info`（工具） |
| G4 协议级别 | `2` |
| 几何 | `affine`（单步无状态 WGSL + WASM `prepare`） |

成品摘要见[英文登记表](README.md#package-identity)。

### 本地构建与校验

在仓库根目录运行，需要 Python 3.11+、支持 `wasm32` 的 Clang 和 `wasm-ld`。

```sh
python3 nodes/collage/sources/build.py --output nodes/collage/release-out
python3 skills/gugu-creator/scripts/g4_check.py --release nodes/collage/release-out/collage.g4n
```

封装单节点体验配方并在电脑浏览器 WebGPU 预览或扫码导入手机：

```sh
# 封装四用途单节点配方
python3 skills/gugu-creator/scripts/pack_g4.py --wrap-recipe \
  nodes/collage/release-out/collage.g4n \
  nodes/collage/release-out/collage.g4r

# 电脑 WebGPU 实时预览与加图调参
python3 skills/gugu-creator/scripts/preview_g4.py \
  nodes/collage/release-out/collage.g4n --image /path/to/photo.jpg

# 局域网二维码导入 GUGU 手机端
python3 skills/gugu-creator/scripts/serve_import_qr.py \
  nodes/collage/release-out/collage.g4r --qr import.png --port 0
```

扫码需安装 `qrencode`，macOS 也可用 Swift 和 Core Image。仅在可信局域网内分享，导入完成后按 Ctrl+C 停止。

## 许可

源码与随包封面均为 [MIT License](LICENSE)。
