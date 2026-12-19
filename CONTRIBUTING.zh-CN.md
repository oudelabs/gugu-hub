# 参与指南

[English](CONTRIBUTING.md) · 简体中文

GUGU Hub 欢迎通过 PR 投稿开源节点、配方和可公开分发的原始素材组，也欢迎改进已有作品。

**分享相机。** 你可以按[相机制作流程](skills/gugu-creator/workflows/camera.md)制作并自行分发 `.g4c`。发布前核对机身素材、声音、封面和自带配方的授权，在手机上检查导入、操作和保存。[相机目录](cameras/README.zh-CN.md)链接到 GUGU Creator 中的四份源码。改介绍时请同步中英文，直接引用原有源码、封面和发布包。改进示例可提 Issue 或建议 PR，暂不单独收录第三方相机包。

**验证实现。** 按[一致性验证指南](conformance/README.zh-CN.md)选择套件和反馈差异。`conformance/` 只收录指南，套件按版次单独发布。请勿把测试包放进投稿作品或 Creator 安装目录。

## 从哪里开始

- **投稿作品**。按下面的清单准备文件、自检，再提交 PR。
- **报告问题或提出建议**。提 Issue，附工具或 App 版本、操作步骤和实际结果。修改格式规范、工具或创作 Skill 的 PR 作为建议处理，由维护者同步。`.github/` 和仓库审计用的 `g4_check.py` 由维护者从本仓库受保护的 `maintenance/*` 分支提交。
- **自行分发**。你也可以在自己的仓库或网站提供作品，以文件、AirDrop 或局域网二维码分享。 [制作、分发与检查](skills/gugu-creator/references/g4.md#制作分发与检查)
- **报告安全问题**。按[安全政策](SECURITY.zh-CN.md)发邮件私下报告。

## 提交你的作品

对外源码、注释、文档字符串和工具提示使用英文。公开文档默认英文，配套简体中文版。节点和配方的界面文案放在多语言文件中，版权与许可声明保留原文。

每件作品都要在目录根放 `README.md`，写明用途、重建或获取方式及许可。

| 作品目录 | 还需提交 |
| --- | --- |
| `nodes/<短名>/` | 完整源码、节点许可、真实输出或准确表达功能的主题示意图作为封面（横向 640×480 JPEG）及封面来源与许可。纯 WGSL 草稿放 `package/`，带 WASM 或构建脚本的源码放 `sources/`。用自己的节点 ID，`ai.oude.node.` 保留给 GUGU 内置节点。 |
| `recipes/<短名>/` | `manifest.json`、默认语言文案、`media/cover.jpg`（横向 1280×960 JPEG）、`licenses/license.txt`、`licenses/cover.txt` 和重建所需的依赖说明。引用 GUGU 内置节点时只写 ID 和版本。 |
| `originals/<短名>/` | `cover.jpg`（横向 1280×960 JPEG）和 `licenses/license.txt`。在 `README.md` 写明设备、输入来源、包身份和 SHA-256。在 PR 中提供从 GUGU 导出的 `.g4o` 下载链接。 |

配方包内文件可放在 `package/`，也可平铺在作品目录。平铺时，把实际入包的文件复制到干净的暂存目录，再运行 `pack_g4.py --prepare`。随包带第三方节点时，附 `build.py` 准备暂存目录和依赖。 [平铺配方示例](recipes/spektranode/README.zh-CN.md#从源码制包)

Git 中放源码和小素材，单文件上限 1 MiB，二进制限无 EXIF 封面、小 LUT 等允许的格式。`.rs`、`Cargo.toml`、`Cargo.lock` 和 `NOTICE` 须为 UTF-8 文本。编译产物和成品包随 GitHub Release 分发。包身份、版本和文件表以 `manifest.json` 为准，发行包摘要记在作品 `README.md`。

## 本地检查

在仓库根目录运行审计，对成品包执行 `--release`。Creator 按[随附规则](skills/gugu-creator/references/builtin-validation.json)标明的 GUGU iOS 版本，离线核对该版全部内置节点的协议级别、实例参数、材料路径、音轨数量和转换接线。引用的精确版本缺少声明时，发布检查会停止。请在目标 App 确认实际可用性，投稿时列出节点 ID、版本、警告与未验项。维护者会用匹配的内部目录复核。所有包均须零警告才能发布。

```sh
python3 .github/scripts/audit_repo.py --repo .
python3 skills/gugu-creator/scripts/g4_check.py --release path/to/node.g4n
```

- **许可**。声明作者选择的许可，保留第三方素材的许可全文、所需 `NOTICE` 和署名。含可识别人物的影像须取得本人同意，未成年人须取得监护人同意。 [许可表](LICENSE.zh-CN.md)
- **配方材料**。独立配方和相机自带配方都要核对 `materialIssues`。在分享副本中移除未引用的文件，清除照片里的敏感元数据，并人工确认画面隐私。报告问题时可附 `g4_check.py --identity` 的结果，无需提供私人原件。
- **封面与隐私**。封面上限 512 KiB。去掉 EXIF、XMP、IPTC、非空注释、APP11/C2PA、MPF、内嵌缩略图和尾载，可保留 ICC 配置。原始素材组还须用 `exiftool` 核对定位及隐私字段。提交前移出已暂存的 Python 字节码、私人影像、日志、密钥和本机路径。 [封面规则](skills/gugu-creator/references/g4.md#封面与样张) · [原始素材验收](skills/gugu-creator/references/original-guide.md#验收)
- **真机试拍**。节点和配方正式收录前，最终候选须在手机上通过取景、照片、Live Photo 和视频的必需检查。 [质量复核清单](skills/gugu-creator/workflows/review.md)

## 提交 PR

说明作品想达到的效果、如何重建和试拍，并列出设备、App 版本以及已验和待验的用途。改进已有作品时，写明改动及受影响的用途。

每个贡献提交用 `git commit -s` 添加 `Signed-off-by: 姓名 <邮箱>`。签署人按 [DCO 1.1](https://developercertificate.org) 确认有权提交，并同意按该路径适用的[许可](LICENSE.zh-CN.md)提供内容。通过 CI、许可、隐私与效果复核后，由维护者合入并按资产发布成品。

## 权利投诉与联系

如果本仓库中的内容涉及你的著作权、肖像权或隐私，请提供权利证明、所涉路径或资源 ID 与版本、具体说明和联系方式。 [support@oude.ai](mailto:support@oude.ai)
