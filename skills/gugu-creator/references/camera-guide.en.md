<!-- Generated reference from docs/cameras.en.md. Reference set version 2026-12-19. Run commands from the skill directory. -->

# G4C camera package

Version: 2026-12-19. English · [简体中文](camera-guide.md)

**Camera level 1 shipped with GUGU iOS 1.1.0.** The outer camera uses `cameraLevel`. Embedded [recipes](recipe-guide.en.md) and nodes use their own `g4Level`. Check both levels independently.

## Files and identity

On compatible versions of GUGU for iOS, open a camera from Files or AirDrop, choose it in camera management, or scan a local network import code with the GUGU viewfinder or system camera. The code carries the SHA-256 of the raw root `manifest.json` bytes in `sha256`. Select a newly installed camera in camera management to start using it. Updates require confirmation.

A `.g4c` is a ZIP for one camera with `manifest.json` at the root. Follow the [G4 file format](g4.en.md#file-format) rules for compression, entries, ZIP64, archive structure and agreement between local headers and the central directory. Use lowercase ASCII letters, digits, hyphens, underscores and periods. No path segment starts with a period. Include regular files only. Exclude wrapper folders, scripts, hidden files and links. The [formal schema](../references/camera.schema.json) ships with the tools. Keep it outside the camera.

| File or field | Rules |
| --- | --- |
| Identity | Set `type` to `ai.oude.camera`, `cameraLevel` to integer 1, `id` to a lowercase UUIDv4 and `version` to a positive integer revision. Hash the raw root manifest bytes with SHA-256 for identity. Hash the full file separately to check transfers. |
| Language | `title`, `description` and `body.gestureGuide` use string keys. Map language files in `localizations` and choose the fallback with `defaultLanguage`. Use `localizedText` for translated layers and `text` for fixed lettering. |
| Capture | `captureModes` is an ordered nonempty list of distinct values from `photo`, `motionPhoto` and `video`. Available modes depend on the body, selected recipe and device. Optional `fixedFraming` supports 4:3, 16:9 and 1:1. |
| Body | `body.page` points to the viewfinder page. `body.layout` optionally selects a layout document. Validate against `page`, `component`, `layout` and `strings` under the schema’s `$defs`. Keep referenced images, sounds, fonts and components under `body/`. Remove unused files. |
| Recipes | `recipes` holds up to 16 entries. Leave it empty for shared recipes. Each entry records the ID, revision and raw manifest digest. Expand each complete recipe under `recipes/<id>/`. Exclude nested archives and built-in node packages. |
| Index | Generate `files` with the packager. Each relative path has `bytes` and `sha256`. Exclude the root manifest and separately validated platform builds in embedded nodes. Reformatting an embedded recipe manifest changes its digest. |
| License and cover | Point `license` to a notice under `licenses/`. Credit the cover in `licenses/cover.txt`. Use `media/cover.jpg`, 1280 × 960, at most 512 KiB, without titles or watermarks. |

## Modes and framing

- GUGU Creator lists the modes shared by the camera's `captureModes` and each embedded recipe's enabled inputs (`uses.<use>.enabled` set to `true`) in `recipeChecks[].compatibleCaptureModes`, in camera order. A video-to-photo conversion still uses video mode. If any embedded recipe has no matching mode, a normal check warns and `--release` fails. Actual availability also depends on the app and device support for preview, capture and delivery.
- On first use, choose the first mode in `captureModes` order that the body controls, recipe and device all support. When returning to a camera, prefer its last confirmed standby mode if still available. A body with tap for photo and hold for video returns to photo standby on release.
- When [selecting a recipe](recipe-guide.en.md), keep the current mode if possible. Otherwise use the body order above. Disable incompatible choices and reject edits that would remove the last compatible mode of the active recipe. On recovery or update, if the previous mode is unavailable, select a compatible mode in body order and notify the user. Return to the Original recipe only when no compatible mode remains for the saved recipe.
- Dual camera, manual segments or steady capture may need native controls. Use them only for a compatible combination and keep the body's mode restrictions. If preparation fails, keep the previous combination and explain the failure. Discard stale shutter requests.
- Explicit dual-camera framing takes priority over `fixedFraming`, then the user's framing for this camera. Do not crop the composite again to the body framing. The recipe controls the final canvas.

## Shooting page

Standby means `phase: idle` and `configuration: ready` with no pending configuration target. A shutter shown only during a switch cannot serve as the standby shutter. For compatibility with earlier app builds, keep the shutter control unconditional and switch its artwork instead.

Layers draw in array order. Each `frame` uses `[x,y,width,height]` in its parent’s design coordinates. Every idle layout needs a viewfinder, focus, shutter and visible one-tap album and settings buttons. Each button measures at least 36 design points on both axes. Both buttons must fit entirely in their immediate parent canvas. Check position, scaling, mirroring, rotation and clipping through all ancestors. Controls and markers entirely outside the visible area cannot count as standby controls. Verify window-dependent placement, bindings and occlusion on devices. Provide a reachable control for each declared mode. The app confirms availability, actions and delivery.

- Place the viewfinder with `finder` and recipe controls with `quick`. Draw with `shape`, `image` and `text`. Compose with `group`, generate options with `repeat` and show graduations with `scale`. Use `body.states` for local choices, `when` for visibility and `bindings` for numeric changes.
- Use `finder.focusMarker` for focus feedback. Its layers and referenced components receive no touch input and cannot serve as standby controls. Creator warns about inactive interactions or slides there. Fix them before running `--release`.
- Bind taps, holds and drags through `interaction`. The default lens policy is `physical`. With `automatic` the device selects lenses. Show the pending state through `configuring` and read the actual selection after confirmation. A lens or exposure change does not confirm capture.
- For optional print feedback, enable photo mode, set `photoCycleMs` to 1 through 2500 ms, supply all four `body.stages` and add one top-level dismissal group. Wait for the current result and minimum delay, present it, hold, then dismiss to the album automatically or by drag. Display the current result with `preview: "capture"`. Keep stage and capture progress separate. The app handles timeouts, failure, interruption and reduced motion.

For multiple products from a photo or motion photo, traverse selected leaves depth first in the declared `outputs` order at each level. Show only the first final product matching the capture mode in `preview: "capture"`. For example, if a motion photo produces a still followed by a motion photo, show the latter's paired still and movie. If no product matches or the chosen result is missing or late, skip presentation. Never substitute a different product or a finder frame. Deliver, save and retry each product using its full path.

## Limits and updates

Allow up to 528 MiB for the ZIP, 10,000 files and 512 MiB unpacked, including up to 64 MiB for the body and 256 MiB per recipe. Each JSON file is at most 2 MiB. Expand up to 512 layers at up to 8 component levels. Static PNG and JPEG images measure up to 2048 pixels per side and 32 million pixels overall. Use up to four TTF or OTF fonts, 8 MiB each and 16 MiB total. Sounds use mono or stereo linear PCM WAV at 8 to 48 kHz. Shutter and print sounds allow 256 KiB and 2.5 seconds each. Other cues allow 128 KiB and 0.5 seconds each.

Use separate camera IDs for local trials and distribution. Each starts at revision 1. Trial builds never advance the release revision. If an old ID was used only for test installs, leave it with those installs and choose a fresh ID for the first release. Keep the ID of a distributed or bundled camera.

For each ID, an installed, distributed or bundled revision identifies one root manifest digest. If the raw manifest bytes change, keep that ID and use a revision higher than any already used for it. An uninstalled, undistributed draft may keep its revision. Recompressing the ZIP alone keeps the revision.

Reimporting the same ID, revision and digest only locates the installed camera. Reject a lower revision or a different digest at the same revision. Updating an external camera requires confirmation. External packages cannot replace built-in cameras. Embedded recipes have independent identities and revisions. Changing a recipe manifest also changes the camera manifest, so apply the same revision rule to the camera.

When upgrading the same camera, compare factory revisions by embedded recipe ID. Reject a downgrade or a changed digest at the same revision. For example, reject a camera upgrade from revision 1 to 2 if an embedded recipe stays at revision 3 but changes digest. Standalone recipe coexistence rules do not apply here. Bind confirmation to both camera digests. Replace only the retained recipe's factory snapshot and preserve even an unedited local copy. Only an explicit restore creates a new local revision from the snapshot. Before removing an entry, confirm retention as an independent copy.

Reject updates or removal while a task holds the camera or an embedded recipe. Do not queue the operation. A capture with a shared recipe still holds the original camera after switching to another camera. After the last task releases it, require a new request and confirmation. See the [camera workflow](../workflows/camera.en.md).

## Declarations and interaction

The [field reference](../references/camera-fields.en.md) lists required fields, choices and nested objects. Names are case-sensitive. Reject duplicate keys, unknown fields, explicit nulls and non-finite values. The largest absolute integer is 9007199254740991. Revisions start at 1. Each path segment is at most 255 bytes and the entire path at most 640 bytes. Only flat packages are accepted.

| Scope | Behavior |
| --- | --- |
| `image` | For a source image, omitted mode and `fill` scale each axis independently to the frame. Only a source accepts `tile`. Require positive `tileWidth` for tiles and forbid it otherwise. Repeat from the top left at the original aspect ratio and clip at the edges. Album, recipe and capture previews follow their own rules. Only album accepts `albumFrame`. Its `color` requires that frame. |
| `interaction` | Camera operations are `flash`, `torch`, `flip` and `toggleManual`. A menu must be a standalone tap. Double tap requires drag. Long press requires tap or drag. Neither long press nor its accompanying tap may be photo or shutter. Parameter actions and drag on one target must use the same parameter. |
| `tap` with `drag` | Require a vertical drag. Forbid long press and double tap. Crossing the threshold cancels the tap even if the gesture reverses. Independent drags can be horizontal, vertical or angular. Only angular drags accept tickLimit. |
| `hold: "record"` | Require a photo tap. Allow optional vertical zoom only. Forbid long press and double tap. Hold defaults to 400 ms, long press to 500 ms. Only a release before 200 ms without dragging triggers a photo. Interruptions and cancellation before the first frame must end the original request. |
| `body.states` | Define 1–16 states with 2–16 distinct values each. The first is the default. Use set, cycle or toggle. Toggling a named non-default value twice returns to the first value. A toggle without a target and a slide require two values. Each layout reading a state must have its own way to change it. |
| `when` | Up to eight atoms per layer. Count three levels including the atom, at most two nested operators from all, any and not. Use phase for capture and stage for presentation. |
| `bindings` | Bind each property at most once. Images and groups with bindings cannot have interaction. A slide group cannot have bindings. Text can have both. Only a stroked circle with a trim binding can combine shape bindings with interaction. A portable pattern is a parent action with passive children that read pressed state and progress. |
| `motion` | Use rotate for a dial, slide for travel, pulse for opacity, curl for a print and moveTo for dismissal. The slide gesture uses group.slide independently. A stage plan requires exactly one top-level dismissal group targeting an album button available in every layout. |

Map a value with `t = (value − from[0]) / (from[1] − from[0])`. Input endpoints must differ. Clamp t to 0…1 by default and interpolate between the output endpoints. Keep the base value if the source is unavailable. Apply scale, mirroring, rotation, offset and opacity in that order. The page shares one budget of 512 expanded layers across all layouts. Count each component occurrence, excluding generated repeat items. Count pixels once per image path, including identical files at different paths.

Wait for the matching result and at least `max(preparing.minimumMs, photoCycleMs − presenting.durationMs)`. Present for presenting.durationMs. Holding can play a muted clip once and can dismiss automatically. A cancelled or short drag returns to the resting position. A successful release dismisses over dismissing.durationMs. Use preparing, presenting and dismissing as sound events. Clip length never drives the stage clock. Reduced motion preserves capture status and delivery.

## Layout allocation

1. Select split for a divider, a short edge of at least 560 points or a landscape window with a portrait or square page. Otherwise select side for height/width at most 1.62 and standard for taller windows. Missing optional plans fall back to standard. Band IDs and includes aliases must be unique within a plan. Match layers by region. Unscoped top-level layers use the window.
2. Use the safe rectangle unless fullBleed requests the window. Use either pane or rail. For a pane, inset the safe rectangle by 16 and leave 12 points on either side of a matching fold. Without a fold, split portrait height equally. In landscape place the divider at `max(172, min(W/2, W − minWidth − 12))` from the left. Assign the first area to pane and the second to rows. Place the rail on the larger safe edge, right on ties. Take the larger of design width and that inset. Cap the top gap at the spare height.
3. Let A equal the top inset if the first row uses safeTop, otherwise zero. Add top − A to the origin. Height H is the remaining height plus A less top and bottom, at least one point. Center and cap width W at plan maxWidth. Each row gets `max(1, min(row.maxWidth, W − 2 × inset))`, defaulting the cap to W. Fixed rows take design height, at least A for safeTop. A sole fixed row takes H. At most one flexible row derives its height from width and aspect ratio.
4. F equals H less all heights and gaps. For negative F shrink the flexible row by −F down to one point. Add `min(extraGap, max(0,F)/max(1,n−1))` between rows. If total R including gaps exceeds H, scale by H/R. Otherwise use align to distribute spare height, defaulting to top for a positive A or a rail and center otherwise. Apply each gap before its row. Recompute flexible width from final height and scale other widths uniformly.
5. For axis ratios sx and sy, let s be the smaller. Fit scales center offsets and size by s. Fill scales both by axis. Proportional scales offsets by axis and size by s. Other pins keep size and their edge or center offsets. Resolve onFinder last against the visible finder rectangle with inset.
