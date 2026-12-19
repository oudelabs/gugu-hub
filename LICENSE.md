# GUGU Hub licensing

English · [简体中文](LICENSE.zh-CN.md)

Version: 2026-12-19. Published by OUDE (Hangzhou Oude Network Technology Company Limited). Copyright (c) 2026 杭州偶得网络科技有限公司.

| Content | License |
| --- | --- |
| `skills/gugu-creator/references/camera.schema.json`, camera manifests, body declarations and camera-level localization files under `skills/gugu-creator/assets/cameras/` | MIT |
| Artwork, covers, original sounds and recipes under `skills/gugu-creator/assets/cameras/` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) by OUDE. The MMS 03 shutter sample by LamaMakesMusic is CC0. Keep the individual credits and licenses in each camera and recipe. |
| `skills/gugu-creator/scripts/camera_*.py`, `skills/gugu-creator/scripts/camera_page.swift`, `skills/gugu-creator/references/camera-body-rules.json` and `skills/gugu-creator/references/builtin-validation.json` | [PolyForm Shield 1.0.0](https://polyformproject.org/licenses/shield/1.0.0) |
| [G4 reader and WGSL conformance suites](conformance/README.md) | MIT for the suite code, documentation, catalogs, synthetic materials and bundled G4 Level 2 ABI. GUGU Creator in the reader ZIP retains the licenses listed in its `gugu-creator/LICENSE.md`, `gugu-creator/LICENSE.zh-CN.md` and accompanying notices. External toolchains and Cargo dependencies retain their own licenses. |
| `CONTRIBUTING.md`, `SECURITY.md`, `README.md`, this file and their translations, the Markdown guides in `cameras/` and `conformance/`, plus the instructions, workflows, [standalone license](skills/gugu-creator/LICENSE.md), and specification snapshots in `skills/gugu-creator/` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `skills/gugu-creator/scripts/preview_g4.py`, `recipes/*/build.py`, the root `.gitignore`, `.github/workflows/`, `.github/scripts/prepare_audit.py`, `.github/generated.json`, and the ABI files and manifest in `skills/gugu-creator/references/` (`g4-abi-1.wgsl`, `g4-abi-2.wgsl`, `g4-gradient-mask.wgsl`, `g4_node.h`, `source-manifest.json`) | MIT, reproduced below |
| `g4_check.py`, `pack_g4.py`, and `serve_import_qr.py` under `skills/gugu-creator/scripts/`, and `.github/scripts/audit_repo.py` | [PolyForm Shield 1.0.0](https://polyformproject.org/licenses/shield/1.0.0). Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司 |
| `nodes/spektranode/` | Source: [GPL-3.0-only](nodes/spektranode/LICENSE). Baked spectral film and paper profiles from Andrea Volpato / Spektrafilm: [CC BY-SA 4.0](nodes/spektranode/SPEKTRAFILM_LICENSE.txt). See the node README and license files. |
| `nodes/duotone/`, `nodes/pixelate/`, `nodes/emboss/`, and `nodes/crt/` | MIT source. See each directory's `LICENSE`. CRT's scanline and phosphor pattern model draws on Timothy Lottes's public-domain `crt-lottes.glsl`. |
| Other open-source nodes in `nodes/` | The open-source license declared in the node's `LICENSE`, `licenses/license.txt`, and `README.md` |
| Open-source recipes in `recipes/` | Recipe descriptions, manifests, and localization strings use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) by default. A different open-source license may be declared in `licenses/license.txt` alongside `manifest.json` and in the contribution's README. Bundled third-party or open-source nodes and materials use their own package licenses. Referenced built-in nodes ship with GUGU. |
| Original media groups in `originals/`, including `.g4o` originals in Releases | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) by default, unless the applicable `licenses/license.txt` and README specify otherwise |
| Covers, sample photos, and sample videos | The separate license stated in the applicable source notice, `licenses/cover.txt`, or `cover-notice.txt`. Where neither cover notice exists, the asset license applies, as for the cover from the originals in `originals/autumn-ginkgo/`. |
| GUGU's built-in official node packages | Distributed exclusively inside the GUGU app and licensed for use only in GUGU. See the package's `licenses/license.txt` and GUGU's Terms of Use. |

GUGU in this document refers to the camera app published by OUDE.

Third-party code, models, LUTs, fonts, textures, and media retain their respective licenses. Creators can set their own price when sharing original recipes, including recipes that reference only built-in nodes. Recipe licensing covers the materials the creator is entitled to license. Referencing a built-in node grants no right to distribute its package. The original settings and covers of GUGU's built-in recipes are for use in GUGU and free sharing only. Recipes containing those settings or covers, including adaptations of built-in recipes, may not be sold. Creators who distribute work independently choose the license for their work. [Contributing](CONTRIBUTING.md)

## Names and marks

The GUGU and GUGU Hub names and logos are excluded from the licenses above. You may truthfully state compatibility. Keep these names and logos out of the names of other products, services, and resource collections, and avoid implying that OUDE provides or endorses them.

## Format origin and attribution

If your product publicly supports reading, writing, converting, or previewing GUGU files (`.g4n`, `.g4r`, `.g4o`, `.g4c`), please put “Compatible with [GUGU](https://gugu.cam/) file formats” in the feature description or About page.

If you publish a format derived from the GUGU file formats, please state “This format draws on the [GUGU](https://gugu.cam/) file format specifications,” including when you give your format a different name.

These are requests to identify the origin of a format. If you share the specification or an adaptation of it, follow CC BY 4.0 by giving attribution, keeping the copyright and license notices, and indicating changes.

## MIT license for the files listed above

Copyright (c) 2026 杭州偶得网络科技有限公司

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
