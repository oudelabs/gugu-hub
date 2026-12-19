<!-- Generated reference from docs/recipes.en.md. Reference set version 2026-12-19. Run commands from the skill directory. -->

# Recipe specification

Version: 2026-12-19. English · [简体中文](recipe-guide.md)

**G4 Level 2 shipped with GUGU iOS 1.1.0.** Check the [level table](g4.en.md#level-table) and verify that your tools and target app support the features you use.

A recipe combines existing nodes, parameters, and materials into a reusable imaging configuration. This specification defines its supported uses, categories, dependencies, authoring requirements, and `.g4r` directory layout and manifest. [Common G4 package, identity, and version rules](g4.en.md)

## Four uses

Recipes serve the camera first. The viewfinder is a separate use. Each input media type selects one [delivery use](g4.en.md#terms) — photo, Live Photo or video. Each delivery use binds a main route and may specify a viewfinder route. Uses can share routes. After capture or import, the same rules govern sources, processing, conversions, audio and delivery.

| Use | Route | Execution |
|---|---|---|
| Viewfinder | Current delivery use’s `preview`, defaulting to `route` | Viewfinder plan and optional capture assistance, no conversion |
| Photo | `uses.photo.route` | Photo plan |
| Live Photo | `uses.motionPhoto.route` | Video plan and corresponding key photo, requiring an actual pair |
| Video | `uses.video.route` | Video plan |

The host supplies the input and its dimensions, color and time context. Report invalid structure, corruption and provider failures. Handle missing auxiliary data per [runtime rules](node-interface.en.md#handling-unavailable-inputs).

### Rendering and delivery

- **Recording.** Lock the path before capture. Deliver directly if the entire route runs live with no conversion. Resume after a real-time prefix only if precision, original references, timing, state, analysis images and recovery inputs survive up to the first conversion. Otherwise preserve the source and run the full route after capture. Given equivalent conditions, frame order, presentation times, key frame selection, track sample boundaries and delivery count must match. Record tolerances for image and audio values in advance at the target precision. Preserve the source if equivalence cannot be established. Never switch mid-take. Under load, drop frames or interrupt according to recording policy. Keep interrupted files. Resume delivery only for sealed clips with verified frame count, audio coverage and file identity.
- **Live Photo.** A capture starts at shutter acceptance and uses its first actual frame as the key photo. Keep the source key image of an imported pair. When the timeline changes, apply the [paired time mapping](node-guide.en.md#moving-results-and-duration) to the key time and checkpoint. A generated pair follows the [output rules](node-guide.en.md#moving-results-and-duration). Separate photo outputs never replace its key photo.
- Motion rendering uses actual capture or imported inputs, audio, and media times. [Per-frame advancement, initial checkpoints, and still capture state](node-interface.en.md#state-and-capture)

## Recipe categories

Choose **one primary category** based on the look or capture method that matters most to someone selecting the recipe. Write its English key in `category`, or use `uncategorized` for an unassigned recipe. Additional tags are optional. [Node categories](node-guide.en.md#identity-and-category) use their own keys even where labels coincide. Classify the complete recipe independently of its individual nodes.

| Key | Default group | Primary purpose | Examples |
| --- | --- | --- | --- |
| `vintage` | Vintage Film | Reproduce film stock colors, tone, grain, or damage | Film simulation, grainy black and white, light leaks |
| `color` | Color Filters | Adjust color, brightness, contrast, or preserve a range of hues | Clean grades, monochrome, selective hue |
| `beauty` | Portrait & Makeup | Change skin, facial features, makeup, portrait background, or framing | Natural makeup, skin smoothing, ID photos |
| `art` | Creative Effects | Compositing, depth of field, weather, print, art, or old-device looks | Double exposure, people in color, rain, snow, tilt-shift, halftone, pixel art, VHS, CRT |
| `mode` | Shooting Modes | Make the combination of cameras, capture segments, or timing the main reason to use the recipe | Dual camera, segmented capture, long exposure |
| `decor` | Tools & Decoration | Layout, editing, comparison, and adding information, decoration, or sound | Print borders, paper texture, date, text, stamps, soundtracks, an empty recipe, before and after |

- Simultaneous front and back capture belongs in Shooting Modes. Blending two images for a double exposure belongs in Creative Effects. A conversion node alone does not make a recipe a shooting mode. The category cannot enable camera modes or change acquisition or delivery.
- Keep a film look with a date stamp in Vintage Film and makeup with color grading in Portrait & Makeup. Use Vintage Film when soft glow, halation, or light leaks serve a film look. Use Creative Effects when refraction, miniature depth of field, or starbursts define the result.
- Use Color Filters for a general monochrome grade and Vintage Film for the grain and tone of a black-and-white film stock. Preserving a hue range belongs in Color Filters. Preserving color on a segmented person or subject belongs in Creative Effects.

The author’s category suggests the initial group. Users can rename, create, delete, or reorder groups locally and move a recipe to another group or to Uncategorized. These choices leave the author’s package intact.

**Compatibility.** Unknown category keys fall back to Uncategorized.

## Localization

Titles and descriptions SHOULD describe the intended look or purpose, and every translation SHOULD convey the same effect. Use example notes to describe the specific scene in a sample image. See [G4 localization](g4.en.md#localization) for text keys, the default language, and translation fallback.

## File and execution model

Recipes store instances, routes and use bindings. The host provides endpoints. See [manifest](#manifestjson).

- Each route selects an ordered sequence of processing nodes for the actual input source. Conversion bindings belong to the delivery use and do not count toward the `routes[]` limit.
- Declare routes per use. Uses may share an instance to keep their parameters in sync. For independent editing, assign distinct instances of the same node package even if their initial values match. A change in output size can keep the same instance.
- As authoring guidance, placing a stateful node on the mode’s viewfinder route can supply a checkpoint for inheritance. State belongs to a node instance in a host-provided execution context. Viewfinder, video, and Live Photo can advance independently even when they share a recipe instance. A photo uses the shutter checkpoint, or starts from zero when there is genuinely no state to inherit. Missing, damaged, or incompatible checkpoints required for inheritance cause an error. [State and capture](node-interface.en.md#state-and-capture)
- Use exact node IDs, versions, and package identities for enclosed nodes. [Official nodes](g4.en.md#built-in-nodes) come from the app and use ID and version only. Include the entire portable content and materials for other nodes. A recipe does not depend on the current local node library version or a network download.
- Sharing preserves all routes, disabled nodes, settings, and materials. It does not trim to the route currently displayed. Original media can be shared separately as a `.g4o`.
- Delivery format, compression quality, dimensions, and frame rate remain user settings outside the recipe.

Creators can share their own recipes for free or for a price, including ones that only reference official nodes. The reference grants no right to extract or sell the built-in node package. Distribute included third-party nodes, materials, and cover assets under their own licenses.

### Host stages

Outside the node sequence, the host runs a fixed set of host stages. A host stage is not a node: no node package provides it, it never appears in a route's node sequence, and it does not count toward route node or instance limits. Creators influence host stages only through the recipe fields listed below. Sources, node declarations, or the user's personal settings decide the rest.

| Position | Host stage | Decided by | Notes |
| --- | --- | --- | --- |
| Entry | Source decoding | Original file and actual source | Decodes into the working color space and turns the image upright for its saved orientation. [Inputs and outputs](#inputs-and-outputs) |
| Entry | RAW development | Recipe `uses.photo.rawDevelopment` | Applies only to `raw` and `linear-raw` sources. |
| Entry | Multi-frame merge | Recipe `uses.photo.acquisition` | Applies only to multi-frame photo capture. The merged single image enters the node sequence. |
| Entry | Dual-camera or segmented composition | Recipe `dualCamera` or `segmentedCapture` | Composites the layout using `dualCamera.framing` or the aspect-ratio preference into a single SDR image for the node sequence. |
| Entry | Framing crop and size | Personal settings | For ordinary capture, center-crops to the selected aspect ratio and limits size for the use (dual-camera and segmented capture output at the target framing and size directly, without cropping again after layout composition). |
| Between nodes | Reference-domain bridge | Each node's `colorDomain` | Inserted implicitly. [Inputs and outputs](#inputs-and-outputs) |
| Between nodes | Input-plane conversion | The node's `inputPlane` | Orientation and mirroring conversion around `sensor` nodes. [Input planes](node-interface.en.md#input-planes) |
| Delivery | Final forward bridge | Reference domain at the end of the route | Inserted when the domain is still `scene`. |
| Delivery | Delivery transform | Personal settings | Delivery gamut and boundary handling, photo HDR gain map, and encoding. [Color and precision](node-guide.en.md#color-and-precision) |
| Delivery | Watermark | App rules | Not controlled by the recipe. |

- The image after the entry stages is `recipe.input` for the first segment and the initial geometry anchor for face and mask analysis. After a conversion plan runs, its outlet result becomes the next segment’s input. Nodes process images after the entry stages and before delivery. See [segment clocks](node-interface.en.md#segment-clocks).
- This specification and the host guarantee host-stage behavior. Nodes do not reimplement these stages or depend on how a stage is implemented.
- The camera aspect ratio frames the input. Aspect ratio choices for nodes such as borders are stored as instance parameters. Each deliverable uses its own [final canvas](node-interface.en.md#output-canvas). Recipes need no separate output dimensions.
- The host can show host stages at the two ends of a route in its editor, apart from nodes. They cannot be dragged into the node sequence.

## Dependencies and upgrades

**Determine the recipe's G4 Level from declared versions and check execution against resolved versions.** Apply the [minimum level rule](g4.en.md#versions-and-unknown-content) to all instances, including disabled ones. Read `g4Level` from each enclosed node manifest. For official nodes, look up the published `g4Level` for the exact ID and version named in the recipe. Keep only `id` and `version` in the reference. Reject a package that understates its required level and identify the offending field or reference. A checker without exact version data must flag the unresolved check for the host to complete. Do not infer the declared version's level from a substitute. If the host also lacks the declared version's metadata, report a missing dependency and suggest an update. There is no evidence of an understated level in that case.

Check the resolved version's G4 Level and ability to run separately. Automatic patches and minor fallback leave the original package and level unchanged. Recompute the minimum from dependencies actually written when repackaging. If a future compatible patch requires a higher level, it raises the recipe level only when the patch is explicitly referenced in a [new revision](#recipe-updates).

**Check compatibility before resolving versions.** Retain published official declaration metadata, including levels, parameters, controls, and wiring constraints. A substitute MUST satisfy [upgrade compatibility](g4.en.md#upgrade-compatibility) directly from the declared version. Whenever the set of built-in candidates changes, recheck every supported published reference, including later maintenance patches, in the order below. Even removing individual patches must leave a compatible version reachable for every such reference. Builds retained solely for recovery do not count as new-task candidates or keep a series available for resolution.

- **Resolve official nodes by ID and version.** A reference to a node with the `ai.oude.node.` prefix has an ID and version and omits the digest. Official definitions are immutable for an ID and version. Resolve in this order:
  1. First select the highest built-in patch within the same `a.b` series that is at least the referenced version. With reference `1.0.0` and available `1.0.3` and `1.1.0`, use `1.0.3`.
  2. If a newer app no longer includes that `a.b` series, choose the highest patch in the nearest higher compatible minor series within the same major. If `1.0.x` is removed and `1.1.2` is available for `1.0.0`, use `1.1.2`. Keep settings and routes and adapt earlier values by [value degradation](#value-degradation).
  3. Never downgrade or cross a major version automatically. An app with only `1.0.0` cannot satisfy a reference to `1.1.0`; an app with only `2.0.0` cannot supply a `1.x` reference. Report the node missing or unsupported and prompt to update. The app checks availability on import and execution. If the tools have the local official node catalog, they can check versions and node declarations. Otherwise the app checks them.
- **Resolve third-party nodes by package identity.** Use the exact enclosed node. Neither a patch nor another package replaces it automatically. Compile the enclosed WGSL for each GPU program. Identify the missing node if it cannot be used. [GPU compilation](node-guide.en.md#gpu-compilation)
- **Manual upgrades.** For the same ID and major version, the editor can offer a verified higher minor version. It also offers higher third-party patches this way. Keep routes and uses. Adapt parameters and shortcuts under [value degradation](#value-degradation). Saving increments the recipe revision and writes the selected version and its applicable package identity into the reference.
- **Same-version variants.** Different package identities with the same node ID and version can coexist locally. Existing recipes retain exact references. When adding an alternative package of the same ID and version to the same recipe, confirm replacement of its existing instances. Commit the replacement and addition only when old parameters and materials can be kept. New parameters use defaults.
- **Task locking.** Tasks include shooting, recording, background processing, saving, and retries. Lock the actual recipe, resolved node versions, and [applicable builds](node-guide.en.md#obtaining-a-platform-program) at acceptance. Until the last task using the recipe finishes, prevent recipe edits and prevent upgrades or deletion of the nodes and builds in use.
- **Recovery across updates.** Use [delivery paths](#conversion-node-bindings) and receipts to skip delivered outputs. Resume delivery of sealed results directly after verifying the files and delivery information. Pending computation MUST use the dependencies and builds locked by the original task. Restore its [checkpoints](node-interface.en.md#state-and-capture) without resolving versions again. If the original execution conditions cannot be verified, retain the task, inputs, and receipts, and report missing or mismatched dependencies. Never silently recompute with a substitute.
- **Viewfinder edits.** When no task uses the recipe, parameter edits take effect on the next frame without starting a new source stream. During a task, the viewfinder continues, and parameters, nodes, and routes stay locked. Keep the viewfinder's resolved node versions and builds stable during use.
- **Live interaction.** Declared runtime interaction, such as water and particles, is available during locked tasks. It does not edit the recipe. [Interaction](#interaction)
- **Major updates.** A new major version retains node identity. Select it manually in the editor, retune the recipe, and save a new revision.
- **Patch activation.** Keep the locked versions while any task uses the recipe. Resolve again when the last task releases it. If a version or build changes, end the old viewfinder session for this recipe, start a [new stream](node-interface.en.md#time-and-seeds) with the new dependencies, and wait for required checkpoints before accepting the next capture. Do not reset on release if dependencies are unchanged. Automatic patch selection and minor fallback determine execution only. They leave the saved recipe and revision unchanged. Resolve `{"package": "node"}` materials against the version that runs. Handle missing materials under [value degradation](#value-degradation). For export, see [Recipe updates](#recipe-updates).
- [Upgrade compatibility](g4.en.md#upgrade-compatibility)

### Value degradation

First validate the original values and [viewfinder shortcuts](#viewfinder-shortcuts) against the declared node version. Reject known bindings that were invalid in that version. Handle missing version information under [dependencies and upgrades](#dependencies-and-upgrades). Only then adapt instance values to a version selected by automatic patch, compatible fallback or manual upgrade. Ignore deleted parameters and supply defaults for added parameters. Clamp numbers to the supported range and round integers. For an unavailable option or single `{"package": "node"}` material, use the new default. Automatic adaptation does not advance the revision.

Match ordinary lists by material reference, removing discontinued `{"package": "node"}` built-ins while preserving the relative order of the remaining items. With explicit `sources`, append new built-ins in declaration order; when `sources` is omitted, do not append newly added built-ins. Recompute `selected` from the previously selected reference and preserve an absent selection. If the selected built-in disappeared, locate the new default selection by reference; if that reference is absent from the list or the default has no selection, clear `selected` (if a list that requires a selection becomes empty or has no valid selection, treat it as incompatible under the next paragraph). For audio timelines, likewise remove discontinued `{"package": "node"}` entries while preserving the order and timing settings of the remaining entries.

Recheck each affected path after adaptation, including retention of user materials, existing materials combined with new settings, dormant wiring, and capacity limits. If this exceeds `list.max`, a LUT falls outside its encoding range, or wiring becomes invalid, do not truncate materials, clear the list, or run the invalid substitute. A failed manual upgrade leaves the original recipe intact. Automatic resolution excludes incompatible candidates and uses the original or a compatible version in the order above. If none is available, report the dependency and specific reason.

If an upgrade removes the target or eligible control of a previously valid shortcut, disable that shortcut and retain its position and slot. If any binding in `instance` or `instancesByUse` becomes invalid, disable the whole shortcut without retargeting it. Leave other shortcuts and delivery unaffected. Forwarding unchanged preserves the original manifest. When saving a reference to the new version, remove any still-invalid shortcuts and keep the remaining order. Write `quickSettings: []` if the original array becomes empty.

## Recipe updates

- **Export the saved revision.** Forward an unchanged import in its original package. Retain saved node references and the declared level for authored, preinstalled, and previously edited recipes as well. Repeated exports of a revision MUST preserve its first shared manifest bytes and package identity, including the cover and materials. If lossless re-export is impossible, retain the original and explain why.
- **Save before rewriting references.** When saving edits, record the actual ID and version adopted for each official node. Enclose the exact referenced third-party nodes. Update settings, materials, and shortcuts and recompute `g4Level`. Runtime selection of a patch or fallback alone never triggers a save. If export requires rewriting references or other saved content, first save the changes under the [revision rules](g4.en.md#recipe-and-original-media-revisions).
- **Number each save once.** Saving updates the same library entry. A changed local creation keeps its ID and increments its revision by 1. The first edit of an imported recipe gets its own share ID and revision 1 with a reference to its source. Keep that share ID on later saves.
- Duplicate to keep a separate recipe with a new ID and revision 1. Include [derivation](g4.en.md#derivation) when duplicating another author's work.
- For a higher incoming revision of the same ID, allow the user to replace an unchanged import. Preserve local edits and offer to save the incoming version as a copy. [Import replacement rules](g4.en.md#import-replacement-rules)

## Interaction

On-image editing via `layout`, `mask`, `crop` or `collage` changes recipe parameters. A single positioning point uses `layout.kind: "point"`. Such edits are unavailable while tasks lock the recipe. Real-time interaction such as water or particles uses declared runtime inputs, remains available during a task, and keeps touch paths out of the recipe. [Controls](node-guide.en.md#parameters-and-controls) · [Runtime inputs and events](node-interface.en.md#runtime-inputs-and-events)

### Capture mode on selection

When the user explicitly selects a recipe in the camera, the host checks [enabled delivery uses](#enabling-delivery-uses), viewfinder support, acquisition and automatic delivery to determine available capture modes. Recipes have no separate field for this.

| Available capture modes | Camera behavior |
| --- | --- |
| Include the current mode | Keep the current mode. |
| At least one, excluding the current mode | The default camera checks Photo, Live Photo, then Video. A [custom camera](camera-guide.en.md) checks `captureModes` in order. Use the first mode supported by the body, recipe and device. |
| None | Disable selection and retain the active combination. Editing the active recipe must leave a compatible mode. For recovery and updates see [enabling delivery uses](#enabling-delivery-uses). |

Use the native capture interface for specialized controls such as dual or segmented capture only when a compatible mode exists. Never redirect a shutter request to a different combination.

The input determines the capture mode. For example, a long exposure can record video and deliver one photo. A painting recipe can start from one photo and also produce a video of the painting process.

- **Trigger.** Apply this rule once when the user explicitly chooses a camera recipe from a cover, chooses to use it on save, or explicitly imports and uses it. An import-only action applies a new recipe automatically only if it supports capture in the current mode. On startup, resume, or an update to the active recipe, use the order above if the previous mode is unavailable. Browsing and workspace selection keep the current mode.
- **Manual mode changes.** The user can select another available mode whenever the host allows it, and the recipe then uses that mode's routes. If the host accepts a manual mode change before the automatic switch takes effect, prepare the selected recipe in the manually chosen mode. Selecting a recipe that supports capture in the current mode, or selecting Original, keeps the last successfully applied mode. Discard a pending mode superseded by a later selection. On restart, restore only a successfully applied recipe selection.
- **Activation.** Apply the recipe and target mode together once the viewfinder and capture are ready in that mode. Capture requires a separate shutter press. Observe the camera's restrictions during capture and countdowns. An on-screen or hardware shutter press may wait only for the complete recipe and mode combination visibly presented at the time of the press. Discard the request if the combination has yet to be fully presented, the selection fails, or a newer choice supersedes it. Capture source and format may fall back within the same mode. If the target mode ultimately fails to prepare, restore the previous recipe and mode and show the reason.
- **Switch confirmation.** When an automatic switch changes the mode successfully, the host names the active mode in the current interface language. Show this confirmation before any applicable [first-use viewfinder hint](#first-use-viewfinder-hint).

### Enabling delivery uses

Each delivery use requires its own `enabled` flag. Declare all three, even if they share a route. Newly created recipes start with all three enabled. At least one must be enabled. Every enabled use must have a structurally valid path to each selected result. Disabling a use makes it unavailable to both camera and workspace while preserving its connections and selections. Offer a camera mode only if the device can run the viewfinder, capture the input and automatically deliver all selected results. After an update, keep the current mode if available. Otherwise switch modes as specified above and notify the user. If no mode is available, switch to the Original recipe. Previously accepted tasks keep their frozen recipe, resolved dependencies, inputs and settings.

### Editing input exclusions

Start with the original. Match its exact type, source and pairing. A Live Photo must match `uses.motionPhoto`. Never substitute `uses.video`. The verified motion clip determines `sources`, `bySource` and the clock. Decode the still according to its own source. If the branch cannot align reference domain, geometry and state, the use is unavailable. Never use `system` to bypass missing Log decoding support. One original cannot substitute for multiple required live inputs. In both the recipe editor and workspace, when adding, rewiring, switching or adjusting, check upstream, downstream, shared paths and outputs. Exclude only provably inapplicable options. Zero defaults or absent faces do not disqualify a node. On failure identify the location and retain the last valid result. Workspace edits affect only the work copy and selected deliveries. They never modify or create public recipes.

### First-use viewfinder hint

A recipe can provide one sentence of capture advice or an action through `firstUseHint`. For multi-frame photo recipes the hint appears only in photo mode; otherwise it applies to all capture modes. The field references a localized key following the [G4 language selection and fallback rules](g4.en.md#localization). Provide one plain-text line with 1–80 Unicode scalar values after trimming whitespace. The host decides when and where it appears and deduplicates it as a viewfinder overlay.

## Recipe package format

### Directory layout

```text
manifest.json                required: identity, strings, instances, routes, uses, inventory
nodes/<node-id>/<version>/   portable files of non-official dependencies
materials/                   recipe LUTs, images, fonts, audio, and other materials
localizations/               localized strings
media/cover.jpg              required recipe cover
licenses/                    licenses and credits
```

- One node ID and version has exactly one package identity in a recipe, across all instances and routes. Store one copy under `nodes/`, such as `nodes/com.example.my-glow/1.0.0/`. Store instance parameters in the recipe manifest.
- Reference official nodes only by manifest entry. Reject the whole recipe if a directory under `nodes/` starts with `ai.oude.node.`.
- Each enclosed node directory is its unpacked portable `.g4n` content. After stripping `nodes/<node ID>/<version>/`, each node path still has a 255-byte limit. Nodes may include different or multiple platform targets. Check each target independently. Include source for each GPU program in `shaders/`. Omit the directory if there are no GPU programs. SHA-256 of that directory's `manifest.json` identifies the node package. The app excludes builds on export. Validate any enclosed `builds/` under the same [platform build rules](node-guide.en.md#platform-builds) as standalone nodes. Never load these builds. [Node package format](node-guide.en.md#node-package-format)
- Exclude the recipe's root manifest from its `files`. Include each enclosed node's manifest and other portable files.
- When an export would exceed the [size limits](g4.en.md#size-limits), reject it and identify the largest nodes and materials.
- Each third-party instance's referenced ID, version, and digest MUST match its directory. Every enclosed node MUST be referenced.

### `manifest.json`

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | Yes | `ai.oude.recipe` |
| `g4Level` | Yes | Minimum G4 Level required to read and run this recipe. Use the integer `2` for this specification. G4 Level 2 covers `quickSettings`, `dualCamera`, `segmentedCapture`, system fonts, audio materials, and [conversion nodes](#conversion-node-bindings). Cover the features used, all enclosed nodes and the official node versions named in the manifest. See [Versions and unknown content](g4.en.md#versions-and-unknown-content) and [dependencies and upgrades](#dependencies-and-upgrades). |
| `id` | Yes | Randomly generated lowercase UUIDv4 assigned at creation. [ID format](g4.en.md#id-format) |
| `version` | Yes | Revision. [Revision rules](g4.en.md#recipe-and-original-media-revisions) |
| `derivedFrom` | No | [Derivation chain](g4.en.md#derivation) |
| `category` | Yes | [Primary category key](#recipe-categories) |
| `tags` | No | Free-form author tags as a string array, kept in the original language |
| `defaultLanguage`, `title`, `description`, `localizations` | Yes | Default language, title and description keys, and language file map. [G4 localization](g4.en.md#localization) |
| `firstUseHint` | No | Localization key for the [first-use viewfinder hint](#first-use-viewfinder-hint) |
| `author` | No | [Author](g4.en.md#author) |
| `seed` | Yes | Base random seed, an integer from 0 to 4,294,967,295. [Time and seeds](node-interface.en.md#time-and-seeds) |
| `nodes` | Yes | 0–256 instances including disabled ones. Connect every instance. Unfinished wiring is draft-only. |
| `quickSettings` | No | Up to sixteen [viewfinder shortcuts](#viewfinder-shortcuts), including dual-camera and segmented layouts, in display order. Guidance for authors is to prioritize frequently used controls |
| `dualCamera`, `segmentedCapture` | No | Mutually exclusive [host capture](#host-capture) objects |
| `routes` | Yes | Array of 1–8 routes. Count a shared route once. |
| `uses` | Yes | Bindings from uses to routes |
| `cover` | Yes | `media/cover.jpg` |
| `license` | Yes | License file path |
| `files` | Yes | `bytes` and `sha256` of files in the [recipe inventory](#directory-layout) |

Instance and route IDs are unique within their respective sets and match `[a-z][a-z0-9-]{0,63}`. Keep instance IDs through rearrangement and round trips so traversal order cannot change [frame seeds](node-interface.en.md#time-and-seeds).

#### Inputs and outputs

Each use has independent `sources`. Only `uses.photo` accepts `rawDevelopment`. Write `rawDevelopmentEnabled: false` only when `rawDevelopment` is present and disabled (never `true`, and never without `rawDevelopment`). Omission enables it. Retain valid branches, development settings and materials even when a source or use is disabled.

Ordinary photos and frames are baseline sources. The photo viewfinder uses the standard frame from the same capture session. Live Photo and video select the first source supported by the lens in the [current use's priority list](#use-bindings). The viewfinder shares the actual recording source. The list can fall back to `system` when the preferred source is unavailable.

Sources describe media properties. The app decodes them into the [working color encoding](node-guide.en.md#color-and-precision) before passing them to a node.

| Source | Meaning | Examples | Decode into the working color encoding |
| --- | --- | --- | --- |
| `system` | System-processed photos or motion frames | HEIC, JPEG, standard video, imported HDR video | Convert using embedded color information. For SDR, take the SDR base of a gain-map photo or map a PQ/HLG photo or an imported PQ/HLG video to SDR; treat an imported video without color information as sRGB. For a single HDR photo, expand source highlights using the gain map from the same original. |
| `raw` | Sensor RAW | Bayer DNG | The app demosaics and develops. |
| `linear-raw` | Already demosaiced linear RAW | Apple ProRAW, Samsung Expert RAW | Keep the original's baseline exposure and white balance and apply the selected policy to produce the working image. |
| `log` | Log-encoded video | Apple Log and other vendor curves | Use metadata to determine and invert the actual curve. If the curve is unknown, the source cannot be treated as `log`. |

**HDR in an ordinary single photo.** If no effect node runs for that capture, the host preserves the original HDR luminance and color, then crops, resizes, converts gamut, and caps peaks for delivery. Disabled nodes, parameter pass-through, and bypass caused by missing inputs may all lead to this path. If an effect runs, the host anchors midtones to SDR and supplies source highlights to a qualifying HDR photo plan. [Source highlight declaration](node-guide.en.md#source-highlight-declaration)

**RAW photo development.** Write a nonempty `rawDevelopment` object with keys from the supported `raw` or `linear-raw` sources. Each contains both entries in the following shape: `{"basePolicy":"custom","overrides":{}}`. Any undeclared RAW source uses system development. Each source starts from its own baseline exposure and white balance. Ordinary photos, viewfinder frames, and motion clips keep their own decoding behavior.

If the author disables recipe RAW development, retain every configured RAW source's settings—including temporarily disabled sources and system-default sources with empty overrides—and export `"rawDevelopmentEnabled":false`. Restore that switch on import. While disabled, use default decoding for all RAW sources. Restore the saved settings when re-enabled.

- `system` starts from the decoder's defaults for the original. Unspecified overrides keep those defaults.
- `custom` starts from neutral development. Turn off global tone gain, local tone, sharpening, extra detail, noise reduction, and decoder gamut mapping by default. Set shadow bias and additional dynamic-range gain to zero and use highlight recovery when supported. `overrides` can be empty. Both policies decode RAW at full quality.

| Optional override | Meaning and range |
| --- | --- |
| `exposure` | Compensation relative to decoded exposure, −2 to +2 EV |
| `tone` | Absolute development tone-curve strength, 0 to 1 |
| `shadow` | Shadow gain offset from −1 to +1. Relative to original default gain for `system` and to 1 for `custom`. Clamp the resulting gain to 0–2. |
| `localTone`, `sharpness`, `noiseReduction` | Local tone, sharpening, and noise reduction. For `system`, the relative setting is −1 to +1, with negative values interpolating toward 0 and positive values toward 1. For `custom`, the strength is absolute from 0 to 1. |

All overrides are finite. Report any requested policy or nonzero override that the selected decoder cannot apply.

**Reference domains and automatic bridging.** The input is `scene` for `log` and for `raw` or `linear-raw` with custom development enabled (the corresponding `basePolicy` is `"custom"` and `rawDevelopmentEnabled` is not `false`). Ordinary `system` inputs and system RAW development start in `display`; stand-in `system` inputs start in `scene` as specified below. A `scene` input is scene-referred and has unmapped dynamic range.

For each delivery path's actual input source, the host derives the domain along enabled, non-pass-through nodes and inserts the [standard reference-domain bridge](node-interface.en.md#reference-domain-bridging) when needed. Node rules for `colorDomain` are in the [node manifest](node-guide.en.md#manifestjson).

- Use inverse bridging (`display → scene`) ahead of a scene-referred node when the upstream result is display-referred, for example before a Log-to-display LUT on a system input.
- Use forward bridging (`scene → display`) ahead of a display-referred node when the upstream result is scene-referred, for example before Curves, Tone, a Display P3 LUT, Makeup, Border, or other display-calibrated effects.
- An output declaration of `preserve` retains the actual input domain after any bridge immediately before the node. Otherwise use the stated `scene` or `display` output. A Log-to-P3 LUT, film node, or custom output display transform that already outputs `display` takes responsibility for the transition.
- Derive conversion nodes per outlet: a same-type `from: "input"` pass-through outlet preserves the upstream reference domain and HDR eligibility, while a planned outlet follows the [node's color reference domain rules](node-guide.en.md#color-reference-domain), including inference from LUT `encodings` when `colorDomain` is omitted, and downstream `after` and `next` continue along their own paths. Reference domain and HDR delivery are evaluated independently (for example, long exposure may accumulate in linear `scene` domain before final forward bridging to SDR, and generating a parallel SDR conversion deliverable never strips HDR from a pass-through photo outlet).
- If the last active node or conversion outlet leaves the delivery path in `scene`, bridge forward before delivery. Delivered output is display-referred.
- If a node reads `recipe.input` or a planned conversion outlet reads `secondary: "reference"` (`conversion.1`) and the segment input is in a different domain from the node input, bridge the reference input to the node's domain before binding it. When the editor displays an intermediate `scene` node, bridge its display copy once with `headroom = 1.0`. Downstream processing still receives the original intermediate.
- A cross-domain LUT node (whose input and output encodings belong to different reference domains, one `scene` and one `display`) with an intensity blend parameter retains its output reference domain even at partial strength: the strength mixes between the host's standard bridge and the LUT result, with strength 0 producing the standard bridge (therefore strength 0 must not declare `bypassWhen`).

**Stand-in input.** When a `system` image stands in for `log` or custom RAW entering the node sequence, the host applies an inverse tone curve at entry to reconstruct a scene-referred input, and the route entry domain starts in `scene` (ordinary `system` inputs start in `display`). For a `system` single photo with expanded HDR source highlights, the same stand-in formula runs on both the SDR base pass and the highlight pass (for `n > 1.0`, `c = 1.0`, scaling super-white highlights linearly by the constant gain `mapped(1.0)` so both passes share the same midtone anchor). The `capture.source` runtime input always reports the actual capture source.

- **Trigger.** When Live Photo or video (including its viewfinder) runs `system` with `log` ahead of `system` in that use’s effective `sources`, apply the Log stand-in (`t = 0`, `e = 0`). For the photo viewfinder, check the active RAW source when the photo source is RAW; otherwise (and for `system` photo capture) check the first RAW source (`raw` or `linear-raw`) ordered before `system` in `uses.photo.sources`. Apply the RAW stand-in only when `rawDevelopmentEnabled` is not `false` and that source has `basePolicy: "custom"`, taking `t = clamp(overrides.tone, 0, 1)` (default `0`) and `e = overrides.exposure` (default `0`).
- **Inverse tone formula.** Unpremultiply each premultiplied extended linear Rec.2020/D65 entry pixel to `(R, G, B, A)` and compute Rec.2020 luminance `n = 0.2627002120 R + 0.6779980715 G + 0.0593017165 B`. If `n ≤ 1e-7`, output `(0, 0, 0, A)`. Otherwise set `c = min(n, 1.0)`, evaluate the SDR inverse tone curve of the [standard reference-domain bridge](node-interface.en.md#reference-domain-bridging) without gamut decompression: `r = (c / 1.1606245040893555)^(1 / 1.597391128540039)` and `g = min(0.3980770409107208 * r / max(1 - r, 1e-6), 4.072935104370117)`, compute `mapped = ((1 - t) * g + t * c) * 2^e`, multiply unpremultiplied `RGB` by `mapped / c`, and re-premultiply by `A`.

#### Node instances

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | Yes | Instance ID |
| `node` | Yes | Enclosed node: exact `{id, version, digest}` matching `nodes/<id>/<version>/`. Official node: `{id, version}` only, resolved from the app. |
| `parameters` | Yes | The instance's values as specified below |
| `enabled` | No | Default `true`. With `false`, a processing instance passes image through and disables all of its [audio output](node-interface.en.md#audio-output), and an assistance instance disables both its overlay and its audio. A conversion instance must not set `enabled: false`. |
| `position` | No | Editor canvas position `[x, y]`. Both coordinates are finite and in the inclusive interval from −100000 to 100000. |

- Write every instance parameter for the node version, except node-selected [indexed materials](node-guide.en.md#parameters-and-controls), which the node defines. Retain the selecting `choice` or `integer` parameter.
- A material value `{"package": "recipe", "path": …}` resolves from the recipe root and `{"package": "node", "path": …}` from the node root. A font parameter may also use the system font `{"system":"<weight>"}` and an audio parameter may use the literal `"none"` for silence. System fonts, `"none"` audio values, and audio file overrides all require `g4Level` of at least `2` in the recipe. Custom audio files in the recipe package follow the same format and decoding validation as node packages. [Text](node-interface.en.md#text) · [Audio output](node-interface.en.md#audio-output)
- Use `"unselected"` for an unselected image. Imported images and extracted frames use `{"package":"recipe","path":"materials/…"}` and include the actual picture. With explicit [material sources](node-guide.en.md#material-sources), use only the declared built-in candidates for `node` references. A node-only slot cannot import recipe materials.
- In G4 Level 2, single recipe image references (`"package": "recipe"`) listed in the [collage definition](node-guide.en.md#collage-controls) `definition.collage.photos` array may add `clip`. Example: `{"package":"recipe","path":"materials/frame.jpg","clip":{"path":"materials/take.mov","kind":"video","duration":5,"playback":"parallel"}}`. The outer image is the first frame. All four clip fields are required. Include both files in the manifest. The movie must be a self-contained MOV directly under `materials/`, trimmed to the selection, free of location metadata and at most 64 MiB. Positive `duration` is the actual length in seconds. Use `kind` of `video` (up to 86400 s) or `livePhoto` (in collage cells, up to 3 s with 1 ms tolerance). All dynamic cells share one `playback` value: `parallel` (muted), `sequential` (original sound) or `sequentialMuted`.
  - Import checks for a single video track, self-contained references and first-frame decoding. The absolute differences between the declared duration and both the movie duration and the video track end, and between the track start and zero, must each be strictly less than 0.05 seconds. Newly generated share packages keep only collage materials used by the current template. Muting affects playback and delivery. Clips may still contain original audio.
- A selected `media: "image"` stores a still image reference. Selected `motionPhoto` and `video` parameters require an outer `"package": "recipe"` reference carrying the first frame and a silent MOV with `playback: "hold"` and `clip.kind` of `"livePhoto"` and `"video"`, respectively. For `motionPhoto`, a clip trimmed from a video in the picker is at most 3 seconds long, while a native Live Photo retains its actual paired duration (package validation allows positive duration up to 86400 s, which may exceed 3 seconds). Both use the playback and capacity rules below and store `"unselected"` when empty.

- These two motion slots apply the same size, track, duration and privacy checks, and reject audio tracks. The viewfinder and photos show the first frame. Video and the motion part of Live Photos use the main clock, hold the final frame of a short clip and stop at the end of the input. The main duration, audio and pairing stay unchanged. For Live Photo and video, enabled instances on each source branch may use at most 8 distinct clips with `playback: "hold"` simultaneously. References sharing a path share a reader. Effects after a dynamic conversion output require static materials.
- For PNG `lut3d`, supply the full `layout` even if the node default has a layout. The extension MUST be in its `accept`. Omit `layout` for `.cube` and other materials. [PNG LUT layouts and validation](node-interface.en.md#png-lut-layouts)
- A [material list](node-guide.en.md#material-lists) parameter value is `{"items": […], "selected": <index>}` and requires `g4Level` of at least `2` in the recipe, for example `{"items": [{"package": "node", "path": "materials/meow_soft.m4a"}, {"package": "recipe", "path": "materials/<digest>.m4a", "name": "Purr"}], "selected": 1}`.
  - Each entry uses the single reference form above, never `"none"` or `"unselected"`. For an ordinary list with explicit `sources`, keep every built-in candidate when changing selection or reordering.
  - Each entry may include `name`, a user-entered display name: 1–64 Unicode scalars after trimming leading and trailing whitespace, with no `Cc` control characters, preserved as written and never translated. The app displays `name` if present, otherwise the `title` of the same file in the node's default entries, otherwise the localized system font label for a system font or the entry number for other materials.
  - The entry count does not exceed the node's `list.max`. Ordinary lists require distinct references. Audio timelines may reuse a material. `selected` follows the same rules as the node default.
  - An [audio timeline](node-guide.en.md#audio-timeline) value omits `selected`. Each entry may also write `in`, `out`, `at`, `volume`, and `loop`, for example `{"items": [{"package": "recipe", "path": "materials/<digest>.m4a", "name": "Intro", "in": 12.5, "out": 40, "at": 2, "volume": 80, "loop": false}]}`. `in` and `out` are finite seconds within the audio file, with `0 ≤ in < out ≤ effective decoded duration` (after trimming encoder priming and padding). `at` is the finite second in the deliverable where the entry starts sounding, within `0…86400`. Round sample frames under the [track runtime rules](node-interface.en.md#track-runtime-rules). Entries that round to an empty selection or start at or after the end of the deliverable affect neither the mix nor original audio gain. `volume` is an integer in 0–100, and `loop` is a boolean. Omitted fields take the fixed protocol defaults (`in = 0`, `out = effective decoded duration`, `at = 0`, `volume = 100`, `loop = true`). The same file may appear in several entries, which are told apart by index.
  - The `.g4r` format permits authorized `package: "recipe"` audio files in audio timelines. When the app generates a new share package from a local recipe, it strips user-imported personal audio by default and keeps only timeline entries from the node package. [Forwarding an unmodified imported recipe](g4.en.md#import-and-export) preserves the original package.
- Keep unconnected instances in drafts only. Trace all references from `uses` through the viewfinder route, capture assistance, routes, source branches and nested outlets, including disabled uses and sources and unselected outlets. Reject an unreferenced route or instance at its key.

#### Host capture

`dualCamera` combines synchronized images from the physical front and back cameras. `segmentedCapture` combines photos or clips captured one cell at a time. Both apply to viewfinder, photo, Live Photo and video. A capture method is unavailable without the required host capabilities.

Dual capture, segmented capture and focus bracketing are mutually exclusive. When any of these three modes is configured, all three delivery uses must resolve solely to `system` with no RAW development settings or `bySource`. Neither `dualCamera` nor `segmentedCapture` may be combined with [conversion node bindings](#conversion-node-bindings). For dual capture, use the active primary camera. When none is configured, select sources under ordinary capture rules.

| `dualCamera` field | Values |
| --- | --- |
| `cameras` | Required. `"front-back"` |
| `framing` | Optional composite canvas aspect ratio. Accepts `"4:3"`, `"16:9"`, or `"1:1"`. An explicit value overrides fixed body framing and personal preferences. Otherwise use fixed body framing when present, then the camera preference. Use the same composite canvas for preview and delivery without a second crop. |
| `layout` | `"pip"` (default, picture-in-picture), `"split-vertical"` (top/bottom), `"split-vertical-reversed"` (bottom/top), `"split-horizontal"` (left/right), `"split-horizontal-reversed"` (right/left), `"split-diagonal"` (diagonal split), `"split-diagonal-reversed"` (swapped diagonal split), or `"double-exposure"`. Split positions list the primary view first. Double exposure crops each view to fill the canvas and blends them in the linear working space using `doubleExposure.blend` |
| `pip` | Optional object. `center` is a pair of normalized 0–1 coordinates measured from the top left and defaults to `[0.76, 0.78]`. `size` is the inset short edge as a fraction of the canvas short edge, 0.22–0.50, default 0.32. `aspect` is `"follow"` (default, matches the canvas), `"3:4"`, `"4:3"`, `"1:1"`, `"9:16"`, or `"16:9"`. `cornerRadius` is a fraction of the inset short edge, 0–0.25, default 0.10. `border` is `"white"` (default), `"black"`, or `"none"` |
| `split` | Optional object. Defaults are 0.08 for `gap` and `cornerRadius`, `gap` for `margin`, 0 for `innerShadow` and 30° for `slantAngle`. `margin` is the outer canvas margin as a fraction of the canvas short edge (0–0.16); `gap` is the cell spacing as a fraction of the canvas short edge (0–0.16); `cornerRadius` is the cell corner radius as a fraction of a cell's short edge (0–0.25); `innerShadow` is the recessed mat inner shadow strength (0–1, active when margin or gap > 0); `slantAngle` is the diagonal cut angle (−60° to 60° inclusive); `backdrop` is the unified backdrop object (solid/pattern/image, default white) |
| `doubleExposure` | Optional object. `blend` selects the double-exposure blend mode: `"screen"` (default), `"average"`, `"lighten"`, or `"darken"` |

| `segmentedCapture` field | Values |
| --- | --- |
| `template` | Required. `"2-vertical"`, `"2-horizontal"`, `"3-strip"`, `"4-grid"`, `"4-strip"`, `"slant-duo"`, `"slant-v-trio"`, `"slant-strip-trio"`, `"slant-manga-quad"`, or `"slant-cross-quad"` |
| `margin` | Outer canvas margin as a fraction of the canvas short edge, 0–0.16. Falls back to `gap` when omitted (0.08 when both are omitted). |
| `gap` | Cell-to-cell gutter spacing as a fraction of the canvas short edge, 0–0.16. Omission uses 0.08. |
| `cornerRadius` | Corner radius as a fraction of a cell's short edge, 0–0.25. Omission uses 0.08. |
| `innerShadow` | Recessed mat inner shadow strength, 0–1. Omission uses 0 (disabled). Active when margin or gap is greater than zero. |
| `slantAngle` | Optional. Slant angle for slanted templates, −60° to 60° inclusive. Defaults to 30°. |
| `backdrop` | Optional unified backdrop object (solid/pattern/image, default white) |
| `videoPlayback` | Video only. `"parallel"` (default) plays all cells together, loops shorter clips, and delivers a silent movie. `"sequential"` retains the layout and plays one cell at a time in capture order with its microphone audio. Waiting cells hold their first frames, and completed cells hold their last frames. Live Photo ignores this field: each cell records a silent motion clip; offline compositing aligns every cell's first frame to `t = 0` and plays captured cells in parallel for the longest captured duration (looping shorter clips, showing the backdrop in uncaptured cells, with no audio track) while compositing the paired still from each cell's key frame. |

#### Capture backdrop

`segmentedCapture.backdrop` and `dualCamera.split.backdrop` use the same object. Omission follows the capture settings' defaults above.

| Field | Values |
| --- | --- |
| `kind` | `"solid"` (default), `"pattern"`, or `"image"` |
| `pattern` | Pattern key, default `"cotton"`. Allowed keys are `cotton`, `watercolor`, `linen`, `grid`, `dots`, `pinstripe`, `gingham`, `checker`, `herringbone`, `diamond`, `terrazzo`, `polka`, `dalmatian`, `daisy`, `blossom`, and `botanical`. |
| `color` | Three nonlinear sRGB components `[r,g,b]` in 0–1, default `[1,1,1]`. |
| `image` | Selected images use `{"package":"recipe","path":"materials/…"}` with extension `.png`, `.jpg`, `.jpeg`, or `.webp` and travel with the recipe. Omit `image` when no image is selected. Reject explicit `null` under the [manifest rules](g4.en.md#manifest). |

Import verifies that the bundled backdrop image can be decoded. The host scales and crops the centered image to cover the canvas and composites transparent areas over the base color. With no image selected, an image backdrop displays the base color. A recipe may retain its image when the backdrop kind changes.

#### Viewfinder shortcuts

Each recipe declares **0–16** entries in a single ordered `quickSettings` array. Array membership selects an entry and array order controls its position. Capture modes using the same node instance share its shortcut and alias. Omitting the array leaves the recipe without an author configuration. An empty array explicitly clears it. When the array is omitted and the recipe uses dual-camera or segmented capture, the host provides the matching layout entry by default.

```json
{
  "quickSettings": [
    {
      "title": "quick.grain",
      "instance": "film",
      "parameter": "grain"
    },
    {
      "instance": "border",
      "parameter": "style"
    }
  ]
}
```

- Include `title` only for an explicit alias. It names a key in the default-language file. Each supplied translation must contain 1–100 Unicode scalars after trimming whitespace and contain no `Cc` control characters. Omit the field to inherit the localized control name, node name for enable switches, or property name for capture and assistance properties. Retain existing explicit labels and translations until the author clears them. [G4 localization](g4.en.md#localization)
- Bind a reachable node via `instance` and exactly one of `parameter` or `property`. Bind only parameters with an eligible control. Adjust subordinate parameters of composite controls (`layout`, `mask`, `collage`, `backdrop`, `adjustment`) through their primary control. `crop` controls and motion material slots declaring `media: "motionPhoto"` or `"video"` cannot be bound in `quickSettings` (edit them in node settings). `"property":"enabled"` enables or disables a processing node instance only (never a conversion or assistance instance). It does not change `enabled` on a delivery use.
- For an assistance instance with `definition.overlay`, bind `poseSelect`, `poseOpacity`, or, with at least two images, `poseRandom`. For example, `{"instance":"guide","property":"poseRandom"}` counts as one authored entry. Overlay actions and values apply to the viewfinder session. `poseOpacity` binds opacity. A transparency control uses the [overlay conversion](node-guide.en.md#capture-assistance).
- Host targets take `property` and an optional title. `durationSeconds` requires timed capture, `dualCameraLayout` dual capture and `segmentTemplate` segmented capture. No endpoint ID. Each host `property` may appear at most once.
- [Skip](g4.en.md#versions-and-unknown-content) only unknown `property` values. Retain their order and slots. Never restore defaults when every item was skipped. Reject invalid known bindings and unrecognized fields against the declared version. For valid shortcuts affected by an upgrade, apply [value degradation](#value-degradation).
- Optional nonempty `instancesByUse` maps `photo`, `motionPhoto`, or `video` to another reachable node instance with the same node ID and version. Omitted modes use `instance`. One shortcut occupies one slot. Default targets and effective targets in each mode must be unique by instance and parameter or property.
- Determine shortcut eligibility using the effective control after [fallback](g4.en.md#versions-and-unknown-content). Inherit visibility conditions, ranges, options and material requirements. Use a toggle for `enabled`. The viewfinder supports sliders, toggles, choices, color, curves, text, photos, files, layouts, masks, collages and standalone backdrops. Bind only the primary parameter for a collage or backdrop. Confirm short text in a system dialog. Layout and mask shortcuts bind the primary parameter. Read related parameters from `control.layout` or `control.mask`. Single anchors and masks use numeric editing when the viewfinder cannot reliably map node-input coordinates. Material `kind` distinguishes a user photo from a file.
- Bind only the selector for a `control.adjustment` panel. Its child curves and sliders cannot be bound separately. Standalone `curve` parameters can be bound directly. A color shortcut with `control.original` manages its flag and fixed color together.
- When a `picker` shortcut links to a node's `kind: "event"` audio entry with `"control"` in `on` (targeting its indexed material's `index` parameter), switching an option plays immediately and saves as usual, while **re-tapping the currently selected option replays immediately** without modifying the parameter, saving a new revision, or blocking on background render task locks. A `file` shortcut for a single `kind: "audio"` material expands a compact action row (play preview, replace audio, restore default, and mute/clear when audio is set; or select audio, plus restore/unmute when the node provides a built-in default, when set to `"none"`) instead of opening the system file picker directly. [Audio output](node-interface.en.md#audio-output)
- Expand a [material list](node-guide.en.md#material-lists) to show its entries and an action to add one. Tapping an ordinary list entry selects it. Audio follows the [playback rules](node-guide.en.md#audio). A tap selects and previews a single-choice entry but only previews a pool entry. Neither advances cycle or random state. The event play button uses `pick`. A direct playback list for capture assistance has one shortcut. It opens silently. Tapping a sound plays it, keeps the list open and leaves the saved selection unchanged. During recording, users can play existing sounds but cannot edit the list. Other lists linked only to `on: ["control"]` events play by `pick` when the shortcut is tapped and have a separate action to expand. Edit audio timelines entry by entry without converting them to single selection.
- Authors SHOULD NOT expose the option that defines the recipe's name as a shortcut, so the result stays consistent with the name. For example, a recipe named after a film stock SHOULD NOT expose the film stock; a recipe where the stock is only a secondary style option may.
- Resolve eligibility from `uses`, the actual input source, and each mode's viewfinder and delivery branches. A border used only on the photo delivery branch is eligible in photo mode. Its open control indicates that changes apply after capture. Assistance follows the active viewfinder route, and timed capture follows the video acquisition binding. The host derives the sharing scope, prompts and visibility conditions. Keep these out of the shortcut declaration. A shortcut may enable a disabled processing node instance if the resulting configuration is valid.
- The editor presents up to three levels of conditions. Selecting a descendant adds its ancestors together if they fit in the sixteen slots. The viewfinder requires every ancestor condition to match. Keep valid shortcuts that bind a conditional parameter alone. Evaluate them against actual node values and retain their original bindings, order, and slot count.

#### Routes

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | Yes | Route ID |
| `nodes` | Yes | Instance IDs in execution order. An empty sequence passes through. |
| `bySource` | No | Maps source names to complete replacement sequences, including retained disabled sources. Use `nodes` where no override exists. |
| `assist` | No | ID of the [capture assistance](node-guide.en.md#capture-assistance) instance attached to this route. At most one. Only for the viewfinder route of a use. |

The app labels routes by their uses. No route title is stored. Routes may share instances. An instance occurs only once in a sequence.

At most one `assist` instance per viewfinder route. When shared with delivery, only the processing sequence executes for delivery. Assistance never appears in a sequence, source branch or output.

For each source, a processing sequence allows at most 16 node instances, including disabled instances and excluding the separate capture assistance node. The input, output, and RAW development are provided by the host and take no route or package slot. The default and each `bySource` sequence are counted separately. If no branch applies, count the selected default sequence. Per source, each motion delivery route (Live Photo or video) allows at most one duration-changing [motion collage](node-guide.en.md#collage-controls).

For each source, all node instances in a route sequence and its `assist` may declare at most **4** [`definition.audio`](node-guide.en.md#audio) entries in total (validated statically on import and save, including disabled instances). `event` playback uses the current capture mode’s viewfinder route. Tracks follow the actual delivery path for video or Live Photo. Audio-only processing nodes may appear on shared routes.

#### Use bindings

Each of `uses.photo`, `uses.motionPhoto` and `uses.video` requires a boolean `enabled` and a main route ID `route`. Optional fields are `preview`, `sources` and `conversion`. Photo also permits RAW development settings and `acquisition`. Video also permits `acquisition`. If `preview` is omitted, the viewfinder uses the main route for this use. An empty sequence passes the input through. Validate all routes, references and types even for disabled uses.

`sources` defaults to `["system"]`. An explicit ordered list must contain `system` without duplicates. Photo may add `raw` and `linear-raw`; both moving uses may add `log`. Capture uses the first available source. The photo viewfinder uses the system source. Match an imported original by its actual source, rejecting disabled sources. Disabling development alone never changes the source.

The optional `uses.photo.acquisition` accepts these combinations.

| `mode` | Parameters | Host behavior |
| --- | --- | --- |
| `single` | None | Use the photo source and apply source-appropriate development for RAW. |
| `focus-bracket` | `shots` is 3 or 5 | Focus stacking. |

Focus bracketing follows the [host capture restrictions](#host-capture).

Video capture optionally declares `uses.video.acquisition: {"durationSeconds": 6}`. Use 3–15 seconds in 0.5-second increments. The clock starts at the first accepted source frame. Ordinary timed recordings can be stopped early. If the timed route delivers a single synthesized photo aligned to the first frame, as in Light Trails, one shutter press waits for steadiness and captures the configured duration. Further presses during that take are ignored. Omit the field for manual recording. Imported media uses its own timeline.

#### Conversion node bindings

`conversion` and `next.<outlet ID>` use the same binding structure. The required `instance` must reference an enabled conversion node instance. The required `outputs` array lists distinct outlet IDs for this input in order and cannot be empty. Omit the entire binding to deliver directly. Optional `after` and `next` are nonempty objects keyed by declared outlet IDs at this level. Each `after.<outlet ID>` is a nonempty array of stateless processing instance IDs in execution order, as in `{"after":{"result":["frame"]}}`.

1. Run each selected outlet, then its optional `after` sequence of stateless processing nodes applicable to that outlet's media type. This sequence must be ordered and nonempty. Apply at most one `next` to the resulting media type. Deliver only final results. To retain an intermediate result, select a parallel `from: "input"` outlet. Apply any required watermark once per final result.
2. Check wiring only for outlets referenced by the recipe at each binding. Take the union of the IDs in `outputs` and the keys of `after` and `next`, counting each ID once at this binding. Validate connections, media, resources and limits for any `after` or `next` retained on a deselected outlet. Allocate no execution resources to inactive branches. Exclude unreferenced outlets, including those added by an upgrade, from recipe wiring checks and counts. Validate the full node against G4N independently.
3. Check each delivery use separately for each source valid for that use (`system`, `raw`, and `linear-raw` for photo; `system` and `log` for Live Photo and video), including the saved wiring of disabled uses and sources, without pairing another use's `bySource` branch with this use's conversion. For each referenced outlet, follow `next` if present. Otherwise count one terminal path. A main route without conversion counts as one path. Allow at most **32** terminal paths including inactive branches. At most **8** final results may be selected, counting only paths whose outlet appears in `outputs` at every level. Count only at the leaves. Reject as soon as a limit is exceeded and identify the exact path, such as `uses.video.conversion.next.result.instance`.
4. Count processing, conversion and `after` instances from the main route along each path, including disabled instances. Allow at most **16** instances per path with no repetition. Exclude capture assistance. Different branches may reuse a conversion instance to share parameters and materials while retaining independent wiring.
5. Allow at most **4** audio declarations statically per path. Count all declarations on processing instances. For conversions add only the `audioTracks` entries referenced by that outlet. Pass-through and still outlets add zero and retain the running static count; at runtime, passing through a static photo outlet terminates upstream original audio (primary and auxiliary source tracks), while node `track` declarations collected along the full delivery path still mix once on the final motion timeline under [track runtime rules](node-interface.en.md#track-runtime-rules). For the viewfinder count all declarations in the processing sequence and `assist`. The host must be able to deliver all selected final results and may do so sequentially.
6. Identify each final result by the task, input use and ordered pairs of conversion instance ID and outlet ID along the delivery path. For [camera body](camera-guide.en.md) presentation, follow each path to its end in declared `outputs` order at every level. Display the first final result matching the capture mode, or skip presentation if none matches. Completion order has no effect on selection and presentation never changes delivery. Key manual frame selections, state and receipts by full path. Retry only results still awaiting delivery. Cancellation before library submission retracts temporary files and references for that attempt. Report corruption as a failure and preserve the work item, original and pending files. For interruptions, follow [recording recovery](#rendering-and-delivery). Never deliver partial results.

### After import

- Register enclosed nodes by package identity and compile their GPU programs. Allow same-ID, same-version nodes with different package identities to coexist. Use built-in packages for official references. Register the recipe in the recipe library. [G4 import and export](g4.en.md#import-and-export)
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

Creator checks the recipe’s `materials/` when packing standalone or camera recipes and before serving an import QR code. Unreferenced files and photos with EXIF, XMP or unverified metadata block output. Existing package reports list these issues in `materialIssues`. Clear them before `--release`. References from disabled instances, unselected list items, clips and posters, and segmented or dual-camera backdrops all count. Clean only the shared copy and review visible private details and permissions separately.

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

This draft uses standard capture for Live Photo and prefers Log for video. Each mode adjusts its own Exposure. The video viewfinder route and main route share the video Tone instance. The main route adds Halation. To link settings across uses, let the routes share a node instance.

This example requires a target app that supports G4 Level 2. See the [G4 Level table](g4.en.md#level-table) for release status. Generate a UUIDv4 for your own work and supply the declared localization file, a representative 1280×960 JPEG cover, and your license. The target app must provide compatible versions of the referenced built-in nodes.

Save the manifest as `package/manifest.json` and the text below as `package/localizations/en.json`. Put the other files at the paths declared within `package/`.

```json
{
  "type": "ai.oude.recipe",
  "g4Level": 2,
  "id": "3f6c2a1e-8b4d-4c1a-9e2f-7d5b6a8c9e01",
  "version": 1,
  "category": "color",
  "defaultLanguage": "en",
  "title": "recipe.title",
  "description": "recipe.description",
  "localizations": {"en": "localizations/en.json"},
  "seed": 20261117,
  "nodes": [
    {"id": "tone-photo", "node": {"id": "ai.oude.node.tone", "version": "1.0.1"}, "parameters": {"ev": 0.3, "contrast": 0, "highlights": 0, "shadows": 0, "whites": 0, "blacks": 0}},
    {"id": "tone-live", "node": {"id": "ai.oude.node.tone", "version": "1.0.1"}, "parameters": {"ev": 0.1, "contrast": 0, "highlights": 0, "shadows": 0, "whites": 0, "blacks": 0}},
    {"id": "tone-movie", "node": {"id": "ai.oude.node.tone", "version": "1.0.1"}, "parameters": {"ev": 0.2, "contrast": 0, "highlights": 0, "shadows": 0, "whites": 0, "blacks": 0}},
    {"id": "halation", "node": {"id": "ai.oude.node.halation", "version": "1.1.0"}, "parameters": {"amount": 0.7, "size": 1, "threshold": 0.45}}
  ],
  "routes": [
    {"id": "photo", "nodes": ["tone-photo"]},
    {"id": "live", "nodes": ["tone-live"]},
    {"id": "movie-preview", "nodes": ["tone-movie"]},
    {"id": "movie", "nodes": ["tone-movie", "halation"]}
  ],
  "uses": {"photo": {"enabled": true, "route": "photo"}, "motionPhoto": {"enabled": true, "route": "live", "sources": ["system"]}, "video": {"enabled": true, "route": "movie", "preview": "movie-preview", "sources": ["log", "system"]}},
  "quickSettings": [{"title": "quick.exposure", "instance": "tone-photo", "parameter": "ev", "instancesByUse": {"motionPhoto": "tone-live", "video": "tone-movie"}}],
  "cover": "media/cover.jpg",
  "license": "licenses/license.txt"
}
```

`localizations/en.json`

```json
{
  "recipe.title": "Night Halation",
  "recipe.description": "A light Live Photo look and warmer halation for night video.",
  "quick.exposure": "Exposure"
}
```

Drafts omit `files`; `pack_g4.py --prepare` populates it from the actual files. From the [GUGU Creator skill directory](../SKILL.md#tools-and-examples), package the draft and check its structure.

```sh
python3 scripts/pack_g4.py --prepare package/ night-halation.g4r
python3 scripts/g4_check.py night-halation.g4r
```

Import and shoot in both modes. Check the video fallback when Log is unavailable, then adjust Exposure in Live Photo and verify that video retains its value. Export and import again to check both source priorities and shortcut targets.
