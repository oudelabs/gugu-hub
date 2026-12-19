# WGSL compilation and image conformance

English · [简体中文](README.zh-CN.md) · [All suites](../README.md)

[Download the WGSL ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-wgsl-1.1.0-1.zip) and [verify it](../README.md#verify-a-download). Run commands in `g4-wgsl-conformance/`. Edition `g4-wgsl-1.1.0-1` includes the G4 Level 2 ABI and synthetic inputs.

**Only run the supplied programs.** The runners do not isolate third-party code. Of the 26 programs, 20 must compile, execute and return RGBA16F pixels. The other 6 must trigger WGSL parsing or validation errors on the intended line. A crash, timeout or missing tool cannot count as a compiler diagnostic.

## Start with WebGPU

```sh
python3 run.py run webgpu browser-run
```

Open the printed local URL in a WebGPU browser on the same machine. Keep the complete output directory, including `results.json`, `images/` and `score.json`.

## Add a native backend

Use a recent stable Rust toolchain, Cargo and a native linker. Prepare dependencies once with `cargo fetch --locked --manifest-path native/Cargo.toml`. Choose a supported backend on each machine.

| Backend | Command | Requirements |
| --- | --- | --- |
| Metal | `python3 run.py run metal metal-run` | Metal-capable Mac, macOS 12+, Xcode tools with Swift 6 |
| Vulkan | `python3 run.py run vulkan vulkan-run` | Little-endian host, Vulkan 1.1 compute, RGBA16F sampling and storage, `spirv-val` on PATH |

## Compare readbacks

Bring the complete result directories together. The example uses Metal and WebGPU. The comparator checks the images against a scalar CPU reference, checks four tiles against full-image crops and compares the two runs.

```sh
python3 run.py compare metal-run browser-run --report nearest.json
```

The default `nearest` comparison allows one half-precision step (ULP) in the RGB channels of the luma, shoulder and square root probes. Other channels require exact agreement. The optional `--rounding enclosing` check considers adjacent half values bracketing some pre-store results. Use a separate `--report enclosing.json` and retain the original report, including failures. The ZIP's README details the criteria and the result format for other backends.

A pass covers the tested programs, devices and stated criteria. Different backends can share one GPU. Desktop or software results cannot establish phone behavior, capture quality or performance.
