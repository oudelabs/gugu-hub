# Emboss for GUGU (G4 Node)

English · [简体中文](README.zh-CN.md)

Multi-scale normal-mapped relief emboss node (`ai.oudelabs.node.emboss`, v`2.0.0`, G4 Level 2, category `creative`) for the GUGU G4 imaging framework.

## License & Attribution

- **Node source code** (`sources/build.py`, `sources/prepare.c`, `sources/shaders/*.wgsl`, `sources/translations.json`): **MIT License** — see [LICENSE](LICENSE).
- **G4 ABI header** (`g4_node.h`, build-time only): **MIT License** — loaded from [`g4_node.h`](../../skills/gugu-creator/references/g4_node.h).
- **Cover image** (`cover.jpg`): `640×480` JPEG (EXIF stripped), left half original / right half rendered with Emboss `v1.0.0` — see [cover-notice.txt](cover-notice.txt).

## Package Identity

The source here builds 2.0.0. The table identifies the reference build. For the previous package, use the [1.0.1 source and checksums](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/emboss).

| File | Node ID & Version | Package Digest (`manifest.json`) | Package SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `emboss.g4n` | `ai.oudelabs.node.emboss` `2.0.0` | `2b397b6ecf6a01e34146226d8e9d6ae8233d79b8173dc34126dd5dee362cac84` | `483e23164006665fda76e73c7639616b8bdb787fdee8ce443d80215316d92e3c` | `55,229` bytes |

## Parameters

| Parameter | Type | Range | Default | Description |
| --- | --- | --- | --- | --- |
| `relief` | `number` | `0 … 1` (`step 0.01`) | `0.45` | Surface relief depth |
| `light_angle` | `number` (`°`) | `0 … 360` (`step 1`) | `225°` | Light azimuth (`0°` from right, clockwise) |
| `light_height` | `number` (`°`) | `10 … 80` (`step 1`) | `40°` | Light elevation angle above the surface |
| `color` | `color` | Linear Rec.2020 RGBA | Warm plaster (`#dcd7ca`) | Material color and alpha opacity over the source image |

## Build From Source (No Xcode / No Rust Required)

### Prerequisites

- Python 3.11+
- LLVM `clang` with the `wasm32` target and the `wasm-ld` linker. On macOS with Homebrew, run `brew install llvm lld`.

### Steps

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/emboss.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/emboss.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/emboss.g4n --qr import.png --port 0
```

The output `release-out/emboss.g4n` is an unsigned cross-platform G4 node package ready for local file, AirDrop, or LAN QR import into GUGU.

## Architecture

- **Two-scale height field**: Downsamples perceptual luminance onto a reference-scaled grid (short side ≤ 960), runs separable two-scale Gaussian smoothing (`1 ref px` fine detail + `6 ref px` broad volume), computes surface gradients & cavity occlusion (`em_slope`), and shades with directional diffuse + subtle Blinn-Phong specular lighting (`em_shade`).
- **Resolution invariant**: All feature scales anchor to the input short side so viewfinder, photo, Live Photo, and video share consistent relief texture.
