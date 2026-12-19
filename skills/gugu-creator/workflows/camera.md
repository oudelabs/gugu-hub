# 制作 G4C 相机

[English](camera.en.md) · [单拍起步示例](camera-starter.md)

用户说「做一台涂鸦相机」，先分清想画在取景框上，还是让每张照片都带涂鸦边框。前者用 G4C 机身图层，后者走[配方流程](recipe.md)。两者都要时，分别设计并验证。只改成片时可直接交付配方。

## 先让它能拍

1. 确认目标 App 支持相机级别 1、相机导入和所需档位。完整 Skill 已带[格式指南](../references/camera-guide.md)、检查器和示例。
2. 选一次具体操作，例如「点按对焦，轻点拍照，拍完看缩略图」。从[起步示例](camera-starter.md)建立目录。保留一个取景器、可操作的快门，以及待机时单击直达的相册和设置。调整装饰时复查触区、横竖握持和中英文。文字用语言键，固定印字按原样显示。
3. 为新作品生成独立 ID。试装与公开发布各用独立 ID，各从修订 1 开始。安装或分发后，根清单有变化就提高对应身份的修订。补齐自己的无标题、无水印 1280 × 960 JPEG 封面 `media/cover.jpg`（最多 512 KiB）、来源和使用许可 `licenses/cover.txt`、作品许可 `licenses/license.txt`。标明复用内容的来源、许可与改动。去除不应公开的元数据。
4. 机身外层用 `cameraLevel: 1`。保留空的 `recipes` 即可使用公共配方。若需要专属风格，先单独验证 G4R，再按 `recipes/<id>/` 展开完整配方，保留清单原始字节，在相机的有序列表登记配方 ID、修订和清单 SHA-256。内嵌配方按自身 `g4Level` 判断兼容性。

自带配方与独立配方都要[写全实例参数](recipe.md#完整实例参数)。先逐份检查 `.g4r`，再检查最终 `.g4c` 报告中的 `creator` 和每份 `recipeChecks` 的 `officialNodes[].parameterCheck`、`compatibleCaptureModes` 与 `notChecked`。生成导入码前确认提供的是最后一次检查过的包。

`compatibleCaptureModes` 按机身顺序列出与配方已启用输入用途相符的档位。例如仅拍照的机身不能选用仅开启视频输入的配方，即使它最终输出照片。列表为空时，普通检查给出警告，`--release` 会失败。核对配方 `uses` 的 `enabled` 值和机身 `captureModes`，调整接线与操作入口或移除不匹配的配方。具体能否拍摄和交付仍需在目标设备确认。

## 按操作增加个性

| 想要的体验 | 制作与检查重点 |
| --- | --- |
| 手绘门板、宠物音效 | 依次放置 `finder`、`quick`、透明边框图。后两层的 `onFinder` 指向同一取景器，设 `pin: "fill"` 并省略 `inset`。展开检查四边。点播声音由配方快捷项和节点提供，机身负责放置快捷栏。检查导出的照片仍为预期画幅。 |
| 点按倍率切换镜头 | 设 `lensPolicy: "physical"`。在 `repeat` 层设 `source: "physicalLenses"`、`select: "cycle"`。检查前摄隐藏、单镜头不切换、多镜头循环、配置失败回退和切换后对焦。 |
| 录时与收片 | 用 `when` 根据实际阶段显隐，用 `bindings` 驱动位移或进度。收片需同时声明根字段 `photoCycleMs`、`body.stages` 的 preparing、presenting、holding、dismissing 四段，以及唯一一个收起用的顶层 `group`。示例的相册 ID 为 `album`，组上设 `"motion":{"kind":"moveTo","target":"album"}`，组内用一个图层以 `preview: "capture"` 显示本拍成片。检查慢出图、停留、拖动、收回和减弱动态效果。收片完成不能证明保存成功。 |

扩展时对照相机工具的 [Schema](../references/camera.schema.json)。检查页面、布局、组件和语言文件，避免猜测字段。对焦标记 `finder.focusMarker` 只显示反馈。其子层和引用组件不接收触摸，`interaction` 和 `slide` 等操作在这里无效。普通检查会提示相关图层，`--release` 会拒绝发布。请把控件移到标记外。配置中、拍摄中、展示中各自依赖宿主回执。首版不支持任意关键帧脚本或机身直接调用某个配方快捷项。

## 制包与交付

在 macOS 上从安装后的 Skill 根目录执行，需要 Python 3.11+ 与 Apple Swift 命令行工具（`xcrun --find swiftc`）。检查器在本机编译随附的 Swift 源码。使用新目录和新输出文件名。仅第一次运行 init，然后编辑机身和两种语言的文案再打包。省略 `--from` 则从最小单拍模板开始。

```sh
python3 scripts/camera_package.py init my-camera --from after-school --title "Blue Hour"
python3 scripts/camera_package.py build --trial 1 --index-files my-camera blue-trial.g4c
python3 scripts/camera_package.py check blue-trial.g4c
python3 scripts/camera_package.py preview blue-trial.g4c blue.html
```

先预览默认语言。换一个 HTML 输出文件名，追加 `--language en` 或 `--language zh-Hans` 查看相应机身文案。语言标签取自相机的 `localizations`，缺失的文案沿用默认语言。逐份查看 `recipeChecks` 中未验的着色器编译、媒体解码和交付等项目。


用 `--trial N` 从原目录生成稳定的独立试装 ID 和试装修订 N，只改输出包的根清单。更新已装试用版时提高 N。分发时从原目录去掉该选项重新制包，使用源码中的 ID 和修订。 发布检查用 `--release`，它会拒绝试装身份，与 `--trial` 互斥。

本地打开 HTML，可切换查看触区。预览按设计坐标绘制，用封面代替取景画面，实际状态、手势和动效在设备上确认。原样复建可直接用 `assets/cameras/field-m`、`assets/cameras/mms-03` 或 `assets/cameras/after-school` 作为源目录。另做新作品用 init 分配新相机 ID，保留署名并记录改动。修改内嵌配方时需另行处理配方身份和文件表。

仅根清单没有 `files` 时加 `--index-files`。在这条制包命令中追加 `--recipe look.g4r` 可将校验过的配方加入输出，允许重复，不改源目录。保留输入配方供复建。查看警告、未验项和两种摘要。发布方的 `--release` 要求零警告并核对许可。按配方 ID 查看 `recipeChecks` 的内置引用和未验项。零警告时仍须在 App 确认参数和快捷项。自带配方使用相同的[内置节点离线规则](recipe.md#电脑上从示例开始)。试装需在目标 App 确认实际支持情况。

在支持相机导入的 iOS 版 GUGU 中，可从「文件」或 AirDrop 打开 `.g4c`，也可在「设置 → 切换相机」点导入并选择文件。经授权后，在可信局域网运行 `python3 scripts/serve_import_qr.py blue-trial.g4c --qr blue.png --port 0`，用 GUGU 取景器或系统相机扫码即可导入。需要额外的文件下载码时加 `--download-qr download.png`。传完按 Ctrl+C 停止共享。

导入后在相机管理页选用。相同包会复用已有安装。更高修订需确认更新，同 ID、同修订、不同摘要会冲突，保留原安装。

交付时分列源目录、包检查、导入、真机交互与相册回读。仅在获授权设备上逐档验证，分开记录等图、展示和入册耗时。明确标注未实测项目。
