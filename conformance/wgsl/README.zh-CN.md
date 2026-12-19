# WGSL 编译与成像一致性

[English](README.md) · 简体中文 · [全部套件](../README.zh-CN.md)

[下载 WGSL 套件 ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-wgsl-1.1.0-1.zip) 并[核对文件](../README.zh-CN.md#核对下载文件)。请在 `g4-wgsl-conformance/` 目录运行命令。`g4-wgsl-1.1.0-1` 随附 G4 协议级别 2 的 ABI 和合成输入。

**只运行随附的程序。** 执行器不隔离第三方代码。26 个程序中，20 个应完成编译、实际执行并读回 RGBA16F 像素，另 6 个应在指定行触发 WGSL 解析或验证错误。崩溃、超时或缺少工具都不能算作编译诊断。

## 从 WebGPU 开始

```sh
python3 run.py run webgpu browser-run
```

用同一台机器上支持 WebGPU 的浏览器打开终端显示的本机地址。保留完整的结果目录，包括 `results.json`、`images/` 和 `score.json`。

## 增加原生后端

准备近期稳定版 Rust 工具链、Cargo 和本机链接器。首次运行前用 `cargo fetch --locked --manifest-path native/Cargo.toml` 获取依赖。每台机器可按环境选择后端。

| 后端 | 命令 | 运行要求 |
| --- | --- | --- |
| Metal | `python3 run.py run metal metal-run` | 支持 Metal 的 Mac、macOS 12+、含 Swift 6 的 Xcode 工具链 |
| Vulkan | `python3 run.py run vulkan vulkan-run` | 小端主机、Vulkan 1.1 计算设备、支持 RGBA16F 采样和存储、PATH 中有 `spirv-val` |

## 比对回读结果

将完整结果目录放在一起。下例比对 Metal 和 WebGPU。比对器逐图核对 CPU 标量参考值，检查 4 个分块与整图对应裁切是否一致，再比对两次运行的结果。

```sh
python3 run.py compare metal-run browser-run --report nearest.json
```

默认的 `nearest` 判据允许亮度、亮部压缩和平方根探针的 RGB 通道相差一个半精度步长（ULP），其余通道须完全一致。可选的 `--rounding enclosing` 只对特定样本额外检查存储前的值是否严格落在相邻两个半精度值之间。请另用 `--report enclosing.json` 保存结果，并保留原报告及其失败记录。详细判据和其他后端的接入格式见 ZIP 内 README。

通过结论仅适用于所测程序、设备和标明的判据。不同后端可能共用同一颗 GPU。桌面或软件适配器的结果无法证明手机上的表现、拍摄画质或性能。
