<!-- Generated reference from docs/nodes.en.md. Reference set version 2026-12-19. Run commands from the skill directory. -->

# Node specification

Version: 2026-12-19. English · [简体中文](node-guide.md)

**G4 Level 2 shipped with GUGU iOS 1.1.0.** Check the [level table](g4.en.md#level-table) and verify that your tools and target app support the features you use.

This specification defines a node, its execution and acceptance requirements, and its `.g4n` package. See the [node runtime interface](node-interface.en.md) for program calls, data, and events and the [G4 package format](g4.en.md) for packaging, identity, and versions.

- Start with the [manifest](#manifestjson) and [parameters and controls](#parameters-and-controls).
- See [conversion nodes](#conversion-nodes) for [sampling and accumulation](#sampling-and-accumulation), [video time mapping](#video-time-mapping) and [outlet audio](#outlet-audio).
- Consult [execution phases](#execution-phases), [four uses](#four-uses), [tiling](#tiling), and [CPU and GPU responsibilities](#cpu-and-gpu-responsibilities) for performance and delivery.
- See the [package format](#node-package-format), [cover](#cover), and [examples](#examples) for release.

## What a node does

There are three kinds of G4 node. A [capture assistance node](#capture-assistance) (`assist`) provides a viewfinder overlay or local sound. A processing node (`processing`) handles images or audio. An image processing node is a processing node that handles images. A [conversion node](#conversion-nodes) (`conversion`) declares input media types and named outlets. The host supplies the input and delivers each final result. The route below contains only image processing nodes.

```text
Input image → [Tone] → [Grain] → [Halation] → Output image
                 ↑         ↑          ↑
             Parameters Parameters Parameters + runtime inputs
```

- A recipe uses routes to order processing nodes. Routes may be empty. Multiple recipes can use the same node.
- An image processing node has one primary image input. Supply additional images as `material` parameters or runtime inputs such as masks, face data, or `recipe.input`, without adding more image endpoints.
- A [node package](#node-package-format) declares capabilities and supplies a description and any required programs and materials. The app provides common scheduling, color management, and runtime inputs.
- Every image processing node MUST support [all four uses](#four-uses). Conversion nodes declare outlets by input media type. Live Photo and video can share a sampling plan. Processing nodes and another conversion may follow each outlet.

Anyone can author and share a `.g4n` for import and use in the app. [Build, distribute, and check](g4.en.md#build-distribute-and-check)

## Define a node

### `manifest.json`

The exact bytes of `manifest.json` are shared across platforms. Their SHA-256 is the node **package identity**.

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | Yes | `ai.oude.node` |
| `g4Level` | Yes | Minimum G4 Level required to read and run this node. Use the integer `2` for this specification. [G4 Level 2](g4.en.md#g4-level-2) · [Conversion nodes](#conversion-nodes) · [Node runtime interface](node-interface.en.md#version) |
| `id` | Yes | Author-chosen stable ID. `ai.oude.node.` is reserved for official nodes. [ID format](g4.en.md#id-format) |
| `version` | Yes | [Node release version](g4.en.md#node-versions) |
| `derivedFrom` | No | [Derivation chain](g4.en.md#derivation) |
| `category` | Yes | Primary [category key](#identity-and-category) |
| `author` | Yes | [Attribution](g4.en.md#author) |
| `defaultLanguage`, `title`, `description`, `localizations` | Yes | Default language, text keys, and [localized files](#localization) |
| `parameters` | Yes | Parameters with controls, possibly an empty array |
| `kind`, `definition` | Yes | Mutually exclusive kinds are `assist`, `processing` and `conversion`. Each kind declares its own definition. |
| `programs`, `execution` | For executable plans | Provide nonempty program and image plan maps together. Assistance nodes, audio-only processing nodes and conversion nodes with only same-type pass-through outlets must omit both maps and `runtimeInputs`. |
| `definition.variants` | For image processing | Bind the viewfinder, photo and video variants to plans. Live Photo reuses these plans as specified in [Four uses](#four-uses). |
| `definition.inputs` | For conversion | Accepted source media and named outlets. [Conversion inputs and outlets](#conversion-inputs-and-outlets) |
| `definition.audio` | Optional | Event playback or timeline tracks, as supported by the node kind. |
| `runtimeInputs` | No | Declare inputs by alias, semantic and missing-data policy. A processing variant uses `runtimeInputs` to list its active aliases. |
| `inputPlane` | No | Shared [input plane](node-interface.en.md#input-planes). Default `upright` uses the saved orientation. `sensor` uses media storage orientation and limits all plans to `preserve` or `warp` geometry. |
| `bypassWhen` | No | Parameter value map `{"<parameter-id>": <value>}` (requires G4 Level 2). When every listed parameter equals its value, output equals input. Only for stateless nodes. [Pass-through contract](node-interface.en.md#pass-through-contract). |
| `colorDomain` | No | Input and output color reference domains for image processing nodes and conversion nodes with planned outlets; the host bridges between nodes automatically. See [Color reference domain](#color-reference-domain) |
| `cover` | Yes | `media/cover.jpg` |
| `license` | Yes | License file path |
| `files` | Yes | Byte counts and SHA-256 digests of common files. Exclude root `manifest.json` and platform `builds/<target>/`. [G4 manifest](g4.en.md#manifest) |

The following `definition` combinations are exhaustive. Reject empty definitions, unused fields and obsolete aliases.

- `assist` requires `overlay` or `audio` or both. Only local event playback is allowed for audio. Omit plans, programs and runtime inputs.
- `processing` requires `variants`, `audio`, or both, and permits `collage` only when `variants` is present. An image processing node must declare `preview`, `photo` and `video` under `variants`, each with a required `plan` and optional `runtimeInputs`. Only `photo` accepts `hdr`. An audio-only processing node requires at least one `track` and omits `variants`, `collage`, `programs`, `execution`, `runtimeInputs`, and all other image fields.
- `conversion` requires nonempty `inputs` and permits `audio` and `collage` (`collage` requires at least one outlet declaring `samples`). Audio is limited to `track` entries referenced by plan outlets that produce video or Live Photo. Omit `execution`, `programs`, `runtimeInputs`, and `colorDomain` for a conversion whose outlets all use `from: "input"`. Outputs reference timeline programs directly.
- `inputPlane` and `bypassWhen` apply to image processing; `colorDomain` applies to image processing and to conversion nodes with planned outlets. Only stateless image processing nodes may use `bypassWhen`. Image pass-through does not by itself mute audio. In a conversion node, a `from: "input"` pass-through outlet preserves the upstream color reference domain.

### Identity and category

The node library has seven task-based categories and an Other Nodes fallback. Built-in and third-party nodes follow the same rules. Each node has one primary group, regardless of its recipe, source, or how many nodes are installed. A single makeup node still belongs in Portrait & Makeup.

**For authors.** Every node requires a `kind` and one `category`. Use the English key that best describes the primary function. The app localizes group names. [Recipe categories](recipe-guide.en.md#recipe-categories) have their own keys even where labels coincide.

| `category` | Group for processing nodes | Scope | Examples |
| --- | --- | --- | --- |
| `film` | Vintage Film | Film response, grain, damage, and diffusion for a film look | Film, Film Grain, Film Artifacts, Soft Glow, Halation |
| `adjust` | Color Filters | Brightness, tone, color, and brightness at the edges | Auto Exposure, White Balance, Curves, HSL, LUT, Vignette |
| `portrait` | Portrait & Makeup | Skin, facial features, makeup, and portrait framing | Makeup, skin smoothing, ID photos |
| `creative` | Creative Effects | Compositing, depth of field, refraction, artistic rendering, scenes, and interactive effects | Double exposure, tilt-shift, starbursts, glass, rain, snow, oil painting, VHS, sound-reactive neon |
| `info` | Tools & Decoration | Cropping, layout, capture information, decoration, inspection, and adding sound | Crop, collage, date, borders, text, before and after, soundtracks, sound effects |
| `other` | Other Nodes | Use only when none of the functions above applies | — |

**For hosts.** Check `kind` first. Categories organize browsing. The node type and its declarations determine connection and execution rules.

- For `processing`, use the table. Neon effects that react to music belong in Creative Effects. Use `info` (Tools & Decoration) for nodes that add music or sound effects to the finished work.
- Group `conversion` under Media Conversion. Examples include long exposure, transitions from an original photo to a finished Live Photo, and video grids. A conversion with a soundtrack on an output still belongs only in Media Conversion.
- Group `assist` under Shooting Aids. Examples include posing guides, framing references, and on-set cues. A sound that attracts the subject’s attention to the camera also belongs here.

Conversion and assistance nodes still use a functional key from the table, such as `info` for a video grid or `portrait` for a posing guide. Do not repeat `conversion` or `assist` in `category`. The library may hide groups with no available nodes. This leaves the package category intact.

**Compatibility.** Display older processing nodes with `category: "audio"` under Tools & Decoration. Keep the original package intact. The checker warns about this legacy key. Use `info` for new soundtrack and sound effect releases to pass `--release`. Audio tracks still use `definition.audio`. Apply [G4 fallback rules](g4.en.md#versions-and-unknown-content) to unknown category keys.

### Localization

Use localization keys for node titles and descriptions, control titles and descriptions, group titles, and option names. [Files and fallback](g4.en.md#localization)

Choose a recognizable function or effect as the name and describe the visible result. Use consistent terms in descriptions, controls, and options. Keep localization keys stable across translations and preserve parameter IDs, option values, and program code. Keep control titles short enough to read on small screens.

### Parameters and controls

- `parameters` is an ordered array of entries with stable `id`s. The array gives panel display order. Programs declare their own read order.
- Parameter IDs, program and plan names, program output names, program `buffers[].id`, `temp` and `history` names, runtime input aliases, and `definition.audio[].id` start with a lowercase ASCII letter, contain only lowercase ASCII letters, digits, and underscores, and have at most 64 characters. Names are distinct within the node. A `temp` or `history` name is unique within a plan, can recur in another plan, and cannot collide with other names. [Conversion outlet IDs](#conversion-inputs-and-outlets) are scoped to the input media type. Different input types may reuse the same outlet ID.
- Every parameter declares `type` and `default` plus applicable fields below. The default satisfies its own constraints.
- A parameter's optional `control` requires `type` and a localized `title`. It can include localized `description` and `group`. Types: `slider` for number or integer, `toggle` for boolean, `picker` for choice, `color`, `layout` for point or number, `mask` for a gradient anchor, `crop` for a center point, `collage` for a multi-cell collage editor, `curve`, `textField` for text, or `file` for material. Only a parameter with `control` can be displayed as its own panel row.
- Optional `control.visibleWhen` references another choice or toggle control in the same node. For example, `{"parameter":"band","values":["red"]}` matches a nonempty array of distinct valid option values. Toggle conditions accept exactly `[true]` or `[false]`. In G4 Level 2 the parent control may have its own condition, up to three control levels (two references). All ancestor conditions must match. Reject self-references, cycles, missing parameters, invalid values and deeper chains. Hidden descendants retain their parameter values.
- A `color` control can provide [`control.presets`](#color-presets). A `lut3d` material parameter can declare [`encodings`](#lut-encoding-declaration) independently of `control`.
- In G4 Level 2, a `choice` parameter may also use a [backdrop control](#backdrop-controls).
- Controls and on-image gestures write values directly. They do not store an independent UI or gesture state. A control does not change parameter semantics. The app edits `layout`, `mask`, `crop`, and `collage` on the image and displays the parameter type's default control when it does not recognize the declared control type. A `point` parameter falls back to a single-anchor layout (`layout.kind: "point"`). Validate the original fields first. For an unknown control with no new fields, use the default control for material lists, sources, visibility conditions and shortcuts. Numbers use `slider` and materials use `file`. Preserve the declaration. Fallback cannot supply an absent control, repair a known incompatible type or make an invalid material valid.
- `step` defines slider increments. Gestures and recipes can store any valid value. Convert it for execution using the [runtime parameter rules](node-interface.en.md#parameters).

| `type` | Value | Additional fields |
| --- | --- | --- |
| `number` | Floating-point number | Required `min` and `max` (`min ≤ max`); `min`, `max`, `default`, and optional positive `step` must be finite after f32 conversion. Optional `unit`. |
| `integer` | Integer | Required `min` and `max` (`min ≤ max`) within −16,777,216 to 16,777,216. Optional positive integer `step` and `unit`. |
| `text` | String | Required `maxLength` of 1–256 Unicode code points. Only for a [`text.raster` template](node-interface.en.md#text). |
| `boolean` | `true` or `false` | — |
| `choice` | Selected option's `value` | Required `options` |
| `color` | Unpremultiplied extended linear Rec.2020 `[r, g, b, a]`, each component finite after f32 conversion | — |
| `point` | `[x, y]` normalized to node input, with top-left origin, both coordinates finite after f32 conversion | — |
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

- Preserve `text` values, including defaults, as authored. Maximum length is `maxLength`, with no newlines (including `U+2028` and `U+2029`) or Unicode `Cc` control characters. Text does not enter `params`. Programs must omit it from `parameters`, and `bypassWhen` and `omitWhen` cannot refer to text.
- `choice.options` is an array of `{"value": "<value>", "code": <integer>, "title": "<localization-key>"}` objects with optional [`swatch`](#option-swatches) or [`thumbnail`](#slider-gradients-and-option-thumbnails) under the corresponding control rules. The `value` uses lowercase ASCII letters, digits, and hyphens. `code` is 0–65,535. Both are unique per parameter. Preserve them after release and never reuse them. `default` matches one `value`. Recipes save the selected `value` and programs receive its `code`; neither depends on display order. Only a presentation change to ordinary options with no positional meaning qualifies as a reorder patch. Classify additions and removals under [upgrade compatibility](g4.en.md#upgrade-compatibility). A removal qualifies for a minor release only if [falling back to the default](recipe-guide.en.md#value-degradation) preserves delivery.
- Identify optional images by `"unselected"`, a clearable list or declared user sources. Reject optional images in conversions unless `runWhenUnselected: true` and output is defined without a selection. For a single optional user photo, when `sources` is omitted, use default `"unselected"`. The system picker selects one photo, saved with the recipe; with a [material list](#material-lists), omitting `sources` uses default `{"items": []}` and users can add several photos and select one. By default an unselected photo causes the host to return the input unchanged in all uses, without advancing node state. Only a user photo supports `runWhenUnselected`. When `true`, run the node and allow it to use current input as the substitute. For such a photo (`runWhenUnselected: true`), its `file` control may provide `unselectedPhoto: {"summary":"<localization-key>","clearTitle":"<localization-key>"}` for the unselected row and clear menu item. Provide both default-language strings or omit the whole object to use the built-in “Select Photo” and “Clear Photo” labels. Demonstration photos used for covers remain cover material only.
- For other materials, a default is a path inside the node, generally under `materials/`. PNG `lut3d` uses `{"path":"materials/film.png","layout":"squareTiles"}` and requires `.png` in `accept`. [Four PNG layouts](node-interface.en.md#png-lut-layouts). Omit layout for `.cube` and other materials. The recipe may select files in either package according to [instance rules](recipe-guide.en.md#node-instances). Any selected extension must be in `accept`.
- A `kind: "font"` default may instead be the system font `{"system":"<weight>"}` with weight `regular`, `medium`, `semibold`, or `bold`, which requires G4 Level 2. The node bundles no font file and the app lays out text in the system font. Users and recipes can still choose a font file. [Text](node-interface.en.md#text)
- `kind: "audio"` (requires G4 Level 2) declares an audio material with `accept` set to a nonempty subset of `[".wav", ".m4a"]`. Its default may be a path inside the node or the literal `"none"` for silence. An optional `file` control lets users replace audio. Only `list.mode` determines whether a list is an [audio timeline](#audio-timeline). Users can import audio from Files or extract the audio track from a video in their photo library; the host converts it to a format listed in `accept`. It does not enter `params` or GPU binding slots; programs must omit `kind: "audio"` from `parameters`, and `bypassWhen` and `omitWhen` cannot reference it. [Audio](#audio) · [Audio output](node-interface.en.md#audio-output)
- To reuse one slot for multiple materials of the same kind, use an indexed default such as `{"id":"look","type":"material","kind":"lut3d","accept":[".cube"],"default":{"index":"selected","items":["materials/a.cube","materials/b.cube"]}}`. Each entry in the nonempty `items` matches a single material default (`"none"` is permitted for `kind: "audio"`), with multiple references to the same material permitted. The material has no `control` or `runWhenUnselected` and cannot be of kind `font`. [Selection and binding](node-interface.en.md#materials). The author fixes these candidates; to let users add, remove, and reorder entries, use a [material list](#material-lists).
- [runtime parameter representations](node-interface.en.md#parameters)

#### Material sources

A G4 Level 2 `material` may specify `sources` alongside `kind`. Supply a nonempty array of distinct values. Omitting it preserves the existing behavior for the material kind. Collage cells and backdrop images may specify a subset of `photos`, `files` and `frame`. Omitting sources keeps the original composite picker, including video clips in collage cells.

Single image parameters may declare `media` alongside `kind`. The default is `image`.

| `media` | Selection and stored result |
|---|---|
| `image` | Use a still directly or select one frame from a Live Photo or video. Store only the image. |
| `motionPhoto` | Use a native Live Photo’s full motion component. For video lasting at least 3 seconds, select any clip longer than zero and at most 3 seconds long. Use the entire video if it is shorter than 3 seconds. Store the first frame and a silent motion clip. |
| `video` | Accept videos only. Confirm the start and end, optionally keeping the full range. Store the first frame and the selected silent video clip. |

The two motion media types require an image processing node, start at `"unselected"`, and are edited in node settings. The Files picker accepts movies. The Photos picker also recognizes native Live Photos. The following table describes declarations that omit `media`.

| Source | Meaning |
|---|---|
| `node` | The bundled default, single-slot alternatives or default list for this parameter. When specifying sources, include `node` exactly when there are built-in entries, including system fonts. Files live under the node’s `materials/`. A recipe cannot select another parameter’s bundled files. |
| `photos` | Still images from the photo library. Valid for `image` and for `lut3d` accepting PNG, which requires the unmodified PNG. |
| `files` | System file picker. Validate against the material kind and `accept`. |
| `frame` | Choose a still from a video or Live Photo. Requires `image` accepting JPEG or PNG. Store only the chosen frame. |

A single `image` or `lut3d` with `node` in its sources can declare `"included":[{"path":"materials/sky.png","title":"sky"}]` alongside `default`. Use 1–16 distinct paths and localized title keys. Each PNG LUT also requires `layout`. An image can start `"unselected"`; when `default` is not `"unselected"`, its path (and `layout` for a PNG LUT) must appear in `included`. Only one item is active and imported replacements do not accumulate. Use `list` instead of `included` to retain multiple imported items.

This example starts with a bundled texture. Add photos, files or single frames as recipe materials without external addresses. Keep bundled choices in the list and count them toward `list.max`. Restoring the selected default keeps user additions. Each slot binds one selected file.

```json
{"id":"texture","type":"material","kind":"image","accept":[".png",".jpg"],"sources":["node","photos","files","frame"],"list":{"max":8},"default":{"items":[{"path":"materials/grain.png","title":"grain"}],"selected":0},"control":{"type":"file","title":"texture"}}
```

#### Material lists

Materials may declare `list`. A regular list stores multiple entries but binds the selected entry only. Soundtrack timelines evaluate entries independently.

```json
{"id": "meow", "type": "material", "kind": "audio", "accept": [".wav", ".m4a"],
 "list": {"max": 8},
 "default": {"items": [{"path": "materials/meow_soft.m4a", "title": "meow_soft.title"},
                       {"path": "materials/meow_loud.m4a", "title": "meow_loud.title"}],
             "selected": 0},
 "control": {"type": "file", "title": "meow.title"}}
```

- Required `max` is 2–16 for ordinary lists. Only audio permits `mode: "timeline"`. The single-selection rules below apply when `mode` is absent.
- `default` is an object `{"items": […], "selected": <index>}` with no other fields.
- Each `items` entry follows the single-material default reference for the kind: a file under the node's `materials/` is `{"path": …}`, with `layout` added for a PNG LUT; a font may use the system font `{"system": "<weight>"}`. Each entry also requires `title`, a localization key in the default-language file, used as the entry's display name. References within one list are distinct, and the entry count does not exceed `max`.
- `selected` is a zero-based index into `items`. `kind: "audio"` and user photos may omit `selected`, meaning silence and no selected photo respectively. Every other kind must write `selected`, and its `items` cannot be empty.
- List entries never use `"none"` or `"unselected"`: silence and a cleared photo are both expressed by omitting `selected`.
- Without `sources`, a photo list defaults to `{"items": []}` and users add photos from their library. With `node`, include bundled images with localized titles and optionally select one. It may declare `runWhenUnselected`, which applies when no entry is selected.
- A list parameter cannot also be an indexed material, and cannot be a parameter managed by a `collage`, `backdrop`, or `layout` control.
- Recipe values are described in [node instances](recipe-guide.en.md#node-instances). User-imported files and user-entered names are saved with the recipe. Which entry an audio list plays for event playback is set by the audio entry's [`pick`](#audio).

#### Audio timeline

Default entries use single material references and `title`. Multiple entries may reference the same material.

An audio list with `list.mode: "timeline"` evaluates each entry for the final video. The control only provides an editor.

```json
{"id": "tracks", "type": "material", "kind": "audio", "accept": [".m4a", ".wav"],
 "list": {"max": 8, "mode": "timeline"},
 "default": {"items": []},
 "control": {"type": "file", "title": "tracks.title"}}
```

- Evaluate each entry independently. Omit `selected` from the default and from recipe values. `list.max` is 2–8.
- Besides the material reference and `name`, each entry stores an in point, out point, position, volume, and loop flag, written as described in [node instances](recipe-guide.en.md#node-instances). The in and out points are times within the audio file; the position is when that segment starts sounding in the deliverable. Node default entries omit these fields, and the host fills in an in point of 0, an out point at the end of the file, a position of 0, 100% volume, and looping on.
- An audio entry that references this parameter must be `kind: "track"` and omits `pick` and `loop`. The host mixes each list entry separately; see [track rules](node-interface.en.md#track-runtime-rules).
- Freeze music and parameters at acceptance. [Mix](node-interface.en.md#track-runtime-rules) on the final video timeline. The workspace supports manual alignment.
- The alignment page shows the deliverable's filmstrip at the top and one row per track below it, with a waveform. Drag a whole track to move it, or drag its ends to change the in and out points. Tap a track to adjust its volume, toggle looping, or delete it. An "Add Track" entry adds more.

#### Parameter groups

Group controls by function, such as contour, foundation, eyes and brows, lips, and blush.

```json
{"id": "lip_amount", "type": "number", "default": 0, "min": 0, "max": 1, "step": 0.01,
 "control": {"type": "slider", "title": "lip_amount.title", "group": "group.lips"}}
```

- Put the group label key in `control.group`. Matching keys identify the same group.
- Place the group header at the first visible control and allow it to expand or collapse. Keep the order in `parameters` and apply `visibleWhen`. Hide a group with no visible controls. Start collapsed and show at most one expanded group at a time.
- Grouping affects presentation only. Controls without a group can appear between groups.

#### Color presets

A `color` parameter with a `color` control can provide an ordered nonempty list of distinct lowercase sRGB swatches in `#rrggbb` form.

```json
{"type": "color", "title": "color.title", "presets": ["#ff943f", "#ffc170", "#d85343"]}
```

- Hosts that support color presets show swatches in declaration order. Offer free color selection when `presets` is omitted. Check how the target editor displays and selects swatches. Manifest validation confirms only that the field is valid.
- Choose colors for the parameter's intended use, using relevant real work, physical swatches, or actual captures. Consider light and dark backgrounds for a date, and material and print contrast for paper and ink. To make a default easy to restore, put its sRGB swatch first.
- Evaluate candidates on real images with other settings at their defaults whenever possible. Test deliberate pairings. Swatches in a group SHOULD be visibly distinct in both the picker and the final image. Merge close colors and omit options that obscure key details or lack a purpose.
- Selecting a swatch converts its sRGB to extended linear Rec.2020, replaces RGB, and preserves alpha. `default` remains the initial value. Store and deliver actual RGBA. Changing presets changes the manifest and package identity.

#### Slider gradients and option thumbnails

A G4 Level 2 `slider` can declare `"gradient": ["#236391", "#e0e0e0", "#ee8f42"]`. Supply 2 to 16 evenly spaced lowercase sRGB `#rrggbb` stops from minimum to maximum. Repeated colors are allowed. The gradient affects presentation only. An explicit gradient overrides the color track inferred from the active HSL band.

Thumbnails are optional for a regular `picker`. If any option includes `"thumbnail": "materials/soft.png"` next to its `title`, provide thumbnails for every option of that parameter, limit it to 64 options, and omit `swatch` and `adjustment`. Each thumbnail must be a bundled single-frame PNG of at most 256 pixels per side and 256 KiB. Unique thumbnails in a node may total up to 8 MiB. The host loads images on demand and keeps labels visible. The program receives the usual option code.

#### Original color and adjustment panels

In G4 Level 2, a `color` control may declare `"original": "keep_ink"` to reference a separate `boolean` parameter without a control in the same node. Each color owns its flag exclusively. Selecting Original sets the flag and keeps the last fixed RGBA. Tapping Original again restores that color. Selecting a swatch or custom color clears the flag and updates the color together. The shader must honor the flag by preserving the source pixel colors in the affected region. No alpha or RGB value serves as a sentinel.

An unconditional `choice` parameter with a `picker` control can declare `adjustment`. Use only that selector and its groups in the node. Each child control's `visibleWhen` references the selector and lists exactly one option in `values`. Authors choose parameter IDs and option values. The order in `options` determines the color bands or channels. Optional `swatch` colors override the host palette. Within a major version, preserve the mapping between each band or channel position, option `value` and `code`, child parameter IDs, and their roles. Preserve the order of the three sliders within each HSL band as well. A swap that makes a control edit the wrong channel is invalid. A deliberate change of mapping requires consistent updates to controls and programs and a new major version.

- `"adjustment": "hsl"` declares eight bands in red, orange, yellow, green, aqua, blue, purple and magenta order. For each band declare three `number` sliders in hue, saturation and lightness order with limits ±180, ±100 and ±100 and step 1. The panel displays ±100 on all axes. One hue step on screen equals 1.8° in the node. Switching the active axis in the viewfinder leaves all values unchanged.
- `"adjustment": "rgbCurve"` declares four channels in RGB, red, green and blue order. Each has one `curve` parameter with a `curve` control. The editor uses an input histogram and applies the master curve to individual channel histograms. The viewfinder uses the same points and interpolation, omits the histogram and offers a single undo.

#### Option swatches

A color choice such as a hue or shade can provide a swatch for each option.

```json
{"value": "rose", "code": 0, "title": "lip_color.rose", "swatch": "#c72952"}
```

Use `#` and six lowercase hexadecimal digits, displayed as sRGB. Provide a swatch for every option or none. Swatches are interface reference colors. They are not program inputs or guaranteed output colors.

#### Curves

- A `curve` contains 2–16 `[x, y]` points with x and y in 0–1, strictly increasing x, and at least 0.01 between adjacent x values (compared exactly in decimal or with a `1e-9` binary floating-point rounding tolerance). Endpoints have x = 0 and x = 1 with arbitrary valid y. Import rejects invalid order or duplicate positions rather than fixing them. The identity curve is `[[0, 0], [1, 1]]`.
- The `curve` widget supports dragging points, tapping to add a point, and double-clicking an interior point to delete it. Endpoints move vertically only. Maintain point count and separation. Draw the curve in 0–1 with PCHIP (Fritsch–Butland monotonic cubic Hermite, as in MATLAB `pchip` and SciPy `PchipInterpolator`, using a limited three-point endpoint formula). Nodes using the widget follow the same interpolation. The node defines and documents out-of-range extension and color domain.
- With no control, provide the fixed node or recipe curve to the program.

#### Crop controls

A `crop` control belongs to the crop center `point`, with both normalized coordinates in the inclusive range 0–1. `control.crop` lists the accompanying parameters it edits.

| Field | Required | Referenced parameters |
| --- | --- | --- |
| `size` | Yes | `[width, height]` as two `number` parameters with `unit` set to `%`, `min` above 0 and `max` at most 100. Each value is a percentage of input width or height. |
| `aspect` | No | `choice` with values `free`, `original` (input aspect ratio after turns), or `<width>-<height>` using integers 1–9999 without leading zeros, for example `4-3`. Default: free. |
| `turns` | No | `integer` with `min` 0 and `max` 3, counting clockwise quarter turns. Default: 0. |
| `angle` | No | `number` with unit `°` within −45 to +45, degrees clockwise after turns. Default: 0. |
| `mirror` | No | `[horizontal, vertical]` as two boolean parameters. Default: no mirror. |

- **Geometry.** Mirror horizontally and vertically as declared, rotate clockwise by `turns` × 90°, then clockwise by `angle` to obtain the editing view. The crop is aligned to the view axes, centered at the transformed input-normalized point. The width setting represents the crop edge along input x and becomes the view height after an odd number of turns. Output is the view crop at the specified aspect ratio and is not upscaled.
- **Editing.** Edit crop-linked values together. Adjust aspect or angle using their selector or slider, and turns or mirroring with buttons. Drag to move, drag corners or pinch to size, and rotate directly to adjust angle. Keep a fixed aspect ratio and keep the box inside the transformed image. On rotation, switch `<width>-<height>` to `<height>-<width>` in the same parameter when needed. Mirror along the screen axis. After an odd number of quarter turns, toggle the other mirror parameter. In both cases negate `angle` to mirror the result while keeping a straightened horizon level. When the crop control is visible, put linked scalar rows in its settings. Retain independent layout controls as declared. The aspect picker and angle slider retain their `control` labels and `visibleWhen` conditions.
- Linked parameters are distinct, in the same node, and different from the crop center. If values would place the box outside the image, first shrink it proportionally until it fits centered, then move its center to the nearest valid location. The widget displays continuous geometry. The plan determines pixel alignment and integer output dimensions. [Integer conversion](node-interface.en.md#integer-conversion)
- Reject imports with invalid parameter values, including out-of-range values, non-integers where required, nonexistent options, and extensions absent from `accept`.

#### Layout controls

The `layout` control edits related parameters on one image view. A node selects it using `control.type: "layout"` and `control.layout` and supplies its own parameter IDs.

| `layout.kind` | Primary parameter | Other fields |
| --- | --- | --- |
| `point` | `point`, a single anchor | G4 Level 2. No other fields. Moves only the anchor in normalized node-input coordinates. Example `{"type":"layout","title":"center.title","layout":{"kind":"point"}}`. |
| `overlay` | `point`, a position and rotation pivot | At least one of `scale` or `angle`. Positive `scale` uses the input short edge as reference, in percent with `unit: "%"` or as a ratio without a unit. `angle` is clockwise in `°`. Use optional positive `aspect` for the guide box ratio or optional `image` for a static single-slot `kind: "image"` material (non-indexed, non-list); `aspect` and `image` are mutually exclusive. With an image, scale gives its long edge. Otherwise it gives guide height. |
| `frame` | `number` with `unit: "%"`, centered scale as a percentage of input width and height, with `0 < min ≤ max ≤ 100` | None |

`scale`, `angle`, `range`, and `transition` reference distinct number parameters in the same node. Omit their controls or give them sliders without `visibleWhen`. A node may declare several layout and mask controls. Their primary and referenced parameters, including `shape` and `inverted`, must not repeat or overlap with crop, collage, or backdrop parameters: each parameter is edited by at most one canvas control. Nodes declaring `inputPlane: "sensor"` cannot use layout, mask, crop, or collage controls, whose coordinates refer to the upright node input. When the layout row is visible, it provides editing for those linked values. The material control referenced by `image` may also appear independently. Coordinates are relative to node input. Guides assist editing, and the actual render determines the effect.

#### Gradient mask control

From G4 Level 2, declare a `mask` control on a `point` parameter, with references in `control.mask`. Example `{"type":"mask","title":"region.title","mask":{"shape":"style","range":"range","transition":"transition","angle":"angle"}}`. The anchor uses normalized node-input coordinates, from `[0, 0]` at the top left to `[1, 1]` at the bottom right. Both coordinates must be in `0…1`, inclusive, in node defaults and recipe values. The anchor deliberately stays inside the frame. To put a boundary along an edge, place the anchor on that edge, for example `y = 0` for a linear gradient starting at the top.

| Field | Declaration |
| --- | --- |
| `shape` | Required. References a `choice` parameter with any nonempty subset of the fixed option codes `0` (two-sided band), `1` (circular radial), and `2` (one-sided linear). The node supplies the option values and labels. |
| `transition` | Required. References a `number` with `unit: "%"` and `min ≥ 0`. The feather width is a percentage of the input short edge. |
| `range` | Required for band or radial and omitted if only linear is available. References a `number` with `unit: "%"` and `min ≥ 0`. It gives the band half-width or circle radius as a percentage of the input short edge. Linear ignores this parameter. |
| `angle` | Optional. References a `number` with `unit: "°"`. Clockwise from a horizontal boundary, with `0°` as the default when omitted. May be declared for band or linear and must be omitted when only radial is available; ignored for radial. |
| `inverted` | Optional. References a `boolean`, with `false` as the default when omitted. When on, the result is `1 - weight`. |

With two or more shapes, `shape` must have an unconditional `picker`. With only one shape, declare it as a single-option `choice` without a control. `inverted` may omit its control or expose an unconditional `toggle`. For fixed inversion the user cannot switch, declare `inverted` as a `boolean` defaulting to `true` without a control. Both are still passed to the program.

Angle is periodic: a band repeats every 180° and a linear gradient every 360°. When the `angle` parameter spans a full 360°, canvas rotation wraps around within the range. With a narrower range it stops at the ends. For continuous rotation of a band or a linear gradient, use `0…360` or `−180…180`.

Canvas handles edit the anchor, range, feather and angle as applicable. With a positive feather width, solid lines mark the zero-weight edge and dashed lines mark the full-weight edge.

Let the input be `W` × `H` with short edge `S = min(W, H)`. The normalized pixel center is `uv = ((x + 0.5) / W, (y + 0.5) / H)`, the anchor is `c`, the angle is `θ`, and `range` and `transition` become short-edge fractions `r` and `f` (percent × `0.01`):

- `p = (uv − c) · (W, H) / S` and normal `n = (−sin θ, cos θ)`, positive downwards at `0°` and leftwards at `90°`.
- Linear `d = p · n`. Band `d = |p · n| − r`. Radial `d = |p| − r`.
- Weight is `0` for `d ≤ 0`, `1` for `d ≥ f`, and `t²(3 − 2t)` with `t = d / f` in between. With `f = 0`, any `d > 0` gives `1`.
- With `inverted` on, output `1 − weight`.

Each node uses the weight to control its effect, for example by scaling the blur radius or exposure adjustment. Programs can include the [WGSL reference implementation](g4-gradient-mask.wgsl) directly and call `gradient_mask_weight` with the shape code, input size and parameter values. The host uses the layout declaration for editing and the program computes the effect.

#### Collage controls

Declare template, slots and execution parameters once in `definition.collage`. The first slot offset (`point`) may use `control.type: "collage"`. Optional `control.settings` is a nonempty array of distinct extra parameter IDs from the same node. Exclude parameters already bound by the collage. Template, framing and slot assignment work without controls.

| Field | Required | Description |
| --- | --- | --- |
| `template` | Yes | A `choice` parameter in the same node (shown as a centered template picker at the top of the collage editor sheet). |
| `templates` | Yes | Object whose keys match every option `value` of `template`. Each entry is `{"aspect":[w,h],"cells":[[x,y,w,h],…],"polygons"?:[[[x,y],…],…],"slant"?:...}` with positive integer aspect ratio components in 1–99 (omitted when the `aspect` field below is declared) and `1…slots.length` normalized cell rectangles inside `[0, 1]²` (`w, h > 0`, `x + w ≤ 1`, `y + h ≤ 1`). Optional `polygons` declares normalized convex polygons in screen coordinates (`y` down) with vertices in `[0, 1]²`, clockwise winding, positive area, and 3–8 vertices per cell, matching `cells.length`. Optional `slant` selects a parametric slanted layout (`"duo"` 2 cells, `"trio-v"` 3 cells, `"trio-strip"` 3 cells, `"quad-manga"` 4 cells, or `"quad-cross"` 4 cells; mutually exclusive with `polygons` and matching `cells.length`). |
| `photos` | Processing nodes | 1–8 distinct user photo parameter IDs (`kind: "image"`, default `"unselected"`, `runWhenUnselected: true`, and must omit `media`). Conversion nodes omit it; see [Conversion collage](#conversion-collage). |
| `slots` | Yes | 2–9 entries. Each `offset` references a `point` parameter (default in 0–1) and `zoom` a `number` parameter (`min >= 1`). Processing also requires `source` referencing an `integer` from −1 to `photos.length`. Use −1 for empty, 0 for the main image and 1…N to index `photos`. Conversion omits `source`. An optional collage control must be on the parameter referenced by `slots[0].offset`. |
| `aspect` | No | A `choice` parameter in the same node that selects the canvas aspect ratio separately from the template in the collage editor. |
| `aspects` | With `aspect` | Object whose keys match every option `value` of `aspect`. Each entry is `[w,h]` with two positive integers in 1–99. When declared, `templates` entries omit `aspect`. |
| `margin` | No | Optional `number` parameter (`unit: "%"`, `min >= 0`) for outer canvas margin; edited in the sheet's bottom settings panel and synced live with the preview (falls back to `gap` in preview when omitted). |
| `gap` | No | Optional `number` parameter (`unit: "%"`, `min >= 0`) for cell-to-cell spacing; edited in the sheet's bottom settings panel and synced live with the preview. |
| `cornerRadius` | No | Optional `number` parameter (`unit: "%"`, `min >= 0`) for cell corner radius; edited in the sheet's bottom settings panel and synced live with the preview. |
| `innerShadow` | No | Optional `number` parameter (`unit: "%"`, `min >= 0`) for recessed mat inner shadow strength; edited in the sheet's bottom settings panel and synced live with the preview. |
| `angle` | No | Optional `number` parameter (`unit: "°"`) for slant angle; edited in the sheet's bottom settings panel and synced live with `slant` templates (host previews clamp to `−60°…60°` and default to `30°` when `angle` is omitted; may use `visibleWhen` to show only for slanted templates). |
| `background` | No | Optional `color` parameter for canvas background; edited in the sheet's bottom settings panel and synced live with the preview. |

- All parameter IDs referenced in `photos` and `slots` are distinct and disjoint from `template`, `aspect`, `margin`, `gap`, `cornerRadius`, `innerShadow`, `angle`, `background`, and `control.settings`.
- When the collage row is visible, the node detail page shows one collage entry and the collage editor presents the linked parameters instead of listing them separately outside.
- In the collage editor sheet, the centered picker at the top switches templates; the canvas supports tapping an empty cell to add media, tapping a filled cell to replace/clear/reset it, single-finger pan, pinch zoom, and press-and-drag live cell swapping; the bottom settings panel adjusts margin, gap, corner radius, inner shadow, slant angle, backdrop texture, and color directly. Tapping Done commits parameter values and selected photos together, while Cancel or dismissing restores the state prior to opening.

- In G4 Level 2 the photo parameters may carry [motion clips](recipe-guide.en.md#node-instances). Photo use selects a still, Live Photo also accepts a live clip, and video accepts all three formats. Layout editing and the viewfinder use the first frame. During delivery the host binds the current frame to the same image texture. Only one time-changing collage is allowed per motion route. The main input and each active clip must occur once in visible cells.
- Parallel playback loops shorter clips to the longest duration and mutes the complete movie. Sequential playback follows cell order for the sum of the durations, holding the first frame before each clip and the last frame afterwards. Original sound is optional. Empty cells and stills take no time. Live Photo keeps its paired duration and scales sequential playback to fit. Map the [paired key time](#moving-results-and-duration) accordingly.

##### Conversion collage

A conversion node declares `definition.collage` once to fill cells from [sample slots](#sampling-and-delivery).

- An outlet declaring `samples` must set it to the number of `slots`. The host samples one frame per cell of the current template and binds a 1×1 transparent image to the remaining slots.
- Omit `photos`. Slots contain only `offset` and `zoom`. Sampling alone binds `input` then `conversion.1…N−1`. With accumulation keep the current frame in `input` and read `conversion.1…N` at finalization.
- `aspect` and `aspects` choose the canvas aspect ratio independently. Rectangle, polygon and slant templates fill the selected aspect ratio in normalized coordinates. The node computes `outputSize` from the aspect parameter in `prepare`.
- A workspace selection can replace each cell with a frame from [this conversion’s input](#sampling-and-delivery) or an external still. Swapping cells moves their images, offsets and zoom together. Switching templates preserves slot content.
- A conversion collage has no motion clips and no parallel or sequential playback.

#### Backdrop controls

`control.type: "backdrop"` requires G4 Level 2 and belongs on the `choice` parameter that selects the backdrop kind. That parameter MUST have `solid`, `pattern`, and `image` options and may also have `blur`. The control groups linked parameters in one editor. Programs receive them through the usual parameter and material bindings.

| `control.backdrop` field | Required | Referenced parameter |
| --- | --- | --- |
| `pattern` | Yes | `choice` with exactly the 16 pattern keys in [Capture backdrop](recipe-guide.en.md#capture-backdrop) |
| `color` | Yes | `color` used for solid fills, patterns, and transparent areas of an image |
| `image` | Yes | User photo material with `kind: "image"`, a control, default `"unselected"`, and `runWhenUnselected: true` |
| `colorMode` | No | `choice` with `fixed`, `adaptive-light`, and `adaptive-dark` |
| `blurMood` | Conditional | Required if the kind offers `blur` and omitted otherwise. A `choice` with `natural`, `spotlight`, and `airy` |

References MUST point to distinct other parameters on the same node. Backdrop controls MUST NOT share parameters they manage. When a collage includes a backdrop entry through `control.settings`, `definition.collage.background` may share the same `color` parameter as `control.backdrop.color`.

#### LUT encoding declaration

A `lut3d` material can reference the encoding parameters directly.

```json
{"id": "lookup_table", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
 "default": "materials/neutral.cube",
 "encodings": {"input": "input_encoding", "output": "output_encoding"},
 "control": {"type": "file", "title": "lookup_table.title"}}
```

- Require both `encodings.input` and `encodings.output`, referencing distinct `choice` parameters in this node.
- Both choice lists MUST use values from the table below. Each may offer a subset. The node chooses codes and labels. The host uses option `value` for encoding.
- When the user imports a new file for this material, the host may detect both encodings using a method it chooses. Apply the option when detected and offered. Leave the other side unchanged when unknown or unavailable. Reselecting a bundled or existing recipe material does not trigger detection. Retain the parameter values without persisting a separate detection record. A host without detection retains the values and must still validate the decodable range and determine the [color reference domain](#color-reference-domain) using the selected encodings.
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

The recipe orders nodes. The following fields describe a node's programs, plans, and bindings. Conversion nodes reference their plans through [`definition.inputs`](#conversion-inputs-and-outlets).

| Field | Purpose |
| --- | --- |
| `programs` | Programs keyed by name |
| `execution` | One or more plans keyed by name |
| `definition.variants` | Each processing use selects a plan and its runtime input aliases. |
| `runtimeInputs` | Declare inputs by alias, semantic and missing-data policy. A processing variant uses `runtimeInputs` to list its active aliases. |

#### Source highlight declaration

Optional `definition.variants.photo.hdr` describes how the photo plan treats source luminance above SDR reference white (linear luminance 1), and whether it produces HDR highlights above that white using [`image.headroom`](node-interface.en.md#output-headroom).

| Value | Meaning |
| --- | --- |
| `preserve` | Supports HDR by retaining source highlights or mapping them using `image.headroom`. Preserve the SDR render when headroom is 1 and avoid false highlights or structural drift between the two passes. |
| `discard` | Treats all source highlights as SDR or redraws/replaces the image. The SDR image can retain highlight detail. Bright areas created by redrawing do not count as source highlights. |

An omitted `hdr` on a photo plan means `discard`. Nodes without an image plan do not enter this decision and preserve upstream HDR capability and color reference domain. When present, `hdr` MUST be one of the strings in the table. For each delivery path, the app evaluates the plans and effective parameters actually used, skipping disabled or confirmed pass-through nodes. Conversion nodes are evaluated per outlet: a same-type `from: "input"` pass-through outlet inherits upstream HDR capability and color reference domain, while in G4 Level 2 a planned conversion outlet counts as `discard` (SDR) without stripping HDR from a parallel pass-through photo outlet; downstream `after` processing continues along each path independently. Color reference domain and HDR delivery are evaluated independently (for example, long exposure may accumulate in linear `scene` domain before final mapping to SDR). A stateful photo plan or one containing `advance` counts as `discard` even if it declares `preserve`. If any executed node or planned outlet on the path counts as `discard`, that path is delivered as SDR, even if a later node reads `recipe.input`. When every step on the path qualifies as `preserve`, whether HDR is actually delivered also depends on whether the original has usable source highlights; the app decides.

#### Color reference domain

`colorDomain` declares the color reference domain of an image processing node's or a planned conversion outlet's input and output. The host uses it to insert the [standard reference-domain bridge](node-interface.en.md#reference-domain-bridging) between nodes automatically. [Inputs and outputs](recipe-guide.en.md#inputs-and-outputs)

- Fixed form: `{"input": "scene" | "display" | "any", "output": "scene" | "display" | "preserve"}`.
- Dispatch on a choice: `{"byParameter": "<parameter-id>", "cases": {"<option-value>": {"input": …, "output": …}}}`. `byParameter` must name a `choice` parameter in this node. `cases` must cover its option values exactly. Dispatch on the actual value. An absent or hidden control affects neither validation nor dispatch.
- Algorithms calibrated to display-referred [0, 1] should declare `{"input": "display", "output": "display"}`. A custom display transform declares `{"input": "scene", "output": "display"}` and thereby takes the place of the host's forward bridge.
- An explicit `colorDomain` determines the node's overall input and output domains (applying uniformly to all planned outlets of a conversion node). When omitted, a node without `encodings` defaults to `{"input": "any", "output": "preserve"}`. For each `encodings` declaration infer each end from its selected encoding. `srgb`, `display-p3` and the three `bt709-*` values map to `display`. `linear-rec2020` maps to `any` for input and `preserve` for output. All other encodings in the table map to `scene`.
- In a conversion node, a `from: "input"` pass-through outlet bypasses `colorDomain` and preserves the upstream reference domain. For a planned outlet with `secondary: "reference"`, if the segment input's domain differs from the conversion node's input domain, the host bridges `conversion.1` with the same standard bridge before binding.
- With multiple `encodings` declarations, omit `colorDomain` only if every legal parameter combination gives all materials the same input domain and the same output domain. Otherwise reject at packaging and import for missing `colorDomain` and identify the conflicting materials. References to the same parameter share a value. Never choose a domain by material order.
- A node bypassed through `bypassWhen` takes no part in the derivation; the domain stays unchanged.

Program fields:

| Field | Applies to | Required | Meaning |
| --- | --- | --- | --- |
| `type` | All | Yes | `wgsl` for GPU or `wasm` for CPU |
| `parameters` | All | Yes | Read order for values. Use an empty array when there are none. |
| `entry` | WGSL | Yes | Compute entry function, with the same name in platform builds |
| `source` | WGSL | Yes | `bytes` and `sha256` of source after inserting shared modules and before inserting the frame layout. [GPU programs](node-interface.en.md#gpu-programs) |
| `file` | WASM | Yes | Package path to the `.wasm`, generally in `programs/` |
| `outputs` | Non-timeline WASM | No | Ordered names of numeric outputs. Omit when none. Prohibited on timeline programs. |
| `buffers` | WASM for advance or a photo step | No | Buffer outputs listed below. Prohibited on timeline programs. |

A program may read author parameter IDs and outputs from earlier phases. No program may list `text` or `kind: "audio"` parameters in `parameters`, and WASM programs also cannot list `material` parameters without `runWhenUnselected: true`. Those names remain unique. An output reference must be available before every step that uses the program. A [timeline program](node-interface.en.md#timeline-program) referenced by an outlet's `timeline` must be a dedicated `wasm` program: it cannot also serve as a plan's `prepare`, `advance`, or photo WASM step, must not declare `outputs` or `buffers`, and its `parameters` may list only numerically encoded author parameters of the node (excluding earlier phase outputs, `text`, `audio`, and materials without `runWhenUnselected`).

`buffers` is an ordered array of `{"id":"<name>","maximumBytes":<number>}`. Follow node naming and uniqueness rules. At most six per program. Each capacity is an integer multiple of 16 and at least 16 bytes. Total capacity per program is at most 16 MiB, counting payload only. GPU steps read `advance.<id>` from the plan's advance buffers. A stateful photo uses the inherited checkpoint or the first advance if genuinely none exists. Other uses read the current source frame's advance buffers. GPU steps following a photo analysis step read `analyze.<id>`. [Advance buffers](node-interface.en.md#advance-buffers)

Plan fields:

| Field | Required | Meaning |
| --- | --- | --- |
| `geometry` | No | `preserve` (default), `affine`, or `warp`. [Geometry](#geometry) |
| `outputSize` | For `affine` | Output `[width, height]`. Other geometries omit it and use the input size. |
| `content` | For `affine` | Input rectangle on the output canvas `[x, y, width, height]` with finite `x`, `y` and finite positive `width`, `height` |
| `rotation`, `mirror` | No | Only for `affine`. Rotate clockwise in degrees around the content center (default 0), and optionally mirror horizontally first (0 or 1, default 0). [Integer conversion](node-interface.en.md#integer-conversion) |
| `tileable` | No | Boolean opt-in for photo tiling. Defaults to false. [Tiling](#tiling) |
| `prepare` | No | `{"program":"<WASM program>"}` |
| `advance` | No | `{"program":"<WASM program>","stateBytes":<size>,"inputs":["data.<alias>",…]}`. `program` is required. `stateBytes` is an integer in 0–16,777,216 and defaults to zero. `inputs` defaults to an empty array, must contain distinct names, and may include nontexture data and history declared in the plan, at most 131,072 pixels in total. History is the prior committed result. [Reading history from advance](node-interface.en.md#reading-history-from-advance). Events arrive through `events_ptr` and must not appear in `inputs`; a plan without `advance` must not enable events for its use. |
| `temp` | No | Map from names to intermediate declarations with optional `size` or `downscale` and optional `format` |
| `history` | No | Map from names to up to eight persistent images with optional `format`. Use fixed integer dimensions. GPU history in a streaming conversion may omit `size` to follow the output extent. CPU-readable history requires fixed dimensions. |
| `steps` | Yes | 1–64 ordered steps, with the last writing `output`. Reject `steps: []`. Omit the entire plan when no image plan is required under the [manifest](#manifestjson) rules. |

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
- All uses of a stateful processing node share the same `advance` program, `stateBytes`, ordered `advance.inputs`, and `history` declarations, compared with their defined defaults. Conversion outlets use their own plans. The meaning, layout, and units of state, history, and inheritable advance outputs are independent of use and delivery size. Each use computes its size-dependent values in `prepare`.
- A still reads the shutter checkpoint without rerunning its stateful advance or writing history. Begin from zero only when no state actually exists, including on a genuinely new stream. A different output size does not require zeroing. A required checkpoint that is missing, damaged, or incompatible is an error. Check normalized geometry in the declared input plane and split incompatible cases into distinct instances. Document which uses need separate instances in the instructions for the node. [Context and inheritance](node-interface.en.md#execution-context-and-inheritance)
- `repeat` is a numeric or `advance` output for per-frame repetitions. Read the substep in `G4Frame.substep`. Zero skips the step. If a later executing step would read a `temp` not yet written this frame, the host must report the step and `temp` name before reading it and fail the frame without committing. The step writing `output` must omit `repeat`.
- A Photo plan may call a WASM program that exports `analyze` on `temp` with numeric `size` and at most 1,048,576 total pixels. Its `outputs` and `buffers` are available to later steps. Examples include metering, contour tracking, and path planning. Viewfinder, video, and conversion plans cannot use WASM analysis steps (which would wait for same-frame GPU readback). Use `advance` on small `history` from the previous frame for viewfinder and video.
- Use the same WASM program in at most one phase or step within a plan to avoid duplicate outputs.

#### Resource names

| Name | Meaning |
| --- | --- |
| `input` | The node's input image |
| `output` | The node's output, written by the last step |
| `temp.<name>` | Intermediate image discarded after this execution |
| `history.<name>` | Image retained across frames for this context and node instance. [State rules](node-interface.en.md#state-and-capture) |
| `data.<alias>` | Runtime data declared in `runtimeInputs` |
| `advance.<id>` | Buffer output of the plan's advance, read-only for the GPU |
| `analyze.<id>` | Buffer output of a photo WASM step, read-only for later GPU steps |

A temporary image has `size: [width, height]` or integer `downscale` from 1 to 64. If neither is present, use the node output size. GPU history in a streaming conversion may follow the output extent. Other history slots require a fixed `size`. Numeric sizes have integer dimensions from 1 to 16,384. `format` is `rgba16float` (default), `rgba32float`, or `r32float` for temporary and history images; declare `rgba32float` or `r32float` explicitly for slots that require full precision or store non-color data such as accumulation buffers, physics/particle state, coordinates, sort keys, statistics, or lookup tables. Exchanged `input` and `output` are always `rgba16float`. [Integer conversion](node-interface.en.md#integer-conversion)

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

GUGU on iOS defaults to 12 MP for single shots. Users can select 48 MP in supported recipes. Automatic source selection checks enabled photo sources in priority order and stops at the first system photo source. RAW branches listed after that source do not affect whether the 48 MP option appears. The photo route selected for the shot, the device, and available memory determine capture and processing sizes. These capture limits do not apply to workspace exports of existing photos.

Both built-in and external processing nodes can qualify for high-resolution single shots with system processing or RAW capture by opting into photo tiling or using a single per-pixel color step. A single-step color plan preserves the canvas and runs one GPU step without repetition. It reads the current pixel from `input`, writes to `output`, and declares `reads: "pixel"`. The plan may use parameters, `prepare`, `lut3d`, and `image.headroom`. It uses no other runtime inputs or materials, temporary images, `advance`, or `history`. The app also supports some built-in nodes that use other plans.

In G4 Level 2, a processing node may set `"tileable": true` on the plan referenced by `definition.variants.photo.plan`. It promises that tiled and whole-image execution produce identical pixel values. The field may be declared only on a `preserve` photo plan with no `advance` or `history` and a nonempty array of GPU-only `steps`; reject the field, whether `true` or `false`, on any other plan. A `prepare` program may compute sizes and radii. Omit the field or set it to `false` for whole-image execution. Viewfinder and video always run the whole image, even if they share that plan.

The app may run the whole image or tile consecutive pixel-dispatch steps on the same canvas without `repeat`, depending on the memory budget. Tiling keeps the full input and final output while reducing intermediate texture sizes. Steps that use `reads: "whole"`, row dispatch, repetition, an explicit output `size`, or `downscale > 1` run on the whole image. Plans can mix both modes. The host assembles full images for results needed by later groups.

`reads` specifies the footprint on pixel-aligned inputs. Explicitly sized grids and whole-image statistics remain fully bound.

- `"pixel"` reads only the current position.
- `{"radius": R}` or `{"radius": [RX, RY]}` declares the maximum footprint in output pixels of this step, including interpolation taps. Each radius is an integer in 0…1024 or a `prepare` output name. The host computes write regions backward, adding radii along chains and taking the union across branches. For a vertical pass that reads 12 pixels above and below from a horizontal intermediate, declare `{"radius":[0,12]}` on the vertical pass. The host computes extra rows in the horizontal pass.
- `"whole"` MUST be used for row dispatch (`dispatch: "row"`), steps writing `history.*`, steps reading `conversion.*` (sample slots or `secondary: "reference"`), steps writing an explicitly sized `temp` while reading `input` or a `temp` without explicit `size`, as well as whole-image statistics, arbitrary lookups, or any step without a guaranteed local footprint. Reading beyond the declared footprint produces unspecified results.

Base positions and random values on the full-image pixel `vec2<u32>(frame.outputOrigin) + id.xy` and the shared logical frame seed. Use `seed` for noise that changes every frame. Use `capture.random` for outcomes that differ between captures but stay fixed within one, such as light-leak placement or pattern layout; the editor offers a reroll for it. Check `frame.outputExtent` and write to the local texel `id.xy`. Use full-image coordinates with `g4_load` and `g4_bilinear`. For direct `textureLoad`, subtract `regions[i].origin` first. Clamp or exclude reads at image boundaries. Tile edges are internal to the image. Pixel centers are `(x + 0.5, y + 0.5)`. Divide by the full dimensions for normalized coordinates with a top-left origin. See [dispatch and bindings](node-interface.en.md#dispatch).

#### Geometry

| `geometry` | Meaning | Requirements |
| --- | --- | --- |
| `preserve` | Pixel-aligned input and output | Output size equals input size. |
| `affine` | Scale and translate the input into an output canvas, optionally rotating and mirroring, such as a crop, border, or collage | Declare `outputSize`, `content`, and any `rotation` and `mirror`. [Affine mapping](node-interface.en.md#affine-mapping) |
| `warp` | Local distortion, such as portrait reshaping or makeup | Output size equals input size. |

- The app maps face, mask, and touch data into each node's input coordinates. Reanalyze faces and masks on a warped output for downstream nodes that need them. Map touch through only the affine components.
- All use plans for a processing node declare the same geometry. For the same `affine` instance, parameters and input aspect ratio, independently compare output aspect ratio, mapped corners, `rotation` and `mirror` across uses. [Framing tolerance](node-interface.en.md#consistent-framing-across-uses)
- Geometry also constrains missing-input behavior. [Unavailable inputs](node-interface.en.md#handling-unavailable-inputs)
- **G4 Level 2 aspect ratio rule.** A border node can use an ordinary `choice` to follow its input or set a fixed 4:5 canvas. The recipe instance stores the selection. Recipe previews, the viewfinder, capture, and the workspace use the current value whenever they run that instance. Hosts must never reset the value based on node identity, parameter name, or control visibility. Subsequent nodes receive the [actual output canvas](node-interface.en.md#output-canvas).

### Capture assistance

In the camera, capture assistance applies only to the viewfinder route. Overlays appear only in the viewfinder. Event audio plays locally. Neither is included in the delivered media. A recipe uses the viewfinder route’s [`assist`](recipe-guide.en.md#routes), at most one per viewfinder route, outside the node sequence.

A static viewfinder overlay uses `kind: "assist"` in G4 Level 2. Declare 1–64 items in display order in `definition.overlay.items`. Each item references a distinct transparent PNG in the package and a localized title. The host fits the current overlay to the viewfinder and provides selection and opacity controls. The package stores opacity, which defaults to 65. A transparency control displays `100 − opacity`, or 35% by default. Orientation and mirroring follow the viewfinder. Capture and export use the underlying media.

```json
{
  "kind": "assist",
  "parameters": [],
  "definition": {
    "overlay": {
      "opacity": 65,
      "items": [
        {"title": "guide.side", "image": "materials/side.png"},
        {"title": "guide.front", "image": "materials/front.png"}
      ]
    }
  }
}
```

List 1–64 items in display order. The first is initially selected. Each `title` is a default-language localization key. Each distinct `image` must be a single-frame 8-bit RGBA PNG under `materials/` with a lowercase `.png` suffix. Use a transparent background. Limit each side to 2048 pixels and each file to 4 MiB, with 16 MiB total. Optional `opacity` is an integer from 0 (transparent) to 100, default 65.

A static overlay omits `programs`, `execution`, and `runtimeInputs`. Its content can be a composition guide, a pose, or an alignment reference. For legibility across bright and dark scenes, draw crisp white or light-colored anti-aliased strokes on a transparent background (the host applies a subtle drop shadow automatically). For portrait silhouettes, a 3:4 vertical canvas (such as 900×1200) works well; let half-body or close-up strokes extend cleanly to the bottom edge so they do not float abruptly above the frame border.

### Conversion nodes

A conversion node accepts one media input and produces one or more named results according to the [recipe bindings](recipe-guide.en.md#conversion-node-bindings). The first conversion receives the result of the main route. Each subsequent conversion receives the preceding outlet’s result after any `after` processing. Select outlets according to the actual input media type at each stage.

Input → main route → conversion → optional `after` for each selected outlet → optional `next` → deliver each final result.

The host handles encoding, Live Photo pairing, watermarking and library delivery according to each result’s media type. The viewfinder never runs conversions.

#### Conversion inputs and outlets

Use `kind: "conversion"` and `definition.inputs`. Each declared input media type requires a nonempty `outputs` object. The allowed types are `photo`, `motionPhoto` and `video`. An outlet ID is unique within an input type. It is a stable author-defined key matching `[a-z][a-zA-Z0-9_]{0,63}`. Multiple outlets may produce the same media type. The editor displays the localized `title` from the node package and connects downstream nodes according to `media`.

Each outlet requires `title`, `media` and exactly one of the following.

- `from: "input"` passes through the same media type. The only permitted keys are `title`, `media` and `from`.
- `plan` references a plan in `execution`. When a plan serves multiple inputs or outlets, each reference must satisfy all bindings of the plan. Resolve images, audio tracks and timing along the actual path.

A plan outlet may declare the following inputs.

- `secondary: "reference"` binds the reference image from the segment input to `conversion.1`. Active processing nodes upstream in this segment must keep `preserve` geometry (excluding `affine` and `warp`) so reference and main images stay geometrically aligned. With `timeline`, bind `conversion.1` for each output frame from the segment input frame at the same `sourceIndex`. If the reference domain differs from the conversion node's input domain, bridge it with the [standard bridge](node-interface.en.md#reference-domain-bridging) before binding. This field and `samples` are mutually exclusive.
- `runtimeInputs` lists the top-level aliases enabled for the plan. Only `capture.datetime` is allowed. The only valid `missing` value is `omit`, also the default. Do not declare `omitWhen`.

Live Photo and video share the four-cell plan below.

```json
{
  "kind": "conversion",
  "definition": {
    "inputs": {
      "photo": {
        "outputs": {
          "clip": {
            "title": "out.clip",
            "media": "video",
            "plan": "animate",
            "durationSeconds": 3,
            "fps": 30
          },
          "original": {
            "title": "out.original",
            "media": "photo",
            "from": "input"
          }
        }
      },
      "motionPhoto": {
        "outputs": {
          "grid": {
            "title": "out.grid",
            "media": "photo",
            "plan": "compose",
            "samples": 4
          }
        }
      },
      "video": {
        "outputs": {
          "grid": {
            "title": "out.grid",
            "media": "photo",
            "plan": "compose",
            "samples": 4
          }
        }
      }
    }
  }
}
```

An outlet with `from: "input"` retains the input media type and timeline at this stage. A paired Live Photo inherits the key time already mapped to this stage, then follows the selected downstream path. Each outlet has its own ID even when two outputs have the same media type.

Use container presentation time after track edits and offsets for the source key moment of a genuine pair. Choose the covering frame using start-inclusive, end-exclusive intervals. A sequential collage preserves the source key image. Its output time is `(start of the main cell in the sequence + source key time) × paired duration / total sequential duration`. For two 2-second clips with the main cell second, a source key time of 1 second maps to 1.5 seconds in a 2-second output. Round to the nearest output tick without crossing the corresponding frame boundary. Stop delivery of that pair if its marker is missing, inconsistent, out of range or cannot be mapped reliably.

#### Photo input

A plan used for photo input must omit `advance` and `history`. Evaluate still output at `stillSeconds` (0–60 seconds, default 0). For moving output require `durationSeconds` (0.5–60 seconds) and allow integer `fps` from 1 to 60, default 30. Start frames at `i / fps` below the duration and end the last at that duration.

Stills generated from a photo use the floating-point image and processing resolution of the photo input at this stage. The main image and reference skip intermediate JPEG encoding. Downstream effects run before final watermarking and encoding. In the current GUGU iOS host, synthesized stills are delivered as SDR JPEGs with a long edge up to 8192 pixels (subject to source dimensions, canvas and memory budget) and videos or Live Photos generated from a photo keep a 1600-pixel long-edge limit; other hosts follow their own device budgets and user delivery settings.

#### Moving input to photo

Run the selected outlets on the frozen timeline. For camera capture, the host samples frames for template cells automatically. A valid one-frame video can fill every active cell with that frame. Accumulation advances once and delivers one photo. Empty or damaged clips and invalid pairs cannot be delivered as valid short clips. For interrupted recordings, follow the [sealing and verification rules](recipe-guide.en.md#rendering-and-delivery).

Frame accumulation from a moving input to a photo (without `samples`, or combining `samples` with `advance` or nonempty `history` in a continuous stream) may specify `alignment: {"reference":"first"}`; pure sampling-only plans cannot declare it. Align the main input to the first presented frame, with transparent uncovered pixels; active processing nodes upstream in this segment must keep `preserve` geometry (excluding `affine` and `warp`). Optional `alignment.sparseRecoveryWhen` has `parameter` and `values` referencing a local `choice` parameter and a nonempty list of distinct valid option values. On a match, it hints that the host should enable sparse-feature alignment recovery for low-texture or sparse-highlight scenes (such as night light trails); otherwise, or when omitted, use ordinary alignment. The alignment algorithm itself is host-defined. History without a `size` uses output dimensions. CPU history reads still require explicit bounded dimensions.

#### Sampling and accumulation

For video or Live Photo input, a photo outlet may use `samples` to select 2–9 frames. When the node declares a [collage definition](#conversion-collage), the host samples one frame per cell of the current template. For sampling alone, omit `advance` and omit `history` or leave it empty. The first slot is `input` and subsequent slots bind to `conversion.1` through `conversion.(samples - 1)`. Extra images require whole-image reads.

A moving input retains its actual presentation times. A photo outlet without `samples` processes the entire input and uses the last evaluated image.

For a moving input and photo outlet, `samples: N` can be combined with `advance` or nonempty `history` in the same plan. Here `input` is the current input frame at this stage, and all N selections bind in order to `conversion.1` through `conversion.N`. Advance once per presented frame and run the steps needed to write history. A history write cannot depend on a selected sample, even through a temporary image. On the final frame, advance and write history once and evaluate the output with all slots available. For example, a four-frame composite can read both a background accumulated across the stream and four selected poses.

Replacing or repeating a slot changes only its selected image. The plan may use `alignment`. Sample slots retain their input images before alignment at this stage. Slots use the main frame’s aspect ratio and can have a different resolution. Map normalized output coordinates using each texture’s actual dimensions. In the current GUGU iOS host’s workspace, continuous input is limited to a 2560-pixel long edge and each sample slot to 1600 pixels. The device memory budget and the textures required by the plan can further limit the render size. Export fails explicitly if allocations exceed the budget. An outlet cannot combine `samples` with `secondary`.

#### Moving results and duration

Moving inputs preserve duration and intervals for video by default and cannot declare `durationSeconds` or `fps`. For video or Live Photo input converted to Live Photo, optional static `durationSeconds` (0.5–60 seconds) trims from the start of the segment; omission uses the full segment. At runtime, the actual result duration is the minimum of the declared duration and the available segment duration—never use the 0.5-second declaration minimum to reject a shorter valid recording or original. For every generated pair, `keyFrameSeconds` must be a finite number in `0…60` seconds (and at most `durationSeconds` when declared statically on the same outlet); omission uses the midpoint of the actual result duration. If `keyFrameSeconds` exceeds the actual result duration at runtime, use the last frame; otherwise use the frame covering that time (or the last frame at the end). Pass-through preserves the paired key time. Only photo-to-video or photo-to-Live Photo plans may set the frame rate.

#### Video time mapping

Moving input to video permits `timeline` referencing a dedicated WASM [timeline program](node-interface.en.md#timeline-program) (see [programs and execution steps](#programs-and-execution-steps) for declaration rules). Exclude `from`, `samples`, `fps` and `durationSeconds`. `timeline` may be combined with `secondary: "reference"`, taking the reference image from the segment input frame at the same `sourceIndex`. The image plan has no `advance` or nonempty `history`. Programmed mapping discards the primary and all auxiliary source tracks and source timed metadata. Without `timeline`, retain original audio still available in this segment. Mix node tracks separately on the [final timeline](node-interface.en.md#track-runtime-rules). Derive one table per frozen input, selection and parameters for preview, seek, export and recovery. Follow [segment clocks](node-interface.en.md#segment-clocks) for upstream dependencies.

For example, source frames 0, 1 and 2 each carry one event. Reference `0, 2, 2, 1` with cumulative ends `60000, 120000, 180000, 240000`. Advance upstream once each for 0, 1, 2. Reuse results for the second 2 and the return to 1. Advance downstream four times, for a total duration of 0.4 seconds.

#### Outlet audio

Only plan outlets generating video or Live Photo may list distinct `track` IDs from this node in `audioTracks`. Omission or an empty array selects no local track. A `media: "motionPhoto"` outlet must not reference an [audio timeline](#audio-timeline) track (`list.mode: "timeline"` applies only to final video). The union must cover every track declared by the node. [Mix once](node-interface.en.md#track-runtime-rules) on the final timeline.

#### Sampling and delivery

**Sampling range.** Both default sampling and manual workspace selection use the images and presentation timeline of [the input to this conversion](#conversion-nodes). The first conversion receives the main route’s result. Each subsequent conversion receives the preceding outlet’s result after its `after` sequence. Distinguish frames by presentation order at this stage. Two output frames referring to the same source frame retain their respective upstream effects. Sample a video generated from a photo on its generated timeline.

**Default times.** For one cell use only the first frame. For two or more cells use the first and last presented frames for the first and last slots. Space intermediate targets evenly in presentation time and choose the nearest displayed frame, preferring the earlier frame on a tie. Three slots use the start, middle and end. A four-frame grid uses the start, one third, two thirds and the end. Use presentation time even for variable frame rates. A short source may reuse a frame.

**Manual workspace selection.** For a selected photo outlet with `samples`, the host may select a presented frame from this conversion’s input for each slot. Slots may repeat a frame or use frames in any order. When selecting by time, use the frame whose presentation start is nearest, preferring the earlier frame on a tie. When locating an instant in the original of a main-route motion collage, map it using the main cell’s start and playback rate and take the nearest presented frame within that cell. Parallel playback uses the first cycle. Apply this mapping only at the first conversion. Later conversions use their own input timelines.

An external still from the photo library or a frame from another video or Live Photo replaces only the target slot, bypassing all preceding processing and conversions. When `definition.collage` is declared, fit it to the target cell under the slot-size rules below; otherwise fit it to the first slot’s dimensions for sampling alone or to the sample-slot canvas for accumulation. Other slots retain their selections or default times. Number slots in binding order. Keep the declared slots and sample as many frames as the current template has cells for a collage. The work item retains the selected frame of this conversion’s input or the external still by [full outlet path](recipe-guide.en.md#conversion-node-bindings) and slot number. Shared recipes omit work-item timestamps, photo library identifiers and media referenced only by manual selections.

**Slot sizes.** A sampling-only plan receives each slot, including `input`, at the size the result needs. With a collage definition, size each slot to its cell’s pixel size in the result times the cell zoom, filled at the slot’s aspect ratio (in the current GUGU iOS host, each slot long edge is capped at 1600 pixels). Process just the selected frames when evaluation is independent. With history, events, audio analysis, tracking or motion vectors, advance in source order and reuse the corresponding results for repeated or backward references.

The workspace renders checked preview resources. Saving an unchanged preview uses the same resources for the photo library save request. Sampled and moving-to-photo outlets deliver SDR stills, and a moving-to-video outlet without `timeline` retains the segment video timeline and still-deliverable audio (including any main-route mix). In the current GUGU iOS host, sampled and moving-to-photo outlets deliver an SDR JPEG whose short edge is capped at 1080 pixels (scaled down proportionally when larger) and moving-to-video outlets without `timeline` deliver H.264; other hosts follow their device budgets and user delivery settings. The host handles the source identity, time and frame index, encoders, watermark, photo library transaction and receipt.

### Audio

A node may declare a `definition.audio` array (requires G4 Level 2) to bind bundled or user-selected `kind: "audio"` materials to host device playback or delivered media audio tracks. Audio declarations are fully host-managed and keep the GPU/WASM binary layout unchanged.

- `audio` is a nonempty array of 1–4 objects. Each object has an `id` following node naming and uniqueness rules, a discriminator `kind` (`"event"` or `"track"`), and `material` naming a `kind: "audio"` parameter in the same node.
- Optional `gain` (default `1.0`) is either a finite number in `0…1` or `{"parameter": "<parameter-id>", "scale": <optional finite number in 0…1, default 1.0>}` (with `parameter` required in object form). The referenced parameter must be a `number` parameter in the same node that either omits `unit` (with `0 ≤ min ≤ max ≤ 1`) or uses `unit: "%"` (with `0 ≤ min ≤ max ≤ 100`, normalized by dividing by 100). Effective gain is the normalized value multiplied by `scale`, clamped to `0…1`. Zero gain skips playback and mixing.
- Optional `when` names a `choice` in `parameter` and a nonempty array of distinct valid option values in `values`. The entry is inactive when the selection is outside that set.
- Optional `pick` (default `"selected"`): when the referenced parameter is a [material list](#material-lists), chooses which entry plays for event playback triggered by `capture`, `recordStop`, or the quick-bar play button.
  - `"selected"`: play the selected entry.
  - `"cycle"`: play the selected entry first, then the next entry on each trigger, wrapping from the last entry to the first.
  - `"random"`: play a random entry each time; when the list has more than one entry, the same entry never plays twice in a row.

  `"cycle"` and `"random"` apply only to `event` entries referencing regular material lists. Each event entry keeps its own cycle position or last random result for this run only, outside the recipe. Tapping a list entry previews that entry directly without advancing cycle or random state.

  - A regular audio list is a pool if all references use `"cycle"` or `"random"`. Neither the panel nor the quick bar highlights a selected entry. Tapping an entry leaves selection unchanged. Mute is separate. Any selection enables playback. The panel explains the playback mode.
  - An `assist` node offers direct playback when every reference to a regular audio list is an event with `on: ["control"]` and an omitted or `"selected"` pick. Opening the list is silent. Tapping an entry plays that sound from the start, replacing any previous playback of the same event. The host uses the tapped entry for this trigger only and leaves the saved selection unchanged. During recording the list is read-only and playback remains available.
  - Other regular audio lists use single selection, including those referenced by a `"selected"` event or a `track`. Tapping an entry selects and previews it. Tapping the current selection only previews it. A regular `track` with no selection is inactive.
  - [Audio timelines](#audio-timeline) mix each entry individually. Omit `pick` and `selected`.

The two `kind` variants are mutually exclusive:

| `kind` | Meaning | Variant fields |
| --- | --- | --- |
| `event` | Discrete single-shot device playback; never loops and never mixes into delivered media | Required `on`: nonempty array of distinct event names from `"control"`, `"capture"`, `"recordStop"` |
| `track` | Timeline track mixed into the deliverable. A plain material starts at delivered media time `t = 0`; audio timeline entries start at their own positions | Optional boolean `loop` (default `true`; omit when referencing an audio timeline), and optional `original` |

Set `loop: false` to play once from the beginning of the deliverable.

`original` sets the gain of the original audio across the whole deliverable for each `track`, using the same syntax as `gain`. The value `0` removes original audio. Only active tracks contribute to the minimum. A track referencing a timeline requires at least one entry in the actual mix. See [track runtime rules](node-interface.en.md#track-runtime-rules) and [conversion node audio](#outlet-audio).

An audio-only node omits image variants, programs and execution plans. Use `assist` for event playback or `processing` for timeline tracks. A disabled instance silences its audio.

For event triggers, system shutter-sound suppression, decoding and duration limits, and mixing behavior, see [Audio output](node-interface.en.md#audio-output). For route audio limits and viewfinder shortcut replay, see [Recipe routes](recipe-guide.en.md#routes).

```json
{
  "kind": "assist",
  "definition": {
    "audio": [
      {
        "id": "attention_sound",
        "kind": "event",
        "material": "sound_clip",
        "on": [
          "control"
        ]
      }
    ]
  }
}
```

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
materials/                   images, LUTs, numeric data such as weights, fonts, audio
localizations/               localized strings
media/cover.jpg               required cover
licenses/                    licenses and credits
```

- At minimum, `localizations/` and `licenses/` contain the referenced files. Include `programs/` and `materials/` as needed.
- Provide one complete WGSL file in `shaders/` per GPU program after inserting shared modules. Bytes and SHA-256 match program `source`, appear in `files`, and count toward package identity. Keep WASM C or Rust source, build scripts, and other project files out of the package.
- Omit `shaders/` and `builds/` when no GPU program is declared. Empty directories and placeholder files are prohibited. Only bundled [official nodes](g4.en.md#built-in-nodes) may omit source for a declared GPU program. When GPU programs are declared, platform builds are optional; the app validates [platform builds](#platform-builds) in external packages without loading their binaries. [GPU compilation](#gpu-compilation)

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
- Build identity is SHA-256 of the actual `build.json` bytes. The contents of `builds/<target>/` must match `build.json` itself and the files listed in its `programs` inventory exactly.
- **Validation.** The table lists the targets known at this level. For every known target, the checker and host validate the `build.json` structure, owning node identity, target and directory, program inventory, file sizes, and file digests. Verify the [layout digest](node-interface.en.md#platform-builds) in `toolchain.abi` against the node’s `g4Level`. This includes builds for other platforms and builds enclosed in recipes. Reject the whole package on any mismatch. Only [unknown targets](g4.en.md#versions-and-unknown-content) receive inventory checks alone. There is no separate version for `build.json`.
- **Loading.** Load only built-in official builds whose `target` matches the host platform and whose `requirements` are met. For imported nodes, compile each GPU program from `shaders/` even if a build is included.

### Obtaining a platform program

The host must obtain GPU programs locally and must not download them. Official nodes use builds bundled in the GUGU app. Other nodes compile the packaged WGSL. See [GPU compilation](#gpu-compilation) and [dependency resolution](recipe-guide.en.md#dependencies-and-upgrades).

A [task](recipe-guide.en.md#dependencies-and-upgrades) locks the build it actually executes. For an official GPU node, use the identity of its built-in build. For a third-party GPU node, identify the local build by the verified node, target, layout, compiler settings and compiled artifacts. Never use an unused attachment as its identity. A node without GPU programs requires no GPU build. Still verify the definition, programs and materials.

### Nodes in recipes

Reference official nodes by ID and version only. For other nodes, also record the package digest and include the node in the recipe. Include `shaders/` for GPU programs. [Recipe layout](recipe-guide.en.md#directory-layout)

## Authoring and acceptance requirements

### Four uses

Each image processing node MUST support all four uses.

| Use | Plan |
| --- | --- |
| Viewfinder | `definition.variants.preview` |
| Photo | `definition.variants.photo` |
| Live Photo key photo | Reuse the captured keyframe for new captures. Use the photo plan with key-time state for an imported high-resolution paired still. |
| Live Photo motion | `definition.variants.video` |
| Video rendering | `definition.variants.video` |

- Live and deferred rendering use the same video plan. See [delivery](recipe-guide.en.md#rendering-and-delivery).
- Implement each use in the node's own plan as a full effect, simplified effect, or pass-through. Document differences. Replacing, disabling, or bypassing the node in the recipe does not establish support.
- Verify the real still, clip, and paired Live Photo output. Share a plan when effects match. A size difference is not a reason to split a plan by itself.

### Cover

Supply `media/cover.jpg` using the [cover rules](g4.en.md#covers-and-samples). The cover must show at a glance what the node does. It may be the node's actual output or an illustration of the node's theme, such as a film roll or film strip for a film node. Exclude added titles and watermarks, and do not use third-party trademarks, packaging, or brand marks. When showing actual output, rendering with default parameters is enough, and a left-input, right-output comparison is recommended. The input may be a licensed photograph or a procedurally generated test chart such as a hue sweep, gray ramp, or color patches. Document a photograph's source, author, and license, and do not use private user photos. For a generated test chart or illustration, state how it was generated in `licenses/cover.txt`.

### Generative content

Base node effects on captured images. Do not use learned models to generate, fill, or replace content, including face swaps, background generation or replacement, inpainting, generative restyling, or super-resolution that invents detail.

- Procedural grain, halation, water, particles, borders, text, and deterministic adjustments such as LUTs and tone curves are permitted.
- Bundled trained weights may analyze an image or estimate values for classification, metering, or masks. Use the result to control deterministic processing in the node. Do not output the model's result directly as picture content.
- When a distinction is unclear, treat the operation as generative.

### Self-containment and versions

- Package all programs, author-supplied materials, and strings needed to run the effect. Do not depend on other nodes, paths on the creator's computer, or downloads. Obtain native GPU programs locally. Bind any user-selected conversion media locally under [Conversion node bindings](recipe-guide.en.md#conversion-node-bindings).
- Compile each platform build of one identity from the same source and verify each platform separately.
- Declare changes and test scope under [node versioning](g4.en.md#node-versions). [Platform build identity](#platform-builds) governs reissuing a build.

### Unused content

Packaging and import reject violations of these execution and presentation requirements.

- Each program must be referenced by a plan or by an outlet’s `timeline`. Include only referenced WASM files. Reject empty `programs`, `execution` or `steps`.
- Every image processing node plan is referenced by at least one `variants` entry. Every conversion node plan is referenced by at least one `definition.inputs.<media>.outputs` entry.
- In one plan, write each temporary before it is read and read each written temporary later. Only one step writes a given temporary. Iteration can use distinct temporary images or history with `repeat`. For processing nodes, each history image is written in at least one plan and read in at least one plan; for conversion nodes, each history image must be both written and read within its own plan.
- Every numeric output from `prepare`, `advance`, or a WASM step is used by a program parameter or a plan dimension, rectangle, radius, or repetition count. A material index can also use a `prepare` or `advance` output. Every buffer from `advance` or photo analysis is read by a step.
- Every parameter is used by program `parameters`, a material index, a text template, `font`, `fontSize`, `omitWhen`, `control.visibleWhen`, `definition.collage`, `encodings`, `alignment.sparseRecoveryWhen`, `colorDomain.byParameter`, `definition.audio[].material`, `definition.audio[].gain.parameter`, `definition.audio[].original.parameter`, or `definition.audio[].when.parameter`. Every `kind: "audio"` parameter must be referenced by at least one `definition.audio[]` entry.
- Every runtime input is enabled in at least one processing use or conversion plan outlet. Each enabled data item is read by its plan. That plan's advance receives events (`touch`, `device.shake`, and `audio.onset`). Shake and audio onset require a stateful viewfinder or video plan.
- Among the common files listed in `files` (excluding `localizations/` and platform `builds/`), no two files may have identical content.

Materials for recipe authors, such as alternate LUTs, may be supplied without a default reference. Additional attribution files may be included. Document their purpose in the description or license.

Creators also check requirements that static validation cannot establish.

- Match file format, size, and precision to the use. Store no extra resolution or precision. Compute data from parameters or programs where practical.
- Keep only the logic needed for the declared effect. Remove unused branches, duplicate implementations, debug paths, and obsolete compatibility code.

### GPU compilation

- Official nodes use the programs bundled with GUGU for the target platform.
- On import, compile all non-official GPU programs from `shaders/` using the app's compiler. Verify WGSL bytes and SHA-256 against `source`, and the entry name against `entry`. Check the shader’s `@workgroup_size` against each referencing step’s [`dispatch` rules](node-interface.en.md#gpu-programs) and interface limits. Verify binding groups and slots against the layout derived from the manifest and allow only features in the [WGSL baseline for the declared level](node-interface.en.md#gpu-programs). Reject import if verification, validation, or compilation fails and identify the program and reason. [Bindings](node-interface.en.md#bindings) · [Limits](node-interface.en.md#limits) · [Platform build rules](node-interface.en.md#platform-builds)
- Use results compiled from WGSL for imported nodes and do not load any supplied platform binary.
- Use compiled programs locally. Compilation MUST NOT modify the package or its identity. Reuse compiled programs when switching or running nodes.
- Report a load failure, without switching to degraded execution.
- iOS compiles complete packaged WGSL locally. For other platforms, check source compilation support in the target app.

### Color and precision

- Exchange images in extended linear Rec.2020/D65, premultiplied Float16 RGBA (`rgba16float`) storage, using Float32 (`f32`) arithmetic inside shaders. SDR reference white is 1.0. For HDR, 203 cd/m² maps to 1.0 and brighter values exceed 1. Ensure values written to `rgba16float` stay finite within the Float16 range (±65,504) so near-zero alpha unpremultiplication or extreme arithmetic does not overflow to infinity or NaN. Intermediate `temp` and `history` slots that require higher precision may explicitly declare `rgba32float` or `r32float`.
- The normal input uses the saved orientation and selfie mirroring. A node may opt into the [sensor plane](node-interface.en.md#input-planes).
- Meaning depends on source and development. `system` is display-referred with camera tone already applied. For an ordinary single HDR photo, the source gain map expands highlights above white. Log and neutral custom RAW can convey scene luminance. Use different routes where sources need different processing. [Inputs and outputs](recipe-guide.en.md#inputs-and-outputs)
- Authors of image processing nodes must document which regions retain or map highlights above SDR reference white using [`image.headroom`](node-interface.en.md#output-headroom) and which stay in SDR, such as borders, text and stamps. If present, `definition.variants.photo.hdr` must be `preserve` or `discard`. For omission, apply the [source highlight rules](#source-highlight-declaration).
- A photo plan declaring `preserve` may run several times for one capture: first with `image.headroom = 1` for the SDR base, then twice at the same target headroom, once with source highlights and once without. The local difference between those two runs becomes the delivered gain. All runs reuse the same analysis, masks, and the photo WASM analysis result from the `image.headroom = 1` pass. The control and SDR base use the same input with source highlights removed. Compare those two passes for headroom drift, and the two passes at equal target headroom for delivered gain. Genuine display-referred highlights can extend a print result below 0.80. See [output headroom](node-interface.en.md#output-headroom).
- A node that spreads light into its neighborhood, such as halation, soft glow, or starburst, leaves the two runs' difference around highlights, creating false highlights, if it spreads super-white input directly. The two runs differ only in non-transparent pixels whose unpremultiplied peak exceeds 0.8 (`A > 0` and `max(R, G, B) > 0.8 * A`), and those pixels may differ in both brightness and chromaticity. To declare `preserve`, such a node MAY, when `image.headroom > 1`, replace every spread-source pixel satisfying `A > 0 && max(R, G, B) > 0.8 * A` with neutral 0.8 (premultiplied `(0.8A, 0.8A, 0.8A, A)`), and leave pixels unchanged at headroom 1. Both runs then spread bit-identical input, the delivered spread light (including its color) comes from the SDR pass, and super-white highlights still pass through from the original image. Scaling brightness down while keeping chromaticity still leaves the spread light differing with highlight chromaticity.
- In SDR delivery, composite alpha over black and handle out-of-range values in the delivery color space. Keep in-gamut colors. For out-of-gamut chroma, preserve luminance and hue and lower saturation. Nonpositive luminance becomes black and luminance of 1 or above becomes white. The app adds no highlight shoulder. Any desired roll-off or gamut compression belongs in the recipe. Nodes cannot depend on a delivery encoding.
- Nodes may convert internally and must convert back correctly. Treat masks, statistics, and exposure or density as quantities with their own semantics.
- Declare and separately validate reductions in precision, dimensions, or sampling density. Keep these independent of automatic load-based changes.

### Spatial scale

Define grain, strokes, dots, halation, and similar style sizes relative to input short edge, or specify a reference short edge such as 960 pixels for `ref px`. For the same framing and values, the perceived scale SHOULD match across viewfinder, photo and video at equal display size. Do not fix style size in output pixels.

### Stateful and dynamic effects

- Advance using actual source frame times.
- Document how a stateful photo uses shutter state and how video and viewfinder advance and resume. Document the absence of history for a stateless effect.
- The workspace replays recorded interactions. If touch, shake, gravity or acceleration records are absent, follow [the unavailable-input rules](node-interface.en.md#handling-unavailable-inputs). An imported photo normally performs a first advance from zero and a video advances from zero at the first frame. The node SHOULD provide a representative result, for example by seeding rain or snow from a steady-state distribution.
- Touch, swipe and shake events come from live input or the events recorded for the work item. Replay uses source time. For purely triggered effects use `missing: "omit"` and render the initial image until the first event. Provide a default result or safe pass-through for [unavailable auxiliary data](node-interface.en.md#handling-unavailable-inputs).
- For video and Live Photo, follow the work item’s applied interaction recording and original audio choice. Without an applied recording, use the selected source track. The live viewfinder uses authorized audio. Apply `missing` if no audio source is available. Valid captured silence is ready. Authors of audio-driven effects SHOULD document the base image and how motion continues when the audio source stops. [Audio](node-interface.en.md#audio)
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
| Small, sequential or branching analysis, such as tracing contours or planning paths | For the viewfinder or video, the GPU writes a small `history` image for the next `advance`. For photos, use a WASM step. |
| Building a conversion outlet’s timeline | A dedicated WASM [timeline program](node-interface.en.md#timeline-program), independent of per-frame advancement |
| Massively parallel processing | GPU steps |

Each WASM program SHOULD belong to one of these classes. Use GPU for pixel work and reserve history reads in advance for small analysis that suits the CPU. WASM is appropriate for small sequential or branching logic when GPU would be slower or harder to implement, and for progression that needs bit-for-bit agreement across platforms. Keep per-frame advance minimal. Prepare reusable results once. Moving a stage between CPU and GPU SHOULD yield a repeatable net gain across the whole chain. Preserve the algorithm, precision, color, sampling, random sequence and state semantics.

## Authoring workflow

Start with the [Creator skill tools](../SKILL.md#tools-and-examples) or [English node workflow](../workflows/node.en.md), then design, build, shoot, and review. The GUGU Hub Spektranode example provides rebuildable viewfinder and delivery plans.

Export a portable `.g4n`. Include WGSL for each GPU program for compilation on import. Use your own namespace. Built-in nodes ship inside GUGU. Avoid including private media, device logs, or secrets in packages or source repositories. [G4 distribution and checks](g4.en.md#build-distribute-and-check)

## Examples

Drafts can omit `files` and GPU `source`. Replace the example node ID with your own, outside the reserved `ai.oude.node.` prefix. From the creator skill directory, run `python3 scripts/pack_g4.py --prepare package/ out.g4n` to compute file sizes and SHA-256 digests for the node in `package/`.

### Tone node

The example manifest includes a `choice` parameter.

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.tone",
  "version": "1.0.0",
  "category": "adjust",
  "author": {
    "name": "Example Author"
  },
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
      "control": {
        "type": "slider",
        "title": "ev.title",
        "description": "ev.description"
      }
    },
    {
      "id": "curve",
      "type": "choice",
      "default": "soft",
      "options": [
        {
          "value": "soft",
          "code": 0,
          "title": "curve.soft"
        },
        {
          "value": "hard",
          "code": 1,
          "title": "curve.hard"
        }
      ],
      "control": {
        "type": "picker",
        "title": "curve.title"
      }
    }
  ],
  "programs": {
    "tone": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<filled by packager>"
      },
      "entry": "tone_apply",
      "parameters": [
        "ev",
        "curve"
      ]
    }
  },
  "execution": {
    "main": {
      "steps": [
        {
          "program": "tone",
          "inputs": [
            "input"
          ],
          "output": "output",
          "reads": "pixel"
        }
      ]
    }
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<filled by packager>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<filled by packager>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<filled by packager>"
    },
    "localizations/zh-hans.json": {
      "bytes": 0,
      "sha256": "<filled by packager>"
    },
    "shaders/tone.wgsl": {
      "bytes": 0,
      "sha256": "<filled by packager>"
    }
  },
  "kind": "processing",
  "definition": {
    "variants": {
      "preview": {
        "plan": "main",
        "runtimeInputs": []
      },
      "photo": {
        "plan": "main",
        "hdr": "preserve",
        "runtimeInputs": []
      },
      "video": {
        "plan": "main",
        "runtimeInputs": []
      }
    }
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
    "ripple_sim": {
      "type": "wasm",
      "file": "programs/ripple_sim.wasm",
      "outputs": [
        "substeps"
      ],
      "parameters": [
        "viscosity"
      ]
    },
    "ripple_step": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<filled by packager>"
      },
      "entry": "ripple_step",
      "parameters": [
        "viscosity"
      ]
    },
    "ripple_render": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<filled by packager>"
      },
      "entry": "ripple_render",
      "parameters": [
        "refraction"
      ]
    }
  },
  "execution": {
    "live": {
      "advance": {
        "program": "ripple_sim",
        "stateBytes": 4096,
        "inputs": []
      },
      "history": {
        "height": {
          "size": [
            512,
            512
          ],
          "format": "r32float"
        }
      },
      "steps": [
        {
          "program": "ripple_step",
          "inputs": [
            "history.height"
          ],
          "output": "history.height",
          "reads": "whole",
          "repeat": "substeps"
        },
        {
          "program": "ripple_render",
          "inputs": [
            "input",
            "history.height"
          ],
          "output": "output",
          "reads": "whole"
        }
      ]
    },
    "still": {
      "advance": {
        "program": "ripple_sim",
        "stateBytes": 4096,
        "inputs": []
      },
      "history": {
        "height": {
          "size": [
            512,
            512
          ],
          "format": "r32float"
        }
      },
      "steps": [
        {
          "program": "ripple_render",
          "inputs": [
            "input",
            "history.height"
          ],
          "output": "output",
          "reads": "whole"
        }
      ]
    }
  },
  "kind": "processing",
  "definition": {
    "variants": {
      "preview": {
        "plan": "live",
        "runtimeInputs": [
          "touch"
        ]
      },
      "photo": {
        "plan": "still",
        "runtimeInputs": []
      },
      "video": {
        "plan": "live",
        "runtimeInputs": [
          "touch"
        ]
      }
    }
  },
  "runtimeInputs": [
    {
      "alias": "touch",
      "semantic": "touch",
      "missing": "omit"
    }
  ]
}
```

`ripple_sim` emits the current number of `substeps`. The first `ripple_step` uses the pre-frame height field and later substeps use the preceding result. `ripple_render` samples the source displaced by height with `reads: "whole"`. The still uses the same advance program, no touch, and a read-only height field. A shutter checkpoint supplies the advance results. With no state to inherit, first advance uses zero state and height and `deltaTime = 0`. A required missing, damaged, or incompatible checkpoint produces an error. [Photo and Live Photo](node-interface.en.md#photo-and-live-photo)

### Capture assistance node

This complete `assist` manifest combines static viewfinder overlays with a local attention sound (omitting `programs`, `execution`, `runtimeInputs` and `shaders/`):

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.pose-guide",
  "version": "1.0.0",
  "category": "portrait",
  "author": {
    "name": "Example Author"
  },
  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json"
  },
  "parameters": [
    {
      "id": "cue",
      "type": "material",
      "kind": "audio",
      "accept": [
        ".m4a",
        ".wav"
      ],
      "default": "materials/cue.m4a",
      "control": {
        "type": "file",
        "title": "cue.title"
      }
    }
  ],
  "kind": "assist",
  "definition": {
    "overlay": {
      "opacity": 65,
      "items": [
        {
          "title": "pose.front",
          "image": "materials/front.png"
        },
        {
          "title": "pose.side",
          "image": "materials/side.png"
        }
      ]
    },
    "audio": [
      {
        "id": "cue_sound",
        "kind": "event",
        "material": "cue",
        "on": [
          "control"
        ]
      }
    ]
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "materials/front.png": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "materials/side.png": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "materials/cue.m4a": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    }
  }
}
```

### Conversion node with time mapping

This complete `conversion` manifest pairs a `timeline`-remapped video outlet with a parallel `from: "input"` pass-through outlet. The dedicated timeline WASM program `retime_map` declares no `outputs` or `buffers`, and the image pass-through plan `copy_plan` has no state or history:

```json
{
  "type": "ai.oude.node",
  "g4Level": 2,
  "id": "com.example.retime",
  "version": "1.0.0",
  "category": "creative",
  "author": {
    "name": "Example Author"
  },
  "defaultLanguage": "en",
  "title": "node.title",
  "description": "node.description",
  "localizations": {
    "en": "localizations/en.json"
  },
  "parameters": [
    {
      "id": "mode",
      "type": "choice",
      "default": "half",
      "options": [
        {
          "value": "half",
          "code": 0,
          "title": "mode.half"
        },
        {
          "value": "reverse",
          "code": 1,
          "title": "mode.reverse"
        }
      ],
      "control": {
        "type": "picker",
        "title": "mode.title"
      }
    }
  ],
  "programs": {
    "retime_map": {
      "type": "wasm",
      "file": "programs/retime_map.wasm",
      "parameters": [
        "mode"
      ]
    },
    "copy": {
      "type": "wgsl",
      "source": {
        "bytes": 0,
        "sha256": "<generated at packaging>"
      },
      "entry": "copy_frame",
      "parameters": []
    }
  },
  "execution": {
    "copy_plan": {
      "steps": [
        {
          "program": "copy",
          "inputs": [
            "input"
          ],
          "output": "output",
          "reads": "pixel"
        }
      ]
    }
  },
  "kind": "conversion",
  "definition": {
    "inputs": {
      "video": {
        "outputs": {
          "retimed": {
            "title": "out.retimed",
            "media": "video",
            "plan": "copy_plan",
            "timeline": "retime_map"
          },
          "original": {
            "title": "out.original",
            "media": "video",
            "from": "input"
          }
        }
      }
    }
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt",
  "files": {
    "media/cover.jpg": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "licenses/license.txt": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "localizations/en.json": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "programs/retime_map.wasm": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    },
    "shaders/copy.wgsl": {
      "bytes": 0,
      "sha256": "<generated at packaging>"
    }
  }
}
```
