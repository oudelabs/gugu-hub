# G4 包读取一致性

[English](README.md) · 简体中文 · [全部套件](../README.zh-CN.md)

[下载读取套件 ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-conformance-1.1.0-1.zip) 并[核对文件](../README.zh-CN.md#核对下载文件)。报告中的套件 ID 为 `g4-readers-1.1.0-1`。请在解压后的 `g4-conformance/` 目录运行命令。

**逐包隔离验证。** 部分 ZIP 和清单故意损坏。每个样本都用空白状态读取原包，请勿解压、安装、执行或单独分发这些测试包。

| 格式 | 样本数 | 验证重点 |
| --- | ---: | --- |
| 相机 `.g4c` | 38 | 相机级别 1、控件、页面和自带配方 |
| 配方 `.g4r` | 65 | G4 协议级别 2、处理线路、设置和内嵌节点 |
| 节点 `.g4n` | 50 | G4 协议级别 2、参数、着色器声明和构建清单 |
| 原始素材 `.g4o` | 54 | 来源、方向、成组和历史 `abi` 兼容 |

## 运行随附的 Creator

在有 Swift 和 `xcrun` 的 macOS 上，先记录随附 Creator 的身份，再离线运行全部 207 个样本。内置节点声明对应 GUGU iOS 1.1.1，验证目标仍是 1.1.0 的格式。

```sh
python3 gugu-creator/scripts/g4_check.py --identity
python3 run.py verify --report creator.json
```

预期有 45 个直接接受、9 个接受并提示、153 个拒绝。Creator 的诊断也须与预期相符。没有 Swift 时可用 `python3 run.py verify --format g4r --format g4n --format g4o` 验证相机以外的 169 个样本。

## 比对自己的读取器

按 `cases.json` 逐个读取原包，根据 ZIP 内 README 的示例将实际结果写入 `reader.json`。用索引和整包的原始字节分别计算摘要。对已接受的包，还要计算根目录 `manifest.json` 原始字节的摘要。跳过、异常、崩溃和超时均不能记为拒绝。

```sh
python3 run.py compare reader.json --report comparison.json
```

比对器核对接受或拒绝的判断和包身份。两边须选择相同的格式，每个所选样本只出现一次。将 `creator.json` 再交给比对器只能演示报告格式。

测试媒体均为合成材料。例如，`g4o-pair` 的成组声明有效，但缺少真实配对信息，完整导入应拒绝。发布检查、导入、渲染、拍摄和保存需单独验证。
