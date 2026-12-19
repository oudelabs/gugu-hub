# Node workflow

English · [简体中文](node.md)

Implement a new imaging capability as a reproducible `.g4n`. Follow the [node guide](../references/node-guide.en.md) and [runtime interface](../references/node-interface.en.md) for exact fields and execution behavior.

## Quick start

Choose the [node cover style](#node-cover-style) first. Prepare separate covers when delivering both a node and a recipe.

**Node cover** and **Recipe cover** remove metadata from the rendered JPEG before download. If the file still exceeds 512 KiB after compression, the preview shows an error and skips the download. Choose another frame. Check the result at full size before release.

For a [conversion node](../references/node-guide.en.md#conversion-inputs-and-outlets), pack the `.g4n` with `pack_g4.py --prepare`. Bind the input, outlets and any subsequent conversions in the [recipe](../references/recipe-guide.en.md#conversion-node-bindings), then pack the `.g4r` with `--prepare`. On a host that supports this configuration, verify both the default capture results and workspace exports. The quick capture steps below apply to ordinary imaging nodes, audio-only nodes and [capture assistance nodes](../references/node-guide.en.md#capture-assistance).

1. Write down the intended visual change, key settings, and missing capability. Decide how it will run in the viewfinder and in saved outputs. Choose pure WGSL first. Use WASM for dynamic preparation or CPU state when needed. Building WASM requires LLVM/Clang with a `wasm32` target. [Authoring interface](../references/g4_node.h)
2. Preview the node on a representative image if possible. To get a third-party node onto a phone quickly, wrap it in a single-node recipe for viewfinder, photo, Live Photo, and video:

   ```sh
   python3 scripts/pack_g4.py --wrap-recipe /path/to/package out.g4r
   python3 scripts/g4_check.py out.g4r
   ```

   `--wrap-recipe` creates a G4 Level 2 recipe. For a trial, use a target app that supports G4 Level 2. When rebuilding an existing example, `--prepare` preserves the level declared in its manifest.

   Add `--params params.json` or `--cover recipe-cover.jpg` for a previously chosen parameter set or cover. Without parameters, the recipe uses node defaults. Without a cover, the packer adds a temporary trial cover. Use representative work for publication and record its source and license. Use `--author` for your name. For release, add `--license recipe-terms.txt --cover-notice cover-credit.txt` with your recipe terms and the cover’s source, author and terms in separate UTF-8 files. Keep the original node’s notices. The release check rejects temporary notices.
3. Read `warnings` and `notChecked`, then [import the same package on a phone](recipe.en.md#import-on-a-phone). When the user wants a node, run `python3 scripts/pack_g4.py --prepare /path/to/package out.g4n` and check the resulting node instead.

GUGU for iOS compiles WGSL on import. Check support in the target GUGU version before delivering a custom node for Android.

### Preview on a computer

```sh
python3 scripts/preview_g4.py /path/to/package --image test.jpg
```

Use a browser with WebGPU. Compare against the original on the same image and inspect compiler errors. When previewing a directory, save the source to reload. Both preview and packaging reject WGSL `override` constants. Photos use the original 3D LUT. Viewfinder and video plans resample grids larger than 33³ to 33³ using [tetrahedral interpolation](../references/node-interface.en.md#3d-luts).

The single-frame preview runs `prepare` and uses zero for outputs from `advance` and photo WASM analysis. An `advance` output used as a material index selects the first item. As a `repeat` count, it skips the step. If a later step runs and reads a `temp` that has not been written this frame, the preview reports the step and resource. Verify actual inputs, multi-frame state, and the full recipe in GUGU.

Choose **Copy parameters** and save the JSON as `params.json`. For still overlays, choose **Export parameters and overlays** to include the images. Video and Live Photo slots stay unselected until you choose media in GUGU after import. For a representative single-frame result, choose **Node cover** (640 × 480) or **Recipe cover** (1280 × 960).

Each image plan has 1–64 steps. Assistance, audio-only processing and conversions with only same-type pass-through outlets preserve the input image. Omit `programs`, `execution`, `runtimeInputs` and `shaders/` for these nodes under the [manifest rules](../references/node-guide.en.md#manifestjson). Verify pose guides attached through the preview route's `assist`, including disabled state and isolation from output. Verify event playback and saved audio tracks in the app too.

For pixel dispatch, check `id.xy` against `frame.outputExtent` and write to the bound tile with `textureStore(outputTexture, id.xy, value)`. Use `vec2<u32>(frame.outputOrigin) + id.xy` for input coordinates and full-image positions. A full-frame preview has zero origin and can hide a tile offset error.

## Node cover style

Help people recognize a tool among small thumbnails. For a new node with no style specified, use an optical illustration on charcoal. This works for independently distributed nodes too. Keep the author's chosen art and existing covers. A representative render is also a valid choice. For a proof, make a separate image and leave the package intact.

1. **Show one action.** Describe what changes, then choose a shape that makes it visible. Let light spill from a ring for halation, break a disc's light boundary for refraction, or offset blue and pink halftone discs with a deep violet overlap for two-ink printing. Repeated positions can show movement.
2. **Keep the composition consistent.** Use a landscape 4:3 canvas with lightly grained charcoal, slightly brighter at the center. Try `#131418` at the edges and `#202126` near the center. Center a disc, ring or diagonal cut at 45°, about 60% of the image height. Leave both upper corners clear for controls. Waveforms, curves and frames can follow their own geometry.
3. **Distinguish materials.** Make a regular screen, random grain and translucent overprint look distinct. Use color and glow only where they explain the effect. Omit titles, badges, watermarks, decorative borders and before-and-after panels. Characters or dates may be the subject if the node produces them.
4. **Check the thumbnail first.** Draw at 1280 × 960 and downsample to 640 × 480. Compare similar nodes at 64 × 48 without labels. If they look alike, change the silhouette or contrast. Then inspect fine lines, grain and overlap at full size. Follow the [cover requirements](../references/node-guide.en.md#cover) and record the source, author, license and drawing method in `licenses/cover.txt`.

Illustrations explain the tool. Assess image quality with actual renders from the current version and use the recipe's own output for its cover.

## Set a visual baseline

- For a port, identify the underlying photographic, optical, print, or signal-processing mechanism. Pin the original code version, settings, materials, and licenses. Verify rights for each source and asset.
- On identical source media, compare the before image, existing version, pinned original, and candidate. Match direction, crop, dimensions, color and encoding, seed, and warm-up. Document differences like a simplified phase or lower-resolution viewfinder. Keep unaltered outputs and record how to reproduce them.
- For a new effect, compare against the stated visual goal, real references, and independent formulas where applicable. Keep difficult scenes and previously accepted results as regression cases.

## Specify the node

| Area | Record |
| --- | --- |
| Identity and look | Visible intent, applicable input types, parameter use, known limits, ID, version, author, [category](../references/node-guide.en.md#identity-and-category), source, and `g4Level` |
| Capture uses | Viewfinder, photo, Live Photo, and video plans, including legitimate simplifications or pass-through. Test imported media with no live inputs or shutter checkpoints. |
| Parameters and materials | Stable keys, defaults, ranges, units, choice codes, controls, encodings, and licensed dependencies |
| Execution and resources | Entry points, dispatch, `reads`, preparation, state advancement, temporary textures, history, resource lifetimes, and budget |
| Runtime inputs and state | Orientation and geometry, available inputs, `requiredBy`, `missing`, ready but empty results, viewfinder freshness limits, timestamps, random seeds, and continuity across uses |

For a local effect with feathered edges, declare a separate [`mask` control](../references/node-guide.en.md#gradient-mask-control) on the anchor `point` parameter. Choose a one-sided linear, two-sided band, or circular radial shape, and give the shape parameter a `picker` when it offers more than one. Include the shared WGSL implementation and use its `0–1` weight in the effect. In G4 Level 2 this replaces the `region` layout.

### Design the viewfinder plan

1. Set the device, lens, capture settings, and frame-rate goal. Budget live texture memory, per-frame sampling, and any host analysis cost on that device.
2. If the shared plan is too expensive, give `definition.variants.preview` its own lightweight plan. For example, compute smooth halation on a lower-resolution working image while preserving final composition and halo scale. Use the full plan for saved images when required. The rendered Live Photo motion clip and video use the `video` variant.
3. Compare rehearsed scenes at the same crop, direction, filter settings, and source size. Preserve dark texture and subjects if they affect composition. Use shared state only with compatible layouts and transitions. If the whole recipe is still heavy, [adjust its viewfinder route](recipe.en.md#routes-and-viewfinder-performance).

### Validate color and numerical behavior

- Track primaries, white point, transfer function, reference domain, and alpha at each stage. Track units and range for masks and other non-RGB quantities.
- Compare precision changes against f32 and an independent baseline with the same settings. Lower-precision storage keeps its rounding even when later calculations use f32. Check dark and negative values, superwhites, gradients, alpha edges, accumulation, and repeated legal combinations.
- Test defaults, extremes, resets, and the documented `bypassWhen` pass-through. Include denominator limits, log/sqrt domains, quantization, and non-finite values where relevant. Set measurement thresholds before collecting results.

## Source layout

Keep source, small materials, licenses, and rebuild instructions in Git. Use a clean `package/` for pure WGSL, or a source project with a build step for WASM. Keep compiled modules and intermediate build files out of Git. Deliver compiled WASM inside the package when required. Include WGSL source in `shaders/` for each GPU program. Use portable manifest declarations. Follow the [node package format](../references/node-guide.en.md#node-package-format) and [interface](../references/node-interface.en.md).

Use an actual output or a thematic illustration that accurately represents the node. Supply a landscape 640 × 480 JPEG at `media/cover.jpg`, at or below 512 KiB. Strip identifying metadata and preserve the correct ICC profile. Record its permissions and source. See [covers and samples](../references/g4.en.md#covers-and-samples).

### Compile a WASM program

Use LLVM/Clang with the `wasm32` target and `wasm-ld`. Set `GUGU_SKILL` to the installed Skill directory. From the node source project, compile a small `prepare` module with one 64 KiB memory page:

```sh
mkdir -p build/programs
clang --target=wasm32 -O2 -ffreestanding -nostdlib -ffp-contract=off \
  -I "$GUGU_SKILL/references" -DNL_HEAP_BYTES=4096 \
  -Wl,--no-entry -Wl,--export-memory -Wl,-z,stack-size=16384 \
  -Wl,--initial-memory=65536 -Wl,--max-memory=65536 -Wl,--strip-all \
  sources/prepare.c -o build/programs/prepare.wasm
```

- Ensure stack, static data, and heap fit in initial memory. The 1 MiB default `NL_HEAP_BYTES` requires at least 17 pages (1,114,112 bytes) for this stack budget, and may require more for static data. A program consuming `audio.samples` needs at least 2 MiB for its heap, plus stack and static data. Set initial and maximum memory in whole 64 KiB pages and specify `--max-memory` explicitly, at most 1,024 pages (64 MiB).
- The [C header](../references/g4_node.h) exports the required symbols using `NL_EXPORT_*` and `NL_STAGE(...)`. Export only the functions required by the manifest and the [runtime interface](../references/node-interface.en.md#exports-and-call-order). When using the header macros, no additional `-Wl,--export=` flags are needed.

### Review implementation and resources

- Check all declared variants, options, switches, and states for reachable execution. Trace each output and every history value read by subsequent frames. Remove unused intermediate values, resources, and fallback materials.
- Match working size to the features being processed. Reuse storage only when lifetimes and formats allow it. Count concurrently live textures and avoid repeated full-resolution work where a lower-resolution pass preserves the documented result.
- Check orientation, optional inputs and failures, static and dynamic delivery, and middle frames of clips. Keep lawful option extremes and scenes that previously failed. Record real device timings when performance is a requirement. [Review checklist](review.en.md#node-checklist)

## Handoff and release

- [ ] **Quick trial.** Provide a validated `.g4r` or `.g4n`, key settings, and what to test on the phone.
- [ ] **Approval.** Record the final package identity, source, rebuild commands, input and evidence, licenses, and actual results for each required use. State which tests still need a device or reviewer.
- [ ] **Authorized publication.** Build the final candidate from clean source and run `python3 scripts/g4_check.py --release out.g4n`. Require zero warnings, an approved cover, and matching package identity. Record node ID and version, `digest`, `sha256`, and `bytes` in the README. Upload the `.g4n` and `SHA256SUMS.txt` to its GitHub Release. Keep source and licenses in Git.
