# Create a G4C camera

[简体中文](camera.md) · [Photo camera starter](camera-starter.md)

For a doodle camera, find out where the drawing should appear. Use G4C layers for the viewfinder frame. Use the [recipe workflow](recipe.en.md) for a border in every saved photo. If the user wants both, design and check each separately. A recipe alone can deliver an image-only change.

## Make a working shutter first

1. Check for camera level 1 support, camera import and the requested modes in the target app. The complete Skill includes the [format guide](../references/camera-guide.en.md), checker and examples. No separate camera SDK is required.
2. Choose one action sequence, such as tapping to focus, shooting and reviewing a thumbnail. Create the directory from the [starter](camera-starter.md). Keep one viewfinder, an operable shutter, and one-tap access to the album and settings when idle. Check hit targets, both orientations and both languages after adding artwork. Use localization keys for translated text. Printed lettering stays as drawn.
3. Give a new work separate trial and release IDs, each starting at revision 1. After installation or distribution, raise the revision for the affected ID when the root manifest changes. Supply a 1280 × 960 JPEG cover without a title or watermark at `media/cover.jpg` (up to 512 KiB), its source and usage rights in `licenses/cover.txt`, and the camera license in `licenses/license.txt`. Credit reused content, identify licenses and describe changes. Remove private metadata.
4. Use `cameraLevel: 1` at the root. An empty `recipes` list allows shared recipes. For a bundled look, verify each G4R independently. Expand each complete recipe under `recipes/<id>/`, preserve its manifest bytes and record its ID, revision and manifest SHA-256 in the ordered camera list. Check each recipe against its own `g4Level`.

Apply the [complete instance rules](recipe.en.md#complete-instance-parameters) to each bundled recipe. Check each `.g4r`, then review `creator` in the final `.g4c` report and inspect `officialNodes[].parameterCheck`, `compatibleCaptureModes` and `notChecked` for each entry in `recipeChecks`. Serve the same checked package when generating an import code.

`compatibleCaptureModes` lists the body's modes that match enabled recipe inputs, in camera order. A photo-only body cannot select a recipe with only video input enabled, even if the recipe outputs a photo. An empty list triggers a warning and fails `--release`. Compare the `enabled` values in the recipe's `uses` with the body's `captureModes`. Adjust the routes and controls or remove the incompatible recipe. Verify capture and delivery on the target device.

## Customize the interaction

| Goal | Design and verify |
| --- | --- |
| Hand-drawn frame and pet sounds | Stack `finder`, `quick` and a transparent frame image in order. Point both overlays at the same finder via `onFinder`, set `pin: "fill"` and omit `inset`. Check all edges with controls expanded. A recipe quick setting and a node provide sound playback. The body places the controls. Verify the saved photo retains the intended framing. |
| Tap to switch lenses | Set `lensPolicy: "physical"`. Set `source: "physicalLenses"` and `select: "cycle"` on a `repeat` layer. Verify that the control hides on the front camera, skips switching with one rear lens and cycles multiple rear lenses. Check failure recovery and focus after switching. |
| Recording feedback and print animation | Use `when` for visibility and `bindings` for movement or progress. A staged print needs root `photoCycleMs`, all four `body.stages` entries (preparing, presenting, holding, dismissing) and exactly one top-level dismissal group. With the starter’s album ID, set `"motion":{"kind":"moveTo","target":"album"}` on that group and use one layer with `preview: "capture"` inside it for the current shot. Check late images, holding, dragging, dismissal and reduced motion. Verify saving independently. |

Consult the toolkit’s [Schema](../references/camera.schema.json) for page, layout, component and localization fields. Use `finder.focusMarker` for feedback only. Its layers and referenced components receive no touch input, so controls such as `interaction` and `slide` have no effect there. The regular check warns about these layers and `--release` rejects the package. Move the controls outside the marker. Configuration, capture and presentation each follow app events. Level 1 excludes arbitrary keyframe scripts and direct bindings from the body to a specific recipe quick setting.

## Build and deliver

Work from the installed Skill directory on macOS with Python 3.11+ and Apple Swift command line tools (`xcrun --find swiftc`). The checker compiles the included Swift source locally. Use fresh paths. Run init once, then edit the body and both translations before building. Omit `--from` for the minimal starter.

```sh
python3 scripts/camera_package.py init my-camera --from after-school --title "Blue Hour"
python3 scripts/camera_package.py build --trial 1 --index-files my-camera blue-trial.g4c
python3 scripts/camera_package.py check blue-trial.g4c
python3 scripts/camera_package.py preview blue-trial.g4c blue.html
```

Preview the default language first. Add `--language en` or `--language zh-Hans` with a new HTML filename to inspect the translated body. Use tags from the camera’s `localizations`. Missing strings fall back to the default language. Each embedded recipe lists unverified steps in `recipeChecks`, including shader compilation, media decoding and delivery.


Build from the original directory with `--trial N` for a stable, separate trial ID at revision N. Only the output root manifest changes. Increase N when updating an installed trial. For distribution, rebuild from the original directory without this flag to use the source ID and revision. The `--release` check rejects trial IDs and cannot be combined with `--trial`.

Follow the field path in the validation message. Correct missing fields, unknown fields or duplicate keys before rebuilding.

Open the HTML file locally and toggle hit areas. This is a design-coordinate diagram, with the cover in the finder. Verify actual states, gestures and motion on the device. For a byte-for-byte example build use `assets/cameras/field-m`, `assets/cameras/mms-03` or `assets/cameras/after-school` as the source directly. For a new work use init to assign an independent camera ID. Keep credits and record changes. Editing bundled recipes requires their own identities and file indexes.

Use `--index-files` only when the root lacks `files`. Add `--recipe look.g4r` to this build command to append a checked recipe to the output only. Repeat for additional recipes. Preserve the input files to rebuild. Check warnings, unverified items and both digests. The publisher’s `--release` requires zero warnings and license notices. Read `recipeChecks` by recipe ID for built-in references and unchecked items. Verify parameters and shortcuts in the app even with zero warnings. Embedded recipes use the same [offline checks](recipe.en.md#start-on-a-computer). Check that the installed rules match the target app version. Check the actual target app before claiming support.

On a compatible version of GUGU for iOS, open the `.g4c` from Files or AirDrop, or choose Import Camera under Settings → Switch Camera. With permission to share on a trusted LAN, run `python3 scripts/serve_import_qr.py blue-trial.g4c --qr blue.png --port 0`. Scan with the GUGU viewfinder or system camera to import. Add `--download-qr download.png` for a separate file download code. Stop sharing with Ctrl+C when done.

Select the imported camera in camera management to use it. An identical package reuses the existing installation. A higher revision requires confirmation. A different digest at the same ID and revision leaves the installed camera intact.

Report source, package checks, import, device interactions and saved media separately. Check each declared mode on an authorized device. Time image preparation, display and library delivery separately. Identify unverified steps.
