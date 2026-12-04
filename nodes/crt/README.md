# CRT for GUGU (G4 Node)

English · [简体中文](README.zh-CN.md)

Band-limited CRT television & monitor simulation node (`ai.oudelabs.node.crt`, v`1.0.1`, ABI `1`, category `creative`) for the GUGU G4 imaging framework.

## License & Attribution

- **Node source code** (`sources/build.py`, `sources/prepare.c`, `sources/shaders/*.wgsl`, `sources/translations.json`): **MIT License** — see [LICENSE](LICENSE).
- **Upstream algorithm reference**: Scanline reconstruction, barrel curvature, and phosphor mask model follow Timothy Lottes' public-domain `crt-lottes.glsl`, adapted for compute shaders with area-averaged virtual rasterization, analytic pixel-footprint integration, and mean-preserving highlight adaptation.
- **G4 ABI header** (`g4_node.h`, build-time only): **MIT License** — loaded from [`g4_node.h`](../../skills/gugu-creator/references/g4_node.h).
- **Cover image** (`cover.jpg`): `640×480` JPEG (EXIF stripped), left half original / right half rendered with CRT `v1.0.0` — see [cover-notice.txt](cover-notice.txt).

## Package Identity

The source here builds 1.0.1. The table records this candidate build. For the previous package, use the [1.0.0 source and checksums](https://github.com/oudelabs/gugu-hub/tree/a2994970450a60ba4485eede1652034c9f4034c9/nodes/crt).

| File | Node ID & Version | Package Digest (`manifest.json`) | Package SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `crt.g4n` | `ai.oudelabs.node.crt` `1.0.1` | `602d5f0a8cc3d377008ec9c62213bea44230d3dd22e31b2697ed877888da1cbb` | `4c11923f6f6c640b2d827b50edbdc022e9ff5e454a47b8e96f550dbc1d4c048a` | `92,716` bytes |

## Parameters

| Parameter | Type | Range | Default | Description |
| --- | --- | --- | --- | --- |
| `amount` | `number` | `0 … 1` (`step 0.01`) | `1` | Blend strength with original (`0` passes through) |
| `density` | `integer` | `120 … 420` (`step 1`) | `240` | Scanline count across the image short side |
| `curvature` | `number` | `0 … 1` (`step 0.01`) | `0.35` | Screen barrel curvature |
| `mask` | `number` | `0 … 1` (`step 0.01`) | `0.6` | RGB phosphor aperture-grille texture strength |

## Build From Source (No Xcode / No Rust Required)

### Prerequisites

- Python 3.11+
- LLVM `clang` with the `wasm32` target and the `wasm-ld` linker. On macOS with Homebrew, run `brew install llvm lld`.

### Steps

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/crt.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/crt.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/crt.g4n --qr import.png --port 0
```

The output `release-out/crt.g4n` is an unsigned cross-platform G4 node package ready for local file, AirDrop, or LAN QR import into GUGU.

## Architecture

- **Two-pass compute pipeline**: `crt_raster` area-averages the input onto a virtual CRT pixel grid in linear Rec.709 phosphor primaries; `crt_screen` applies aspect-consistent curvature, analytically integrated Gaussian scanlines + bloom, and phosphor mask modulation before converting back to linear Rec.2020.
- **Display-referred SDR (`hdr: "discard"`)**: Calibrated in `[0, 1]` display-referred Rec.709 phosphor primaries; photo HDR headroom is explicitly discarded.
- **Anti-aliased & mean-preserving**: Band-limited integration prevents moiré in viewfinder preview and keeps average brightness consistent across `mask` settings.
