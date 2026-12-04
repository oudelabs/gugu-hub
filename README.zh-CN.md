# GUGU Hub

[English](README.md) · 简体中文

**GUGU 是一款手机相机软件。它把手机相机强大的成像能力开放给创作者。** 你可以用 RAW 显影和 Apple Log 做专业调色，把夜里的车流拍成光轨，也可以为人像调整底妆、唇色和腮红。打开 GUGU 就能选一套内置配方拍摄，也可以做一套自己的。

GUGU 负责采集、对焦、曝光、显影、色彩管理和成片交付。配方可以设置采集方式、编排节点，节点则定义画面怎么处理。你可以调整已有节点的参数，也可以用 WGSL 写新的处理效果。一套配方可以分别为实时取景、照片、Live Photo 和视频安排成像路线，也能导出分享。

GUGU Hub 由 OUDE（杭州偶得网络科技有限公司）维护。这里提供 GUGU 文件格式规范、制作工具、创作 Skill 和可供复现的示例。

[gugu.cam](https://gugu.cam/) · [开始试拍](#开始试拍) · [规范与工具](#规范与工具)

## 看一个成像示例

![Spektranode P400 胶片效果下的首尔街景](recipes/spektranode/media/cover.jpg)

*Spektranode P400 成像示例。原图由 Basile Morin 拍摄，经裁切和胶片模拟处理，改编图采用 CC BY-SA 4.0。* [原图来源与许可](recipes/spektranode/licenses/cover.txt)

## 开始试拍

首批示例适用于 **GUGU iOS 1.0.0（G4 ABI 1）**。配方的取景快捷项（`quickSettings`）需要支持 ABI 2 的 GUGU 版本。

- **试拍现成配方。** 下载 Spektranode 配方，通过「文件」或 AirDrop 用 GUGU 打开，就能试拍上面的效果。 [下载 Spektranode.g4r](https://github.com/oudelabs/gugu-hub/releases/download/recipe/spektranode/v3/spektranode.g4r) · [从源码打包](recipes/spektranode/README.zh-CN.md#从源码制包)
- **自己做一套配方。** 在 App 的配方编辑器里选现有节点、连线和调参。例如添加内置 LUT 节点、导入自己的 `.cube`，核对输入和输出色彩空间，再试拍并导出 `.g4r`。 [内置节点能力](skills/gugu-creator/references/official-node-capabilities.md) · [配方制作流程](skills/gugu-creator/workflows/recipe.md)
- **开发自己的节点。** 从纯 WGSL 的 Duotone 开始，在浏览器里调它的双色效果，再打包成 `.g4n`。手机导入后，把节点加进配方线路就能试拍。下面的命令可在仓库根目录运行，电脑需要 Python 3.11+ 和支持 WebGPU 的浏览器。 [Duotone 源码与打包步骤](nodes/duotone/README.zh-CN.md)

  ```sh
  python3 skills/gugu-creator/scripts/preview_g4.py nodes/duotone/package
  ```

用 AI 编程工具创作时，把整个 `skills/gugu-creator/` 装进工具的 Skills 目录，再交给它具体任务，例如「把这个 LUT 做成能在 GUGU 上试拍的配方」。 [gugu-creator](skills/gugu-creator/SKILL.zh-CN.md) · [独立分发许可](skills/gugu-creator/LICENSE.zh-CN.md)

文件、AirDrop 和局域网扫码导入都无需注册账号。iOS 版导入第三方节点时会在设备上编译包内的 WGSL。面向 Android 交付时，请核对目标 GUGU 版本对第三方节点的支持。 [导入与导出](skills/gugu-creator/references/g4.md#导入与导出)

## GUGU 文件格式与示例

G4 是下面三种文件格式的统称。

| 资源 | 用途 | 示例 |
| --- | --- | --- |
| 节点 `.g4n` | 定义一步画面处理，例如调色、加光晕或应用妆容 | [Duotone 双色调](nodes/duotone/README.zh-CN.md)、[Spektranode 胶片模拟](nodes/spektranode/README.zh-CN.md)、[Pixelate 像素化](nodes/pixelate/README.zh-CN.md)、[Emboss 浮雕](nodes/emboss/README.zh-CN.md)、[CRT 老屏幕](nodes/crt/README.zh-CN.md) |
| 配方 `.g4r` | 组合节点、参数和材料，设定各拍摄用途的路线 | [Spektranode 胶片配方](recipes/spektranode/README.zh-CN.md)组合了内置自动曝光和开源胶片节点，可在 App 中切换 8 款胶卷。 |
| 原始素材组 `.g4o` | 保存处理前的真实采集输入，供调校与复现 | [Autumn Ginkgo](originals/autumn-ginkgo/README.zh-CN.md)包含 `linear-raw`、`raw`、`log`、`system` 四类输入。 |

## 规范与工具

### 文档

规范和 ABI 文件位于 `skills/gugu-creator/references/`。

- [G4 包格式与版本规则](skills/gugu-creator/references/g4.md)
- [节点规范](skills/gugu-creator/references/node-guide.md) · [节点运行接口](skills/gugu-creator/references/node-interface.md)
- [配方规范](skills/gugu-creator/references/recipe-guide.md) · [原始素材规范](skills/gugu-creator/references/original-guide.md)

官方节点随 GUGU App 提供。`ai.oude.node.` 是内置节点保留前缀，创作者应使用自己的 ID。配方引用内置节点时只写 ID 和版本。 [官方节点规则](skills/gugu-creator/references/g4.md#官方节点)

### 工具

从仓库根目录运行。封装和校验只用 Python 3.11+ 标准库。预览在本机浏览器运行，需要 WebGPU。生成局域网导入码需要 `qrencode`，macOS 也可以用 Swift/CoreImage。

```sh
# 封装示例节点，自动填写清单摘要
python3 skills/gugu-creator/scripts/pack_g4.py --prepare nodes/duotone/package duotone.g4n

# 静态校验节点包。配方和素材组用同一个校验器
python3 skills/gugu-creator/scripts/g4_check.py duotone.g4n

# 给已有的配方包生成手机导入码
python3 skills/gugu-creator/scripts/serve_import_qr.py path/to/recipe.g4r --qr import.png --port 0
```

校验报告包含 `digest`、`warnings` 和 `notChecked`。画质、性能和四种用途的实际交付请在手机上验证。 [质量复核清单](skills/gugu-creator/workflows/review.md)

## 分发与参与

- **分发作品。** 用文件、AirDrop 或局域网导入码分享。公开发布前核对封面、许可和包摘要。 [制作、分发与检查](skills/gugu-creator/references/g4.md#制作分发与检查)
- **提交你的作品。** 欢迎通过 PR 投稿开源节点、配方和可公开分发的原始素材组，也欢迎改进已有作品。审核通过后由维护者收录并发布成品。你也可以在自己的渠道分发。 [投稿清单](CONTRIBUTING.zh-CN.md#提交你的作品)
- **许可与安全。** 规范、工具、示例代码和素材分别按其许可使用。安全问题请发邮件至 [support@oude.ai](mailto:support@oude.ai) 私下报告。 [许可声明](LICENSE.zh-CN.md) · [安全政策](SECURITY.zh-CN.md)
