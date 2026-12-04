<!-- Generated reference from docs/nodes.en.md. Reference set version 2026-12-04. Run commands from the skill directory. -->

# Node specification

Version: 2026-12-04. English · [简体中文](node-guide.md)

This specification defines a node, its execution and acceptance requirements, and its `.g4n` package. See the [node runtime interface](node-interface.en.md) for program calls, data, and events and the [G4 package format](g4.en.md) for packaging, identity, and versions.

- Start with the [manifest](#manifestjson) and [parameters and controls](#parameters-and-controls).
- Consult [execution phases](#execution-phases), [four uses](#four-uses), [tiling](#tiling), and [CPU and GPU responsibilities](#cpu-and-gpu-responsibilities) for performance and delivery.
- See the [package format](#node-package-format), [cover](#cover), and [examples](#examples) for release.

## What a node does

A node is GUGU's smallest imaging unit. It receives one image or video frame and a set of parameters and returns a processed image. It performs one task, such as tone adjustment, grain, halation, or water refraction.

```text
Input image → [Tone] → [Grain] → [Halation] → Output image
                 ↑         ↑          ↑
             Parameters Parameters Parameters + runtime inputs
```

- A recipe orders nodes into a processing chain. A node can be used in different recipes.
- A node has one image input. Supply additional images as `material` parameters or runtime inputs such as masks, face data, or `recipe.input`, without adding more image endpoints.
- A [node package](#node-package-format) supplies the programs, materials, and description. The app provides common scheduling, color management, and runtime inputs.
- Each node MUST run in the [four uses](#four-uses).

Anyone can author and share a `.g4n` for import and use in the app. [Build, distribute, and check](g4.en.md#build-distribute-and-check)

## Define a node

### `manifest.json`

The exact bytes of `manifest.json` are shared across platforms. Their SHA-256 is the node **package identity**.

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | Yes | `ai.oude.node` |
| `abi` | Yes | Format and interface level, currently `1` for nodes. [G4 ABI](g4.en.md#abi) · [Runtime versions](node-interface.en.md#version) |
| `id` | Yes | Author-chosen stable ID. `ai.oude.node.` is reserved for official nodes. [ID format](g4.en.md#id-format) |
| `version` | Yes | [Node release version](g4.en.md#node-versions) |
| `derivedFrom` | No | [Derivation chain](g4.en.md#derivation) |
| `category` | Yes | Primary [category key](#identity-and-category) |
| `author` | Yes | [Attribution](g4.en.md#author) |
| `defaultLanguage`, `title`, `description`, `localizations` | Yes | Default language, text keys, and [localized files](#localization) |
| `parameters` | Yes | Parameters with controls, possibly an empty array |
| `programs`, `execution`, `variants` | Yes | Programs, named plans, and bindings by use. Each GPU program's `source` verifies a rebuild from its portable source. [Programs and execution steps](#programs-and-execution-steps) |
| `capabilities` | No | [Runtime input declarations](node-interface.en.md#node-declarations) |
| `inputPlane` | No | Shared [input plane](node-interface.en.md#input-planes). Default `upright` uses the saved orientation. `sensor` uses media storage orientation and limits all plans to `preserve` or `warp` geometry. |
| `passthroughWhenZero` | No | When every listed parameter is zero, output equals input. Only for stateless nodes. [Pass-through contract](node-interface.en.md#pass-through-contract) |
| `colorDomain` | No | Declares an input of `scene`, `display`, or `any` and an output of `scene`, `display`, or `preserve` as `{"input": …, "output": …}`. Alternatively use `{"byParameter": "<parameter-id>", "cases": {"<option-value>": {"input": …, "output": …}}}`. `byParameter` names a `choice` with an unconditional control and no `visibleWhen`; `cases` covers every option exactly. The host [bridges domains automatically](recipe-guide.en.md#inputs-and-outputs). Algorithms calibrated to display-referred [0, 1] should declare display in and out. A custom output display transform declares scene in and display out. If omitted, a `lut3d` using `control.encodings` infers Log as `scene`, Display P3/sRGB/Rec.709 as `display`, and `linear-rec2020` as `any` for input or `preserve` for output. Other nodes default to `{"input": "any", "output": "preserve"}`. |
| `offlineTrigger` | No | Deterministic trigger for a stateful effect activated only by interaction: `{"kind": "tap" \| "swipe" \| "shake", "stillSeconds": [min, max], "videoIntervalSeconds": [min, max]}`. Require `0 < stillSeconds[0] <= stillSeconds[1] <= 10` and `0.5 <= videoIntervalSeconds[0] <= videoIntervalSeconds[1] <= 30`. Tap or swipe needs `touch` enabled in `video` with a policy other than `reject`. Shake needs `device.shake` under the same rule. The host generates seeded events only for imported media and editor previews without live interaction. [Stateful and dynamic effects](#stateful-and-dynamic-effects) |
| `cover` | Yes | `media/cover.jpg` |
| `license` | Yes | License file path |
| `files` | Yes | Byte counts and SHA-256 digests of common files. Exclude root `manifest.json` and platform `builds/<target>/`. [G4 manifest](g4.en.md#manifest) |

### Identity and category

Choose one category based on the node's primary function, independent of how a recipe uses it. Write the English key. The app displays the localized names also used for [recipe categories](recipe-guide.en.md#recipe-categories).

| Key | Category | Scope | Examples |
| --- | --- | --- | --- |
| `adjust` | Color & Tone | Brightness, tone, and color | Auto Exposure, Tone, Curves, HSL, LUT |
| `film` | Film | Film response, grain, and damage | Film, Film Grain, Film Artifacts |
| `optics` | Optical Effects | Lens, filter, and depth-of-field effects | Soft Glow, Halation, Starburst, Vignette |
| `portrait` | Makeup | Skin, facial features, makeup, and portrait layout | Makeup, ID photos |
| `creative` | Creative Effects | Stylization, compositing, scene interaction, and old-device looks | ASCII Art, Double Exposure, Rain on Glass, Water Surface, VHS, CRT |
| `info` | Tools | Crop, delivery metadata, decoration, layout, and comparison | Crop, Date, Border, Before & After |
| `other` | Other | Effects outside the six categories above | — |

### Localization

Use localization keys for node titles and descriptions, control titles and descriptions, group titles, and option names. [Files and fallback](g4.en.md#localization)

Official nodes provide both English and Simplified Chinese. Name the recognizable function or effect and describe what it visibly does. Use consistent terms in descriptions, controls, and options. Keep title and option keys stable, and preserve parameter IDs, option values, and program codes across translations. In English, write node, control, group, and option titles in Title Case, descriptions as sentences, and use US spellings such as Color and Gray. Aim for control titles up to 20 characters. The app wraps longer titles to two lines.

### Parameters and controls

- `parameters` is an ordered array of entries with stable `id`s. The array gives panel display order. Programs declare their own read order.
- Parameter IDs, program and plan names, output names, `temp` and `history` names, and runtime input aliases start with a lowercase ASCII letter, contain only lowercase letters, digits, and underscores, and have at most 64 characters. Names are distinct within the node. A `temp` or `history` name is unique within a plan, can recur in another plan, and cannot collide with other names.
- Every parameter declares `type` and `default` plus applicable fields below. The default satisfies its own constraints.
- A parameter's optional `control` requires `type` and a localized `title`. It can include localized `description` and `group`. Types: `slider` for number or integer, `toggle` for boolean, `picker` for choice, `color`, `point` for on-image dragging, `layout` for point or number, `crop` for a center point, `curve`, `textField` for text, or `file` for material. Only a parameter with `control` can be displayed as its own panel row.
- For `control.visibleWhen`, use an object like `{"parameter":"band","values":["red"]}`. It must reference another `choice` parameter in the same node with an unconditional control. `values` is a nonempty array of distinct option values. Show the control only when the selected value matches. Visibility leaves saved and runtime parameter values intact.
- A `color` control can provide [`presets`](#color-presets). A `lut3d` file control can declare [`control.encodings`](#lut-encoding-declaration).
- Controls and on-image gestures write values directly. They do not store an independent UI or gesture state. A control does not change parameter semantics. The app edits `point`, `layout`, and `crop` on the image and displays a default widget when it does not recognize the declared control type.
- `step` defines slider increments. Gestures and recipes can store any valid value. Convert it for execution using the [ABI parameter rules](node-interface.en.md#parameters).

| `type` | Value | Additional fields |
| --- | --- | --- |
| `number` | Floating-point number | Required `min` and `max`, finite after f32 conversion. Optional positive `step` and `unit`. |
| `integer` | Integer | Required `min` and `max` within −16,777,216 to 16,777,216. Optional positive integer `step` and `unit`. |
| `text` | String | Required `maxLength` of 1–256 Unicode code points. Only for a [`text.raster` template](node-interface.en.md#text). |
| `boolean` | `true` or `false` | — |
| `choice` | Selected option's `value` | Required `options` |
| `color` | Unpremultiplied extended linear Rec.2020 `[r, g, b, a]` | — |
| `point` | `[x, y]` normalized to node input, with top-left origin | — |
| `curve` | [Control points](#curves) `[[x, y], …]` | — |
| `material` | File reference | Required `kind` and `accept`; PNG LUTs also need `layout`. [Materials](node-interface.en.md#materials) |

`unit` describes display. Layout controls convert units for their on-image guides and still pass the original values to programs. Reject other units on import.

| `unit` | Meaning |
| --- | --- |
| `%` | Percentage, with the value itself given in percent |
| `°` | Degrees |
| `EV` | Exposure value |
| `K` | Kelvin for color temperature |
| `ref px` | Reference pixels for a 960-pixel input short edge. [Spatial scale](#spatial-scale) |
| `×` | Multiplier |
| `s` | Seconds |

- Preserve `text` values, including defaults, as authored. Maximum length is `maxLength`, with no newlines or control characters. Text does not enter `params`. Programs must omit it from `parameters`, and `whenNonzero` cannot refer to text.
- `choice.options` is an array of `{"value": "<value>", "code": <integer>, "title": "<localization-key>"}` objects with optional [`swatch`](#option-swatches). The `value` uses lowercase ASCII letters, digits, and hyphens. `code` is 0–65,535. Both are unique per parameter. Preserve them after release and never reuse them. `default` matches one `value`. Programs receive `code`. Reordering options preserves compatibility; removing an option breaks it.
- An `image` material with a control is a user photo with default `"unselected"`. The system picker selects one photo, saved with the recipe. By default an unselected photo causes the host to return the input unchanged in all uses, without advancing node state. Only a user photo supports `runWhenUnselected`. When `true`, run the node and allow it to use current input as the substitute. A file control may provide both `unselectedPhoto: {"summary":"<localization-key>","clearTitle":"<localization-key>"}` for the unselected row and clear menu item. Provide both default-language strings or omit the whole object to use the built-in “Select Photo” and “Clear Photo” labels. Demonstration photos used for covers remain cover material only.
- For other materials, a default is a path inside the node, generally under `materials/`. PNG `lut3d` uses `{"path":"materials/film.png","layout":"squareTiles"}` and requires `.png` in `accept`. [Four PNG layouts](node-interface.en.md#png-lut-layouts). Omit layout for `.cube` and other materials. The recipe may select files in either package according to [instance rules](recipe-guide.en.md#node-instances). Any selected extension must be in `accept`.
- To reuse one slot for multiple GPU materials, use an indexed default such as `{"id":"look","type":"material","kind":"lut3d","accept":[".cube"],"default":{"index":"selected","items":["materials/a.cube","materials/b.cube"]}}`. Each entry in the nonempty `items` matches a single material default, with multiple references to the same material permitted. The material has no `control` or `runWhenUnselected` and cannot be of kind `font`. [Selection and binding](node-interface.en.md#materials)
- [ABI parameter representations](node-interface.en.md#parameters)

#### Parameter groups

Group controls by function, such as contour, foundation, eyes and brows, lips, and blush.

```json
{"id": "lip_amount", "type": "number", "default": 0, "min": 0, "max": 1, "step": 0.01,
 "control": {"type": "slider", "title": "lip_amount.title", "group": "group.lips"}}
```

- Put the group label key in `control.group`. Matching keys identify the same group.
- Place the group header at the first visible control and allow it to expand or collapse. Keep panel order and visibility conditions. Hide a group with no visible controls. Start collapsed and show at most one expanded group at a time.
- Grouping affects presentation only. Controls without a group can appear between groups.

#### Color presets

A `color` parameter with a `color` control can provide an ordered nonempty list of distinct lowercase sRGB swatches in `#rrggbb` form.

```json
{"type": "color", "title": "color.title", "presets": ["#ff943f", "#ffc170", "#d85343"]}
```

- Show swatches in declaration order. Keep free color selection when `presets` is omitted. The GUGU iOS editor supports presets. Android currently validates the field.
- Choose colors for the parameter's intended use, using relevant real work, physical swatches, or actual captures. Consider light and dark backgrounds for a date, and material and print contrast for paper and ink. To make a default easy to restore, put its sRGB swatch first.
- Evaluate candidates on real images with other settings at their defaults whenever possible. Test deliberate pairings. Keep visibly distinct options in the picker and output. Merge close colors and omit options that obscure key details or lack a purpose.
- Selecting a swatch converts its sRGB to extended linear Rec.2020, replaces RGB, and preserves alpha. `default` remains the initial value. Store and deliver actual RGBA. Changing presets changes the manifest and package identity.

#### Option swatches

A color choice such as a hue or shade can provide a swatch for each option.

```json
{"value": "rose", "code": 0, "title": "lip_color.rose", "swatch": "#c72952"}
```

Use `#` and six lowercase hexadecimal digits, displayed as sRGB. Provide a swatch for every option or none. Swatches are interface reference colors. They are not program inputs or guaranteed output colors.

#### Curves

- A `curve` contains 2–16 `[x, y]` points with x and y in 0–1, strictly increasing x, and at least 0.01 between adjacent x values. Endpoints have x = 0 and x = 1 with arbitrary valid y. Import rejects invalid order or duplicate positions rather than fixing them. The identity curve is `[[0, 0], [1, 1]]`.
- The `curve` widget supports dragging points, tapping to add a point, and double-clicking an interior point to delete it. Endpoints move vertically only. Maintain point count and separation. Draw the curve in 0–1 with PCHIP (Fritsch–Butland monotonic cubic Hermite, as in MATLAB `pchip` and SciPy `PchipInterpolator`, using a limited three-point endpoint formula). Nodes using the widget follow the same interpolation. The node defines and documents out-of-range extension and color domain.
- With no control, provide the fixed node or recipe curve to the program.

#### Crop controls

A `crop` control belongs to the crop center `point`, with both normalized coordinates in the inclusive range 0–1. `control.crop` lists the accompanying parameters it edits.

| Field | Required | Referenced parameters |
| --- | --- | --- |
| `size` | Yes | `[width, height]` as two `number` parameters in `%`, with `min` above 0 and `max` at most 100. Each value is a percentage of input width or height. |
| `aspect` | No | `choice` with values `free`, `original` (input aspect ratio after turns), or `<width>-<height>` using integers 1–9999 without leading zeros, for example `4-3`. Default: free. |
| `turns` | No | `integer` with `min` 0 and `max` 3, counting clockwise quarter turns. Default: 0. |
| `angle` | No | `number` with unit `°` within −45 to +45, degrees clockwise after turns. Default: 0. |
| `mirror` | No | `[horizontal, vertical]` as two boolean parameters. Default: no mirror. |

- **Geometry.** Mirror horizontally and vertically as declared, rotate clockwise by `turns` × 90°, then clockwise by `angle` to obtain the editing view. The crop is aligned to the view axes, centered at the transformed input-normalized point. The width setting represents the crop edge along input x and becomes the view height after an odd number of turns. Output is the view crop at the specified aspect ratio and is not upscaled.
- **Editing.** Edit crop-linked values together. Adjust aspect or angle using their selector or slider, and turns or mirroring with buttons. Drag to move, drag corners or pinch to size, and rotate directly to adjust angle. Keep a fixed aspect ratio and keep the box inside the transformed image. When turning, swap an aspect value to `<height>-<width>` if needed and available in the same parameter. When the crop control is visible, put linked scalar rows in its settings. Retain independent layout controls as declared. Aspect and angle use their declared labels and visibility conditions.
- Linked parameters are distinct, in the same node, and different from the crop center. If values would place the box outside the image, first shrink it proportionally until it fits centered, then move its center to the nearest valid location. The widget displays continuous geometry. The plan determines pixel alignment and integer output dimensions. [Integer conversion](node-interface.en.md#integer-conversion)
- Reject imports with invalid parameter values, including out-of-range values, non-integers where required, nonexistent options, and extensions absent from `accept`.

#### Layout controls

The `layout` control edits related parameters on one image view. A node selects it using `control.type: "layout"` and `control.layout` and supplies its own parameter IDs.

| `layout.kind` | Primary parameter | Other fields |
| --- | --- | --- |
| `overlay` | `point`, a position and rotation pivot | At least one of `scale` or `angle`. Positive `scale` uses the input short edge as reference, in percent with `unit: "%"` or as a ratio without a unit. `angle` is clockwise in `°`. Use optional positive `aspect` for the guide box ratio or optional `image` for a static `kind: "image"` material. With an image, scale gives its long edge. Otherwise it gives guide height. |
| `region` | `point`, the region center | Required `range` and optional `transition`, nonnegative percentages of input short edge. They give band half-width or circle radius and outward transition width. Optional `angle` is clockwise in `°`. Optional `circleWhen` uses the `visibleWhen` selector format and switches to a circle without angle editing when matched. |
| `frame` | `number`, centered scale as a percentage of input width and height, with `0 < min ≤ max ≤ 100` | None |

`scale`, `angle`, `range`, and `transition` reference distinct number parameters in the same node. Omit their controls or give them sliders without `visibleWhen`. When the layout row is visible, it provides editing for those linked values. The controls referenced by `image` and `circleWhen` may also appear independently. Coordinates are relative to node input. Guides assist editing, and the actual render determines the effect.

#### LUT encoding declaration

A 3D LUT has an input encoding for lookup and an output encoding to decode the result. If a node exposes both through choice parameters, its LUT material control may declare them.

```json
{"id": "lookup_table", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
 "default": "materials/neutral.cube",
 "control": {"type": "file", "title": "lookup_table.title",
             "encodings": {"input": "input_encoding", "output": "output_encoding"}}}
```

- `control.encodings` is valid only on a `file` control for `kind: "lut3d"`. Required `input` and `output` reference distinct `choice` parameters in the same node, distinct from the material. Each has a control without `visibleWhen` so the user can check and edit it.
- Both choice lists MUST use values from the table below. Each may offer a subset. The node chooses codes and labels. The host uses option `value` for encoding.
- When the user imports a new file for this material, the host may detect both encodings using a method it chooses. Apply the option when detected and offered. Leave the other side unchanged when unknown or unavailable. Reselecting a bundled or existing recipe material does not trigger detection. Retain the parameter values without persisting a separate detection record. A host without detection ignores the declaration.
- The declaration does not change the parameters or their program values. The program still receives selected `code` values.
- Some inverse log curves exponentiate and can overflow. Record the RGB extrema after Float16 quantization when loading the LUT, then validate them against the selected output encoding's interval before execution. If outside, fail the operation, report the material, encoding, and allowed interval, and withhold output. The limits keep intermediate exp/pow values within 2^108 with inward rounding to Float16, leaving margin for interpolation, basis change, and 16-bit delivery. With no interval listed, finite Float16 values suffice. Preview and video resampling stays in the original table's convex hull and uses the original extrema.

| Encoding ID | Primaries and transfer function | Decodable output interval |
| --- | --- | --- |
| `srgb` | BT.709 / sRGB | — |
| `display-p3` | Display P3 / sRGB | — |
| `linear-rec2020` | Rec.2020 / Linear | — |
| `bt709-gamma22` | Rec.709 / Gamma 2.2 | — |
| `bt709-gamma24` | Rec.709 / Gamma 2.4 | — |
| `bt709-bt1886` | Rec.709 / BT.1886 (black 0, white 1) | — |
| `rec2020-apple-log` | Rec.2020 / Apple Log | ≤ 9.921875 |
| `apple-gamut-apple-log2` | Apple Gamut / Apple Log 2 | ≤ 9.921875 |
| `f-gamut-flog` | F-Gamut / F-Log | ≤ 11.9921875 |
| `f-gamut-flog2` | F-Gamut / F-Log2 | ≤ 8.3515625 |
| `f-gamut-c-flog2-c` | F-Gamut C / F-Log2 C | ≤ 8.3515625 |
| `s-gamut3-cine-slog3` | S-Gamut3.Cine / S-Log3 | ≤ 8.71875 |
| `s-gamut3-slog3` | S-Gamut3 / S-Log3 | ≤ 8.71875 |
| `v-gamut-vlog` | V-Gamut / V-Log | ≤ 8.4453125 |
| `arri-wg3-logc3` | ARRI Wide Gamut 3 / LogC3 (EI 800) | ≤ 8.421875 |
| `arri-wg4-logc4` | ARRI Wide Gamut 4 / LogC4 | ≤ 6.69921875 |
| `red-wg-log3g10` | REDWideGamutRGB / Log3G10 | ≤ 7.2890625 |
| `rec2020-nlog` | Rec.2020 / N-Log | ≤ 11.578125 |
| `cinema-gamut-clog2` | Cinema Gamut / Canon Log 2 | −7.75390625 … 7.9375 |
| `cinema-gamut-clog3` | Cinema Gamut / Canon Log 3 | −11.8125 … 12.0625 |
| `rec2020-llog` | Rec.2020 / Leica L-Log | ≤ 9.375 |
| `d-gamut-dlog` | D-Gamut / DJI D-Log | ≤ 8.921875 |
| `davinci-wide-gamut-intermediate` | DaVinci Wide Gamut / DaVinci Intermediate | ≤ 8.421875 |

### Programs and execution steps

The recipe orders nodes. The following fields describe execution inside a node.

| Field | Purpose |
| --- | --- |
| `programs` | Programs keyed by name |
| `execution` | One or more plans keyed by name |
| `variants` | Each of `preview`, `photo`, and `video` has a `plan` and required `capabilities` array of enabled runtime input aliases. Use an empty array when none are used. Share identical plans. Any reference to `data.<alias>` in a plan requires the alias for that use. Photo may also declare `hdr`. |
| `capabilities` | [Runtime input declarations](node-interface.en.md#node-declarations) |

#### Source highlight declaration

Optional `variants.photo.hdr` describes how the photo plan treats source luminance above SDR reference white (linear luminance 1), and whether it produces HDR highlights above that white using [`image.headroom`](node-interface.en.md#output-headroom).

| Value | Meaning |
| --- | --- |
| `preserve` | Supports HDR by retaining source highlights or mapping them using `image.headroom`. Preserve the SDR render when headroom is 1 and avoid false highlights or structural drift between the two passes. |
| `discard` | Treats all source highlights as SDR or redraws/replaces the image. The SDR image can retain highlight detail. Bright areas created by redrawing do not count as source highlights. |

Omission is `discard`. The app evaluates the plans and effective parameters actually used, skipping disabled or confirmed pass-through nodes. A photo plan must be stateless and omit `advance` to qualify. The host delivers a stateful or advancing plan as SDR with `declared-discard` even if it declares preserve. If any executed plan discards HDR, deliver SDR even if a later node reads `recipe.input`. An eligible route still needs genuine source highlights from a gain map or RAW, and the saved output must contain verified luminance or saturated-channel highlights above reference white.

Program fields:

| Field | Applies to | Required | Meaning |
| --- | --- | --- | --- |
| `type` | All | Yes | `wgsl` for GPU or `wasm` for CPU |
| `parameters` | All | Yes | Read order for values. Use an empty array when there are none. |
| `entry` | WGSL | Yes | Compute entry function, with the same name in platform builds |
| `source` | WGSL | Yes | `bytes` and `sha256` of source after inserting shared modules and before inserting the ABI layout. [GPU programs](node-interface.en.md#gpu-programs) |
| `file` | WASM | Yes | Package path to the `.wasm`, generally in `programs/` |
| `outputs` | WASM | No | Ordered names of numeric outputs. Omit when none. |
| `buffers` | WASM for advance or a photo step | No | Buffer outputs listed below |

A program may read author parameter IDs and outputs from earlier phases. Those names remain unique. An output reference must be available before every step that uses the program.

`buffers` is an ordered array of `{"id":"<name>","maximumBytes":<number>}`. Follow node naming and uniqueness rules. At most six per program. Each capacity is an integer multiple of 16 and at least 16 bytes. Total capacity per program is at most 16 MiB, counting payload only. GPU steps read `advance.<id>` from the plan's advance buffers. A stateful photo uses the inherited checkpoint or the first advance if genuinely none exists. Other uses read the current source frame's advance buffers. GPU steps following a photo analysis step read `analyze.<id>`. [Advance buffers](node-interface.en.md#advance-buffers)

Plan fields:

| Field | Required | Meaning |
| --- | --- | --- |
| `geometry` | No | `preserve` (default), `affine`, or `warp`. [Geometry](#geometry) |
| `outputSize` | For `affine` | Output `[width, height]`. Other geometries omit it and use the input size. |
| `content` | For `affine` | Input rectangle on the output canvas `[x, y, width, height]` |
| `rotation`, `mirror` | No | Only for `affine`. Rotate clockwise in degrees around the content center (default 0), and optionally mirror horizontally first (0 or 1, default 0). [Integer conversion](node-interface.en.md#integer-conversion) |
| `prepare` | No | `{"program":"<WASM program>"}` |
| `advance` | No | `{"program":"<WASM program>","stateBytes":<size>,"inputs":["data.<alias>",…]}`. Integer state size 0–16,777,216 bytes. Inputs may include nontexture data and history declared in the plan, at most 131,072 pixels in total. History is the prior committed result. [Reading history from advance](node-interface.en.md#reading-history-from-advance) |
| `temp` | No | Map from names to intermediate declarations with optional `size` or `downscale` and optional `format` |
| `history` | No | Map from names to up to eight persistent images, each with integer `size` and optional `format` |
| `steps` | Yes | 1–64 ordered steps. The last writes `output`. |

`outputSize`, `content`, `rotation`, `mirror`, `temp.size`, and radius in `reads` accept numbers or `prepare` outputs, making output size and tiling stable per frame. `repeat` can also take an `advance` output. [Integer conversion](node-interface.en.md#integer-conversion)

#### Execution phases

| Phase | Execution | Purpose |
| --- | --- | --- |
| `prepare` (CPU) | When parameters, input size, or allowed maximum output size change. Cache the result. | Derive dimensions, content rectangle, blur radius, and similar values. |
| `advance` (CPU) | Once per processed source frame per context. Reuse success for redraws or retries of matching inputs. | Read prior state, optionally committed small history, current events and runtime data. Output next state, numeric values, and buffers. |
| `steps` | In order on each execution | GPU image work. A photo plan may use a small-image CPU step. |

- `prepare` is deterministic for parameters, input size, and allowed maximum output size. It cannot access image content, time, or runtime inputs.
- A node is stateful if `stateBytes > 0` or history is nonempty. It is stateless when state size is zero or omitted and history is empty or omitted. Stateless advance may use each use's actual inputs, including `capture.*`, such as time-driven random events.
- State belongs to a node instance in a host-created execution context. Viewfinder, video, and Live Photo may maintain different progression. Reuse a successful advance only with matching inputs. [State and capture](node-interface.en.md#state-and-capture)
- All plans of a stateful node use the same `advance` program, `stateBytes`, and `history` declaration. The meaning, layout, and units of state, history, and inheritable advance outputs are independent of use and delivery size. Each use computes its size-dependent values in `prepare`.
- A still reads the shutter checkpoint without rerunning its stateful advance or writing history. Begin from zero only when no state actually exists, including on a genuinely new stream. A different output size does not require zeroing. A required checkpoint that is missing, damaged, or incompatible is an error. Check normalized geometry in the declared input plane and split incompatible cases into distinct instances. Document any split in authoring and acceptance. [Context and inheritance](node-interface.en.md#execution-context-and-inheritance)
- `repeat` is a numeric or `advance` output for per-frame repetitions. Read the substep in `G4Frame.substep`. Zero skips the step, so a `temp` not written this frame must not be read as its result. The step writing `output` cannot repeat.
- A Photo plan may call a WASM program that exports `analyze` on `temp` with numeric `size` and at most 1,048,576 total pixels. Its `outputs` and `buffers` are available to later steps. Examples include metering, contour tracking, and path planning. Viewfinder and Video plans cannot wait for same-frame GPU readback this way. Use `advance` on small `history` from the previous frame for those uses.
- Use the same WASM program in at most one phase or step within a plan to avoid duplicate outputs.

#### Resource names

| Name | Meaning |
| --- | --- |
| `input` | The node's input image |
| `output` | The node's output, written by the last step |
| `temp.<name>` | Intermediate image discarded after this execution |
| `history.<name>` | Image retained across frames for this context and node instance. [State rules](node-interface.en.md#state-and-capture) |
| `data.<alias>` | Runtime data declared in `capabilities` |
| `advance.<id>` | Buffer output of the plan's advance, read-only for the GPU |
| `analyze.<id>` | Buffer output of a photo WASM step, read-only for later GPU steps |

A temporary image has `size: [width, height]` or integer `downscale` from 1 to 64. If neither is present, use the node output size. A history image requires `size`. Numeric sizes have integer dimensions from 1 to 16,384. `format` is `rgba32float` (default), `rgba16float`, or `r32float` for temporary and history images. Exchanged `input` and `output` are always `rgba32float`. [Integer conversion](node-interface.en.md#integer-conversion)

#### Steps

```json
{"program": "blur_h", "inputs": ["input"], "output": "temp.h", "reads": {"radius": [16, 0]}}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `program` | Yes | Program name |
| `inputs` | Yes | Resource names in binding order |
| `output` | Required for GPU steps | One destination resource |
| `reads` | Required for GPU steps | Read extent: `"pixel"`, `{"radius": R}`, `{"radius": [RX, RY]}`, or `"whole"`. Radii are in output pixels of this step. |
| `dispatch` | No | GPU only. `"pixel"` (default) writes one pixel per call. `"row"` writes a complete row in sequence. |
| `repeat` | No | GPU only. Repetition count for this frame. |

WASM steps contain `program` and `inputs` only. [Execution phases](#execution-phases)

A GPU program uses the same binding layout in every step and use: count and order of slots by group, resource types and structures, and output format. Names, dimensions, and compatible sampling formats may differ. Reject inconsistent layouts on packaging and import. [GPU bindings](node-interface.en.md#bindings)

#### Tiling

The app may tile large images to limit memory. `reads` determines eligible steps.

- Pixel and radius steps may tile when the output maps to every region-bound input by identity, `downscale`, or affine transformation. The app binds regions for `input` and `temp` with no explicit `size`. History, fixed-size temp, data, and materials are always bound whole.
- Extend the tile by the declared radii in output space and map to each resource. For rotation take the bounding rectangle and round outward. Bind its intersection with the full image. An empty intersection gets a zero 1 × 1 texture. Read region origin and full dimensions from `regions`. [Bindings](node-interface.en.md#bindings)
- The app does not pad beyond image boundaries. Clamp or exclude out-of-image reads in full-image coordinates. Values outside the declared `reads` range are undefined.
- Whole steps run on the full image. Use `"whole"` for row dispatch, whole-image statistics, or an output/input relationship other than the supported mappings.
- Pixel `(x, y)` has center `(x + 0.5, y + 0.5)`. Normalized `uv = (full-image pixel coordinate + 0.5) / full-image dimensions`, with top-left origin.
- Consider downsampling before large-radius blur or halation. A separable blur extends only on the current axis.

#### Geometry

| `geometry` | Meaning | Requirements |
| --- | --- | --- |
| `preserve` | Pixel-aligned input and output | Output size equals input size. |
| `affine` | Scale and translate the input into an output canvas, optionally rotating and mirroring, such as a crop, border, or collage | Declare `outputSize`, `content`, and any `rotation` and `mirror`. [Affine mapping](node-interface.en.md#affine-mapping) |
| `warp` | Local distortion, such as portrait reshaping or makeup | Output size equals input size. |

- The app maps face, mask, and touch data into each node's input coordinates. Reanalyze faces and masks on a warped output for downstream nodes that need them. Map touch through only the affine components.
- All plans for a node declare the same geometry. For an affine node, the four output corners correspond to the same input positions, and rotation and mirroring agree. [Framing tolerance](node-interface.en.md#consistent-framing-across-uses)
- Geometry also constrains missing-input behavior. [Unavailable inputs](node-interface.en.md#handling-unavailable-inputs)
- If the node output and recipe input sizes differ, photos deliver the actual canvas. For viewfinder and video, fit proportionally to user aspect ratio without cropping and fill remaining space with black.

## Node package format

Distribute a node as `.g4n`. [G4 container, paths, and hashes](g4.en.md)

### Directory layout

The package contains one portable definition shared by all platforms and optional compiled platform builds.

```text
manifest.json                 required common definition and inventory
shaders/<program>.wgsl        complete WGSL from which the app compiles
builds/<target>/build.json    target information and GPU build inventory
builds/<target>/…             compiled GPU programs for that platform
programs/                    WASM modules
materials/                   images, LUTs, numeric data such as weights, fonts
localizations/               localized strings
media/cover.jpg               required cover
licenses/                    licenses and credits
```

- At minimum, `localizations/` and `licenses/` contain the referenced files. Add programs and materials as needed.
- Provide one complete WGSL file per GPU program after inserting shared modules. Bytes and SHA-256 match program `source`, appear in `files`, and count toward package identity. Keep WASM C or Rust source, build scripts, and other project files out of the package.
- Include the `shaders/` files for all GPU programs. Platform builds are optional. The app ignores compiled platform programs in external packages. Only [official nodes](g4.en.md#built-in-nodes) bundled in the app may omit the portable WGSL. [GPU compilation](#gpu-compilation)

### Platform builds

In `builds/<target>/build.json`:

```json
{
  "node": "<package identity>",
  "target": "metal-ios",
  "requirements": {"os": "17.0"},
  "toolchain": {"compiler": "<compiler and version>", "abi": "<normalized layout SHA-256>"},
  "programs": {
    "tone": {
      "file": "builds/metal-ios/tone.metallib", "bytes": 0, "sha256": "<filled by packager>",
      "workgroupSize": [8, 8, 1], "storageLengthSlots": [1, 2]
    }
  }
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `node` | Yes | Parent node package identity. Equals SHA-256 of the node's `manifest.json`. |
| `target` | Yes | Matches the directory name. Registered targets are `metal-ios`, `metal-macos`, and `vulkan`. [Runtime build rules](node-interface.en.md#platform-builds) |
| `requirements` | Yes | For Metal, minimum `os` is two or three dot-separated ASCII decimal components, such as `"18.0"` or `"18.0.1"`. An omitted patch is zero for comparison. Vulkan uses minimum `api` such as `"1.1"` and integer `androidApi`. |
| `toolchain` | Yes | Compiler and version, and SHA-256 of normalized shared layout. [Runtime build rules](node-interface.en.md#platform-builds) |
| `programs` | Yes | Exactly the compiled platform files of the GPU programs declared in the node manifest |

- Every program entry includes `file`, `bytes`, `sha256`, and `workgroupSize`. It is a three-positive-integer array `[x,y,z]` matching the compiled entrypoint's `@workgroup_size`. Check it at packaging and source rebuild against [limits](node-interface.en.md#limits) and the [dispatch rules](node-interface.en.md#dispatch) for every use of the program.
- Metal records compiler-generated `storageLengthSlots` ordered by its private length table, or an empty array when absent. If the program uses WGSL workgroup memory, include `threadgroupMemoryLengths`, the required byte count of each `threadgroup` slot in parameter order rounded up to 16 bytes. Omit it when unused. [Bindings](node-interface.en.md#platform-builds)
- Build identity is SHA-256 of the actual `build.json` bytes. The directory's files match `build.json` itself and its program inventory exactly.
- The app uses a built-in build for its platform only if the requirements are satisfied. For builds targeting other platforms, verify the inventory from `build.json` and skip loading their binaries. The structure follows the node's `abi`.
- Compiled platform builds take effect only for official nodes shipped in the app. For imported nodes, compile portable `shaders/` even if a build is included.

### Obtaining a platform program

Programs come from the local device. Official nodes use builds bundled in the GUGU app. Other nodes compile the packaged WGSL. See [GPU compilation](#gpu-compilation) and [dependency resolution](recipe-guide.en.md#dependencies-and-upgrades).

### Nodes in recipes

References use ID, version, and applicable digest. Official nodes are references only. Other nodes go in the recipe with `shaders/`. [Recipe layout](recipe-guide.en.md#directory-layout)

## Authoring and acceptance requirements

### Four uses

Each node MUST support all four uses.

| Use | Plan |
| --- | --- |
| Viewfinder | `variants.preview` |
| Photo | `variants.photo` |
| Live Photo still | `variants.photo` on an explicit still route. Otherwise use the rendered motion keyframe. |
| Live Photo motion | `variants.video` |
| Video rendering | `variants.video` |

- Video renders after recording. Live Photo delivers a custom pair. [Capture and rendering boundaries](recipe-guide.en.md#rendering-and-delivery)
- Implement each use in the node's own plan as a full effect, simplified effect, or pass-through. Document differences. Replacing, disabling, or bypassing the node in the recipe does not establish support.
- Verify the real still, clip, and paired Live Photo output. Share a plan when effects match. A size difference is not a reason to split a plan by itself.

### Cover

Supply `media/cover.jpg` using the [cover rules](g4.en.md#covers-and-samples). Show the actual effect for this version. A left-before, right-after comparison is recommended. Exclude added titles and watermarks. Use licensed material and document its source, author, and license. Do not use icons, placeholders, private user photos, or generated mockups as covers.

### Generative content

Base node effects on captured images. Do not use learned models to generate, fill, or replace content, including face swaps, background generation or replacement, inpainting, generative restyling, or super-resolution that invents detail.

- Procedural grain, halation, water, particles, borders, text, and deterministic adjustments such as LUTs and tone curves are permitted.
- Bundled trained weights may analyze an image or estimate values for classification, metering, or masks. Use the result to control deterministic processing in the node. Do not output the model's result directly as picture content.
- When a distinction is unclear, treat the operation as generative.

### Self-containment and versions

- Package all programs, materials, and strings needed to run the effect. Do not depend on other nodes, paths on the creator's computer, or downloads. Obtain native GPU programs locally.
- Compile each platform build of one identity from the same source and verify each platform separately.
- Declare changes and test scope under [node versioning](g4.en.md#node-versions). [Platform build identity](#platform-builds) governs reissuing a build.

### Unused content

Packaging and import reject violations of these execution and presentation requirements.

- Every program is used by at least one plan. Every file under `programs/` is a referenced WASM module.
- Every execution plan is referenced by at least one variant.
- In one plan, write each temporary before it is read and read each written temporary later. Only one step writes a given temporary. Iteration can use distinct temporary images or history with `repeat`. Each history image is written in at least one plan and read in at least one plan.
- Every numeric output from `prepare`, `advance`, or a WASM step is used by a program parameter or a plan dimension, rectangle, radius, or repetition count. A material index can also use a `prepare` or `advance` output. Every buffer from `advance` or photo analysis is read by a step.
- Every parameter is used by program `parameters`, a material index, a text template, `font`, `fontSize`, `whenNonzero`, `control.visibleWhen`, `control.layout.circleWhen`, or `colorDomain.byParameter`.
- Every runtime input is enabled in at least one use. Each enabled data item is read by its plan. That plan's advance receives events such as `touch`, `device.shake`, and `audio.onset`. Shake and audio onset require a stateful preview or video plan.
- Except for localization files, no two packaged files may have the same content.

Materials for recipe authors, such as alternate LUTs, may be supplied without a default reference. Additional attribution files may be included. Document their purpose in the description or license.

Creators also check requirements that static validation cannot establish.

- Match file format, size, and precision to the use. Store no extra resolution or precision. Compute data from parameters or programs where practical.
- Keep unreachable branches, repeated implementations, debug paths, and old compatibility branches out of the source. Reuse functions for shared computation. Avoid unused abstractions and configuration.

### GPU compilation

- OUDE precompiles official node GPU programs and bundles them in the GUGU app. The app loads only its matching native programs.
- On import, compile all non-official programs from `shaders/` using the app's compiler. Verify WGSL bytes and SHA-256 against `source`, the entry and `@workgroup_size`, binding groups and slots against the derived manifest layout, permitted features, and interface limits. Reject import if verification, validation, or compilation fails and identify the program and reason. [Bindings](node-interface.en.md#bindings) · [Limits](node-interface.en.md#limits) · [Platform build rules](node-interface.en.md#platform-builds)
- Use results compiled from WGSL for imported nodes and do not load any supplied platform binary.
- Store compilation results locally, outside backups and system storage cleanup. Translate WGSL only on import. Re-translate on an app update only if bundled translator output changes. After an OS or GPU change, rebuild native programs in the background on launch from retained translated output. Do not rewrite the package or alter its identity. Normal switching and execution read precompiled results.
- Report a load failure, without switching to degraded execution.
- iOS compiles complete packaged WGSL locally. For other platforms, check source compilation support in the target app.

### Color and precision

- Exchange images in extended linear Rec.2020/D65, premultiplied Float32 RGBA. SDR reference white is 1.0. For HDR, 203 cd/m² maps to 1.0 and brighter values exceed 1.
- The normal input uses the saved orientation and selfie mirroring. A node may opt into the [sensor plane](node-interface.en.md#input-planes).
- Meaning depends on source and development. `system` is display-referred with camera tone already applied. For an ordinary single HDR photo, the source gain map expands highlights above white. Log and neutral custom RAW can convey scene luminance. Use different routes where sources need different processing. [Inputs and outputs](recipe-guide.en.md#inputs-and-outputs)
- Document where the photo plan retains or maps source highlights via [`image.headroom`](node-interface.en.md#output-headroom) and where it keeps SDR, such as frames, text, and stamps. Declare `variants.photo.hdr` accordingly.
- For HDR delivery all enabled nodes that actually execute must qualify as `preserve`. After producing the SDR base, run two inputs at equal target headroom, one with source highlights and one without. Reuse frozen analysis, masks, and photo WASM analysis. Use the local difference to derive delivered gain and verify real source highlights and the SDR base in the encoded output.
- In SDR delivery, composite alpha over black and handle out-of-range values in the delivery color space. Keep in-gamut colors. For out-of-gamut chroma, preserve luminance and hue and lower saturation. Nonpositive luminance becomes black and luminance of 1 or above becomes white. The app adds no highlight shoulder. Any desired roll-off or gamut compression belongs in the recipe. Nodes cannot depend on a delivery encoding.
- Nodes may convert internally and must convert back correctly. Treat masks, statistics, and exposure or density as quantities with their own semantics.
- Declare and separately validate reductions in precision, dimensions, or sampling density. Keep these independent of automatic load-based changes.

### Spatial scale

Define grain, strokes, dots, halation, and similar style sizes relative to input short edge, or specify a reference short edge such as 960 pixels for `ref px`. Keep the perceived scale consistent for the same framing and values in viewfinder, photo, and video at equal display size. Do not fix style size in output pixels.

### Stateful and dynamic effects

- Advance using actual source frame times.
- Document how a stateful photo uses shutter state and how video and viewfinder advance and resume. Document the absence of history for a stateless effect.
- Imported editing has no live touch, shake, gravity, or acceleration. An imported photo normally performs a first advance from zero and a video advances from zero at the first frame. Provide a representative result, such as seeding rain or snow from a steady-state distribution.
- For purely triggered interaction such as tap-to-burn or scatter on shake, declare `missing: "omit"`. Optionally use `offlineTrigger` so the host generates seeded events for imported media and previews with no live interaction. A still advances to a time in `stillSeconds`. Video warms up with a first-frame trigger then uses `videoIntervalSeconds`. If not declared, document pass-through without the interaction. A use with a truly missing enabled input and `reject` cannot deliver.
- Imported motion uses the source audio track. Live viewfinder uses authorized audio. Treat missing tracks or unavailable live audio according to `missing`; valid captured silence is ready. Document base appearance and how an unfinished motion behaves when audio stops. `offlineTrigger` permits tap, swipe, and shake. [Audio](node-interface.en.md#audio)
- Capture EXIF, date, location, face analysis, and touch traces are used only for that execution and never written into a node or recipe package.

### CPU and GPU responsibilities

Process pixels and large data on the GPU. Reserve WASM for work that is unsuitable for the GPU. Some platforms interpret WASM and per-frame WASM is on the rendering critical path.

| Work | Location |
| --- | --- |
| Per-pixel work and large intermediates | GPU steps |
| Output dimensions, content rectangle, read radius, and repeat count | `prepare` for parameter or size dependencies, or `advance` for per-frame values |
| Touch and ordered state such as particle spawning and motion or physics | `advance` updates state and passes results to GPU steps |
| Reusable preparation on parameter changes and faithful upstream CPU algorithms | `prepare` |
| Photo whole-image statistics, such as metering | A photo-plan WASM step |
| Small, sequential or branching analysis, such as tracing contours or planning paths | Preview or video: GPU writes small history for next-frame advance. Photo: a WASM step. |
| Massively parallel processing | GPU steps |

Keep each WASM program within one of these classes. Use GPU for pixel work and reserve history reads in advance for small analysis that suits the CPU. WASM is appropriate for small sequential or branching logic when GPU would be slower or harder to implement, and for progression that needs bit-for-bit agreement across platforms. Keep per-frame advance minimal. Prepare reusable results once. If moving work across CPU and GPU, measure a repeatable gain across the whole chain and preserve algorithm, precision, color, sampling, random sequence, and state semantics.

## Authoring workflow

Start with the [Creator skill tools](../SKILL.md#tools-and-examples) or [English node workflow](../workflows/node.en.md), then design, build, shoot, and review. The GUGU Hub Spektranode example provides rebuildable viewfinder and delivery plans.

Export portable `.g4n` with WGSL for app compilation. Use your own namespace. Built-in nodes ship inside GUGU. Avoid including private media, device logs, or secrets in packages or source repositories. [G4 distribution and checks](g4.en.md#build-distribute-and-check)

## Examples

Drafts can omit `files` and GPU `source`. Replace the example node ID with your own. Run `python3 scripts/pack_g4.py --prepare package out.g4n` to compute sizes and hashes.

### Tone node

The example manifest includes a `choice` parameter.

```json
{
  "type": "ai.oude.node",
  "abi": 1,
  "id": "com.example.tone",
  "version": "1.0.0",
  "category": "adjust",
  "author": {"name": "Example Author"},

  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json",
    "zh-Hans": "localizations/zh-hans.json"
  },

  "parameters": [
    {
      "id": "ev",
      "type": "number",
      "default": 0,
      "min": -4,
      "max": 4,
      "unit": "EV",
      "control": {"type": "slider", "title": "ev.title", "description": "ev.description"}
    },
    {
      "id": "curve",
      "type": "choice",
      "default": "soft",
      "options": [
        {"value": "soft", "code": 0, "title": "curve.soft"},
        {"value": "hard", "code": 1, "title": "curve.hard"}
      ],
      "control": {"type": "picker", "title": "curve.title"}
    }
  ],

  "programs": {
    "tone": {
      "type": "wgsl",
      "source": {"bytes": 0, "sha256": "<filled by packager>"},
      "entry": "tone_apply",
      "parameters": ["ev", "curve"]
    }
  },

  "execution": {
    "main": {
      "steps": [
        {"program": "tone", "inputs": ["input"], "output": "output", "reads": "pixel"}
      ]
    }
  },

  "variants": {
    "preview": {"plan": "main", "capabilities": []},
    "photo": {"plan": "main", "capabilities": [], "hdr": "preserve"},
    "video": {"plan": "main", "capabilities": []}
  },

  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",

  "files": {
    "media/cover.jpg": {"bytes": 0, "sha256": "<filled by packager>"},
    "licenses/license.txt": {"bytes": 0, "sha256": "<filled by packager>"},
    "localizations/en.json": {"bytes": 0, "sha256": "<filled by packager>"},
    "localizations/zh-hans.json": {"bytes": 0, "sha256": "<filled by packager>"},
    "shaders/tone.wgsl": {"bytes": 0, "sha256": "<filled by packager>"}
  }
}
```

`localizations/en.json`. Other languages use the same keys.

```json
{
  "node.title": "Tone",
  "node.description": "Adjust exposure and tonal balance.",
  "ev.title": "Exposure",
  "ev.description": "Adjust overall exposure.",
  "curve.title": "Curve",
  "curve.soft": "Soft",
  "curve.hard": "Hard"
}
```

### Stateful node

This fragment shows programs, runtime inputs, and plans for water. Touch advances ripples across frames. The photo plan only reads the height field.

```json
{
  "programs": {
    "ripple_sim": {"type": "wasm", "file": "programs/ripple_sim.wasm", "outputs": ["substeps"], "parameters": ["viscosity"]},
    "ripple_step": {"type": "wgsl", "source": {"bytes": 0, "sha256": "<filled by packager>"}, "entry": "ripple_step", "parameters": ["viscosity"]},
    "ripple_render": {"type": "wgsl", "source": {"bytes": 0, "sha256": "<filled by packager>"}, "entry": "ripple_render", "parameters": ["refraction"]}
  },
  "capabilities": [
    {"alias": "touch", "semantic": "touch", "missing": "omit"}
  ],
  "execution": {
    "live": {
      "advance": {"program": "ripple_sim", "stateBytes": 4096, "inputs": []},
      "history": {"height": {"size": [512, 512], "format": "r32float"}},
      "steps": [
        {"program": "ripple_step", "inputs": ["history.height"], "output": "history.height", "reads": "whole", "repeat": "substeps"},
        {"program": "ripple_render", "inputs": ["input", "history.height"], "output": "output", "reads": "whole"}
      ]
    },
    "still": {
      "advance": {"program": "ripple_sim", "stateBytes": 4096, "inputs": []},
      "history": {"height": {"size": [512, 512], "format": "r32float"}},
      "steps": [
        {"program": "ripple_render", "inputs": ["input", "history.height"], "output": "output", "reads": "whole"}
      ]
    }
  },
  "variants": {
    "preview": {"plan": "live", "capabilities": ["touch"]},
    "photo": {"plan": "still", "capabilities": []},
    "video": {"plan": "live", "capabilities": ["touch"]}
  }
}
```

`ripple_sim` emits the current number of `substeps`. The first `ripple_step` uses the pre-frame height field and later substeps use the preceding result. `ripple_render` samples the source displaced by height with `reads: "whole"`. The still uses the same advance program, no touch, and a read-only height field. A shutter checkpoint supplies the advance results. With no state to inherit, first advance uses zero state and height and `deltaTime = 0`. A required missing, damaged, or incompatible checkpoint produces an error. [Photo and Live Photo](node-interface.en.md#photo-and-live-photo)
