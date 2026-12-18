# Spektranode 胶片配方

[English](README.md) · 简体中文

以 [Spektranode 节点 2.0.0](../../nodes/spektranode/README.zh-CN.md) 为核心的开源胶片配方。配方 ID 为 `e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95`，修订号 `4`，G4 协议级别 2，分类 `vintage`。

## 来源与用途

- `linear-raw` 和 `raw` 使用自定义场景线性 RAW 显影（`overrides: {}`），再经内置自动曝光节点 `ai.oude.node.auto-exposure`（`1.0.1`，`metering: "overall"`）进入 Spektranode。`log` 和 `system` 直接进入 Spektranode。
- 默认是 P400（`portra-400`）、曝光 0.0 EV、光晕 1.0×、颗粒 1.0×。在 GUGU 的配方编辑器里可以切换八款胶卷。
- 照片在 `main` 路线执行 `film_plan`，HDR 余量按 `discard` 处理。Live Photo 的动态段也运行 `film_plan`，静态图取动图片段的关键帧。取景在同一路线使用 `realtime_plan`，视频在拍摄后用 `film_plan` 渲染并按帧种子生成颗粒。

**已知差异。** 部分场景的静态照片与取景、Live Photo 在明暗或颜色上有明显差异。

## 从源码制包

使用 Python 3.11+ 的标准库。先从上方节点源码构建 `spektranode.g4n` 2.0.0，然后在本目录运行：

Creator 可离线核对示例引用的自动曝光 1.0.1。运行 `g4_check.py --release /path/to/spektranode.g4r`，有警告即停止。节点可用性与实际成像在 App 确认。

```sh
python3 build.py   --node /path/to/spektranode.g4n   --output /path/to/spektranode.g4r

python3 ../../skills/gugu-creator/scripts/g4_check.py --release /path/to/spektranode.g4r
```

通过局域网二维码导入 iPhone：

```sh
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py /path/to/spektranode.g4r --qr import.png --port 0
```

## 成品包

修订 4 的参考包摘要见[英文登记表](README.md#release-package)。旧版可继续[下载修订 3](https://github.com/oudelabs/gugu-hub/releases/download/recipe/spektranode/v3/spektranode.g4r)，并查阅[当时的源码和摘要](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/recipes/spektranode)。

## 许可

- 配方清单和本地化文案采用 [CC BY 4.0](licenses/license.txt)，制包脚本采用 MIT。
- 随包 Spektranode 源码采用 GPL-3.0-only，烘焙光谱资料采用 CC BY-SA 4.0。
- 封面采用 [CC BY-SA 4.0](licenses/cover.txt)，由 Basile Morin 的照片经 P400 胶片模拟处理而成。
