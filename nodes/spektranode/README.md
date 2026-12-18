# Spektranode for GUGU (G4 Node)

English · [简体中文](README.zh-CN.md)

Physically based spectral film & darkroom print simulation node (`ai.oudelabs.node.spektranode`, v`2.0.0`, G4 Level 2, category `film`) for the GUGU G4 imaging framework, ported from [andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm) (`v0.3.4`, commit `3bb2c2d2801ff68b92019cf1dbcbb133d60832bc`).

## License & Attribution

- **Node source code** (`sources/bake.py`, `sources/build.py`, `sources/prepare.c`, `sources/shaders/*.wgsl`): **GNU General Public License v3.0 only (`GPL-3.0-only`)** — see [LICENSE](LICENSE).
- **Spectral film & paper profiles** (and the baked `materials/stocks.f32` derived from them): **CC BY-SA 4.0** — original data by Andrea Volpato / Spektrafilm, see [SPEKTRAFILM_LICENSE.txt](SPEKTRAFILM_LICENSE.txt).
  - *Modifications under CC BY-SA 4.0*: 8 upstream film/paper profiles (`P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64`) are baked into a single native `float32` lookup buffer (`materials/stocks.f32`: `192×192×3` `hanatos2025` spectral table, `256×3` density & DIR curves, and `33³×3` print/scan 3D LUTs).
  - Modified by OUDE. Changes to the upstream profiles and derived data are listed in [CHANGELOG.txt](CHANGELOG.txt), which also ships in the package as `licenses/changelog.txt`.
