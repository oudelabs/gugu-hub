# Recipe workflow

English · [简体中文](recipe.md)

Turn an imaging goal into a repeatable GUGU recipe. The [recipe guide](../references/recipe-guide.en.md) and [G4 package format](../references/g4.en.md) govern package fields.

## Quick start

**In GUGU.** In the recipe editor, add the nodes you need and connect them. For a `.cube` or PNG 3D LUT, add the built-in LUT node and select the file from the material row. Check the LUT's input and output color spaces against its documentation, then tune the strength and node order. Record any assumption about an undocumented LUT. Save, shoot a test, pick a representative cover, and export `.g4r`. Check the export on a computer if one is available.

**On a computer.** Start from a recipe exported by the target app that already uses the built-in LUT node. Extract it to a clean package directory. Keep the confirmed node ID, version, parameter keys, and routes. Add the new LUT to `materials/`, repoint the material reference, set the color spaces, and remove unused materials. PNG LUTs require the documented grid layout. Set the recipe ID and revision for your work. Packaging computes the package identity. When you only have a LUT, use the app workflow to establish a compatible recipe.

```sh
python3 scripts/pack_g4.py --prepare /path/to/package out.g4r
python3 scripts/g4_check.py out.g4r
```

Run these commands from the skill directory. Use the [handoff checklist](#handoff-and-release) and [import the same candidate](#import-on-a-phone).

## Define the look

- Describe visible targets for tone, highlights, blacks, skin and neutrals, saturation, texture, and grain. Identify relevant input types, acceptable tradeoffs, and difficult scenes. Record the source and license of any reference that you reuse as test input.
- Pick a `category` that describes the result. Use the [built-in node catalog](../references/official-node-capabilities.en.md) before developing a node. Test whether the result can be reached by changing node order, parameters, or materials. Add a new node only for an unmet capability.
- Save actual RGBA values in recipe parameters. Treat a picker or swatch name as an editing shortcut. When a dependency changes, verify its exact identity, update the recipe revision, and retest the affected uses.

## Routes and viewfinder performance

All four uses need working routes: viewfinder, photo, Live Photo, and video. Record whether each uses the full look, a lighter route, or pass-through. Check that real delivery matches the intended behavior and that a missing capability, disabled node, or swallowed error does not masquerade as coverage.

| Use | What to decide and check |
| --- | --- |
| Photo | Choose `uses.photo.route` and any required multi-frame acquisition. Check the actual saved photo, input choice, and RAW development. |
| Live Photo | Select the motion route and still-frame source. Check the still and motion clip pair, its key moment, timing, and optional audio. |
| Viewfinder | Start with the node's `variants.preview` plans. Set the device and frame-rate goal. Use the capture mode's `preview` route when simplified node plans are too expensive or need different composition. |
| Video | Select `uses.video.route` and test the saved video. Verify timing, orientation, playback, and audio where enabled. |
| Imported media editing | Apply the recipe to a photo, video, and Live Photo. Verify the exported result, point/layout/crop editing, and state when sensor inputs and shutter checkpoints are unavailable. |

Keep the viewfinder close enough to the final look to guide composition. Test the same framing and source with bright points, a face, and shadow texture. If you drop expensive full-resolution processing in the viewfinder, retain its important composition cues with a lightweight plan or route. When nodes share state, check checkpoint inheritance, rotation, and geometry. [On-device measurement](../references/review-evidence.en.md#on-device-and-performance-evidence)

## Tune and check

- Compare the candidate with the same framing, input type, source transform, crop, and settings. Test the full image and pixel-level detail. Keep difficult cases and at least one input that did not guide tuning.
- Select RAW development and any Log or system branch deliberately. GUGU bridges the declared reference domains. A node that transforms `scene` to `display` takes responsibility for that forward transition. Check LUT domain and clipping in actual saved outputs.
- Check parameter defaults, extremes, transitions, resizing, orientation, and interactions. Match visible changes to the intent of the recipe and verify that the required controls work in the editor.
- Run `g4_check.py` for the actual package. Read its warnings and remaining checks. The supplied browser tool can preview an individual node. Use an appropriate executor or GUGU on a phone to evaluate the entire recipe.

## Packing and identity

- Choose the recipe ID and revision under the [identity rules](../references/g4.en.md#identity-and-versioning). Keep only packaged files in the staging directory. The packer includes the files in that directory.
- Include the root manifest, default language strings, authorized materials, a license for your recipe, and a complete cover source and license. Use a representative 1280 × 960 JPEG at `media/cover.jpg`. Keep it at or below 512 KiB and strip identifying metadata. For a quick candidate you may use a compliant temporary cover. Replace it with a real representative image for publication.
- Reference built-in nodes by ID and version. Supply third-party nodes under `nodes/<id>/<version>/` and use their exact digest. Package each included node before extracting its contents into a recipe staging directory. `--prepare` fills the recipe's file inventory and included node references. The packer does not regenerate the file inventories or sources of included nodes.
- Remove current capture data and review material such as EXIF, location, face analysis, and unlicensed test photos. Keep materials and license notices that belong to the recipe.

## Import on a phone

Open the `.g4r` using Files or AirDrop. To use a QR code, keep the phone and computer on the same local network and use `qrencode` or Swift/CoreImage on macOS.

```sh
python3 scripts/serve_import_qr.py out.g4r --qr import.png --port 0
```

Scan `import.png` from the GUGU viewfinder or with the system camera and follow the prompts. Imports from the viewfinder or by opening the file in the system select the recipe after adding it. Select it manually after importing from the recipe management page. For a download QR code, add `--download-qr download.png`. Stop the server with Ctrl-C after transferring.

## Handoff and release

- [ ] **Quick trial.** Include the `.g4r`, validation result, key settings, dependencies, and what to try on the phone. Identify any pending device test.
- [ ] **Approval.** For the same candidate, record photo, Live Photo, viewfinder, video, and imported media editing results and pending tests. Include the intended look, inputs, exact dependencies, license sources, and known limits. [Recipe checklist](review.en.md#recipe-checklist)
- [ ] **Authorized publication.** Freeze the final candidate. Run `g4_check.py --release` with zero warnings and validate the cover and any included node covers. Record ID, revision, `digest`, `sha256`, and `bytes` in the README. Generate `SHA256SUMS.txt` with `shasum -a 256` or `sha256sum`. Publish the final `.g4r` and checksum as Release assets. Keep source, terms, and rebuild steps in Git.

If you find a defect in a node, return its package identity and evidence to the node workflow. Update the recipe revision and recheck the affected routes after a fix.
