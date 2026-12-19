# GUGU Hub

[English](README.md) · 简体中文

**用 GUGU 拍照，你可以先选一台喜欢的相机，再配上自己喜欢的成片风格。** 比如用翻盖机的按键拍照，套用胶片配方。换一台相机，也可以继续用这套配方。

GUGU Hub 由 OUDE（杭州偶得网络科技有限公司）维护。这里有面向 **GUGU iOS 1.1.0** 的相机、配方、节点和原始素材，也提供创作工具与一致性验证套件。

| 想做什么 | 从这里开始 | 可以改什么 |
| --- | --- | --- |
| 做一台相机 `.g4c` | [改一台现成的相机](#制作自己的相机) | 取景框、快门、拨盘和拍完后的收片动画。可以自带配方 |
| 调一套配方 `.g4r` | [把 LUT 做成配方](skills/gugu-creator/workflows/recipe.md) | 采集方式、节点参数，以及取景、照片、实况照片和视频各自的处理路线 |
| 写一个节点 `.g4n` | [用 WGSL 做双色调](nodes/duotone/README.zh-CN.md) | 一步图像处理，让其他配方也能使用这个效果 |

想直接试拍，可以先[比较四台相机并下载](cameras/README.zh-CN.md)，再到 [Releases](https://github.com/oudelabs/gugu-hub/releases) 选择 G4 协议级别 2 的节点和配方。下载后可对照随附的 `SHA256SUMS.txt` 核对文件。导入后由 GUGU 负责对焦、曝光、采集、显影、色彩管理与保存。

[gugu.cam](https://gugu.cam/) · [选相机](cameras/README.zh-CN.md) · [开始试拍](#开始试拍) · [规范与工具](#规范与工具) · [一致性验证](conformance/README.zh-CN.md)

## 看一个成像示例

![Spektranode P400 胶片效果下的首尔街景](recipes/spektranode/media/cover.jpg)

*Spektranode P400 成像示例。原图由 Basile Morin 拍摄，经裁切和胶片模拟处理，改编图采用 CC BY-SA 4.0。* [原图来源与许可](recipes/spektranode/licenses/cover.txt)

## 开始试拍

- **试拍上图的胶片效果。** 在 [Releases](https://github.com/oudelabs/gugu-hub/releases) 查找 Spektranode 配方修订 4，也可以[从源码打包](recipes/spektranode/README.zh-CN.md#从源码制包)。用「文件」或 AirDrop 在 GUGU 中打开配方，选择 P400。部分场景中，照片的明暗和颜色会与取景或实况照片不同。旧版 App 用户可[下载修订 3](https://github.com/oudelabs/gugu-hub/releases/download/recipe/spektranode/v3/spektranode.g4r)。
- **自己做一套配方。** 在 App 的配方编辑器里选现有节点、连线和调参。例如添加内置 LUT 节点、导入自己的 `.cube`，核对输入和输出色彩空间，再试拍并导出 `.g4r`。 [内置节点能力](skills/gugu-creator/references/official-node-capabilities.md) · [配方制作流程](skills/gugu-creator/workflows/recipe.md)
- **开发自己的节点。** 从纯 WGSL 的 Duotone 开始，在浏览器里调它的双色效果，再打包成 `.g4n`。手机导入后，把节点加进配方线路就能试拍。下面的命令可在仓库根目录运行，电脑需要 Python 3.11+ 和支持 WebGPU 的浏览器。 [Duotone 源码与打包步骤](nodes/duotone/README.zh-CN.md)

  ```sh
  python3 skills/gugu-creator/scripts/preview_g4.py nodes/duotone/package
  ```

用 AI 编程工具创作时，把整个 `skills/gugu-creator/` 装进工具的 Skills 目录，再交给它具体任务，例如「用 FIELD M 做一台双拨盘相机，保留公共配方」或「把这个 LUT 做成能在 GUGU 上试拍的配方」。 [gugu-creator](skills/gugu-creator/SKILL.zh-CN.md) · [独立分发许可](skills/gugu-creator/LICENSE.zh-CN.md)

文件、AirDrop 和局域网扫码导入都无需注册账号。iOS 版导入第三方节点时会在设备上编译包内的 WGSL。面向 Android 交付时，请核对目标 GUGU 版本对第三方节点的支持。 [导入与导出](skills/gugu-creator/references/g4.md#导入与导出)

## 制作自己的相机

G4C 相机（`.g4c`）定义取景框、操作方式和拍摄反馈，可以用公共配方，也可以自带配方。[GUGU Creator](skills/gugu-creator/SKILL.zh-CN.md) 已含检查器和四份可修改源码。在装有 Python 3.11+ 和 Swift 命令行工具的 macOS 上，从仓库根目录执行。

```sh
python3 skills/gugu-creator/scripts/camera_package.py init ../my-camera --from after-school --title "Blue Hour"
python3 skills/gugu-creator/scripts/camera_package.py build --trial 1 --index-files ../my-camera ../blue-trial.g4c
python3 skills/gugu-creator/scripts/camera_package.py check ../blue-trial.g4c
python3 skills/gugu-creator/scripts/camera_package.py preview ../blue-trial.g4c ../blue.html
```

用 `--trial N` 从原目录生成稳定的独立试装 ID 和试装修订 N，只改输出包的根清单。更新已装试用版时提高 N。分发时从原目录去掉该选项重新制包，使用源码中的 ID 和修订。 发布检查用 `--release`，它会拒绝试装身份，与 `--trial` 互斥。

浏览器里的布局图用封面代替取景画面。用「文件」或 AirDrop 打开 `blue-trial.g4c`，也可以在 GUGU 的「设置 → 切换相机」里导入。用局域网导入码时，让手机和电脑连到同一可信网络，用 GUGU 取景器或系统相机扫码。**导入后，在「切换相机」中选用新相机。** 实际手势、动画和保存结果请在手机上确认。

第一次做可以从单拍示例「创作起点」开始。FIELD M 演示双拨盘与手动曝光，MMS 03 演示翻盖和两套自带配方，放课后演示对焦锁定、切换镜头和收片。

[相机制作流程](skills/gugu-creator/workflows/camera.md) · [相机格式](skills/gugu-creator/references/camera-guide.md) · [创作起点、FIELD M、MMS 03 和放课后源码](skills/gugu-creator/assets/cameras/)

## GUGU 文件格式与示例

相机由 `camera_package.py` 制作和检查，其他三类文件由 `g4_check.py` 检查。

| 资源 | 用途 | 示例 |
| --- | --- | --- |
| 相机 `.g4c` | 定义拍摄首页、操作和反馈，按需携带配方 | [选机与下载](cameras/README.zh-CN.md) · [复建与摘要](skills/gugu-creator/workflows/camera-starter.md) |
| 节点 `.g4n` | 定义一步画面处理，例如调色、加光晕或应用妆容 | [智能拼图](nodes/collage/README.zh-CN.md)、[Duotone 双色调](nodes/duotone/README.zh-CN.md)、[Spektranode 胶片模拟](nodes/spektranode/README.zh-CN.md)、[Pixelate 像素化](nodes/pixelate/README.zh-CN.md)、[Emboss 浮雕](nodes/emboss/README.zh-CN.md)、[CRT 老屏幕](nodes/crt/README.zh-CN.md)、[Riso 孔版印刷](nodes/riso/README.zh-CN.md) |
| 配方 `.g4r` | 组合节点、参数和材料，设定各拍摄用途的路线 | [Spektranode 胶片配方](recipes/spektranode/README.zh-CN.md)组合了内置自动曝光和开源胶片节点，可在 App 中切换 8 款胶卷。 |
| 原始素材组 `.g4o` | 保存处理前的真实采集输入，供调校与复现 | [Autumn Ginkgo](originals/autumn-ginkgo/README.zh-CN.md)包含 `linear-raw`、`raw`、`log`、`system` 四类输入。 |

## 规范与工具

### 文档

中英文规范、[WGSL 接口布局](skills/gugu-creator/references/g4-abi-2.wgsl)和 [C 头文件](skills/gugu-creator/references/g4_node.h)位于 `skills/gugu-creator/references/`。

- [相机格式](skills/gugu-creator/references/camera-guide.md) · [相机字段表](skills/gugu-creator/references/camera-fields.md)
- [G4 包格式与版本规则](skills/gugu-creator/references/g4.md)
- [节点规范](skills/gugu-creator/references/node-guide.md) · [节点运行接口](skills/gugu-creator/references/node-interface.md)
- [配方规范](skills/gugu-creator/references/recipe-guide.md) · [原始素材规范](skills/gugu-creator/references/original-guide.md)

官方节点随 GUGU App 提供。`ai.oude.node.` 是内置节点保留前缀，创作者应使用自己的 ID。配方引用内置节点时只写 ID 和版本。 [官方节点规则](skills/gugu-creator/references/g4.md#官方节点)

### 工具

从仓库根目录运行。封装和校验需要 Python 3.11+，含 `.m4a` 音频的包还需要用 FFmpeg 验证解码。节点成像预览在本机浏览器运行，需要 WebGPU。相机布局示意可直接在浏览器中打开。生成局域网导入码需要 `qrencode`，macOS 也可以用 Swift/CoreImage。

```sh
# 封装示例节点，自动填写清单摘要
python3 skills/gugu-creator/scripts/pack_g4.py --prepare nodes/duotone/package duotone.g4n

# 静态校验节点包。配方和素材组用同一个校验器
python3 skills/gugu-creator/scripts/g4_check.py --release duotone.g4n

# 给已有的配方包生成手机导入码
python3 skills/gugu-creator/scripts/serve_import_qr.py path/to/recipe.g4r --qr import.png --port 0
```

校验报告包含 `digest`、`warnings` 和 `notChecked`。要复现同一次检查，请用 `python3 skills/gugu-creator/scripts/g4_check.py --identity` 核对 Creator 的发行清单、检查器和规则摘要。画质、性能和四种用途的实际交付请在手机上验证。 [质量复核清单](skills/gugu-creator/workflows/review.md)

### 验证读取器与 GPU 后端

开发者可以按[一致性验证指南](conformance/README.zh-CN.md)选择套件，用来[比对四种包的读取结果](conformance/formats/README.zh-CN.md)，或[检查 WGSL 编译诊断与成像结果](conformance/wgsl/README.zh-CN.md)。检查自己的作品直接用上面的 Creator 工具即可。

## 分发与参与

- **分发作品。** 用文件、AirDrop 或局域网导入码分享。公开发布前核对封面、许可和包摘要。 [制作、分发与检查](skills/gugu-creator/references/g4.md#制作分发与检查)
- **提交你的作品。** 欢迎通过 PR 投稿开源节点、配方和可公开分发的原始素材组，也欢迎改进已有作品。审核通过后由维护者收录并发布成品。你也可以在自己的渠道分发。 [投稿清单](CONTRIBUTING.zh-CN.md#提交你的作品)
- **许可与安全。** 规范、工具、示例代码和素材分别按其许可使用。安全问题请发邮件至 [support@oude.ai](mailto:support@oude.ai) 私下报告。 [许可声明](LICENSE.zh-CN.md) · [安全政策](SECURITY.zh-CN.md)