- **G4 ABI header** (`g4_node.h`, build-time only): **MIT License** — loaded from [`g4_node.h`](../../skills/gugu-creator/references/g4_node.h).
- **Zero non-GPL shader library dependencies**: all WGSL helper routines are clean, self-contained `GPL-3.0-only` implementations.
- **Trademarks**: Film stock names referenced in upstream profiles are trademarks of their respective owners. UI labels use generic short codes (`P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64`). This project is not affiliated with or endorsed by any film manufacturer.
- **Cover image** (`cover.jpg`): Derivative of [Gyedong-gil street with climbing plants at golden hour in Seoul South Korea](https://commons.wikimedia.org/wiki/File:Gyedong-gil_street_with_climbing_plants_at_golden_hour_in_Seoul_South_Korea.jpg) by Basile Morin (**CC BY-SA 4.0**), center-cropped to 4:3 (`640×480`, EXIF stripped), left half original / right half rendered with Spektranode `v1.0.0` (`P400`) — see [cover-notice.txt](cover-notice.txt).

## Release Package

The source here builds 2.0.0. The table identifies the reference build. For the previous package, use the [1.0.1 source and checksums](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/nodes/spektranode).

| File | Node ID & Version | Package Digest (`manifest.json`) | Release SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `spektranode.g4n` | `ai.oudelabs.node.spektranode` `2.0.0` | `2b7cdbc3431bcdbe4a7574179467ba499e1d82944ff84e404cca69039211bf5e` | `01c87c7adb6382af92f53db17ca8902b58631cfd6b5e3ea6ca28f8d3201b21b4` | `6,502,906` bytes |

## Parameters

The UI exposes 4 concise controls:

| Parameter | Type | Range / Options | Default | Description |
| --- | --- | --- | --- | --- |
| `film` | `choice` | `P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64` | `P400` (`portra-400`) | Film stock + matched darkroom print / slide scan calibration |
| `exposure` | `number` | `-2.0 … +2.0 EV` (`step 0.1`) | `0.0 EV` | Pre-exposure linear compensation (`× 2^EV`) |
| `halation` | `number` | `0.0 … 2.0×` (`step 0.05`) | `1.0×` | Multi-bounce halation multiplier (`0` disables halation) |
| `grain` | `number` | `0.0 … 2.0×` (`step 0.05`) | `1.0×` | Physically based thinned-Poisson silver grain multiplier |

| Code | Value | Label | Upstream Film Profile | Upstream Print / Scan | Reference Illuminant |
| --- | --- | --- | --- | --- | --- |
| 0 | `portra-400` | `P400` | `kodak_portra_400` | `kodak_portra_endura` | D55 |
| 1 | `gold-200` | `G200` | `kodak_gold_200` | `kodak_endura_premier` | D55 |
| 2 | `ektar-100` | `EK100` | `kodak_ektar_100` | `kodak_endura_premier` | D55 |
| 3 | `vision3-250d` | `250D` | `kodak_vision3_250d` | `kodak_2383` | D55 |
| 4 | `vision3-500t` | `500T` | `kodak_vision3_500t` | `kodak_2383` | Tungsten |
| 5 | `pro-400h` | `400H` | `fujifilm_pro_400h` | `fujifilm_crystal_archive_typeii` | D55 |
| 6 | `velvia-100` | `V100` | `fujifilm_velvia_100` | Direct slide scan | D55 |
| 7 | `kodachrome-64` | `K64` | `kodak_kodachrome_64` | Direct slide scan | D55 |

## Build From Source (No Xcode / No Rust Required)

### Prerequisites

- To bake the tables, use Python 3.13 with `numpy`, `scipy`, `colour-science`, `opt-einsum`, `pillow`, `scikit-image`, and `numba`. The upstream `spektrafilm` Git checkout must be at commit `3bb2c2d2801ff68b92019cf1dbcbb133d60832bc`.
- To package existing baked tables, use Python 3.11+ and LLVM `clang` with the `wasm32` target and the `wasm-ld` linker. On macOS with Homebrew, run `brew install llvm lld`.

### Steps

```bash
# 1. Bake spectral tables, characteristic curves, and print/scan 3D LUTs from upstream
python3 sources/bake.py \
  --upstream /path/to/spektrafilm \
  --output bake-out

# 2. Build the portable unsigned G4 node package (reads local LICENSE / cover.jpg / cover-notice.txt by default)
python3 sources/build.py \
  --bake bake-out \
  --output release-out

# 3. Validate for release (structure + 0 warnings + zero-EXIF cover)
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/spektranode.g4n

# 4. Preview locally in browser (WebGPU) or send to iPhone via LAN QR
python3 ../../skills/gugu-creator/scripts/preview_g4.py release-out/spektranode.g4n
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py release-out/spektranode.g4n --qr import.png --port 0
```

The output `release-out/spektranode.g4n` is an unsigned cross-platform G4 node package ready for local file / LAN QR import into GUGU.

## Architecture & Scenario Coverage

- **Color domain**: Extended linear Rec.2020 / D65 premultiplied RGBA; declares `colorDomain: {"input": "any", "output": "display"}`. Recommended inside a film recipe with `custom` scene-linear RAW + `auto-exposure` for photos and Apple Log / Log 2 for viewfinder & video.
- **Five usage scenarios**:
  - **Photo (`film_plan`)**: Full 9-step spectral pipeline with `hdr: "discard"` (physical darkroom print paper & slide base peak reflectance/transmittance sits in `0.60–0.77`, strictly within the SDR display domain).
  - **Video & Live Photo**: Motion frames run `film_plan`; deterministic frame-seeded grain evolves naturally without cross-frame state.
  - **Realtime Viewfinder (`realtime_plan` / `prepare_rt.wasm`)**: Runs the same 9-step physics with tightened spatial grids (`stride >= 2`, max grid σ `3.2 / 3.0`, max Gaussian radius `8`, full `2.5σ` support) and only binds `["film", "halation"]` in `prepare_rt` so dragging `exposure` / `grain` never re-runs WASM or reallocates intermediate textures.
  - **Imported Media Editing**: Stateless, no runtime inputs (`runtimeInputs` omitted).
- **Spatial scale & memory**:
  - Physical scale is anchored to a 35mm short edge (`pixel_size_um = 24000 / min(w, h)`) so halation, DIR diffusion, and grain match across orientations and resolutions; wide images > 4096 px uniformly clamp stride to preserve isotropic blur.
  - Both halation and DIR grids enforce `stride >= 2` (with max grid σ `4.0` / radius `12` in `film_plan`, preserving full `3.0σ` support without truncation), keeping peak internal full-resolution intermediates strictly at 2× `rgba16float` (`temp.raw` and `temp.log_raw` overlap in Step 5). The current plans run on the full image. Before enabling tiling, write to tile-local coordinates in the affected steps and verify pixel equality with the full image.
- **Documented differences from upstream Python**:
  - Disables global image `auto_exposure`, scan `unsharp_mask`, and random `glare` for deterministic, flicker-free viewfinder & video rendering.
  - `exposure` applies direct pre-exposure EV compensation without darkroom enlarger auto-compensation (`enlarger.print_exposure_compensation = False`), matching camera user intuition.
  - Omits intra-emulsion small-scale `scatter` (`scatter_core_um ≈ 2 μm`) to stay within real-time mobile memory/bandwidth budgets (high-contrast micro-edges are slightly crisper; same-image sRGB MAE vs upstream is `~1.1–1.9 / 255` with `grain = 0`).
  - Multi-bounce halation and DIR exponential tails use equivalent-width separable Gaussians; `dir_down` evaluates nonlinear characteristic curves per tap before box averaging to eliminate log-domain hard-edge artifacts.
  - Grain uses the analytic thinned-Poisson standard deviation convolved with a `σ = 0.65` 3×3 Gaussian kernel over a zero-transcendental PCG + Irwin-Hall(4) field (sum-normalized to match upstream single-layer `grain.blur = 0.65` RMS, with zero extra full-resolution noise texture and tile-invariant deterministic seeding).
