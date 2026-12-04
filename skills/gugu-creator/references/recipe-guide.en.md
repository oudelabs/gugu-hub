<!-- Generated reference from docs/recipes.en.md. Reference set version 2026-12-04. Run commands from the skill directory. -->

# Recipe specification

Version: 2026-12-04. English · [简体中文](recipe-guide.md)

A recipe combines existing nodes, parameters, and materials into a reusable imaging configuration. This specification defines its supported uses, categories, dependencies, authoring requirements, and `.g4r` directory layout and manifest. [Common G4 package, identity, and version rules](g4.en.md)

## Four uses

A recipe MUST support **photo, Live Photo, viewfinder, and video**. Each use MUST execute and deliver successfully. A use MAY omit the intended look.

- Provide an executable route for each use and record whether it provides the full effect, a simplified effect, or pass-through. Verify a Live Photo as a real still/motion pair. Working photo and video routes alone do not establish Live Photo support.
- If execution fails, report the error. Do not return stale frames or remove or disable nodes temporarily to disguise failure. A use label is not implementation evidence.
- **The input always has an image.** If a device cannot provide the requested source, frame rate, encoding, or size, the app falls back during capture so all four uses have input. Nodes remain responsible for the quality of their effects.
- A recipe may route around a node. Assess the node itself under [the node use requirements](node-guide.en.md#four-uses).
- Capture, rendering, and delivery of video and Live Photo follow the [rendering rules](#rendering-and-delivery).

| Use | Minimum requirement |
| --- | --- |
| Photo | Capture or process normally, then save a photo that opens and matches the selected delivery settings. |
| Live Photo | Deliver a playable custom pair with the still image, motion clip, key moment, and any enabled audio intact. |
| Viewfinder | Enter, display continuously, and switch routes without errors, crashes, or hangs. |
| Video | Capture the full source video and audio, then render and save playable output after recording, with correct timing and audio. |

The recipe selects routes through `uses`; each node in the route selects [its plan for that use](node-guide.en.md#four-uses).

| Use | Recipe route | Node variant |
| --- | --- | --- |
| Viewfinder | Current capture mode's `preview` | `preview` |
| Photo | `photo.route` | `photo` |
| Live Photo still | `motionPhoto.photo`, if declared, processes the source keyframe. Use the first actual source frame for a new capture, and the original key moment for imported media. If omitted, use the rendered motion clip's keyframe. | `photo` when an independent still route is declared |
| Live Photo motion | `motionPhoto.motion` | `video` |
| Video rendering | `video.route` | `video` |

When sharing, include a verification record with recipe version and package identity, device, inputs, full/simplified/pass-through behavior, result and evidence, and visual status for each use. You may report “works, look still needs tuning.” Record failures and untested uses accurately.

### Rendering and delivery

- **Video renders after recording.** During recording, save the full source video and audio and the required per-frame inputs. The live viewfinder uses its own route. After recording stops and the source is sealed, run `video.route` against the actual source frames and media times, then encode and save.
- **Live Photo renders a custom pair.** The new motion segment begins when the shutter is accepted. Its first actual source frame is the keyframe. Audio and video from before the shutter are excluded. After capture, run `motionPhoto.motion`. If `motionPhoto.photo` is present, process the source keyframe on that route for the still. Otherwise use the keyframe of the rendered clip. Deliver the still paired with the clip. For imported paired media, use its original key moment.
- Motion rendering uses actual capture or imported inputs, audio, and media times. [Per-frame advancement, initial checkpoints, and still capture state](node-interface.en.md#state-and-capture)

## Recipe categories

Each recipe has **one primary category** and may have multiple tags. Choose it based on the overall look and the creator's purpose. The app uses the author category as the initial grouping. Users can reclassify the recipe locally or set it to Uncategorized. Local choices do not change the author's package.

Write the English key from the table. The app displays the same localized names as the [node library](node-guide.en.md#identity-and-category) and groups unknown categories as Uncategorized.

| Key | Primary category | Scope | Examples |
| --- | --- | --- | --- |
| `beauty` | Makeup | Portrait appearance, skin, facial features, makeup, portrait background, and framing | Makeup, skin treatment, face slimming, ID photos |
| `color` | Color & Tone | Color relationships, tone, contrast, or selective color by color range | Preserve selected hues, color grades |
| `vintage` | Film | Film stock color and tone, film grain, damage, and light leaks | Film simulation, coarse-grain black and white, film artifacts, leaks |
| `optics` | Optical Effects | Refraction, diffusion, or depth of field as the main feature | Fluted glass, tilt-shift miniatures, starbursts |
| `art` | Creative Effects | Compositing, weather and particles, print, image art, or old-device looks | Double exposure, people in color, water, rain, snow, particles, pixelation, halftone, ASCII, VHS, CRT |
| `decor` | Tools | Text, stamps, borders, layout, editing, inspection, or comparison | Borders with capture metadata, film gates, date, text and text behind subjects, stamps, an empty recipe, before and after |

- Use Film for a film look with a date stamp and Makeup for makeup with color grading.
- Use Film when soft glow, halation, or light leaks serve a film look. Use Optical Effects for a primarily optical effect and Creative Effects for reconstruction or compositing.
- Use Color & Tone for a general black-and-white grade and Film when the goal is a particular black-and-white film grain and tone.
- Use Creative Effects for pixel art and VHS or CRT looks. Use Tools for print borders and paper texture.
- Use Color & Tone to preserve hues based on a color range and Creative Effects to preserve color in a segmented person or subject.

## Localization

Title, description, and fallback rules follow [G4 localization](g4.en.md#localization). An official recipe MUST have titles and descriptions in English and Simplified Chinese, with `en` as the default. Each language explains the intended look or use. Use generic makeup terms for makeup looks. Keep full film stock names and names of manufacturers, cameras, and other brands out of official titles and descriptions. A recipe based on a film stock may use the node's stock option label, such as P400 or 5219, in both languages. Describe sample-image subject matter in material or example notes.

## File and execution model

A recipe consists of input and output endpoints, node instances, routes, and uses. [Manifest](#manifestjson)

- Each route defines an ordered sequence from input to output for every input source it accepts.
- Use separate routes when uses need different effects. Share instances for steps with the same effect, parameters, and order. Each shared instance stores one identity and set of parameters. Output size alone is no reason to duplicate an instance.
- Place stateful nodes on the mode's viewfinder route when possible so they have checkpoints to inherit. State belongs to a node instance in a host-provided execution context. Viewfinder, video, and Live Photo can advance independently even when they share a recipe instance. A photo uses the shutter checkpoint, or starts from zero when there is genuinely no state to inherit. Missing, damaged, or incompatible checkpoints that should be inherited cause an error. [State and capture](node-interface.en.md#state-and-capture)
- Use exact node IDs, versions, and package identities for enclosed nodes. [Official nodes](g4.en.md#built-in-nodes) come from the app and use ID and version only. Include the entire portable content and materials for other nodes. A recipe does not depend on the current local node library version or a network download.
- Sharing preserves all routes, disabled nodes, settings, and materials. It does not trim to the route currently displayed. Original media can be shared separately as a `.g4o`.
- Delivery format, compression quality, dimensions, and frame rate remain user settings outside the recipe.

Creators can share their own recipes for free or for a price, including ones that only reference official nodes. GUGU offers free recipe import, use, and export. The reference grants no right to extract or sell the built-in node package. Distribute included third-party nodes, materials, and cover assets under their own licenses.

## Dependencies and upgrades

- **Resolve official nodes by ID and version.** A reference to a node with the `ai.oude.node.` prefix has an ID and version and omits the digest. Official definitions are immutable for an ID and version. Resolve in this order:
  1. First select the highest built-in patch within the same `a.b` series that is at least the referenced version. With reference `1.0.0` and available `1.0.3` and `1.1.0`, use `1.0.3`.
  2. If a newer app no longer includes that `a.b` series, choose the highest patch in the nearest higher compatible minor series within the same major. If `1.0.x` is removed and `1.1.2` is available for `1.0.0`, use `1.1.2`. Keep settings and routes and default any newly added parameters.
  3. Never downgrade or cross a major version automatically. An app with only `1.0.0` cannot satisfy a reference to `1.1.0`; an app with only `2.0.0` cannot supply a `1.x` reference. Report the node missing or unsupported and prompt to update. There is no external inventory of official packages. The app checks availability on import and execution. Other tools can validate the reference format only.
- **Resolve third-party nodes by package identity.** Use the exact enclosed node. Neither a patch nor another package replaces it automatically. Compile the enclosed WGSL. Identify the missing node if it cannot be used. [GPU compilation](node-guide.en.md#gpu-compilation)
- **Manual upgrades.** For the same ID and major version, the editor can offer a verified higher minor version. It also offers higher third-party patches this way. Preserve the parameters, routes, and uses and use defaults for added parameters. Saving increments the recipe revision and writes the selected version and its applicable package identity into the reference.
- **Same-version variants.** Different package identities with the same node ID and version can coexist locally. Existing recipes retain exact references. When adding an alternative package of the same ID and version to the same recipe, confirm replacement of its existing instances. Commit the replacement and addition only when old parameters and materials can be kept. New parameters use defaults.
- **Task locking.** A task includes shooting, recording, background processing, saving, and retries. From acceptance until the last task using the recipe ends, lock the recipe, resolved versions, and builds against edits, upgrades, and deletion. Locking leaves a single recipe record.
- **Viewfinder edits.** When no task uses the recipe, parameter edits take effect on the next frame without starting a new source stream. During a task, the viewfinder continues, and parameters, nodes, and routes stay locked. Keep the viewfinder's resolved node versions and builds stable during use.
- **Live interaction.** Declared runtime interaction, such as water and particles, is available during locked tasks. It does not edit the recipe. [Interaction](#interaction)
- **Major updates.** A new major version retains node identity. Select it manually in the editor, retune the recipe, and save a new revision.
- **Patch activation and export.** After all existing tasks using a recipe finish, the patch takes effect for subsequently accepted tasks. Automatic patch or minor fallback resolution occurs on selection, import, and task acceptance and locks the resolved execution version. It does not modify the saved recipe or revision. Forwarding an unchanged import preserves its saved version references. When exporting a newly generated package for an authored, preinstalled, or edited recipe, reference the currently resolved official version by ID and version only. A material with `{"package": "node"}` uses the actual runtime node. A patch MUST NOT remove or rename existing bundled material paths.
- [Upgrade compatibility](g4.en.md#upgrade-compatibility)

## Recipe updates

- Saving updates the existing library entry. A locally authored recipe keeps the ID and advances its revision when content changes. First saving an imported edit creates its own share ID and revision. Export identifies the source. [Recipe and original media revisions](g4.en.md#recipe-and-original-media-revisions)
- Duplicate to keep a separate recipe with a new ID and revision 1. Include [derivation](g4.en.md#derivation) when duplicating another author's work.
- For a higher incoming revision of the same ID, allow the user to replace an unchanged import. Preserve local edits and offer to save the incoming version as a copy. [Import replacement rules](g4.en.md#import-replacement-rules)

## Interaction

Editing a `point`, `layout`, or `crop` control changes parameters in the recipe. Such edits are unavailable while tasks lock the recipe. Real-time interaction such as water or particles uses declared runtime inputs, remains available during a task, and keeps touch paths out of the recipe. [Controls](node-guide.en.md#parameters-and-controls) · [Runtime inputs and events](node-interface.en.md#runtime-inputs-and-events)

### First-use viewfinder hint

A recipe can provide one sentence of capture advice or an action through `firstUseHint`. For multi-frame photo recipes the hint appears only in photo mode; otherwise it applies to all capture modes. The field references a localized key with the usual fallback and official-language rules. Provide one plain-text line with 1–80 Unicode scalar values after trimming whitespace. The host decides when and where it appears and deduplicates it as a viewfinder overlay.

## Recipe package format

### Directory layout

```text
manifest.json                required: identity, strings, instances, routes, uses, inventory
nodes/<node-id>/<version>/   portable files of non-official dependencies
materials/                   recipe LUTs, images, fonts, and other materials
localizations/               localized strings
media/cover.jpg              required recipe cover
licenses/                    licenses and credits
```

- One node ID and version has exactly one package identity in a recipe, across all instances and routes. Store one copy under `nodes/`, such as `nodes/com.example.my-glow/1.0.0/`. Store instance parameters in the recipe manifest.
- Reference official nodes only by manifest entry. Reject the whole recipe if a directory under `nodes/` starts with `ai.oude.node.`.
- Each enclosed node directory is its unpacked portable `.g4n` content, including `shaders/`. SHA-256 of that directory's `manifest.json` identifies the node package. GUGU excludes builds on export. Validate the inventory of any enclosed `builds/` under the [G4 manifest rules](g4.en.md#manifest), and skip loading those builds. [Node package format](node-guide.en.md#node-package-format)
- Exclude the recipe's root manifest from its `files`. Include each enclosed node's manifest and other portable files.
- When an export would exceed the [size limits](g4.en.md#size-limits), reject it and identify the largest nodes and materials.
- Each third-party instance's referenced ID, version, and digest MUST match its directory. Every enclosed node MUST be referenced.

### `manifest.json`

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | Yes | `ai.oude.recipe` |
| `abi` | Yes | Format and interface level. At least `2` whenever `quickSettings` is present, including an empty array. Also at least the level of any enclosed node. The app's interface level covers its built-in official nodes. [ABI](g4.en.md#abi) |
| `id` | Yes | Randomly generated lowercase UUIDv4 assigned at creation. [ID format](g4.en.md#id-format) |
| `version` | Yes | Revision. [Revision rules](g4.en.md#recipe-and-original-media-revisions) |
| `derivedFrom` | No | [Derivation chain](g4.en.md#derivation) |
| `category` | Yes | [Primary category key](#recipe-categories) |
| `tags` | No | Free-form author tags as a string array, kept in the original language |
| `defaultLanguage`, `title`, `description`, `localizations` | Yes | Default language, title and description keys, and language file map. [G4 localization](g4.en.md#localization) |
| `firstUseHint` | No | Localization key for the [first-use viewfinder hint](#first-use-viewfinder-hint) |
| `author` | No | [Author](g4.en.md#author) |
| `seed` | Yes | Base random seed, an integer from 0 to 4,294,967,295. [Time and seeds](node-interface.en.md#time-and-seeds) |
| `inputs`, `outputs` | Yes | Input and output endpoints |
| `nodes` | Yes | Array of up to 256 instances, possibly empty. Disabled and unconnected instances count. |
| `quickSettings` | No | Up to five [viewfinder shortcuts](#viewfinder-shortcuts), in display order |
| `routes` | Yes | Array of 1–8 routes. Count a shared route once. |
| `uses` | Yes | Bindings from uses to routes |
| `cover` | Yes | `media/cover.jpg` |
| `license` | Yes | License file path |
| `files` | Yes | `bytes` and `sha256` of files in the [recipe inventory](#directory-layout) |

IDs under `inputs`, `outputs`, `nodes`, and `routes` consist of lowercase ASCII letters, digits, and hyphens, start with a letter, and are at most 64 characters. The first three groups share one unique ID namespace. Routes use their own namespace. [Identity and versioning](g4.en.md#identity-and-versioning)

#### Inputs and outputs

| Field | Required | Meaning |
| --- | --- | --- |
| `inputs[].id` | Yes | Input endpoint ID |
| `inputs[].sources` | Yes | Distinct acceptable input sources, including `system`. The recipe has exactly one input. |
| `inputs[].rawDevelopment` | No | RAW photo development policies and values by source, applied before executing that source's sequence |
| `inputs[].rawDevelopmentEnabled` | No | When present, must be `false` and requires a nonempty `rawDevelopment`. Omit the field to enable recipe RAW development. |
| `outputs[].id` | Yes | Output endpoint ID. The recipe has exactly one output. |

Photo and video use the user's current capture format. Ordinary photos and frames are always available as baseline sources. When the recipe omits the preferred source or the current lens cannot provide it, capture and execute the `system` route. The viewfinder prefers the `log` route when declared and supported by the current lens, otherwise it uses `system`.

Sources describe media properties. The app decodes them into the [working color encoding](node-guide.en.md#color-and-precision) before passing them to a node.

| Source | Meaning | Examples | Decode into the working color encoding |
| --- | --- | --- | --- |
| `system` | System-processed photos or motion frames | HEIC, JPEG, standard video | Convert using embedded color information. For SDR, take the SDR base of a gain-map photo or map a PQ/HLG photo to SDR. For a single HDR photo, expand source highlights using the gain map from the same original. |
| `raw` | Sensor RAW | Bayer DNG | The app demosaics and develops. |
| `linear-raw` | Already demosaiced linear RAW | Apple ProRAW, Samsung Expert RAW | Keep the original's baseline exposure and white balance and apply the selected policy to produce the working image. |
| `log` | Log-encoded video | Apple Log and other vendor curves | Use metadata to determine and invert the actual curve. If the curve is unknown, the source cannot be treated as `log`. |

**HDR in an ordinary single photo.** If no effect node runs for that capture, the host preserves the original HDR luminance and color, then crops, resizes, converts gamut, and caps peaks for delivery. Disabled nodes, parameter pass-through, and bypass caused by missing inputs may all lead to this path. If an effect runs, the host anchors midtones to SDR and supplies source highlights to a qualifying HDR photo plan. [Source highlight declaration](node-guide.en.md#source-highlight-declaration)

**RAW photo development.** Write a nonempty `rawDevelopment` object with keys from the input's enabled `raw` or `linear-raw` sources. Each contains both entries in the following shape: `{"basePolicy":"custom","overrides":{}}`. Any undeclared RAW source uses system development. Each source starts from its own baseline exposure and white balance. Ordinary photos, viewfinder frames, and motion clips keep their own decoding behavior.

If the author disables recipe RAW development, retain every enabled RAW source's settings, including system-default sources with empty overrides, and export `"rawDevelopmentEnabled":false`. Restore that switch on import. While disabled, use default decoding for all RAW sources. Restore the saved settings when re-enabled.

- `system` starts from the decoder's defaults for the original. Unspecified overrides keep those defaults.
- `custom` starts from neutral development. Turn off global tone gain, local tone, sharpening, extra detail, noise reduction, and decoder gamut mapping by default. Set shadow bias and additional dynamic-range gain to zero and use highlight recovery when supported. `overrides` can be empty. Both policies decode RAW at full quality.

| Optional override | Meaning and range |
| --- | --- |
| `exposure` | Compensation relative to decoded exposure, −2 to +2 EV |
| `tone` | Absolute development tone-curve strength, 0 to 1 |
| `shadow` | Shadow gain offset from −1 to +1. Relative to original default gain for `system` and to 1 for `custom`. Clamp the resulting gain to 0–2. |
| `localTone`, `sharpness`, `noiseReduction` | Local tone, sharpening, and noise reduction. For `system`, the relative setting is −1 to +1, with negative values interpolating toward 0 and positive values toward 1. For `custom`, the strength is absolute from 0 to 1. |

All overrides are finite. Report any requested policy or nonzero override that the selected decoder cannot apply.

**Reference domains and automatic bridging.** The input is `scene` for `log` and for `raw` or `linear-raw` with custom development enabled (the corresponding `basePolicy` is `"custom"` and `rawDevelopmentEnabled` is not `false`). Inputs from `system` or system RAW development are `display`. A `scene` input is scene-referred and has unmapped dynamic range.

For the actual input source, the host derives the domain along enabled, non-pass-through nodes and inserts the [standard reference-domain bridge](node-interface.en.md#reference-domain-bridging) when needed. Node rules for `colorDomain` are in the [node manifest](node-guide.en.md#manifestjson).

- Use inverse bridging (`display → scene`) ahead of a scene-referred node when the upstream result is display-referred, for example before a Log-to-display LUT on a system input.
- Use forward bridging (`scene → display`) ahead of a display-referred node when the upstream result is scene-referred, for example before Curves, Tone, a Display P3 LUT, Makeup, Border, or other display-calibrated effects.
- An output declaration of `preserve` retains the upstream domain. Otherwise use the stated `scene` or `display` output. A Log-to-P3 LUT, film node, or custom output display transform that already outputs `display` takes responsibility for the transition.
- If the last active node leaves the route in `scene`, bridge forward before delivery. Delivered output is display-referred.
- If a node reads `recipe.input` and the original recipe input is in a different domain from the node input, bridge the recipe input to the node's domain before binding it. When the editor displays an intermediate `scene` node, bridge its display copy once with `headroom = 1.0`. Downstream processing still receives the original intermediate.
- When mixing a cross-domain LUT at partial strength, mix between the host's standard bridge and the LUT result in the output domain. Zero strength gives the standard bridge.

#### Node instances

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | Yes | Instance ID |
| `node` | Yes | Enclosed node: exact `{id, version, digest}` matching `nodes/<id>/<version>/`. Official node: `{id, version}` only, resolved from the app. |
| `parameters` | Yes | The instance's values as specified below |
| `enabled` | No | Default `true`. With `false`, the instance passes through. |
| `position` | No | Editor canvas position `[x, y]`. Both coordinates are finite and in the inclusive interval from −100000 to 100000. |

- Write every instance parameter for the node version, except node-selected [indexed materials](node-guide.en.md#parameters-and-controls), which the node defines. Retain the selecting `choice` or `integer` parameter.
- A material value `{"package": "recipe", "path": …}` resolves from the recipe root and `{"package": "node", "path": …}` from the node root.
- Use `"unselected"` for an unselected user photo. Otherwise write `{"package":"recipe","path":"materials/…"}` and enclose the actual photo.
- For PNG `lut3d`, supply the full `layout` even if the node default has a layout. The extension MUST be in its `accept`. Omit `layout` for `.cube` and other materials. [PNG LUT layouts and validation](node-interface.en.md#png-lut-layouts)
- Keep unused instances in the package. They do not execute.

#### Viewfinder shortcuts

A shortcut has a localized name and a group of links to instance settings. Omitting `quickSettings` or using an empty array supplies no shortcuts. Each item contains only `title` and `targets`.

```json
{
  "quickSettings": [
    {
      "title": "quick.grain",
      "targets": [{"instance": "film", "parameter": "grain"}]
    }
  ]
}
```

- `title` is a key in the default-language file. The string MUST be nonempty after trimming whitespace. [G4 localization](g4.en.md#localization)
- `targets` is nonempty. Each link identifies an instance via `nodes[].id` and specifies either its `parameter` or `"property": "enabled"`. All targets in a group must reference the same node ID. They must either share a parameter ID or all link to `enabled`. Parameter declarations and saved values must match, including any related values for a layout control. Each target must be unique within the group, and each shortcut must have a distinct set of targets. Applying the shortcut updates each instance.
- Inherit the parameter control type, visibility conditions, ranges, options, and material requirements. An enable link uses a toggle. The viewfinder supports sliders, toggles, choices, color, text, photos, files, and layout. A layout target names its primary parameter and uses `control.layout` for related parameters. Material `kind` distinguishes a user photo from a file.
- The iOS host derives eligible modes from `uses` and source-specific routes. Show the shortcut in a mode only if its viewfinder and all delivery routes can use it, including system fallback routes. Enable links can control a currently disabled instance on a route. Store applied values on the recipe instances and include them when saving or exporting the current revision.

#### Routes

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | Yes | Route ID |
| `input`, `output` | Yes | Input and output endpoint IDs |
| `nodes` | Yes | Instance IDs in execution order. An empty sequence passes through. |
| `bySource` | No | Alternative sequence by input source. Use that sequence if present, or `nodes` otherwise. Its source keys MUST be in the input endpoint's `sources`. |

The app labels routes by their uses. No route title is stored. Routes may share instances. An instance occurs only once in a sequence.

For each source, a route allows at most 16 nodes counting the input, output, and all instances, including disabled instances. Each default or `bySource` sequence therefore allows 14 instances. Host RAW development takes no route or package slot. If no branch applies, count the selected default sequence.

#### Use bindings

| Use | Fields |
| --- | --- |
| `photo` | Required `route` for photos. Optional `preview` defaults to `route`. Optional `acquisition` defaults to one shot. |
| `motionPhoto` | Required `motion` route for rendered motion. Optional `photo` for the still, defaulting to the rendered keyframe. Optional `preview` defaults to `motion`. |
| `video` | Required `route` for post-recording rendering. Optional `preview` defaults to `route`. |

Provide all three bindings to existing routes. The viewfinder uses the current mode's preview binding. See the [four-use table](#four-uses) for the matching node variants.

The optional `uses.photo.acquisition` accepts these combinations.

| `mode` | Parameters | Host behavior |
| --- | --- | --- |
| `single` | None | Use the photo source and apply source-appropriate development for RAW. |
| `continuous` | Integer `halfSeconds` from 6 to 30 (3–15 seconds), and `processing` of `light-trails` or `water-mist` | Measure duration from the first frame. `light-trails` averages shadows over time and accumulates brighter lights along their motion paths. `water-mist` averages valid registered pixels. |
| `exposure-bracket` | `shots` is 3 or 5 | Exposure fusion. |
| `focus-bracket` | `shots` is 3 or 5 | Focus stacking. |

All three multi-frame modes use the ordinary photo `system` route. For `continuous` capture, after shutter acceptance the host waits for the device to stabilize and then captures SDR frames from the same physical lens. The recipe defines no start delay. The host checks actual originals, color, and frame order and composites them at the photo input. The editor shows a separate composite node under the photo input for choosing the continuous algorithm, saved as `acquisition.processing`. Subsequent nodes receive one image. Report inadequate device support or incomplete capture as a failure. Viewfinder, Live Photo, and video keep their own bindings.

### After import

- Register enclosed nodes by package identity and compile their native programs. Allow same-ID, same-version nodes with different package identities to coexist. Use built-in packages for official references. Register the recipe in the recipe library. [G4 import and export](g4.en.md#import-and-export)
- An enclosed node must at least be usable for the enclosing recipe. The app decides whether to show it in the library for new recipes and labels it third-party if shown.
- Changes to installed nodes do not rewrite the imported recipe. Exports keep the referenced third-party packages.
- Keep original media in separate [original media packages](original-guide.en.md#original-media-package-format).

## Authoring and tuning

1. Set clear visual goals and classification, including tone, highlights, color, skin tones, and grain.
2. Select node versions and confirm use support and licenses. Decide on full effects, lightweight routes, or pass-through for all four uses. Implement a capability gap in a node and keep processing logic outside the recipe itself.
3. Prepare authorized inputs across relevant scenes and record whether each is genuine RAW, Log, or an ordinary photo.
4. Use one candidate recipe, the same parameters and materials, and a fixed seed when comparing randomized effects. Record app version, exact node versions and package identities. Keep node versions fixed during review.
5. Render all inputs in the same app version. Inspect the full composition and details in highlights, shadows, skin, and texture.
6. Tune common problems while retaining candidates and failing inputs. Keep the recipe consistent across inputs.
7. Export `.g4r`, verify an import/export round trip, and check all four uses individually.

A LUT is a material; a complete recipe provides routes and actual configured processing.

## Sharing

When sharing, consider listing the primary category, node versions, material provenance, scene coverage, known issues, and behavior and evidence for each use. Sample images are optional. Provide any original media in a separate `.g4o`. [G4 distribution](g4.en.md#build-distribute-and-check)

## Examples

### Node instance example

```json
{
  "id": "film",
  "node": {"id": "com.example.film-lut", "version": "1.0.0", "digest": "<node package identity>"},
  "parameters": {
    "amount": 0.8,
    "lut": {"package": "recipe", "path": "materials/film.png", "layout": "squareTiles"}
  },
  "position": [240, 120]
}
```

This example assumes the node has only `amount` and `lut` parameters, with `kind: "lut3d"` and `.png` in `accept`. For a `.cube`, write `{"package":"recipe","path":"materials/film.cube"}` without `layout`. [Four PNG LUT layouts](node-interface.en.md#png-lut-layouts)

### Recipe manifest example

The draft night halation recipe below uses the same toned viewfinder route in all three capture modes and adds red-orange halation to saved images. When halation guides composition or capture timing, show a lighter form of it in the viewfinder and compare scales on the phone.

Save as `manifest.json`. Generate a UUIDv4 for your work and supply the localization files, representative cover, and license at the declared paths. GUGU export or `pack_g4.py --prepare` generates `files` and checks structure. Use a target GUGU version with compatible built-in nodes.

```json
{
  "type": "ai.oude.recipe",
  "abi": 1,
  "id": "3f6c2a1e-8b4d-4c1a-9e2f-7d5b6a8c9e01",
  "version": 1,
  "category": "color",
  "defaultLanguage": "en",
  "title": "recipe.title",
  "description": "recipe.description",
  "localizations": {"en": "localizations/en.json"},
  "author": {"name": "Example author"},
  "seed": 20261117,
  "inputs": [{
    "id": "camera",
    "sources": ["system"]
  }],
  "outputs": [{"id": "main"}],
  "nodes": [
    {
      "id": "tone",
      "node": {"id": "ai.oude.node.tone", "version": "1.0.0"},
      "parameters": {"ev": 0.3, "contrast": 0, "highlights": 0, "shadows": 0, "whites": 0, "blacks": 0}
    },
    {
      "id": "halation",
      "node": {"id": "ai.oude.node.halation", "version": "1.0.0"},
      "parameters": {"amount": 0.7, "size": 1}
    }
  ],
  "routes": [
    {"id": "main", "input": "camera", "output": "main", "nodes": ["tone", "halation"]},
    {"id": "viewfinder", "input": "camera", "output": "main", "nodes": ["tone"]}
  ],
  "uses": {
    "photo": {"route": "main", "preview": "viewfinder"},
    "motionPhoto": {"motion": "main", "preview": "viewfinder"},
    "video": {"route": "main", "preview": "viewfinder"}
  },
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt"
}
```

The example uses built-in nodes only, so its draft needs no `nodes/` directory. If a recipe contains a third-party node, list all of its portable files such as `nodes/com.example.my-glow/1.0.0/manifest.json` and `shaders/…` in `files`.

`localizations/en.json`:

```json
{
  "recipe.title": "Night Halation",
  "recipe.description": "Keep the viewfinder light and add red-orange halation to captures."
}
```
