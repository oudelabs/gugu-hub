# Duotone for GUGU (Pure WGSL Starter G4 Node)

English · [简体中文](README.zh-CN.md)

Minimal, zero-compiler-dependency pure WGSL reference node (`ai.oudelabs.node.duotone`, v`2.0.0`, G4 Level 2, category `adjust`) for the GUGU G4 imaging framework.

Unlike the WASM-assisted examples (`crt`, `emboss`, `pixelate`, `spektranode`), this node requires **only Python 3.11+** — no LLVM, no Clang, no Xcode, and no custom `build.py`. Edit `package/shaders/duotone.wgsl` or `package/manifest.json`, preview directly in a WebGPU browser with hot reload, and pack with `pack_g4.py --prepare`.

## License & Attribution

- **Node source code** (`package/manifest.json`, `package/shaders/duotone.wgsl`, `package/localizations/*.json`): **MIT License** — see [LICENSE](LICENSE).
- **Cover image** (`package/media/cover.jpg`): `640×480` JPEG (EXIF stripped), left half original / right half rendered with Duotone `v1.0.0` default parameters — licensed separately under **CC BY 4.0**, see [package/licenses/cover.txt](package/licenses/cover.txt).

## Release Package

The source here builds 2.0.0. The table identifies the reference build. For the previous package, use the [1.0.1 source and checksums](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/duotone).

| File | Node ID & Version | Package Digest (`manifest.json`) | Package SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `duotone.g4n` | `ai.oudelabs.node.duotone` `2.0.0` | `40ceb16f4df67110943d0ea47e72e0afd52b6bdd1856c70a7dd76ac6df3f013d` | `2c7be180187f7ed9664771c2ffd36c4c6560a397688eb9fa7c6074f07914e6cc` | `244,903` bytes |

## Parameters

| Parameter | Type | Range / Presets | Default | Description |
| --- | --- | --- | --- | --- |
| `amount` | `number` | `0 … 1` (`step 0.01`) | `1` | Blend strength with original (`0` passes through) |
| `contrast` | `number` | `-0.5 … 0.5` (`step 0.01`) | `0.12` | Smooth S-curve tonal separation between shadow and highlight |
| `shadow_color` | `color` | 4 presets (`#1a2b56`, `#2b1d14`, `#0f332e`, `#3d1635`) | `[0.016, 0.036, 0.095, 1]` | Shadow tint in linear Rec.2020 |
| `highlight_color` | `color` | 4 presets (`#f5d092`, `#f4e6d2`, `#a8f0e0`, `#f7b2c4`) | `[0.92, 0.72, 0.42, 1]` | Highlight tint in linear Rec.2020 |

## Build & Preview From Source (Python 3.11+ Only)

```bash
# 1. Live WebGPU browser preview with automatic hot reload on file edits
python3 ../../skills/gugu-creator/scripts/preview_g4.py package

# 2. Pack directly into a portable unsigned .g4n (auto-fills files & WGSL source digests)
python3 ../../skills/gugu-creator/scripts/pack_g4.py --prepare package release-out/duotone.g4n

# 3. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/duotone.g4n

# 4. Send to iPhone over LAN QR
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/duotone.g4n --qr import.png --port 0
```

## Architecture

- **Single-pass pure WGSL compute shader**: Computes ITU-R BT.2020 luminance from premultiplied extended linear Rec.2020 input, applies a perceptual gamma + endpoint-preserving smoothstep S-curve, interpolates between `shadow_color` and `highlight_color` in linear space, blends by `amount`, and writes premultiplied RGBA16F output using f32 arithmetic. This plan runs on the full image. For a tiled variant, write to local coordinates `id.xy` and use the full-image position for reads.
- **Display-referred SDR (`hdr: "discard"`)**: Declares `colorDomain: {"input": "display", "output": "display"}` and `bypassWhen: {"amount": 0}`. All three variants (`photo`, `preview`, `video`) share the same lightweight `main` plan.
