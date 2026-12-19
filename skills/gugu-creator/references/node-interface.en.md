<!-- Generated reference from docs/node-interface.en.md. Reference set version 2026-12-19. Run commands from the skill directory. -->

# Node runtime interface

Version: 2026-12-19. English · [简体中文](node-interface.md)

**G4 Level 2 shipped with GUGU iOS 1.1.0.** Check the [level table](g4.en.md#level-table) and verify that your tools and target app support the features you use.

This specification defines the interface between node programs and the app: G4 Levels, parameters and frame information, runtime data and events, GPU and WASM calls, time and random seeds, state transitions, and resource limits. See the [node specification](node-guide.en.md) for node definitions, execution plans, and packaging, and [G4 package terminology](g4.en.md#normative-language) for shared terms.

GPU and WASM share the [35 G4 Level 2 frame structures](g4.en.md#frame-layout). A separate [timeline program](#timeline-program) leaves frame layouts intact.

## Version

The runtime interface, node format, and recipe format share the same [G4 Level](g4.en.md#versions-and-unknown-content). A node manifest declares the minimum level it requires in `g4Level`. This specification defines the runtime interface for G4 Level 2. See the [level table](g4.en.md#level-table) for the corresponding layout.

- For the runtime interface, the level covers layouts, binding rules, numerical conventions, call order and timing, WASM exports, runtime inputs, event types, parameter types, material kinds, and values such as `geometry`, `reads`, and `dispatch`. Once G4 Level 2 is published, extending these capabilities requires a higher level.
- The host follows the [level table and its upgrade rules](g4.en.md#level-table). If a node's `g4Level` exceeds the highest level the app supports, the app rejects the import and prompts the user to update.
- Publication of G4 Level 2 freezes field offsets, sizes, array strides, and header sizes, including for structs with runtime-sized arrays. New layouts require a higher level and an explicit opt-in through a new struct, input, or binding. Hosts supporting higher levels MUST retain the layouts for every published level starting at 2. The event `eventSize` and data `byteLength` allow readers to advance between entries while keeping each existing layout fixed.
- The sole exception is that a higher G4 Level may give reserved fields a meaning. For structs the host writes and nodes read, the host fills those fields only for nodes that declare that level or higher and keeps writing 0 for lower-level nodes, so the bytes they receive do not change. When a new field can be missing, mark it with a `present` bit: enable a new bit in an existing `present` bitmask, or define the first reserved word used as the struct's `present`. Existing fields and bits retain their meaning. For structs that nodes write and the host reads, such as advance buffer headers and timeline output entries, the host interprets those fields according to the node's declared level and still requires 0 from lower-level nodes. Any other value fails the execution.
- Layout files are frozen per level. A level that adds structs or gives reserved fields a meaning introduces a new binary layout file named `g4-abi-<level>.wgsl`. Published layout files never change. A level without layout changes keeps the previous file.
- Published behavior is fixed. Introduce new behavior through a new value that nodes opt into. Use a new function name when correcting a public function.

## Terminology

- A **use** is viewfinder, photo, Live Photo or video. [Recipe uses](recipe-guide.en.md#four-uses) determine the delivery use. [Node uses](node-guide.en.md#four-uses) determine the image processing plan.
- A **source stream** is a continuous viewfinder session, an imported video or motion clip, or an interval selected at workspace input. See [time and seeds](#time-and-seeds).
- A **source frame** is a frame in a source stream, numbered in presentation order by `frameIndex`.
- An **execution context** owns node state for a viewfinder, recording, or media processing task. See [execution context and inheritance](#execution-context-and-inheritance).
- A **logical frame** is the unit evaluated once per frame within an execution context. [Segment clocks](#segment-clocks) determine its index. Redraws, retries, tiles and substeps share that logical frame. Advance and commit it successfully at most once. Two reordered output frames referencing the same source frame are distinct logical frames downstream.
- The **geometry anchor** is the current segment’s input image (`recipe.input`) or the output of the nearest preceding `warp` node in that segment. The host analyzes faces and masks at that anchor and maps the results to each node’s input coordinates.
- **Camera space** is right-handed. Its x-axis points right and its y-axis points up in the current segment’s input image in the saved upright orientation, without mirroring. Its z-axis points toward the lens, and the camera looks along −z. The axes rotate in 90° increments with the saved orientation. Nodes declaring `inputPlane: "sensor"` use their own [input plane](#input-planes). Face transforms and 3D motion data use the same camera space for a given source frame. After a `warp`, a face transform is guaranteed to agree only with the geometry anchor the host analyzed.

## Frame Information

Fields of `G4Frame`:

| Field | Meaning |
| --- | --- |
| `inputSize` | Full width and height of the node's `input` image |
| `outputSize` | Full width and height of this step's output resource |
| `outputOrigin`, `outputExtent` | Top-left corner and size of the current write region, or 0 and `outputSize` for an untiled write |
| `maximumOutputSize` | Maximum output dimensions the app permits for the device and use |
| `time`, `deltaTime`, `frameIndex`, `seed` | `frameIndex` is the low 32 bits of the logical frame index. Use the [source frame index](#time-and-seeds) on the main route. For conversions and subsequent processing, [segment clocks](#segment-clocks) determine the index, time and seed. |
| `takeTime` | Always 0 during `advance`. In other phases of a conversion plan, it equals `time`. During regular recording, use seconds since the first frame of the recording or motion clip. A Live Photo still uses its paired motion frame’s value. Use 0 for the viewfinder and ordinary photos. |
| `substep` | Zero-based substep index within this frame |

During `prepare`, only `inputSize` and `maximumOutputSize` are valid. All other fields are zero. During `advance` and WASM steps, `outputSize`, `outputOrigin`, and `outputExtent` are zero.

- Frame information has no use field. `definition.variants` selects the plan for viewfinder, photo, and video. See the [recipe rules for all four uses](recipe-guide.en.md#four-uses). The still and motion clip of a Live Photo share the capture facts.
- Use `frameIndex` to identify frames and `time` to compute elapsed time. A difference in frame numbers provides no measure of elapsed time.
- The main image follows the [color and precision rules](node-guide.en.md#color-and-precision) for color and alpha. Numeric masks and meshes bypass image color management.
- Conversions derive `time`, `frameIndex`, and `seed` from [segment clocks](#segment-clocks).

## Input Planes

A node manifest may declare `inputPlane` at the top level. Effects such as rain, ripples, or particles can use `sensor` to keep their state continuous as the user rotates the phone.

| Value | Node input |
| --- | --- |
| `upright` (default) | Oriented and mirrored as it will be saved. Stateful viewfinder instances restart on a change in saved orientation under [execution context and inheritance](#execution-context-and-inheritance) |
| `sensor` | Unmirrored storage orientation. The sensor orientation for camera capture, or stored pixels before orientation metadata is applied for imported media. Changes in capture orientation preserve the input orientation and state |

- For `sensor`, all plans must use `preserve` or `warp`, with output dimensions matching the input. The host applies orientation and mirroring changes around the node and delivers the saved upright image.
- Runtime data and events follow the node's input plane. Gravity, acceleration, and touch use that plane. Masks, faces, subject bounds, depth, motion vectors, and `recipe.input` are mapped to it. Camera space and `cameraToImage` are relative to it.
- Stateful instances inherit checkpoints across uses in the same plane.

## Parameters

| Type | Value in `params` |
| --- | --- |
| `number` | One f32 |
| `integer` | One f32 with an integer value. `min` and `max` are within −16,777,216…16,777,216 |
| `boolean` | One f32, 0 or 1 |
| `choice` | One f32 containing the selected option's `code` |
| `color` | Four f32 values, r, g, b, a, in extended linear Rec.2020 with straight alpha |
| `point` | Two f32 values, x and y, in normalized node-input coordinates |
| `curve` | 33 f32 values: the number n of control points, then 16 x/y pairs. The first n pairs are the points. The remaining pairs are zero |
| `text` | Omitted from `params`. Available through a `text.raster` template only. See [text](#text) |
| `material` | One f32 only for a user photo with `runWhenUnselected: true`: 0 when unselected or 1 when selected |

When referenced as a parameter, a named result of an earlier phase contributes one f32. The host rounds JSON decimals directly and correctly to f32.

## Integer Conversion

A size, radius, or count returned by `prepare` or `advance` must be exactly integral and within the following range. Otherwise execution fails.

| Use | Range |
| --- | --- |
| `outputSize`, `temp.size` | 1…16,384. `outputSize` must also be within `maximumOutputSize` |
| `reads` radius | 0…1,024 |
| `repeat` | 0…64 |

`content` and `rotation` may be fractional, with `content` width and height (`cw`, `ch`) finite and strictly positive (`cw > 0`, `ch > 0`). `mirror` must be 0 or 1.

For a temporary resource, `downscale: n` uses an integer n in 1…64 and produces dimensions of `ceil(node output width / n) × ceil(node output height / n)`. A `temp` with `downscale > 1` stays fully bound even when later steps run in tiles.

Execution fails if any numeric output from WASM is NaN or infinite.

### Affine Mapping

For an `affine` node, the center `p = (x + 0.5, y + 0.5)` of an output pixel maps to the input coordinate:

```text
(input width / 2, input height / 2) + diag(input width / cw, input height / ch) · M · R(−r) · (p − (cx + cw / 2, cy + ch / 2))
```

`[cx, cy, cw, ch]` is `content`, and `r` is `rotation`. In coordinates with a top-left origin and y pointing down, `R(θ) = [[cos θ, −sin θ], [sin θ, cos θ]]` turns clockwise by θ. With `mirror: 1`, `M = diag(−1, 1)`. Otherwise M is the identity. Without `rotation` and `mirror`, the formula reduces to `((x + 0.5 − cx) × input width / cw, (y + 0.5 − cy) × input height / ch)`. Set `mirror` to 1 and add 180° to `rotation` for vertical mirroring.

### Output Canvas

G4 Level 2 uses the existing `affine` fields. `outputSize` gives the canvas dimensions and `content` describes the input image's position and size on that canvas. The next node receives the actual canvas dimensions as `inputSize`. Compute each route independently. After conversion, continue from the selected output's canvas. Fit the viewfinder image proportionally. Space outside the displayed image never enters processing or delivery.

Photos use the final canvas. Derive video and Live Photo motion dimensions from the final aspect ratio, allowing proportional scaling within size limits and rounding for the encoder. Keep the paired still and motion component framed alike. Hosts must never crop, stretch, or add black bars to restore the capture aspect ratio.

### Consistent Framing Across Uses

Within the same source stream, when executing an `affine` plan for another use of the same instance with the same parameters and input aspect ratio, the host must check both conditions below. Fail execution if either fails. Compare plan canvases before encoding scale and rounding.

1. **Output aspect ratio.** For `outputSize` values `(w1, h1)` and `(w2, h2)`, require `abs(w1 × h2 − w2 × h1) ≤ 2 × max(w1, h1, w2, h2)`. Scale the larger canvas proportionally until its long edge matches the corresponding dimension of the other canvas. The other dimension may differ by at most 2 pixels. Matching mapped corners alone is insufficient.
2. **Framing and orientation.** Substitute each canvas corner `(0,0)`, `(w,0)`, `(0,h)` and `(w,h)` for `p` in the formula above. Normalize by input width and height and scale to the smaller input dimensions. Each coordinate of each corresponding pair may differ by at most 2 pixels. `rotation` may differ by at most 0.01° modulo 360° (shortest angular difference) and `mirror` must match.

## Runtime Inputs and Events

### Overview

A node declares its needs. The recipe executor combines them for the active route, use, and parameter values. The app prepares the requested data and delivers it with the source frame.

Each execution receives the image, frame information, and data. `advance` also receives events. The app prepares only declared inputs. Nodes manage their own author parameters, packaged LUTs, models, fonts, static images, and internal history.

This manifest fragment for a character-art node omits the boolean `subject_only` parameter and the `execution.main` plan that reads `data.foreground`.

```json
{
  "runtimeInputs": [
    {
      "alias": "foreground",
      "semantic": "foreground.mask",
      "missing": "omit",
      "maximumAgeMilliseconds": 250,
      "omitWhen": {"subject_only": false}
    }
  ],
  "kind": "processing",
  "definition": {"variants": {
    "preview": {"plan": "main", "runtimeInputs": ["foreground"]},
    "photo": {"plan": "main", "runtimeInputs": ["foreground"]},
    "video": {"plan": "main", "runtimeInputs": ["foreground"]}
  }}
}
```

- The host prepares no mask while `subject_only` is off.
- The viewfinder may reuse a mask up to 250 ms old.
- A frame with no subject produces a valid empty result. The node still runs.
- A confirmed unavailable mask carries an unavailable flag. The program applies its fallback.

### Node Declarations

Declare unique aliases in the root `runtimeInputs`. List enabled aliases per use or conversion plan output. Omission enables none. Reject unknown, duplicate and unused aliases.

| Field | Required | Meaning |
| --- | --- | --- |
| `alias` | Yes | Name used inside the node. See [parameters and controls](node-guide.en.md#parameters-and-controls). Multiple aliases may refer to the same semantic |
| `semantic` | Yes | Type identifier from the [public data catalog](#public-data-catalog) or [public event catalog](#public-event-catalog) |
| `missing` | No | Default `omit`. Only safe `preserve` processing plans may use `bypass`. Events allow `omit` only. |
| `maximumAgeMilliseconds` | No | Maximum age in milliseconds (0–120000) for viewfinder reuse; valid only for the eight visual analysis inputs: `face.landmarks`, `face.mesh`, `person.mask`, `foreground.mask`, `skin.mask`, `sky.mask`, `depth.map`, and `subject.bounds`. Default 0 requires the same frame. |
| `maximumResults` | No | Maximum number of results, 1…32, default 1. Only for faces and `subject.bounds` |
| `omitWhen` | No | Parameter value map `{"<parameter-id>": <value>}`. The input is disabled while every listed parameter equals its value; without it the input is always enabled. Key and value rules are in the [pass-through contract](#pass-through-contract). |
| `requiredBy` | No | Nonempty array of distinct parameter IDs that is a subset of `omitWhen` and lists the parameters having no effect without this input. The remaining parameters in `omitWhen` must be independent of this input. See the [pass-through contract](#pass-through-contract) |
| `topology` | Required for `face.mesh` | Mesh topology. The only current value is `mediapipe-478` |
| `text`, `font`, `fontSize`, `locale` | Text raster only | Require the first three, default `locale` to `en`. See [text](#text). |
| `depthKind` | No | For `depth.map` only. See [depth](#depth) |

- Refer to data as `data.<alias>` in a step's or `advance`'s `inputs`. The alias must be enabled for that use. Only `advance` receives events through `events_ptr`. Event aliases must not appear in step or `advance` `inputs`, and a plan without `advance` must not enable events for its use.
- Data without a texture may be bound in `advance.inputs` for the current use. A stateful photo reads a checkpoint under [state and capture](#state-and-capture). Newly bound photo metadata leaves that state unchanged.
- An input disabled by `omitWhen` or missing under `omit` retains its binding layout. Its logical data length is the fixed header and `available` is 0. The host pads GPU storage to the minimum binding length required by any runtime-sized array. Texture-bound inputs receive a 1×1 zero texture.
- Measure age on the source clock. Delivery analysis requires the matching frame.
- Reused viewfinder masks are aligned to the current frame. If reliable alignment is unavailable, the host marks the result as unavailable. A node sampling the current image within a mask region can rely on that alignment.
- Face data is delivered at its original position even when reused in the viewfinder. It may lag by up to `maximumAgeMilliseconds`. Set this to 0 when the position must match the current frame exactly.
- Face and mask analysis uses the most recent [geometry anchor](#terminology) and maps it to the node's input coordinates. Earlier color or tone adjustments leave analysis unchanged.

#### Pass-through Contract

Authors may specify when the host can skip an input and when it can pass through the whole node. Both are parameter value maps `{"<parameter-id>": <value>}`, and the host applies them as follows.

- A map has at least one entry. Keys must be `number`, `integer`, `boolean`, or `choice` parameters. Each value must be valid for its parameter: a number within `min`–`max` (an integer for `integer`), `true` or `false` for a boolean, or an option's `value` (not its `code`) for a choice. Usually this is the value at which the parameter has no effect, such as strength 0, a factor of 1, or 6500 K.
- A parameter listed both in the top-level `bypassWhen` and in an input's `omitWhen` must have the same value in both.
- `requiredBy` lists the parameters that have no effect without this input. It must be a nonempty array of distinct parameter IDs that is a subset of the same declaration's `omitWhen` (an empty array `[]` is invalid). Every remaining parameter in `omitWhen` must behave the same with or without this input.
- Only stateless nodes can declare the top-level `bypassWhen`. With every listed parameter at its value, the node's image output equals its input. `bypassWhen` applies to image pass-through only and does not silence node [`audio`](node-guide.en.md#audio).
- If `requiredBy` is explicit and every parameter it lists equals its value in the same `omitWhen`, the app may skip the input and bind it as disabled (`available` is 0, without applying `missing`).
- Only disabled, confirmed unavailable or ready-but-empty demands allow `requiredBy` parameters to count as their `omitWhen` values for `bypassWhen`. Keep actual values. Never infer pass-through from pending analysis.

```json
{
  "bypassWhen": {"lip_amount": 0, "brightening": 0},
  "runtimeInputs": [
    {"alias": "mesh", "semantic": "face.mesh", "topology": "mediapipe-478", "missing": "omit",
     "omitWhen": {"lip_amount": 0, "brightening": 0}, "requiredBy": ["lip_amount"]},
    {"alias": "skin", "semantic": "skin.mask", "missing": "omit", "omitWhen": {"lip_amount": 0, "brightening": 0}}
  ]
}
```

- With both parameters at 0, the app can skip the node, face analysis, and skin analysis.
- With only brightening enabled, the viewfinder can skip mesh detection because brightening is independent of the mesh. The node still runs for a frame without faces.
- With only lip color enabled and no face in the frame, the app can skip the node.

To verify `requiredBy`, set the dependent parameters to their `omitWhen` values, leave the independent effect active, and compare results for the same image with and without the data. With brightening alone, both runs must brighten the image identically. To verify `bypassWhen`, compute the effective values by the rules above. Pixel-for-pixel identity with the input is required when every effective value equals its listed value. For a stateful node triggered by `missing: "bypass"`, see [advancement and commit](#advancement-and-commit).

#### Handling Unavailable Inputs

G4 Level 2 defines depth maps, sky masks and motion vectors without guaranteeing that the host can supply them. Use these auxiliary inputs at this level only if the fallback still delivers the advertised effect. For example, a color grade can skip optional blur when depth is unavailable. If the primary effect requires a depth provider, wait for a higher level that defines mandatory host capabilities. Both the node and recipes referencing it must declare at least that level. Neither `missing` nor `requiredBy` declares a minimum host capability.

Hosts guarantee primary media, size, color, time and required bindings. Missing guarantees and provider failure are errors. The following concerns auxiliary inputs.

| Status | Result |
| --- | --- |
| Ready with content | Deliver the result |
| Ready but empty | Deliver a valid empty result. Keep other independent effects. |
| Pending | For delivery, wait for the same frame’s analysis. In the viewfinder, honor the declared maximum age. |
| Confirmed unavailable | Apply `missing` for denied access, absent device capability or missing source records. |
| No new event of a kind | Keep the event header, other kinds and scheduled advancement. |
| Provider error or damaged data | Report the failure; do not treat as missing |

For delivery analysis requiring a matching frame, the host sets a finite waiting budget before requesting analysis. While the result is pending within that budget, do not bypass it as missing or empty. If the budget expires, fail the attempt as a provider error. Do not commit the frame or incomplete deliverable. Discard late results for that attempt. The host owns the deadline. Node packages do not specify it.

- First exclude unnecessary requests using real values and `omitWhen`. For remaining requests failure takes precedence over absence. Any confirmed missing input with a valid `bypass` passes the image through. Follow [commit rules](#advancement-and-commit) and evaluate audio separately. For `omit` provide zero placeholders and `available = 0`. Events use headers and records only.
- Never bypass a conversion or change media type, geometry or delivery count due to missing auxiliary inputs.
- The app reports node execution errors. It must never disable the node or substitute default values on the author's behalf. Devices supply catalog data and events according to their capabilities.

### Naming Identifiers

A `semantic` is a dot-separated identifier with lower-case starts and camelCase for multiple words in a segment, as in `rawExposure` and `rotationRate`.

| Category | Pattern | Examples |
| --- | --- | --- |
| Capture facts | `capture.<item>` | `capture.datetime`, `capture.exif` |
| Device sensors | `device.<item>` | `device.gravity`, `device.acceleration` |
| Camera | `camera.<item>` | `camera.state` |
| Node image | `image.<item>` | `image.presentation`, `image.inputDomain`, `image.headroom` |
| Recipe | `recipe.<item>` | `recipe.input`, `recipe.rawExposure` |
| Audio | `audio.<item>` | `audio.samples`, `audio.levels`, `audio.onset` |
| Analysis | `<subject>.<representation>` | `face.mesh`, `person.mask`, `text.raster`, `depth.map`, `subject.bounds` |
| Events | Named after the input source | `touch` (screen), `device.shake` (motion), `audio.onset` (audio onset) |

- Representations of one subject share the subject name, as in `face.landmarks` and `face.mesh`. A representation shared by several subjects uses the same suffix, as in `*.mask`.
- Layout struct names capitalize and join the segments, as in `capture.datetime` → `G4CaptureDatetime`. Texture-based analysis data uses a `Data` suffix. The same representation shares one struct across subjects, as in `G4MaskData`.
- Fields use camelCase with units at the end, as in `exposureSeconds`, `focalLengthMM`, `accuracyMeters`, and `compensationEV`. The `present` bitmask marks optional fields.

### Public Data Catalog

See the table and the [frame layout](g4.en.md#frame-layout). The first word `available` is 1 for a ready result, including an empty result indicated by a zero count or all-zero payload. It is 0 for a disabled input or one unavailable for this invocation. This flag describes the value supplied to the program. It cannot classify pending analysis as missing. Field presence is independent of a valid zero value.

| Identifier | Layout | Texture | Contents |
| --- | --- | --- | --- |
| `capture.datetime` | `G4CaptureDatetime` | — | Unix seconds and nanoseconds, UTC offset, and local Gregorian year, month, day, hour, minute, second, and weekday computed by the app |
| `capture.random` | `G4CaptureRandom` | — | Four random values in `[0, 1)`, constant for a capture and independent of the per-frame `seed` |
| `capture.exif` | `G4CaptureExif` | — | `iso`, `exposureSeconds`, `fNumber`, `focalLengthMM`, `focalLength35mmMM`, and actual `flashFired` status. Each field may be absent |
| `capture.exposure` | `G4CaptureExposure` | — | Intended exposure in stops (EV) relative to the camera's metered exposure. A RAW photo also supplies the median camera-rendered display luminance. See [exposure intent](#exposure-intent) |
| `capture.source` | `G4CaptureSource` | — | The recipe input's source domain (SDR display-referred, HDR display-referred, or scene-referred), source primaries, and linear clipping point. See [image sources](#image-sources) |
| `capture.location` | `G4CaptureLocation` | — | WGS84 latitude and longitude (degrees), accuracy (meters), seconds between the fix and capture, and optional altitude and vertical accuracy |
| `audio.samples` | `G4AudioSamples` | — | Contiguous PCM from the selected source, actual sample rate, channel layout, and source time |
| `audio.levels` | `G4AudioLevels` | — | Time-ordered short-window levels, peaks, and energy in 64 bands |
| `device.heading` | `G4DeviceHeading` | — | Azimuth in degrees of the device's natural portrait reference direction, projected onto the horizontal plane. It uses the top edge direction when flat and transitions smoothly to the back-facing normal when upright. True and magnetic north are independently available |
| `camera.state` | `G4CameraState` | — | Camera position, projection, focus point, zoom, exposure, and white balance. See [camera state](#camera-state) |
| `image.presentation` | `G4ImagePresentation` | — | Unit vector pointing down in the final image, expressed in the node input plane. See [image orientation](#image-orientation) |
| `image.inputDomain` | `G4ImageInputDomain` | — | The reference domain the node actually receives. See [image sources](#image-sources) |
| `image.headroom` | `G4ImageHeadroom` | — | Target linear peak relative to SDR reference white (1.0 for SDR, greater than 1.0 for target HDR headroom). See [output headroom](#output-headroom) |
| `device.gravity` | `G4DeviceGravity` | — | A unit vector pointing down in the node input plane, with x right and y down. Horizontal mirroring negates x. Unavailable when gravity projected into the plane is below 0.25 g (phone nearly flat), or when it cannot be measured |
| `device.acceleration` | `G4DeviceAcceleration` | — | Gravity-compensated acceleration in g. x and y use the same node plane as gravity, and mirroring negates x. z points out of the screen and is unaffected by mirroring. Use attitude and rotation rate for 3D directions |
| `device.rotationRate` | `G4DeviceRotationRate` | — | Angular velocity. See [device orientation and rotation](#device-orientation-and-rotation) |
| `device.attitude` | `G4DeviceAttitude` | — | Attitude quaternion. See [device orientation and rotation](#device-orientation-and-rotation) |
| `face.landmarks` | `G4FaceLandmarks` | — | Bounding boxes, poses, and transforms for up to 32 faces. See [faces](#faces) |
| `face.mesh` | `G4FaceMesh` | — | The landmarks data plus all points of the declared `topology` for each face |
| `person.mask` | `G4MaskData` | Filterable r16float `texture_2d<f32>`; r is linear coverage | Combined coverage of detected people, including hair and clothing |
| `foreground.mask` | `G4MaskData` | Same as above | Combined coverage of detected foreground instances, including people and other subjects. All detected instances can contribute |
| `skin.mask` | `G4MaskData` | Filterable rg16float `texture_2d<f32>`; r is linear face and body skin coverage and g is face skin coverage | Face and body skin coverage. The separate face channel distinguishes facial skin from body skin, such as a hand covering part of the face |
| `sky.mask` | `G4MaskData` | Filterable r16float `texture_2d<f32>`; r is linear coverage | Sky coverage. See [sky masks](#sky-masks) |
| `depth.map` | `G4DepthData` | Filterable rg16float `texture_2d<f32>`; r is depth and g is confidence | Scene depth. See [depth](#depth) |
| `motion.vectors` | `G4MotionData` | Filterable rgba16float `texture_2d<f32>`; r and g are displacement and b is confidence | Motion relative to the previous frame. See [motion vectors](#motion-vectors) |
| `text.raster` | `G4TextRaster` | Filterable r16float `texture_2d<f32>`; r is linear coverage | A laid-out single line of text. The node program chooses its color |
| `recipe.input` | `G4RecipeInput` | Filterable rgba16float `texture_2d<f32>` | The input image of the [current segment](#segment-clocks) |
| `recipe.rawExposure` | `G4RecipeRawExposure` | — | Actual RAW development exposure offset in EV |
| `subject.bounds` | `G4SubjectBounds` | — | Visible bounds, tracking IDs, and coverage for up to 32 foreground instances (G4 Level 2 and later). See [subjects](#subjects) |

- A 2D position uses normalized node-input coordinates, with the origin at top left, x right, and y down. Angles are in radians. Each mask semantic describes different coverage and must be used for its declared subject.
- Only GPU steps may consume texture-backed data. Keep it out of `advance.inputs`. Use a small `history` resource when `advance` needs image data. See [reading history from advance](#reading-history-from-advance).
- Enumeration values use `G4_*` constants from the layout file. The `present` bitmask marks optional fields. Use `textureDimensions` for the size of masks, depth textures, motion-vector textures, and the recipe input.
- A point that maps outside `[0, 1]²` by `imageToMask`, `imageToDepth`, or `imageToMotion` is uncovered or invalid. Check these bounds before sampling. The shared sampler clamps to the texture edge.

#### Availability by Use

The table lists sources for each use. “—” means that the use provides no such input. Apply `missing` for unsupported hardware, lack of permission or a confirmed absence of records. For delivery, wait for pending analysis of the same frame. Report timeouts or provider failures as [errors](#handling-unavailable-inputs).

| Identifier | Viewfinder | Photo (including Live Photo still) | Video and Live Photo motion clip | Imported media |
| --- | --- | --- | --- | --- |
| `capture.datetime`, `capture.random`, `capture.location` | See [capture time and location](#capture-time-and-location) | Same | Same | Same |
| `capture.exposure` | See [exposure intent](#exposure-intent) | Same | Same | Same |
| `capture.source` | Actual source. See [image sources](#image-sources) | Same | Same | Same |
| `capture.exif` | Approximate camera readings for ISO, shutter speed, aperture, and 35 mm equivalent focal length, plus the host model. Physical focal length and flash are absent. Values may be rate limited. | EXIF from the source photo file, or — without one | Approximate viewfinder readings frozen at the start of capture and unchanged for the clip, with the same fields as viewfinder | Photos use file EXIF. Both components of a Live Photo use the paired key photo’s EXIF. Standalone video has no photo EXIF. |
| `camera.state` | Current source frame | Actual capture settings with projection and focus point for the photo image | Frozen per source frame at acquisition | Fields available from file metadata |
| `image.presentation` | Current capture orientation and mirroring | Frozen at shutter acceptance | Frozen at capture acceptance | Known output orientation |
| `image.inputDomain` | Actual node-input domain | Same | Same | Same |
| `image.headroom` | 1.0 (SDR) | 1.0 for the SDR pass. The HDR candidate pass receives the target headroom (> 1.0) | 1.0 (SDR) | As for photos on eligible single-photo exports, otherwise 1.0 (SDR) |
| `audio.samples`, `audio.levels` | Selected audio source | Data frozen for the shutter frame | Frozen per source frame | For moving inputs, use an applied interaction recording or the media track under [Audio](#audio). Missing for single photos or when no source is available. |
| `audio.onset` | Stateful plans | Read the shutter checkpoint. Declaration cannot be enabled | Stateful plans, frozen per source frame | Stateful video plans only, on the same audio timeline. Disabled for still photos. |
| `device.gravity`, `device.acceleration`, `device.rotationRate`, `device.attitude`, `device.heading` | Current source frame | Values recorded for the shutter source frame | Frozen with each frame at capture | The media workspace replays `device.gravity` and `device.acceleration` from an interaction recording. For photos, replay through the selected still frame and retain that state. If no frame was selected, use the last replay frame. Other inputs are unavailable. |
| `face.*`, `*.mask`, `depth.map` | May reuse an older source frame within `maximumAgeMilliseconds` | Same source frame | Same source frame | Same source frame |
| `subject.bounds` | May reuse an older source frame within `maximumAgeMilliseconds` | Same source frame | Same source frame | Same source frame |
| `motion.vectors` | Current source frame | Shutter source frame | Current source frame | Current source frame for video, — for photos |
| `text.raster`, `recipe.input` | Available | Available | Available | Available |
| `recipe.rawExposure` | — | Available for RAW sources after development is applied | — | Same as Photo |
| `touch` | Live | Ready with zero events | Events frozen at capture | The workspace replays recorded touches. With no recording, photos and Live Photo stills have a ready empty list. Video and Live Photo motion clips have no touch input. |
| `device.shake` | Stateful plans only | Cannot be enabled | Stateful plans only, with events frozen at capture | In the media workspace, stateful plans replay recorded events. Without a recording, —. |

#### Audio

The host shares capture or decoding and analysis across consumers of the same audio source, timeline, and analysis configuration. Each execution context consumes immutable per-frame inputs independently. Redraws and retries use the original batch. When there are no subscribers, the host releases audio-effect resources. Video recording follows its own sound settings. Only authorized capture sources can drive nodes. Imported moving media defaults to its selected audio track. Without an explicit selection, prefer tracks marked default or enabled by the container. Choose the first of those tracks in file order, or the first track if none is marked. Apply `missing` only if no usable input remains after source selection. All-zero acquired PCM is valid silence and may produce zero levels and zero onsets. Muting playback leaves selected-track analysis active. Silent Live Photo capture follows the microphone setting for that use.

**Workspace interaction audio.** For video and Live Photo the user can apply an authorized microphone recording. Freeze the recording, its actual interval and the choice to retain original audio in the work item. Use the selected source track if only touch or motion was recorded, if no recording was applied, or if microphone access was denied at capture. Replaying an applied recording requires no new capture. Exclude the recording and its settings from the recipe.

- Retain existing source audio by default. Align the selected track and recording to segment time. Mix both during the recorded interval and use only source audio elsewhere. If retention is off or there is no source track, use the recording alone within its interval and valid silence elsewhere. Exclude auxiliary tracks from analysis and omit them from delivery when retention is off.
- The first recording frame sets the time origin and supplies a ready, empty sample interval. Reuse that origin for replay, reopening and export. Derive `audio.samples`, `audio.levels` and any permitted `audio.onset` events from this primary track. Mark batches containing recorded microphone samples as microphone data. The Live Photo still uses the checkpoint at the paired key time. Single photos do not use interaction audio.
- Treat this primary track and retained auxiliary tracks as [original audio](#track-runtime-rules) for delivery. Node tracks and original audio gain affect only the final mix and never feed back into audio analysis. Reordering or producing a still terminates the recording together with the rest of the original audio.

- **Samples.** The header is 64 bytes. `firstSampleLow/High` is the unsigned 64-bit index of the first sample frame in the contiguous segment. `sourceTimeNanosLow/High` is that sample's signed 64-bit time in nanoseconds on the source media clock. `frameZeroSourceNanosLow/High` is the same clock's nanosecond time at the node's logical time zero. Subtract the two 64-bit times before converting to seconds to preserve precision in long viewfinder sessions. `sampleRateLow/High` holds the actual sample rate as its full IEEE 754 binary64 bit pattern, low word first. `sampleRate` gives the f32 approximation for GPU use. The sample index and actual sample rate locate subsequent samples. After the header, the original channel order is preserved with one u32 tag per channel. Each tag is the WAVE speaker-mask bit index plus one. Common values are 1 front left, 2 front right, 3 center or mono, 4 low-frequency effects, 5 back left, 6 back right, and 0 unknown. When the container supplies no layout, mono defaults to 3 and stereo to 1 and 2. The remaining words store finite, signed f32 PCM relative to digital full scale, interleaved by sample frame. A sample frame contains one sample per channel. The valid PCM length is `4 × frameCount × channelCount` bytes. A ready result with zero samples still includes the channel tags, with logical length `64 + 4 × channelCount`. An unavailable result is a 64-byte all-zero header. Each PCM batch is limited to 1 MiB. On overflow, keep the most recent contiguous whole sample frames and flag a gap. Read only the valid length, ignoring alignment padding. WGSL must use `channelCount` and `frameCount` instead of `arrayLength()`. Use `bitcast<f32>` for PCM sample words in `words`. WASM consumers of `audio.samples` that use `g4_node.h` must set `NL_HEAP_BYTES` to at least 2 MiB. The default 1 MiB cannot hold a full PCM batch and other inputs.
- **Continuity.** In both audio data headers, the low bit of `flags` (mask 1) marks a new segment or gap at the start of the batch. Mask 2 identifies microphone data. All other bits are zero. Each sample belongs to one source-frame interval. A change in sample rate, channel layout, source, or a clock discontinuity starts a new segment. Buffering is bounded and unavailable history is marked as a gap. If only the PCM exceeds its byte limit, the gap is recorded only in `audio.samples`. Previously computed levels and onsets keep their timing. Late audio is delivered in source order without updating committed frame snapshots.
- **Levels.** The header is 16 bytes. `count` gives the number of observation windows that ended between advances. `stride` is fixed at 272 in G4 Level 2 for reader validation and does not alter the struct size. Each observation's `time` is the end of its window on the `G4Frame.time` timebase. Prior windows may have a negative relative time when the frame time is near zero. Use cumulative boundaries `round((w + 1) × sampleRate × 0.01)` for drift-free windows of about 10 ms. Estimate DC separately for each channel with a first-order low-pass filter and coefficient `1 − exp(−2π × 25 / sampleRate)`, initialized to zero at the start of a segment. Update the estimate and subtract it from the current sample. RMS is the square root of the average across channels of the mean squares of the DC-removed samples. Peak is the largest absolute raw PCM value across all channels in the window. Compute the spectrum from the last 2,048 raw PCM samples up to the same time, zero-padded at segment start, with a periodic Hann window. For each channel compute a one-sided power spectrum, normalize by `N × Σw²`, and double bins except DC and Nyquist. Average the channel spectra, then add power to each band in proportion to its overlap with bin k's representative interval `[(k − 0.5)·fs/N, (k + 0.5)·fs/N] ∩ [0, fs/2]`. The 65 band edges are 0 followed by `40 × 500^((j − 1) / 63)` Hz for j from 1 to 64, covering 0–20 kHz. Energy above Nyquist is zero. With zero observations, the logical length is 16 bytes. A ready result uses stride 272 and an unavailable result has an all-zero header. GPU buffers reserve space for at least one tail element and round up to a 16-byte multiple, so `samples` binds at least 80 B and `levels` at least 288 B. Exclude padding from the sample and observation counts, and use `count` instead of `arrayLength()` in WGSL. Each band value is linear mean-square power and may be converted to dB.
- **Onsets.** See the [public event catalog](#public-event-catalog). The platform detects actual onsets in source time. Overall strength and low-, mid-, and high-band contributions are in 0…1. Multiple bands can contribute to one onset. Overall strength is at least the largest band strength. There is no time signature, tempo, or instrument classification. Plans that support onset events can subscribe to `audio.onset` without subscribing to `audio.levels`.

#### Faces

- **Topology.** `mediapipe-478` follows the MediaPipe Face Landmarker point order: 468 face points followed by 10 iris points.
- **Bounds.** `bounds` is the smallest box enclosing the first 468 points in the node input.
- **Transform.** `transform` maps canonical face-model coordinates in centimeters into unmirrored, right-handed camera space, with x right, y up, and the camera looking along −z. The matrix is stored by rows and acts on column vectors, `p_camera = M × [x,y,z,1]ᵀ`. `M = [sR,t; 0,0,0,1]`, where `s > 0` is uniform scale and `R` is a pure rotation. See [MediaPipe Face Geometry](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_geometry/protos/face_geometry.proto).
- **Mirroring.** `bounds` and mesh points are mapped into the node input. For horizontal mirroring, `x′ = 1 − x` for a point and `x′ = 1 − x − width` for the box. Depth is unchanged. `transform` and `pose` stay in unmirrored camera space. Keep 2D reflections out of the rotation matrix.
- **Pose.** The definition below uses standard active right-handed matrices `Rx`, `Ry`, and `Rz`, applied right to left. Positive roll turns clockwise in the unmirrored image, positive yaw turns the face to the right of the image, and positive pitch tilts it upward.
- **Projection agreement.** When `cameraToImage` is present, the face `transform` uses its camera space. Canonical face points transformed by `transform` and projected by `cameraToImage` SHOULD align with `bounds` and the mesh points within the rigid-fit residual, excluding changes due to expression.
- **Ordering.** Sort by descending box area, with the largest face first. Deliver at most `maximumResults`.
- **Mesh points.** Each `face.mesh` point is x, y, z, 0. x and y use normalized node-input coordinates. z is relative depth with 0 at the head center, scaled like x by input width, and smaller closer to the lens. This is the MediaPipe convention, with sign opposite to camera-space z.

```text
R = Rz(−roll) × Rx(−pitch) × Ry(yaw)
A = upper-left 3×3 of M, s = sqrt(Σ A[i,j]² / 3), R = A / s
c = sqrt(R[2,0]² + R[2,2]²)                       // Zero-based indices
c > 10⁻⁶:
  pitch = atan2(−R[2,1], c)
  roll  = atan2(R[0,1], R[1,1])
  yaw   = atan2(−R[2,0], R[2,2])
c ≤ 10⁻⁶:
  pitch = sign(−R[2,1]) × π/2
  yaw   = 0
  roll  = atan2(−R[1,0], R[0,0])
```

Normalize `roll` and `yaw` to `[−π, π)`. `pitch` is within `[−π/2, π/2]`. Remove uniform scale when extracting pose but keep it in `transform`. Do not deliver nonuniform scale, shear, or reflection.

#### Subjects

`subject.bounds` describes up to 32 independent foreground subjects on the same image used for the foreground mask.

- **Bounds** `box`: the smallest axis-aligned rectangle `[x, y, width, height]` around the instance's visible coverage, normalized to this node's input with the origin at the top left. The host analyzes the [geometry anchor](#terminology) and maps the result through mirroring, cropping, and preceding affine transforms. Instances with no coverage after mapping are removed.
- **Order**: sort by descending visible coverage area and deliver the first `maximumResults`. Ties are ordered by ascending `y`, `x`, `width`, then `height`.
- **Tracking ID** `track`: a positive integer that stays stable within a source stream. Zero is unused. The app matches all current instances to those from the previous analysis by bounding-box intersection over union. Matched instances keep their ID, and others receive a new ID. IDs are assigned before truncation to `maximumResults`, so nodes declaring different counts see the same ID for the same subject. IDs restart when the source stream or recipe changes or the capture orientation changes. A single photo numbers its instances from 1 in sort order. Array position reflects only the order within the current frame. Use `track` to follow the same subject across frames.
- **Coverage** `coverage`: the instance's visible coverage area as a fraction of this node's input area, 0…1.
- **Empty result**: `count` is 0 when the frame contains no subject.
- As with faces, bounds receive no motion alignment. A viewfinder result reused from an older source frame keeps its original position and can lag by up to `maximumAgeMilliseconds`.

#### Text

A declaration for `text.raster` also specifies the following fields.

| Field | Meaning |
| --- | --- |
| `text` | Template of at most 256 Unicode code points. Allowed placeholders: `{parameter.<id>}`, `{capture.datetime:<LDML date pattern>}`, `{capture.exif.<field>}`, `{capture.exif.camera}`, `{capture.location.altitude}`, `{capture.address.city}`, `{capture.address.text}` |
| `font` | The `id` of a font `material` parameter. Its value is a font file or the system font |
| `fontSize` | Parameter `id` or numeric font size (em) as a fraction of the node input's short edge |
| `locale` | BCP 47 tag for date formatting and address names. Default `en`. Capture-setting numbers are locale independent |

- With a font file, the app lays out a single line using that font, with no wrapping or fallback font. A missing character uses the font's missing-glyph symbol. Texture width is the advance width. Height is the font ascent plus descent. `G4TextRaster.baseline` gives the baseline position.
- With the **system font** `{"system":"<weight>"}` (G4 Level 2 and later), the app lays out a single line, without wrapping, in the platform's system UI font at that weight: `regular`, `medium`, `semibold`, or `bold`. Characters missing from the system font come from the platform's system font cascade, such as PingFang for Chinese on iOS, so glyphs and widths can differ across platforms and system versions. Texture height is the line's actual ascent plus descent, including cascaded fonts. Width is the advance width. A node can show text in any language without bundling a font. Bundle a font file when the glyphs must stay fixed.

All numeric placeholders use ASCII digits and `.`, with units supplied by the template, as in `ISO {capture.exif.iso}` and `{capture.exif.focalLength35mmMM}mm`.

| Placeholder | Output | Example |
| --- | --- | --- |
| `{parameter.<id>}` | Current value of a node's `text` parameter verbatim. Braces in the value do not introduce placeholders | `{parameter.caption}` → `Weekend trip` |
| `{capture.datetime:<pattern>}` | Unicode CLDR LDML formatting with `locale` | `yyyy.MM.dd` → `2026.11.18` |
| `{capture.location.altitude}` | Altitude above mean sea level rounded to meters. May be negative. Supply units in the template | `-12` |
| `{capture.exif.iso}` | Rounded integer | `100` |
| `{capture.exif.exposureSeconds}` | At most 0.25 seconds: `1/N`, where `N` is the rounded reciprocal. Otherwise seconds with at most one decimal place and any trailing `.0` removed | `1/125`, `0.5`, `2` |
| `{capture.exif.fNumber}` | One decimal place | `1.8` |
| `{capture.exif.focalLengthMM}`, `{capture.exif.focalLength35mmMM}` | Rounded whole millimeters | `24` |
| `{capture.exif.camera}` | Manufacturer and model. The model alone if it contains the manufacturer name or the device is from Apple, such as an iPhone or iPad | `iPhone 15 Pro` |
| `{capture.address.city}` | City, or the nearest higher administrative division when the city is unavailable | `杭州市`, `Hangzhou` |
| `{capture.address.text}` | District or county and city. Chinese and Japanese locales concatenate city then district or county. Other locales use “district or county, city”. If no district or county is available, use the city alone | `杭州市西湖区`, `Xihu, Hangzhou` |

- The app resolves addresses from `capture.location` using the device's system reverse geocoder, with names in `locale`. It resolves once per capture and retains the result for redraws and retries. If location is unavailable or reverse geocoding fails, apply `missing` to the entire input.
- `{{` and `}}` insert literal braces. The app supplies capture data required by the template without separate `capture.*` declarations. An empty laid-out string is a ready, empty result with zero `size` and a 1×1 zero texture.
- Import rejects unknown placeholders. `{parameter.<id>}` must refer to this node's `text` parameter. Edits follow normal parameter timing and lay out the string again from the next frame.
- If data for any placeholder is unavailable, apply `missing` to the whole input. Camera model and address are only available through these placeholders.

#### Capture Time and Location

The bound time and random values depend on the use. Redraws and retries keep the bound values.

| Use | `capture.datetime` | `capture.random` |
| --- | --- | --- |
| Viewfinder | Current clock time for each frame | Generated on viewfinder entry, refreshed after each capture is accepted |
| Photo | Time the shutter is pressed | Viewfinder values at shutter acceptance, so the photo matches the viewfinder |
| Imported media | Media time. Both components of an imported Live Photo use the key photo’s capture time, falling back to the paired movie’s creation time. If the source has no timestamp, leave it missing without substituting the current clock. If only local time is known, `present` is 0 (both absolute time and UTC offset unknown) while local calendar fields remain valid. If only the absolute time is known, compute calendar fields in UTC, set `utcOffsetSeconds` to 0, and mark only the absolute time as known in `present` | Generated once at import and saved |
| Video | Start of recording, fixed throughout | Viewfinder values at recording start, fixed throughout |
| Live Photo | Time the shutter is pressed, shared by still and motion clip | Viewfinder values at shutter acceptance, shared by both |

Editor proofs derive `capture.random` from the selected sample. For nodes that declare it, the app may offer a reroll that previews another capture with a new set of values. These values are for preview only and are never written to the recipe.

Every conversion inherits known capture facts. If capture time is absent, deliver unavailable. Never substitute import or export time. Keep the chosen random values through redraws, retries and recovery. Reroll changes preview `capture.random` alone, leaving `seed` unchanged.

The app supplies location only when enabled by the user and permitted by the system. A declaration alone never prompts for permission. Unavailable location follows `missing`.

#### Exposure Intent

`capture.exposure.compensationEV` is the number of stops by which the photographer intended to brighten the image relative to metering. Negative values darken the image. The pixels already contain this exposure. A node that meters the image, such as a film node with auto exposure, should subtract the offset only from its metering statistics. This preserves the photographer's brightness adjustment in the result.

| Exposure mode | `compensationEV` |
| --- | --- |
| Auto exposure | Exposure compensation |
| Manual exposure or exposure lock | Current exposure relative to camera metering, including any compensation |

| Use | Source |
| --- | --- |
| Viewfinder | The current camera state, updated per frame |
| Photo and Live Photo | Frozen at shutter press, excluding internal exposure changes for multi-frame capture |
| Video | Frozen at recording start, excluding subsequent adjustments |
| Imported media | Exposure compensation from EXIF, or unavailable if absent |

`renderedLuminance` is the median display luminance in the camera's own rendering of the same photo over the **field of view corresponding to the recipe input**. It is linear Display P3 luminance from 0 to 1. The camera rendering uses the actual exposure, including user intent and system tone rendering. It is supplied only for Photo from a RAW source that can be matched to the field of view (`present` includes bit mask 2). If both `compensationEV` and `renderedLuminance` are absent, `capture.exposure` is unavailable.

A node with its own metering can use the camera rendering's luminance to match the delivered brightness. Meter the exposure actually recorded in the pixels when this reference is available. Otherwise subtract `compensationEV` from the metered value.

`recipe.rawExposure` is the development EV offset actually applied to the current RAW photo relative to the decoder's original value. `renderedLuminance` excludes this recipe adjustment. To preserve the development adjustment, a node may subtract this EV from scene-linear metering statistics and apply the resulting auto-exposure gain to the original developed pixels. The input is unavailable if RAW development is off or the execution uses a system photo or motion source.

#### Image Sources

`capture.source` describes where the recipe's input image came from. It helps distinguish clipped white from real highlights, for example when restoring brightness to a light source clipped at white in a system image. Earlier nodes can change luminance, gamut, and clipping.

`image.inputDomain` describes the actual image this node receives after preceding nodes and automatic reference-domain bridging. A bypassed node preserves the prior domain. WGSL and C share the named struct `G4ImageInputDomain`. `available` marks readiness and `sceneReferred` is 1 for scene-referred or 0 for display-referred. The last two words are reserved. Use this input to choose metering or highlight formulas for current pixels. Source primaries and clipping level can still inform processing of the original display image.

| Field | Values |
| --- | --- |
| `signal` | 1: SDR display-referred, clipped at `whiteLevel` in the source primaries (`system` photos, sRGB or P3 viewfinder and video). 2: HDR display-referred, clipped at `whiteLevel` (reserved for future HDR video sources). 3: scene-referred, with no known clipping level (RAW and Log) |
| `primaries` | 0 unknown, 1 BT.709/sRGB, 2 Display P3, 3 BT.2020. Scene-referred sources use 0 |
| `whiteLevel` | Linear value at source clipping in the working color space. 1 for SDR, 0 for scene-referred, or the nominal peak relative to SDR reference white for HDR display-referred sources |

- The viewfinder uses the actual current frame source. Photo, Live Photo, and Video use the actual execution source. Imported media uses the verified original source.
- Use the actual original's primaries for SDR. Ordinary photos use the embedded color profile, or 0 if it cannot be read. With unknown primaries, the node SHOULD use a clipping test that recognizes both sRGB and P3. For example, convert to BT.709 primaries and test the maximum channel against `whiteLevel`. A color clipped in P3 has at least one BT.709 channel at or above 1. Each conversion matrix row sums to 1, so a clipped color may convert very close to 1. The comparison SHOULD allow a relative tolerance of about 10⁻⁴.

#### Image Orientation

`image.presentation` gives the viewing down direction. The host uses the orthogonal transform that uprights the image to map it to the node input plane. Later recipe effects do not change it. Live viewfinder uses current capture orientation. Video and Live Photo use orientation and mirroring frozen at capture acceptance. Imported media uses the known output orientation. Unknown orientation is unavailable.

When ready, `down` is a unit vector aligned with one input-image axis, with x right and y down. It is `(0, 1)` for an upright input. If unavailable, `available` is 0. The app supplies this per frame, and changes preserve the state of nodes that use the sensor plane.

#### Output Headroom

`image.headroom` gives the target linear peak for the current render as a multiple of SDR reference white (`1.0`). It informs standard reference-domain bridging and transforms such as film and LUT nodes that need the target dynamic-range limit.

- Viewfinder, video, Live Photo, SDR workspace renders, and the photo SDR base pass supply `available = 1` and `headroom = 1.0`.
- A photo HDR candidate pass, including an eligible single-photo export from the workspace, supplies `available = 1` and the capture's selected `headroom > 1.0`, within the host delivery limit.
- With `available = 0` or `headroom <= 1.0`, the node must run at SDR (`1.0`), identical to execution without the declaration.
- **Comparing headroom.** Render the same input with source highlights removed at `headroom = 1` for the SDR base and at target headroom `H > 1` for the control. Keep parameters, analysis, state and random seeds fixed. For a nontransparent pixel whose unpremultiplied linear RGB peak in the SDR result is at most `0.80`, the control must be bit-identical to the SDR result, subject to the spreading exception below.
- **Comparing sources.** At the same target headroom `H > 1`, compare the candidate containing source highlights with the control without them. Use only local increments corresponding to genuine source highlights. Halation, soft glow, starburst and similar spreading components may use the same [substituted spread source](node-guide.en.md#color-and-precision) for both runs. That component need not match the SDR pass. When inputs differ only at unpremultiplied linear peaks above 0.80, spreading must cause no gain elsewhere.
- **Source limits.** For display-referred input only genuine signal above reference white in the source primaries may extend the corresponding photographic content. A print transform may map white below 0.80 and still apply gain from real source highlights. Increasing headroom must never brighten display-referred input within SDR. For scene-referred input extend only luminance above scene white and retain the 0.80 result-peak threshold. Borders, text and other nonphotographic overlays receive no source gain. Extension must be continuous, monotonic and bounded by the target headroom.
- **Guidance for node authors.** For scene-referred inputs you can use the gain and soft ceiling in the [host bridge](#reference-domain-bridging) and fade in the gain between result peaks of 0.8 and 1.0. The bridge formulas in the next section bind the host only.

#### Heading and Altitude

`device.heading` is the azimuth of the device's natural portrait reference direction projected onto the horizontal plane, matching the system portrait compass. It uses the top edge direction when flat and transitions smoothly to the back-facing normal when upright. It increases clockwise. True and magnetic headings are in [0, 360) degrees with nonnegative estimated angular error. `present` marks them independently. The data is available only if at least one valid heading exists. Magnetic heading cannot substitute for unavailable true heading. Mirroring, front or rear camera selection, and image rotation leave the physical reference unchanged. Capture freezes it per source frame. Imported media without a record treats it as missing. `capture.location.altitudeMeters` is relative to mean sea level and may be negative. Set its presence bit only when that vertical datum and the measurement are known. Record horizontal and vertical position accuracy separately.

#### Camera State

`camera.state` contains the camera state known to the host at capture and can be supplied in every use. `capture.exif` represents settings recorded in a photo file. Photo exposure fields describe actual photo capture and agree with `capture.exif`. `present` identifies the available fields. `position` uses the `G4_CAMERA_*` camera-position constants. With `position` at `G4_CAMERA_UNKNOWN` and `present` at 0, the whole input is unavailable.

- `flashMode` is the known still-photo flash setting (0 off, 1 on, 2 auto). `torchActive` is the actual continuous lamp state for the frame (0 or 1). The photo file's `capture.exif.flashFired` comes from EXIF Flash bit 0 and is absent if the tag is missing.
- `zoomFactor` is equivalent zoom: the full field of view of the same camera position's main wide lens divided by the node input field of view, using linear dimensions. It includes lens switching, acquisition crop, and software zoom, and agrees with the field of view from `cameraToImage`. It can exist independently of `cameraToImage`. `iso`, `exposureSeconds`, and `fNumber` are actual exposure settings.
- **White balance.** `whiteBalanceKelvin` and `whiteBalanceTint` describe the illuminant corrected by white balance using correlated color temperature (K) and Duv. Duv is the signed distance from the Planckian locus in CIE 1960 UCS, positive toward green. The app derives the illuminant's CIE 1931 xy chromaticity from actual white balance gains, then uses Ohno's 2014 method for CCT and Duv. A camera UI tint value is unsuitable. This information is available to effects that reconstruct the scene illuminant, such as film effects.
- **Projection.** For a point `(x, y, z)` in front of the camera (`z < 0`), `cameraToImage` first forms pinhole coordinates `(X, Y) = (x / −z, y / −z)`, then computes normalized node-input coordinates `u = r0.x·X + r0.y·Y + r0.z` and `v = r1.x·X + r1.y·Y + r1.z`. This includes camera intrinsics, acquisition crop, software zoom, mirroring, and preceding `affine` geometry. Field of view can be derived from it. Since image v points down and camera Y up, the linear determinant is negative for an unmirrored image and positive for a mirrored image. The projection describes the distortion-corrected image, excluding lens distortion.
  - Use per-frame camera intrinsics when available. For photos without intrinsics, the app may derive focal length from 35 mm equivalent focal length and use the image center as principal point. The approximation is comparable to field-of-view estimation from equivalent focal length.
  - The projection is absent after a `warp`, with acquisition stabilization (which warps frames), or without either intrinsics or equivalent focal length.
- **Focus point.** `focusPoint` is the user's tap-to-focus point or the camera's default point of interest, usually the center. Tilt shift, blur, and vignetting may use it as their center. It may lie outside 0…1 after cropping and is absent after a `warp`.
- Lens position does not provide a reliable physical focus distance across devices, so the struct has no focus-distance field. Effects that need the plane of focus may sample `depth.map` at `focusPoint`.
- Video and motion clips record each frame's actual changes in zoom, focus, exposure, and white balance.

#### Device Orientation and Rotation

3D quantities use [camera space](#terminology) and are independent of mirroring. Use `camera.state.cameraToImage` to project them into node-input coordinates. That projection includes mirroring. The 2D `device.gravity` and `device.acceleration` use the image plane.

- In the attitude reference frame, z is vertical up and x and y are horizontal. The x direction is fixed within one source stream and unspecified. Nodes must only compare attitude within the same stream.
- Rotate a vector using `v_camera = q · v_reference · q⁻¹`. In camera space, 3D gravity points in direction `q · (0, 0, −1) · q⁻¹`, including when the phone lies flat.
- Angular velocity and attitude describe physical device rotation independently of stabilization. With stabilization, image content may move less than the device rotates. Use `motion.vectors` for actual image motion.

#### Depth

- **Metric depth** (`kind: G4_DEPTH_METRIC`). r is the scene distance from the camera along the optical axis, in meters.
- **Relative inverse depth** (`kind: G4_DEPTH_RELATIVE`). r is 0…1, with larger values closer. Relative ordering is defined within a result. Scale may differ between frames.
- g is confidence, 0…1, or 1 if the provider supplies no confidence estimate. Confidence may be lower at edges such as hair or transparent objects, where blur effects can use it to reduce artifacts. An invalid pixel is zero in both r and g.
- `depthKind` is available only on `depth.map` declarations. `metric` requires metric depth and applies `missing` if unavailable. `any` (default) accepts both kinds, which the node distinguishes by `kind`. Packaging and import reject other values. Deliver a texture with all pixels invalid (both r and g zero) as [ready but empty](#handling-unavailable-inputs), with `available` set to 1.
- Like masks, depth is analyzed at the geometry anchor and mapped into the node input. Reused viewfinder results are first aligned to the current frame. The host obtains depth according to device capability without exposing the acquisition method in the data.

#### Sky Masks

- r is linear sky coverage, including clouds, the sun, and halos in the sky. Exclude buildings, trees, wires, and other occlusions, as well as sky reflected in water, glass façades, and vehicle windows. Gaps in foliage contribute fractional coverage.
- Layout, coordinate mapping, and viewfinder alignment follow the other masks. Use each mask for its own coverage: sky, person, foreground, or skin.

#### Motion Vectors

- The reference is the previous processed source frame of the same stream. For Photo, it is the last processed viewfinder frame before the shutter source frame. A motion clip's first frame is unavailable without a reference. r and g contain the point's position in the reference minus its position in the current frame, both mapped by the current frame's preceding geometry into normalized node-input coordinates. Add the displacement to the current coordinate to sample the reference. Velocity is `−displacement / deltaSeconds`.
- Displacement is total motion in the current segment’s input, including both camera motion and object motion. With acquisition stabilization, motion is calculated after stabilization, which cancels most handheld shake.
- b is confidence, from 0 to 1, or 1 if the provider gives no estimate. It may be lower for occlusions, newly visible regions, or regions without texture. a is 0.
- Motion vectors are calculated at the geometry anchor from the current and reference frames. Older results are never reused and `maximumAgeMilliseconds` does not apply. Without a reference, including at the start of a stream, motion vectors are unavailable. Apply `missing` without waiting.

### Public Event Catalog

Only `advance` receives events. Declare `touch`, `device.shake`, or `audio.onset` in `runtimeInputs`, typically with `missing: "omit"`. Only types enabled for the use are delivered. Events share a `G4EventHeader` and an array of 48-byte `G4Event` entries. Use `eventSize` to advance and skip unrecognized `kind` values. Each event's `startTime` and `endTime` use the frame's `time` timebase.

A `touch` has `kind: G4_EVENT_TOUCH`. The host delivers up to five simultaneous real touches. A touch begins in a free `pointer` slot from 0 to 4 and holds that slot until it ends or is cancelled. Extra fingers are ignored until lifted. Only a new physical press can reuse a free slot. Coordinates are normalized to the node input, with origin at top left, x right, and y down. The host first removes the effects of display letterboxing, orientation, mirroring and cropping. Map from the processing sequence's output back to this node's input, inverting `affine` for this node and all subsequent nodes in this sequence, excluding `warp`. Coordinates outside the node input are still delivered, for example for touches on a border added later in the route. The node handles values below 0 or above 1.

During video and Live Photo capture, freeze touch positions normalized to the viewfinder route output. The workspace replays recorded touches. The main route and each outlet's `after` are separate processing sequences. For each sequence with a corresponding record, interpret the frozen position relative to that sequence's output. Invert geometry only within the sequence. Never cross a conversion binding, even for `from: "input"`. Each subscriber in a shared prefix consumes the event once. Outlet-specific mirroring or cropping cannot change upstream events. This also applies to delivery instances absent from the viewfinder.

Pass-through and moving plans retaining one-to-one source frames, order and frame intervals carry the corresponding frame records forward. Trimming keeps only retained frames. Shift event times to the segment clock. A `timeline` or a still result stops propagation of upstream events. `sourceIndex` selects an image only (with `secondary: "reference"`, the reference image is selected at the same `sourceIndex`). Downstream `after` permits stateless processing only (including stateless `advance`), replaying that segment's own interaction recording once on its frame indices and clock when present; any subsequent `next` conversion manages its own state independently. For main-route workspace replay of an unconverted still original, a photo uses the selected still frame's state, defaulting to the last replay frame, and a Live Photo still uses the state at the paired motion frame. Without a corresponding recording, stills receive a ready empty event list and motion clips apply `omit`.

Each `touch` event is a segment with phase (begin, move, end, cancel), pointer ID, pressure, and start and end coordinates. A begin has both positions at the initial press. An end or cancel has both at the last position and pressure 0. Pressure is 0…1, or 1 while held if the device lacks pressure. Begin, end, and cancel have equal start and end times. A move may use the interval to compute swipe velocity. With `reset: 1`, first end all prior touches. On end or cancel, stop the corresponding continuous effect.

An `audio.onset` has `kind: G4_EVENT_AUDIO_ONSET` (3). `startTime` is onset time and `endTime` is confirmation time. Bind it to the first applicable source frame by confirmation time. `magnitude` is overall strength. `start.x`, `start.y`, and `end.x` hold low-, mid-, and high-band strengths. The remaining fields are zero. Deliver each distinct onset once. A frame may contain several or none. Only stateful Viewfinder and Video plans can declare it. Photo reads committed motion state.

A `device.shake` has `kind: G4_EVENT_SHAKE`. `startTime` and `endTime` delimit the detection window. `magnitude` is the peak gravity-compensated acceleration magnitude in g. All other fields are zero. A node may impose its own higher threshold. Only stateful Viewfinder and Video plans may enable it, for effects that preserve the trigger frame and subsequent state. The host detects clear shakes using actual sensor sample time and applies the same criteria across platforms. It recognizes each continuous shake once. The event belongs to the next applicable real source frame, which the host prioritizes so frame skipping does not discard the event. Video and Live Photo keep events frozen on source frames. Imported media without sensor records applies the missing policy. A program may accept an event according to its own state.

Disabling the touch requirement, losing the touch channel, or re-enabling it sets `reset = 1` for each affected active execution context's next `advance`. End any old touches first. Retain the flag while execution is suspended until it resumes or the context ends. Events during the disabled interval are discarded. After re-enabling, wait for a new physical press. A separate audio interruption uses the audio gap flag. Previously delivered touches continue their own lifecycles.

Of the event types, photo plans may enable only `touch`. They must not enable `device.shake` or `audio.onset`. A photo plan receives a ready empty touch list and does not apply `missing`. If the Photo plan runs `advance`, the event header's `count` is always 0.

Editing controls and gestures update author parameters without generating additional runtime events.

## Reference Domain Bridging

The host inserts an implicit `scene ↔ display` bridge under the [recipe reference-domain rules](recipe-guide.en.md#inputs-and-outputs). All platforms evaluate the same per-pixel formulas in Float32. G4 Level 2 retains the formulas and constants below. They remain fixed after publication. A new bridge is added as a new value at a higher G4 Level. Exchanged inputs and outputs use extended linear Rec.2020/D65 premultiplied RGBA Float16 (`rgba16float`); within fused color segments the host keeps values in Float32 registers and reads or writes textures only at segment boundaries. Alpha ≤ 0 outputs all zeros. For positive alpha, unpremultiply first, convert to linear Display P3/D65 using the SMPTE RP 177 linear primary matrices for D65 (row-major, acting on column vector `[r, g, b]ᵀ`), compute in Display P3, then convert back to Rec.2020 and premultiply by the original alpha:

- `Rec.2020 → Display P3`: `[[1.343578252584, −0.282179670526, −0.061398582058], [−0.065297452789, 1.075787915849, −0.010490463059], [0.002821787262, −0.019598494524, 1.016776707263]]`
- `Display P3 → Rec.2020`: `[[0.753833034362, 0.198597369053, 0.047569596586], [0.045743848965, 0.941777219812, 0.012478931223], [−0.001210340355, 0.017601717301, 0.983608623053]]`

- **Forward gamut compression and inverse decompression.** Apply ACES 1.3 Reference Gamut Compression (RGC) per pixel in linear Display P3 with thresholds `t = (0.8, 0.8, 0.8)`, limits `l = (1.3266, 1.0619, 1.0183)`, and power `p = 1.2`. Let `span = l − t`, `sc = span / (((1 − t) / span)^(−p) − 1)^(1/p)`, and achromatic `ach = max(r, g, b)`. If `ach ≤ 0`, return RGB unchanged. Otherwise compute per-channel distance `d = (ach − c) / ach`. In forward compression, leave `d ≤ t` unchanged; for `d > t`, set `u = (d − t) / sc`, `dc = t + sc · u / (1 + u^p)^(1/p)`, and output `ach − dc · ach`. In inverse decompression, leave `d ≤ t` unchanged; for `d > t`, set `ndp = clamp((d − t) / sc, 0, 0.999)`, `dr = t + sc · ndp / (1 − ndp^p)^(1/p)`, and output `ach − dr · ach`.
- **Forward (`scene → display`).** The curve parameters `(k·grey, q, s, white·grey)` are `(0.32434242963790894, 1.710465908050537, 1.048638105392456, 11.520000457763672)`, with 0.18 middle gray, a log slope of 1.1 at middle gray, and a +6 EV white point. Apply RGC first. Use maximum P3 channel `n` as the norm and compute $y = \min(s \cdot (n/(n + k \cdot \text{grey}))^q, 1)$, with $y = 1$ for $n \ge \text{white}\cdot\text{grey}$ and $y = 0$ for $n \le 0$. For `n ≤ 0`, set RGB to zero. Otherwise scale by `y / n`. For $y > 0.75$, blend toward neutral `(y, y, y)` by $m = ((y - 0.75)/0.25)^2$. In the photo HDR candidate pass, extend this SDR result as specified below.
- **Inverse (`display → scene`).** The curve parameters are `(0.3980770409107208, 1.597391128540039, 1.1606245040893555, 4.072935104370117)`, with 0.18 middle gray, slope 1.1, and a +4.5 EV white point at scene highlight-gain onset `4.072935`. Clamp the linear Display P3 channels to `[0, headroom]`, use maximum channel `n` as the norm, and return zero for $n \le 10^{-7}$. For $n \le 1$ or `headroom <= 1`, use the analytical inverse `r = (min(n, 1) / s)^(1/q)` and `n_scene = min(k·grey · r / max(1 − r, 10^−6), white·grey)`, bit-identical in SDR and HDR passes. For `headroom > 1` and $n > 1$, invert the soft ceiling and scene highlight gain as specified below. Scale channels by `n_scene / n` and apply analytical inverse RGC.
- The host SHOULD fuse adjacent implicit bridges and color nodes when possible. Implicit bridges do not consume route node slots.

### HDR peaks in the bridge

Let `H = headroom`. Apply these rules only for `H > 1`. Use `W = 4.072935104370117`, `T = (1 + H) / 2` and `A = H − T`. Each direction has its own white point. The inversion below applies only to the soft ceiling and scene highlight gain.

1. **Forward gain.** Use the peak `n` after forward RGC and the SDR peak `y` above. For `n ≤ W` or `y ≤ 0.8`, preserve the SDR result bit for bit. Otherwise let `d = log2(n / W)`. Use `f = d² / 2` for `d ≤ 1` and `f = d − 0.5` otherwise. Let `u = clamp((y − 0.8) / 0.2, 0, 1)`. The peak after gain is `x = y × (1 + u² × (3 − 2u) × (2^(0.6 × f) − 1))`.
2. **Soft ceiling.** For `x ≤ T`, use `z = x`. Otherwise use `z = H − A × exp(−(x − T) / A)`. Multiply all three SDR channels after the neutral blend by `z / y`.
3. **Inverse above reference white.** Use the clamped inverse input peak `z = n > 1`. The scene limit is `C = W × 2^8` (i.e. `0.18 × 2^12.5`). Let `remain = 1 − (z − T) / A`. When `z > T` and `remain ≤ 10^−6` (including `z ≥ H`), use `C` directly. Otherwise use `x = z` for `z ≤ T` and `x = T − A × ln(remain)` above it. Set `f = log2(max(x, 1)) / 0.6`. Use `d = sqrt(2f)` for `f < 0.5` and `d = f + 0.5` otherwise. The scene peak is `min(C, W × 2^d)`. Divide the scene peak by `z` to scale channels, then apply inverse RGC.

## GPU Programs

A GPU program is a WGSL compute entry point. Declare `@workgroup_size` with positive integer literals. G4 Level 2 forbids WGSL `override` pipeline-overridable constant declarations anywhere in the module.

**WGSL baseline.** G4 Level 2 fixes its core grammar, reserved words, types, built-ins, semantics, and validation rules to the [W3C WGSL draft dated 28 November 2026](https://www.w3.org/TR/2026/CRD-WGSL-20261128/). The binding, dispatch, precision, and resource limits in this specification also apply. The set of permitted optional extensions is empty. Neither `enable` nor `requires` directives are allowed. Implicit use of language extensions is also prohibited. Packaging and import MUST validate the complete module, including shared modules and the level's frame layout, against this same baseline. Reject the entire package on violation and identify the program and reason.

Hosts may update their compilers. When recompiling a node, use the baseline selected by its own `g4Level`. A newly reserved word in a later language revision cannot invalidate a previously legal identifier. A new compiler cannot authorize features outside the declared level. Changing the language baseline or permitting extensions requires a higher G4 Level.

- Compute `programs.<name>.source` separately for each GPU program. At packaging, concatenate the selected shared WGSL modules in packaging order, then the node's WGSL. Store the complete UTF-8 byte count and SHA-256 in `bytes` and `sha256`. Include comments, whitespace, and line breaks inserted by concatenation. With no shared modules, use the program's WGSL source bytes directly.
- After computing `source`, prepend the frame layout for the relevant level and a separating newline for compilation. Third-party packages store author WGSL for the app to concatenate and compile during import. Platform-build `toolchain.abi` stores the layout digest separately.
- Author source and concatenated shared modules must not declare identifiers starting with `G4` or `g4_` (including `G4_`). They may reference types, constants and functions declared in the frame layout.
- Declare used resources under the [binding rules](#bindings). Unused slots may be omitted from WGSL while their slot numbers remain reserved.

### Dispatch

- For `dispatch: "pixel"`, the z component of `@workgroup_size` must be 1. The app dispatches enough workgroups to cover `outputExtent`, rounding up. Check `all(id.xy < vec2<u32>(frame.outputExtent))` for the global invocation ID and write to local texel `id.xy`. For [photo tiling](node-guide.en.md#tiling), the host binds a regional output texture. Compute positions, normalized coordinates and random values using `vec2<u32>(frame.outputOrigin) + id.xy` and the full step size `frame.outputSize`. A whole-image dispatch sets the origin to zero. With `var<workgroup>` and `workgroupBarrier()`, every invocation must reach the barrier. Apply the bounds check before writing, after all barriers. Returning early before any barrier can deadlock the GPU if image dimensions are not multiples of workgroup dimensions.
- For `dispatch: "row"`, use `@workgroup_size(N, 1, 1)`. The app dispatches `ceil(output height / N) × 1 × 1` workgroups. Row index is `global_invocation_id.x` and must be checked against the output height. There is only one active invocation per row and the slowest row determines the duration. Use `row` only for a recurrence with dependencies. Put per-pixel work in a `pixel` step.

### Bindings

The manifest fixes slot numbers independently of which declarations are written in WGSL.

| Group | Bindings |
| --- | --- |
| `@group(0)` | 0: `var<uniform> frame: G4Frame`. 1: `var<storage, read> params: array<f32>`. 2: output `texture_storage_2d<format, write>`. 3: nearest-neighbor clamp-to-edge `sampler`. 4: linear clamp-to-edge `sampler`. Slots 5 and above are reserved for future levels |
| `@group(1)` | 0: `var<storage, read> regions: array<G4Region>`. From 1: images in step `inputs` order (`input`, `temp.*`, `history.*`, and `conversion.*` in conversion plans), each `texture_2d<f32>` |
| `@group(2)` | From 0: `material` entries in program `parameters` order, excluding fonts and audio (audio must not be listed in program `parameters`) |
| `@group(3)` | Index `data.*`, `advance.*`, and `analyze.*` together in step `inputs` order. At zero-based index k, `@binding(2k)` is its `var<storage, read>` buffer. Only texture-backed `data.*` uses `@binding(2k + 1)` |

- `regions` has one entry for each image in step `inputs`. It gives the bound texture's origin within the full resource and the full resource size. A full-image binding has origin 0. A regional texture may have a different origin from the output. For `textureLoad`, subtract `vec2<i32>(regions[i].origin)` from the full-image pixel. Use `regions[i].wholeSize` for image boundaries and `textureDimensions` for the bound texture size. Steps reading `conversion.*` require `reads: "whole"`. Material and data textures have no entry. Construct one with `g4_whole` if needed.
- `params` contains numerically represented parameters in program `parameters` order. See [parameters](#parameters) for encoding.
- Bind at least 16 bytes for buffers and zero any extra bytes. This applies even with no parameters or images.
- `rgba32float` and `r32float` `temp` and `history` textures are unfilterable; use `g4_bilinear` for interpolation. Exchanged images (`input`, `conversion.*`, and `recipe.input`) and `rgba16float` `temp` and `history` textures support hardware linear filtering with `textureSampleLevel` via the linear sampler at `@group(0) @binding(4)`. Full-image bindings (`recipe.input`, `conversion.*`, `history`, `temp` with `size`, `input` in non-tiled steps, and steps with `reads: "whole"`) can use full-image normalized coordinates. For a regional `temp` binding (no `size` and a tileable step), convert through the corresponding `regions` entry to local normalized coordinates and sample within `reads`. Use `g4_bilinear` if these conditions cannot be met. A program that uses linear filtering on a slot requires a filterable texture in that slot across all steps and uses.
- A GPU program's binding layout must agree across all steps and uses: count and order of slots, resource binding types, buffer layouts, and output storage format. Resource names, input image sizes, and compatible sampled texture formats may vary. Packaging and import reject inconsistent layouts. Define separate programs for different layouts.

### Materials

A `material` parameter's `kind` determines its binding. `accept` lists allowed extensions for that kind.

| `kind` | Extensions | Binding | Decoding |
| --- | --- | --- | --- |
| `image` | `.png`, `.jpg`, `.jpeg`, `.webp` | Filterable rgba16float `texture_2d<f32>` | Apply orientation and convert to the working color space using the embedded ICC or cICP, defaulting to sRGB. Premultiply alpha |
| `numericImage` | `.png` | Unfilterable rgba32float `texture_2d<f32>`, or r32float for grayscale | Accept only 8-bit or 16-bit static PNGs; skip orientation and color conversion. Normalize by `value / (2^bitDepth − 1)`. Grayscale goes to r, grayscale with alpha to r and a, RGB or RGBA to the corresponding channels. Missing color channels are 0 and missing alpha is 1. Palette PNGs are unsupported |
| `lut3d` | `.cube`, `.png` | Filterable rgba16float `texture_3d<f32>` | 3D LUT with grid edge `N` in 2…65. See the decoding and PNG layout rules below |
| `buffer` | `.f32` | `var<storage, read> array<f32>` | Raw little-endian f32 array, a multiple of 4 bytes and at most 64 MiB |
| `font` | `.ttf`, `.otf` | No binding | Used for `text.raster`. Font collections are unsupported. The default may be the system font `{"system":"<weight>"}` (G4 Level 2 and later). [Text](#text) |
| `audio` | `.wav`, `.m4a` | No binding | Used by [`definition.audio`](node-guide.en.md#audio) declarations (G4 Level 2 and later). Decoded to Float32 PCM; defaults and indexed entries allow `"none"`. [Audio output](#audio-output) |

WASM `parameters` may include a user photo with `runWhenUnselected: true`. It receives only the selection flag.

An [indexed material](node-guide.en.md#parameters-and-controls) reuses one slot for materials of the same kind: GPU materials occupy one GPU material slot of their type, while `kind: "audio"` materials are resolved on the host by the current index (including `"none"`). At every GPU step using the slot, the host reads the value named by `default.index` and decodes, uploads, and binds only `items[index]` under the use's material decoding rules. Import checks all candidate references. Ordinary switching reuses registered files and available GPU resources. The index comes from a `choice` parameter's `code`, an `integer` parameter, or a scalar output of `prepare` or `advance` in this plan (`kind: "audio"` supports only `choice` or `integer`). All possible parameter values must fit the zero-based index range. A runtime index must be a finite integer with `0 ≤ index < items.length`. An invalid value fails the frame. Photo inherits `advance` outputs from the shutter checkpoint. Imported media without a checkpoint advances from zero state. See [state and capture](#state-and-capture).

The host handles `"unselected"` user photos. If any unselected photo lacks `runWhenUnselected: true`, return the node input directly and skip prepare, advance, and GPU calls. For an unselected photo declared with `true`, pass 0 in parameter order and bind an all-zero 1×1 RGBA16F placeholder in the GPU material slot. The program should use this flag or the advance result to choose an actual source such as the current input. A selected photo binds normally with flag 1. A broken selected reference or decoding failure is still an error.

A bundled choice and an imported frame both bind as a single image. A single image accepting [motion clips](node-guide.en.md#material-sources) with `playback: "hold"` uses the outer first-frame image for the viewfinder and photos. For video and the motion part of a Live Photo the host binds the frame at the current main input time, holding the last frame after the clip ends. The shader still receives one texture. The attachment adds no audio input and does not extend the output.

The host resolves a [material list](node-guide.en.md#material-lists) to a single material by `selected` before passing it to the program. A GPU material still occupies one slot of its type; the host decodes, uploads, and binds only the selected entry. A user photo list with no selected entry is handled as an unselected photo. Event playback chooses an entry by [`pick`](node-guide.en.md#audio). A regular `track` uses the selected entry. Audio timelines mix entries individually. Changing the selected entry works like replacing a single material: reuse registered files and available GPU resources without revalidating the other list entries.

#### 3D LUTs

- Photo binds the original grid. For Viewfinder and Video, including Live Photo motion and stills derived from video, the host tetrahedrally resamples tables with `N > 33` to 33³. If `N − 1` is divisible by 32, as for 65³, this selects existing grid points. Use `textureDimensions` for the actual bound edge length. Check finite half-precision range and sample extrema on the original table for all uses.
- `.cube` accepts 3D tables only, with `LUT_3D_SIZE` equal to `N`. 1D tables and nondefault `DOMAIN_MIN` or `DOMAIN_MAX` are unsupported.
- Decode `.png` by the file reference's `layout`. A node parameter can default to `{"path":"materials/film.png","layout":"squareTiles"}`. A recipe value can be `{"package":"recipe","path":"materials/film.png","layout":"squareTiles"}` and can also use `package: "node"`.
- `layout` is required only for `kind: "lut3d"` with a PNG reference, with values from the table below. Packaging and import reject missing, unknown, or dimensionally inconsistent layouts. Declare it again for each replacement. `.cube` and other materials forbid `layout`.
- Both formats decode to `N³` RGB samples on input grid coordinates `(r,g,b)/(N−1)`, stored at `x=r`, `y=g`, `z=b` with alpha 1 and r varying fastest. Reject samples that become nonfinite when converted to `rgba16float`. The node program handles input and output color domains and sampling.

Creator uses the same decoder for packing, checking and previewing referenced LUT files in a package. It validates the entire source grid at its declared layout and precision. PNGs may use non-interlaced or Adam7 encoding. For tables supplied by built-in nodes, Creator checks the reference only. Verify color, device budgets and image quality in the target app.

#### PNG LUT Layouts

`r`, `g`, and `b` are integer input-grid indices in `0…N−1`, distinct from the values stored in the PNG pixels. `W` and `H` are the stored PNG width and height. Coordinates start at `(0,0)` at top left, with x right and y down. `mod` means remainder and `floor` rounds down.

| `layout` | Grid and dimensions | Pixel `(x,y)` |
| --- | --- | --- |
| `horizontalStrip` | `N=2…65`, `W=N²`, `H=N` | `(bN+r, g)` |
| `verticalStrip` | `N=2…65`, `W=N`, `H=N²` | `(r, bN+g)` |
| `hald` | Integer `L=2…8`, `N=L²`, `W=H=L³` | `i=r+Ng+N²b`, then `(i mod W, floor(i/W))` |
| `squareTiles` | Same dimensions, with `C=L` tile columns | `((b mod C)N+r, floor(b/C)N+g)` |

Hald stores the table as a continuous stream with r changing fastest. Square tiles store each b slice as a square with r horizontal and g vertical and lay the tiles out by rows. A 512×512 image can represent a 64³ `hald` or `squareTiles` grid, with different pixel order. Always use the declared layout. Dimensions, filename, and appearance are insufficient.

#### PNG LUT Validation

- Require a valid static PNG with original IHDR bit depth 8 or 16 and color type RGB (2) or RGBA (6). Reject grayscale and indexed-color PNGs, `tRNS` transparency keys, and APNG chunks. Check the original before any RGB conversion.
- Check exact stored dimensions for `N³` samples under the declared layout. Every RGBA alpha sample must be the maximum at the stored bit depth.
- Preserve source integers and normalize RGB to f32 by `v/(2^d−1)`, where `d` is the stored bit depth. Preserve 16-bit samples through this step. Storing the 3D texture in rgba16float then rounds to f16. A 16-bit PNG has higher precision than f16, and retaining input bit depth avoids intermediate 8-bit quantization.
- Ignore display metadata such as ICC, sRGB, gAMA, cICP, and orientation. Perform no color or gamma conversion, premultiplication, flipping, rotation, or resampling during decoding. Report damaged or unsupported files without falling back to another layout or the default LUT.

Example node `lut3d` default and recipe reference for PNG layouts:

```jsonc
// Node parameter definition with a Hald default
{
  "id": "lut", "type": "material", "kind": "lut3d", "accept": [".cube", ".png"],
  "default": {"path": "materials/hald.png", "layout": "hald"},
  "control": {"type": "file", "title": "lut.title"}
}

// Recipe parameter value: declare the actual layout (horizontalStrip / verticalStrip / hald / squareTiles)
{"package": "recipe", "path": "materials/film.png", "layout": "squareTiles"}
```

### Audio Output

This section defines decoding limits for `kind: "audio"` materials and the host execution, playback, and mixing contract for [`definition.audio`](node-guide.en.md#audio) declarations added in G4 Level 2.

#### Formats, Decoding, and Duration Limits

Packaging, import, and user file replacement MUST decode and verify the audio stream rather than checking the file extension alone:

| Extension | Allowed encoding | Channels | Sample rate |
| --- | --- | --- | --- |
| `.wav` | Linear PCM (16-bit or 24-bit signed little-endian integer, or 32-bit little-endian float) | 1–2 | 8,000–96,000 Hz |
| `.m4a` | AAC-LC | 1–2 | 8,000–96,000 Hz |

- Reject ADPCM, ALAC, Opus, xHE-AAC, multichannel (> 2) streams, and damaged or undecodable files.
- Each file MUST have an effective decoded duration from **20 ms to 3,600 s** (1 hour); file size is also bounded by the [package size limits](g4.en.md#size-limits). Audio files under a node package's `materials/` and custom audio files under a recipe package's `materials/` MUST pass the same format and duration checks.
- The host decodes while mixing and need not decode a whole file into memory at once.
- Before playback or looping, trim container priming and padding samples (especially for `.m4a` AAC-LC) using container metadata, then decode to Float32 PCM.
- When a user replaces or adds audio in the app, the app may accept other common formats the system can decode (such as MP3, AAC, AIFF, CAF, and FLAC). After decoding and passing the duration check, the app re-encodes the audio to a format in the parameter's `accept` before writing it to the recipe: preferably `.m4a` (AAC-LC), or 16-bit PCM when only `.wav` is accepted. Node and recipe packages contain only the two formats in the table above.

#### Activation and Gain

- An audio entry is inactive and skipped for both playback and mixing when its node instance has `enabled: false`, the instance is not on the active route, `when` does not match, the resolved material is `"none"`, or the effective `gain` is `0`.
- Compute effective `gain` as the constant in `0…1`, or for a parameter binding, the parameter value (`0…1` if unitless, `value / 100` if `unit: "%"`) multiplied by optional `scale` (default `1.0`), clamped to `0…1`.

#### `event` Runtime Rules (Single-Shot Device Playback)

- In the camera, run `event` entries only on the current mode’s viewfinder route. When `preview` is omitted, the viewfinder uses `route`. Event audio plays locally, never loops and never enters the final mix. The recipe editor’s node detail panel may audition `control` events for an enabled instance satisfying `when`, even if that instance is absent from the current viewfinder route.
- Re-triggering the same `event` interrupts its own previous playback and restarts from sample 0.
- **`control`**: triggers only when the entry's own `material` parameter or its indexed material's `index` parameter is changed, switched, or re-selected in the parameter panel or viewfinder shortcuts. Unrelated parameter edits or continuous slider drags MUST NOT trigger it. Tapping a list entry plays just that entry without advancing cycle or random state. The [list playback rules](node-guide.en.md#audio) determine whether the selection changes. The quick-bar play button chooses by `pick`. Because `control` is user-initiated preview/playback, it follows media volume and is not muted by system Silent Mode.
- **`capture`**: applies to ordinary Photo mode only and **never** triggers in Live Photo (preventing shutter audio from bleeding into the start of the motion clip). Fires once when real exposure is accepted: after a countdown reaches 0, and on the first frame only for burst or focus bracketing. Obeys the user's shutter-sound setting. On devices that support shutter-sound suppression, when at least one active `capture` entry exists, the host **MUST suppress the system shutter sound** so only the node sound plays; on devices where system shutter sound cannot be suppressed, skip node `capture` playback to prevent double sound.
- **`recordStop`**: applies only when Video mode stops recording, and plays only after microphone capture hardware has fully closed and audio trailing frames are sealed (never in Live Photo; still triggers when stopping muted video recording, subject to system Silent Mode).
- Coordinate device playback through the host camera audio session (speaker or Bluetooth A2DP, never switching to low-bandwidth HFP). `capture` and `recordStop` obey system Silent Mode.

#### `track` Runtime Rules

**Determine active tracks per final deliverable before computing original audio gain.**

1. Apply [activation and gain](#activation-and-gain) and the mute rules below. Still deliverables have no audio. For audio-enabled output, a regular list requires a selection. Soundtrack timelines apply only to final videos. Ordinary tracks may also apply to Live Photos.
2. Freeze the target mix sample rate `fs` in Hz before evaluating track activity. Default to 48,000 Hz. Use a different mix rate only if the path retains source audio and the delivery settings explicitly specify that rate. Neither the source file rate nor gain calculations change `fs`. Without mixing, the original audio pass-through rules below still apply. For nonnegative times in seconds, let `Q(t) = floor(t × fs + 0.5)`. Use `[Q(in), Q(out))`, clamping both boundaries to the valid resampled material after removing encoder padding (the end boundary is the total frame count). Use the full range for a plain material. Let `L` be the selected frame count. An entry with `L = 0` is inactive and never loops. The output interval is `[0, Q(final duration))`. A timeline entry uses track gain multiplied by `volume / 100` and starts at frame `Q(at)`. Defaults for `volume` and `at` are 100 and 0 respectively. Mix an entry only if its effective gain is positive and its playback interval overlaps the output interval by at least one output audio sample frame. An entry starting at or after the end does not qualify. Use interval overlap regardless of silence in the samples.
3. A `track` is active only if at least one entry qualifies. Empty lists, all-zero volume and wholly out-of-range entries exclude that track's `original` from the calculation. Without active tracks, retain any original audio available for delivery. Do not restore audio removed by time mapping.

For example, take a video with sound and a single soundtrack with `original = 0` starting at 5 seconds. A 3-second output at normal speed keeps its original audio. An 8-second output at normal speed removes original audio throughout and adds music at 5 seconds. When [time mapping](node-guide.en.md#video-time-mapping) slows 3 seconds to 6 seconds, the output has no original audio and the music still starts at output time 5 seconds.

- Collect main-route tracks, selected `audioTracks` at every conversion and corresponding `after` tracks. Deduplicate by instance and track IDs and mix once on the final timeline. Original audio includes the primary track determined under [Audio](#audio) and retained auxiliary tracks. It continues only through time-preserving video or Live Photo segments. A still result or a custom timeline ends all source tracks permanently.
- Resolve each track from its node audio material, using the current instance’s parameter values. The viewfinder and camera capture play no automatic soundtrack. Runtime inputs follow the [audio source rules](#audio). Preview may audition the output mix.
- The mix covers the whole delivered timeline. A plain material starts at media time `t = 0`. Each [audio timeline](node-guide.en.md#audio-timeline) entry starts at its own position, plays only the content between its in and out points, and is mixed separately. Place original audio samples at their presentation timestamps and use silence for gaps.
  - With `loop: true`, repeat the selection until the deliverable ends. Use `F = min(Q(0.008), floor(L / 2))` crossfade frames and advance by `P = L − F` frames per cycle. For selection `x` and frame `n` relative to the entry start, play `x[n]` for the first `P` frames. Thereafter let `r = n mod P`. For `r ≥ F`, use `x[r]` (including `F = 0`). For `r < F`, let `a = π × (r + 0.5) / (2 × F)` and use the equal-power mix `cos(a) × x[P + r] + sin(a) × x[r]`. Seeking and continuous playback use the same phase. Apply a 5 ms fade-in at the start of a looping entry or a single-play entry whose in point is after the start of the file.
  - `loop: false`: plays once from the start point to the end of the material or the out point, then outputs silence, without loop crossfades.
  - Truncation fade: when a track is cut off by the end of the deliverable or by an out point before the end of the file, apply a **1 s fade-out**. When the track sounds for less than 2 s, the fade lasts half of that time. A track that plays to its natural end gets no extra fade.
  - Apply the minimum `original` gain declared by active tracks to the entire primary source track, including the interval before music starts. If no active track declares `original`, the gain is 1. A gain of 0 removes all original audio, including auxiliary tracks. In this case the primary track carries only the node mix.
  - Mixing quality: resample and channel-align active `track` tracks in Float32 to the target track format, sum with the original audio track (if any; downmix > 2-channel primary tracks such as Spatial Audio or 5.1 to stereo before mixing), and pass the sum through a unified soft limiter (for example, soft knee above 0.85 capped below 0.99) to prevent clipping. When **no active `track` entry** applies and the original audio can be delivered unchanged, pass the compressed audio through without re-encoding.
  - Mute and track-count contract:
    - If the user disables audio recording for video or Live Photo capture, mute all `track` entries and create no audio track. This applies to both live and deferred rendering.
    - For workspace export of multi-track videos, select the primary track under [Audio](#audio). Pass auxiliary tracks through within the delivery interval only when original audio is retained, its gain is positive and the source timeline is preserved. Otherwise omit them. When no primary track is available even after accounting for interaction audio, or the path already terminated original audio, active node tracks create a single 48 kHz AAC-LC mix for the final duration, using the largest channel count among active materials (1 or 2). With neither deliverable original audio nor active node tracks, produce no audio track.
    - Media Workspace preview playback MUST play the effective output mix in lockstep with the video playhead `t` across play, pause, seek, and mute.

### Platform Builds

A node package can store compiled GPU programs under `builds/<target>/`. See [platform builds](node-guide.en.md#platform-builds). Packaging tools generate and verify builds from WGSL. On external import, the app compiles WGSL from `shaders/` under the [GPU compilation rules](node-guide.en.md#gpu-compilation). Both follow this section. Authors supply WGSL, with compiled results and binding maps generated by tooling.

| `target` | Compiled result |
| --- | --- |
| `metal-ios`, `metal-macos` | metallib with the same function name as the WGSL entry point |
| `vulkan` | SPIR-V 1.3 (Vulkan 1.1) with the same entry-point name as WGSL |

- The packager and app compile with fast math disabled, preserving IEEE 754 infinity and NaN behavior. GPU results may differ at the bit level between devices.
- The `toolchain.abi` field in `build.json` records the SHA-256 of the normalized layout text. Replace each comment with a space, collapse consecutive whitespace to a single space, then trim both ends. Changing whitespace next to punctuation can alter the digest. Every platform build of a node declaring `"g4Level": 2` uses the [G4 Level 2 frame layout](g4.en.md#frame-layout). For [known targets](node-guide.en.md#platform-builds), the checker and host use `g4Level` in the node manifest to select the layout and verify its digest. Check only the inventory for [unknown targets](g4.en.md#versions-and-unknown-content). After publication, future hosts retain the same digest for builds at that level.
- Metal reserves buffer slot `30` for the compiler-generated runtime-sized-array length table. Each Metal program's `storageLengthSlots` in `build.json` lists the Metal buffer slot numbers in table order: distinct integers 0…29 with at most 8 entries. Bind a little-endian `u32` array of that length in slot 30, giving the actual bound byte length for each listed slot. An empty `storageLengthSlots` needs no private slot binding. Author WGSL leaves slot 30 undeclared. Metal programs using `var<workgroup>` also record optional `threadgroupMemoryLengths` in `build.json`, containing 1 to 31 positive multiples of 16 bytes totaling at most 16,384 bytes (omit when unused). The host assigns the declared byte counts to the corresponding `threadgroup` slots in array order.

### Limits

Per step:

| Item | Limit |
| --- | --- |
| Invocations per workgroup | 256 total, at most 256 in x and y and 64 in z |
| Shared workgroup memory (`var<workgroup>`) | At most 31 variables and at most 16,384 bytes (16 KiB) after rounding each variable's platform size up to 16 bytes |
| Storage buffers, including `params`, `regions`, `buffer` materials, `data.*`, `advance.*`, and `analyze.*` | 8 |
| Sampled textures, including image, material, and data textures | 16 |
| Output | 1 |

Packaging checks these limits statically. The app runs a node only on a device that meets these limits. Android requires Vulkan 1.1 or later.

Per node:

| Item | Limit |
| --- | --- |
| Node parameters (`parameters`) | 64 |
| `parameters` and `outputs` per program | 64 each |
| Runtime input declarations (`runtimeInputs`) | 16 |
| Steps per plan | 1…64. Omit the plan when no image plan applies under the [node manifest](node-guide.en.md#manifestjson) rules. Per-step `inputs` for GPU steps are bounded by the storage-buffer (8) and sampled-texture (16) limits above. |
| `temp` resources per plan | 32 |
| `audio` entries (G4 Level 2 and later) | 1–4 entries |
| Material lists | Ordinary `list.max` is 2–16, audio timeline 2–8. |
| `history` | 8 entries |
| `stateBytes` | 16 MiB |
| `advance` or `analyze` output buffers | 6 per program, 16 MiB total valid data |
| `history` read by `advance` | 131,072 pixels total |
| `temp` read by a Photo WASM step (`analyze`) | 1,048,576 pixels total |
| Individual WASM binary module | 16 MiB |
| WASM linear memory | 1,024 pages (64 MiB). See [module requirements](#module-requirements) |

The app supplies `maximumOutputSize` and a WASM execution budget for the device and use. Nodes adapt to the current call's `maximumOutputSize`. G4 Level 2 defines no guaranteed minimum across devices for output size or WASM budget.

Before execution the app checks device capability and memory against the actual use and dimensions. Exceeding a limit fails the route and preserves committed state. Author-defined simplified routes follow their own dimensions, precision, and effect contracts.

## WASM Programs

### Module Requirements

- Use WebAssembly 2.0 core features. Threads, atomics, relaxed SIMD, exception handling, tail calls, memory64, multiple memories, and GC are excluded.
- A module must have no imports or start function.
- Export `memory` with a declared maximum of at most 1,024 pages (64 MiB). The module manages its memory using `memory.grow`.
- Use one instance for an execution, from buffer allocation and input writes through invocation and output reads. The app may instantiate a fresh module for the next execution. Only the state buffer retains data between frames. Initial state is all zeros.
- Programs must not depend on NaN sign or payload bits. For example, avoid `reinterpret` or `copysign` on values that may be NaN.

These requirements give bit-identical results for identical inputs across platforms. The NaN requirement accounts for the unspecified bit pattern under the [WebAssembly numerical rules](https://webassembly.github.io/spec/core/exec/numerics.html#nan-propagation).

### Timeline program

Only a moving-input to video plan output can reference a dedicated WASM timeline program. Use a fresh instance per table under the module memory and no-import rules above. Require only `memory` and the following exports. Call once each in order on a shared budget. There is no `frame_ptr`, frame input or advance state.

1. `params_ptr(i32) → i32` receives `max(16, parameter bytes)`. Only directly encodable frozen [parameters](#parameters) are allowed.
2. `timeline_ptr(i32) → i32` receives the full table size. Both addresses must be nonzero, 16-byte aligned, valid and disjoint. After checking, zero both regions, then populate parameters, the first three header fields and the input array.
3. `map_timeline() → i32` must return zero before host validation. A failure, exhausted budget or trap commits nothing.

Use packed little-endian data. The header contains four `u32` values in order: input count N (1–200000), output capacity 400000, ticks per second 600000, and actual output count K (initially zero). Follow with N+1 records `(i64 value, u32 timescale, u32 reserved)` for presentation starts and the last end. Require a positive denominator, a zero first time and strictly increasing rational times. The output region contains 400000 records `(u32 sourceIndex, u32 reserved, u64 endTick)`. Write only K and its first K records. Size is `16 + 16 × (N+1) + 16 × 400000` bytes, at most 9600032.

Validate against original host bounds. Require unchanged parameters, fixed header, and input, zero reserved fields and unused output slots (indices `K…399999`), 1 ≤ K ≤ 400000, and `sourceIndex < N`. Intervals are contiguous, start at zero, and exclude their end. End ticks strictly increase with the first `endTick > 0` up to at most 51840000000 (24 hours). Reject overruns and budget violations. Recheck every chained segment without truncation.

### Exports and Call Order

The requirements below apply only to per-frame phases.

| Export | Signature | Used by | Meaning |
| --- | --- | --- | --- |
| `frame_ptr` | `(i32) -> i32` | All phases | Returns a writable address for `G4Frame` |
| `params_ptr` | `(i32) -> i32` | All phases | Returns a writable address for parameters, in GPU `params` order |
| `state_ptr` | `(i32) -> i32` | `advance` | Interframe state of length `stateBytes` |
| `events_ptr` | `(i32) -> i32` | `advance` | `G4EventHeader` plus events for this frame. `count` is 0 if empty |
| `data_ptr` | `(i32) -> i32` | `advance` | Items in `advance.inputs` order, starting at 16-byte aligned addresses. Each item begins with `G4DataItemHeader` and its `byteLength` excludes padding. A `history` item then stores one f32 per channel of its declared format for each pixel, in row-major order. See [reading history from advance](#reading-history-from-advance) |
| `input_ptr` | `(i32) -> i32` | WASM steps | Images in `inputs` order, each starting at a 16-byte aligned address, with one f32 per channel of the image format for each pixel, in row-major order |
| `output_ptr` | `(i32) -> i32` | All phases | Returns the output address. The program writes one f32 per entry in `outputs` order |
| `buffer_ptr` | `(i32, i32) -> i32` | `advance` and `analyze` with `buffers` | Returns buffer addresses in declaration order. Arguments are the zero-based index and `16 + maximumBytes` |
| `prepare`, `advance`, `analyze` | `() -> i32` | Corresponding phases. WASM steps in the Photo plan use `analyze` | Return 0 for success |

- Each per-frame phase requires its phase function, `frame_ptr` and `params_ptr`. Export `output_ptr` when declaring `outputs`. An `advance` requires `state_ptr` when `stateBytes > 0`, `data_ptr` when `advance.inputs` is nonempty, and `events_ptr` when any use of its plan enables events. A WASM step requires `input_ptr`. An `advance` or `analyze` with `buffers` requires `buffer_ptr`. Unused exports may be omitted. If several plans share an `advance` module exporting `events_ptr`, the host still calls it for a plan without events and writes a valid empty header (`count = 0`, `eventSize = 48`, `reset = 0`). The app calls the applicable `*_ptr` exports in table order. Except for `buffer_ptr`, pass `max(required bytes, 16)`. Return a nonzero 16-byte aligned address with the requested capacity whose range is disjoint from all other returned ranges in this execution, or 0 on failure. Call the phase function before reading outputs. After `advance`, read back state at the same address returned by `state_ptr`.
- The app applies a terminable execution budget to one phase execution. The pointer exports and phase function share it. The host chooses the budget by use. On exhaustion, stop execution and discard that phase's uncommitted outputs and state.
- A nonzero phase return, trap, or exhausted budget fails the execution. The app reports the error and handles the frame under [advancement and commit](#advancement-and-commit).

### Advance Buffers

- `advance` and `analyze` write the full 16-byte `G4AdvanceBufferHeader` and payload at each address returned by `buffer_ptr`, with reserved fields set to 0. `byteLength` must be zero or a multiple of 16 no greater than `maximumBytes`. A zero-length result is valid.
- The host checks addresses, requested ranges, and payload lengths. Bounds, alignment, or length errors fail the phase. Later GPU steps read `analyze` buffers as `analyze.<id>` using the same layout. On success, provide the header and valid payload to the GPU. The node defines the payload layout in 16-byte chunks. In WGSL read it with `G4AdvanceBufferHeader` plus `array<vec4<f32>>` or `array<vec4<u32>>`. Read only within `byteLength`. Data beyond it is unspecified.
- Steps, tiles, substeps, redraws, and retries for a logical frame read the same buffer contents.

### Reading History from Advance

`advance` may read `history` in its plan for small images needing sequential or branch-heavy analysis, such as contour tracing or path planning. GPU steps write the small image to `history`. On the next frame `advance` reads it and returns results to the GPU in buffers.

- List `history.<name>` alongside `data.<alias>` in `advance.inputs`. The host writes entries in the listed order to `data_ptr`. Total the pixels of all listed `history` resources, at most 131,072.
- Reads see the previous frame's committed contents in the current execution context, identical to reads at the start of this frame's GPU steps. The first frame without a checkpoint reads zeros. Resuming from a checkpoint reads its contents. Latency is fixed at one frame.
- Each entry begins with `G4DataItemHeader`. `byteLength` is the byte count of the following data, excluding padding. Reserved fields are zero. The next entry begins at a 16-byte aligned address. Store f32 channels per pixel in row-major order. Width and height are the declared `size`. `format` determines channel count: one for `r32float`, four otherwise. Expand `rgba16float` to f32 under IEEE rules.
- `history` already belongs to cross-frame state. Reading it leaves inheritance, checkpoints, reuse, and zero-initialization unchanged. Stateful Photo reads `history` from its checkpoint when there is a source to inherit. With no such source, first advance reads zeros. A missing required checkpoint is an error. To analyze a small image for the current Photo, use a WASM step in the Photo plan. See [Photo and Live Photo](#photo-and-live-photo).

## Time and Seeds

A source stream is a continuous viewfinder session, an imported video, or an imported motion clip. An imported still has no source stream. Switching cameras, capture modes, recipes, or [resolved node versions or builds](recipe-guide.en.md#dependencies-and-upgrades) starts a new stream. Changing viewfinder resolution or returning from the background also starts a new stream. Recording start and stop, recipe parameter edits, and capture orientation changes keep the stream. See [execution context and inheritance](#execution-context-and-inheritance) for state behavior on rotation. A new source stream starts `time` and `frameIndex` at 0, zeroes state and `history`, and sets `reset` to 1 in the first event batch.

- **`time`.** Seconds since the presentation time of the first source frame. Compute the difference as an exact rational, then round to the nearest f32. For imported video use presentation order after applying edit lists.
- **`frameIndex`.** Zero-based index in presentation order. Unprocessed frames still count, so processed frames may have gaps.
- **`advance` runs only for source frames processed by the current execution context.** `deltaTime` is seconds since the last committed advance in that context, capped at 0.25. With an inherited checkpoint, measure from its source-frame time. Otherwise the first value is 0. Starting a recording or Live Photo task keeps source-frame numbering, `time`, and `seed`.
- **`seed`.** Take the first four bytes of SHA-256(recipe seed as four little-endian bytes ‖ node instance `id` in UTF-8 ‖ 0x00 ‖ `frameIndex` as eight little-endian bytes) and interpret them as little-endian u32. Tiles, steps, redraws, and retries of a source frame share it.
- **Shutter source frame for an ordinary photo.** Select the latest processed viewfinder frame with a sensor exposure timestamp at or before shutter time. The Photo uses its `time`, `frameIndex`, and `seed`.
- **Imported photos and still proofs.** Start at frame 0 with zero time and frame index. Use the recorded interaction timeline when available. Redraws use `deltaTime = 0`.

### Segment clocks

- Carry the source frame index and `time` from the viewfinder into recording. A workspace input selection starts a new stream at zero. Trimming an existing deliverable only restricts export and leaves effect and audio timing intact.
- `from: "input"` preserves image, clock and state without running a plan. A moving plan starts a new segment at frame and time zero even when preserving frame intervals. Reordering uses output times and indices. `sourceIndex` only identifies a source image. Use frame zero for single still evaluation and `stillSeconds` for photo-to-photo time. Accumulate by segment input index and relative time. Finish on the final invocation. The following still segment starts at zero.
- Compute `seed` from the current index and stable instance ID. If upstream depends on state, events, audio windows, tracking or motion, advance in source order and retain needed results or restore frozen results. Never advance again on repeated or reverse reads. Downstream advances independently in output order.
- Isolate stateful conversion plan state by task, use, complete output path and instance. `after` permits stateless processing only (including stateless `advance`), and each `next` conversion manages its own state independently. Advance and commit a shared prefix once. Each planned output becomes the next segment’s `recipe.input`, same-source reference and initial analysis anchor. Use current image orientation, color reference domain and output headroom. Use original projection, motion and sensor data only with valid correspondence. Otherwise apply missing-data rules. Never fabricate events.

## State and Capture

`advance` advances the node per frame. A node is stateful when `stateBytes > 0` or `history` is nonempty. With zero or omitted `stateBytes` and empty or omitted `history`, it is stateless and `advance` computes only current-frame outputs.

### Execution Context and Inheritance

- **State ownership.** The app manages an execution context as the state boundary for a viewfinder, recording, or media processing task. It stays outside the package. Separate contexts may use the same node instance, each holding independent state.
- **Viewfinder saved orientation changes.** Within the same source stream, `time`, `frameIndex`, and per-frame `seed` continue on the original timeline. A stateful instance handles the rotation by its [input plane](#input-planes).

  - An `upright` input rotates with the saved orientation. The first frame in the new orientation starts from zero state and zero `history`, with `deltaTime = 0` and `reset = 1` in the first event batch.
  - A `sensor` input remains in sensor orientation. Advance from the last committed state and `history`, using normal `deltaTime`. Rotating the phone alone does not reset events.

- **Checkpoints.** A successful source frame records state, `history`, `advance` scalars and buffers, source-frame time, and frame index. At Video or Live Photo capture acceptance, freeze the starting checkpoint for delivery: the last one for the same instance and stream before the first source-clip frame. Delivery advances in its own context independently of the live viewfinder. A different delivery size preserves state.
- **Cross-use semantics.** A stateful node's state, `history`, and any `advance` scalar or buffer read in another use must have meaning, units, and layout independent of use and delivery dimensions. Compute size-dependent values in the current use's `prepare`. For cross-use checkpoint inheritance, compare normalized input geometry in the declared [input plane](#input-planes). In the same orientation, the inputs are compatible when their mirroring agrees and their aspect ratios differ by no more than half a pixel of the smaller input. Uses with incompatible geometry require separate stateful instances. Incompatible inheritance at runtime fails execution.
- **Result reuse.** The host may reuse an existing result only if it is equivalent to executing the node again on the actual input.

### Advancement and Commit

- For each processed source frame in a context, run `advance` once when present, then run the steps. Stage successful advance outputs and next state. Redraws and retries reuse them without consuming events again. An advance failure has no reusable result.
- At the start of a frame, `history` comes from the context's last committed frame. The initial content is zero without a checkpoint. A step writing `history` must use `reads: "whole"`. If a step reads and writes the same `history`, the app double-buffers so each execution, including each `repeat` substep, reads the content immediately before it. The first substep reads from before the step and later substeps read the previous substep's result. Subsequent steps read the latest write from this frame.
- Commit next state, `history`, scalar and buffer outputs, and advance time together after the full frame succeeds. On failure, redraw, or retry, discard frame image writes and run the steps from the pre-frame checkpoint while retaining any successful advance cache for this frame. The next frame advances from committed state. A logical frame commits at most once. Redrawing a committed frame does not change later state in the context.
- With `missing: "bypass"`, output passes through the upstream pixels and reference domain. The host schedules subsequent nodes and delivery bridges based on that actual domain. Per-frame `advance` still runs and commits on success, with `history` carried forward. Photo reading an existing checkpoint still reuses its advance result. If a failed frame is abandoned, discard its cache and end the interrupted interaction with `reset = 1` on the next advance.

### Photo and Live Photo

- **Stateful Photo** reads the checkpoint committed after the shutter source frame. It reuses `advance` results from that checkpoint. Its plan reads state, `history`, and use-independent `advance` scalars and buffers from the checkpoint and uses its own `prepare` for Photo dimensions. It must never write `history`. Stateless nodes compute from actual Photo inputs.
- **Without an inheritance source**, for example when an instance has never advanced, run the first `advance` with zero state and `history` and `deltaTime = 0`. Nodes must produce a representative image on first advance. See [stateful and dynamic effects](node-guide.en.md#stateful-and-dynamic-effects). A required checkpoint that is missing, damaged, or incompatible is an error.
- **Video and Live Photo orientation** freezes at capture acceptance. The viewfinder and delivery use the saved orientation and mirroring from acceptance for the duration of the take. Each node still runs in its declared input plane. Device rotation during the take does not trigger a viewfinder orientation reset.
- Video and Live Photo process actual frame order and times with frozen initial state. Live delivery, resuming a live prefix and full post-capture runs follow the same commit and inheritance rules. Freeze live inputs and touches at acquisition and supply analysis for the matching frame.
- **The Live Photo still** shares `uses.motionPhoto` with the motion clip. A new capture reuses the first actual motion frame. For imported pairs the clip determines the source branch and clock. Decode the high-resolution still from its own original, report its actual `capture.source` and use a supported host adaptation to align with the reference domain required by that branch. If source, geometry or state cannot be aligned, the use is unavailable. At each stage apply the [paired time mapping](node-guide.en.md#moving-results-and-duration) and use the checkpoint committed after advancing the frame covering that time for the photo plan. If there is no state to inherit, advance the motion clip frame by frame from zero. The still neither starts separate motion state nor selects `uses.photo`. Generated Live Photos take their key time from the conversion outlet.

### Host Guarantees

The app provides the following behavior for nodes to rely on.

- **Resumption.** For pending computation, first restore the [versions and builds locked at task acceptance](recipe-guide.en.md#dependencies-and-upgrades). Restore the last committed checkpoint and any successful advance cache for this frame. Continue the same logical frame without advancing twice. Never pass old state, `history`, or caches to a substitute version or different build. A sealed deliverable needs no further node execution.
- **Data reuse.** Time and location may be reused within their validity windows. See [node declarations](#node-declarations) for analysis reuse.
- **Events belong to the next frame.** Each delivered event is consumed once in a logical source frame per subscribed context. Initial task replay uses the frozen events. Redraws, steps, and retries of that frame do not consume them again. Each frame receives at most 128 events. Touch begins, ends, and cancels have priority in original order. Deliver at most eight move segments per pointer per frame. Consecutive moves may be coalesced or omitted when capacity runs out. Never merge across a press or release. If begins, ends, and cancels exceed the remaining capacity or the consumer falls behind the retained input window, end old touches with `reset` and resume from new physical presses. Use the header's `count` to read events.
- **Advance and GPU history reads agree.** `advance` reads the same committed `history` that the GPU sees at the start of the current frame, pixel for pixel, with `rgba16float` expanded to f32 under IEEE rules.
- **Reproducibility.** For the lifetime of the task, preserve the capture time, random values, available location, runtime data, and accepted events, or enough information to reconstruct them exactly. Use the original values for redraw, retry, or task recovery without querying again. The recipe remains read-only during the task. Reproducibility covers a single capture only. Across app versions, OS versions, or devices, system analysis models, GPU floating-point differences, and official node patches can change the output of the same recipe.
