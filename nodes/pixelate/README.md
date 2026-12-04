# Pixelate for GUGU (G4 Node)

Area-averaged square pixelation node (`ai.oudelabs.node.pixelate`, v`1.0.0`, ABI `1`, category `creative`) for the GUGU G4 imaging framework.

## License & Attribution

- **Node source code** (`sources/build.py`, `sources/prepare.c`, `sources/shaders/*.wgsl`, `sources/translations.json`): **MIT License** — see [LICENSE](LICENSE).
- **G4 ABI header** (`g4_node.h`, build-time only): **MIT License** — loaded from [`g4_node.h`](../../skills/gugu-creator/references/g4_node.h).
- **Cover image** (`cover.jpg`): `640×480` JPEG (EXIF stripped), left half original / right half rendered with Pixelate `v1.0.0` — see [cover-notice.txt](cover-notice.txt).

## Package Identity

| File | Node ID & Version | Package Digest (`manifest.json`) | Package SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `pixelate.g4n` | `ai.oudelabs.node.pixelate` `1.0.0` | `3d0c10d44243aac4cca4c4b6f6f871cb2b3476ed712d169ea6d04002f468f7c7` | `b4bb3d4ccf3bdcfc3d0dc5e2c929b212e75d5ed227c0f5756cd2ea9e63292a75` | `64,772` bytes |

## Parameters

| Parameter | Type | Range | Default | Description |
| --- | --- | --- | --- | --- |
| `size` | `number` (`%`) | `0.2 … 15` (`step 0.1`) | `2` | Square block size relative to the image short side |

## Build From Source (No Xcode / No Rust Required)

### Prerequisites

- Python 3.11+
- LLVM `clang` with the `wasm32` target and the `wasm-ld` linker. On macOS with Homebrew, run `brew install llvm lld`.

### Steps

```bash
# 1. Build the portable unsigned G4 node package (contains WGSL shaders + WASM)
python3 sources/build.py --output release-out

# 2. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/pixelate.g4n

# 3. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/pixelate.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/pixelate.g4n --qr import.png --port 0
```

The output `release-out/pixelate.g4n` is an unsigned cross-platform G4 node package ready for local file, AirDrop, or LAN QR import into GUGU.

## Architecture

- **Separable area averaging**: `prepare.c` computes symmetric square block grids centered on the frame; `px_rows` averages pixels horizontally per block, `px_cells` averages vertically, and `px_paint` fills each output pixel from its cell mean.
- **Stable across scales & motion**: Area averaging in extended linear Rec.2020 prevents shimmering on fine textures across viewfinder, photo, Live Photo, and video, and preserves HDR highlights (`hdr: "preserve"`).
