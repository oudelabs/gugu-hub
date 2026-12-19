# G4 一致性验证套件

[English](README.md) · 简体中文 · [GUGU Hub](../README.zh-CN.md)

开发读取器或渲染后端时，可以用固定样本比对不同实现。要制作、预览或检查自己的相机、配方或节点，请使用 [GUGU Creator](../skills/gugu-creator/SKILL.zh-CN.md)。

| 想验证什么 | 使用指南 | 下载 |
| --- | --- | --- |
| 读取器能否正确接受或拒绝各类包，并识别已接受的包？ | [207 个读取样本](formats/README.zh-CN.md) | [读取套件 ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-conformance-1.1.0-1.zip) |
| Metal、Vulkan 和 WebGPU 的编译诊断与像素回读结果是否符合预期？ | [26 个 WGSL 程序](wgsl/README.zh-CN.md) | [WGSL 套件 ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-wgsl-1.1.0-1.zip) |

[首版套件](https://github.com/oudelabs/gugu-hub/releases/tag/g4-conformance-1.1.0-1)面向 GUGU 1.1.0。文件名末尾的 `-1` 表示套件版次，格式定义以[公开规范](../skills/gugu-creator/references/g4.md)为准。每个 ZIP 都含源码、样本、预期结果和双语说明，可独立使用，无需另装 Creator Skill。

## 核对下载文件

1. 从同一次发布中下载所需的 ZIP 和 [SHA256SUMS.txt](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/SHA256SUMS.txt)。请选上表中的附件。GitHub 自动生成的源码压缩包只包含仓库文件。
2. 在下载目录执行下方对应的一行命令，按文件名找到发布清单中对应的 SHA-256 摘要，逐一核对全部 64 个十六进制字符。若有差异，请停止使用。
3. 只将外层 ZIP 解压到新目录。用 Python 3.11+ 在 `run.py` 所在目录执行 `python3 run.py check`，核对套件文件。接着按上表的指南验证实现。每次运行请使用新的输出路径。

```sh
shasum -a 256 g4-conformance-1.1.0-1.zip
shasum -a 256 g4-wgsl-1.1.0-1.zip
```

## 反馈差异

[提交 Issue](https://github.com/oudelabs/gugu-hub/issues) 时请附套件版次、实现名称与版本、样本 ID、预期和实际结果。GPU 验证还请注明设备、驱动、编译器、舍入模式及是否使用软件适配器。请移除个人信息和本机路径。安全问题请[私下报告](../SECURITY.zh-CN.md)。

套件新增材料采用 MIT 许可。随附的 Creator 文件、外部工具链和依赖各自保留原许可。详见[许可表](../LICENSE.zh-CN.md)和各 ZIP 中的 `LICENSE` 与 `NOTICE.txt`。
