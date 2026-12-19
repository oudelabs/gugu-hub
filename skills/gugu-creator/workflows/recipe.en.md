# Recipe workflow

English · [简体中文](recipe.md)

Turn an imaging goal into a repeatable GUGU recipe. The [recipe guide](../references/recipe-guide.en.md) and [G4 package format](../references/g4.en.md) govern package fields.

## Align on the look

- When a style label has plausible interpretations that would produce visibly different results, research examples with traceable sources. Show the user a few representative images with links to the original work. Describe what visibly changes across the options, such as highlight spread, shadow color, texture, or distortion. Explain what depends on the subject, lighting, framing, or compositing and what the recipe can reproduce.
- Use one prompt to ask which reference is closest or what feature to retain, soften, or avoid. If the differences are still hard to see, make lightweight proofs using the same authorized original that matches the intended subject. Confirm the direction before selecting the final nodes, tuning, and packaging.
- If the user already supplied a clear reference, specified the visible result, or delegated the choice, proceed to a trial with that direction. Credit references used in the discussion. Check permission separately before using them for proofing, packaged materials, or covers.

## Optional choices

Offer choices during the first discussion of the look. Ask once about unresolved decisions that affect the result. Let the user choose any subset or delegate everything. Preserve existing choices on edits and recheck the cover if the effect changes.

- **Cover.** Use an authorized result from this revision or process a permitted original through the complete recipe. Accept subject, pose, background and crop preferences. By default, choose a representative result that reads well at thumbnail size. If the user wants to choose, show two or three numbered thumbnails side by side when available. Keep the selected original and match its approved framing in a landscape 4∶3 crop. A compliant temporary image is acceptable for trials if identified as temporary in the handoff. Report missing material or rights before final delivery.
- **Presentation.** Accept a name, description, language, category and tags. Default to the user's language and suggest one category based on the look and shooting method. Allow uncategorized. Use only confirmed credits and permissions.
- **Shooting.** Accept default strengths, ordered quick controls and a first-use hint. Default to the key adjustable parameters and include a hint only for special actions. Check parameter availability and supported uses.

For example, a user might ask for “Evening Breeze, cover two, keep the person on the right, only grain and diffusion on the quick bar.” Apply these choices, fill in the rest and report the selected image, category and controls at handoff.

Automatic app thumbnails and local album overrides are for local display. Inspect the actual packaged image after export. For a complete recipe, stage the chosen `media/cover.jpg` and its source, creator and license in `licenses/cover.txt`. Update the strings, manifest and file list, then pack with `pack_g4.py --prepare`. The following command is for a single-node trial only. Omitting `--cover` generates a trial placeholder.

```sh
python3 scripts/pack_g4.py --wrap-recipe --title "Evening Breeze" --category color --cover chosen.jpg effect.g4n trial.g4r
```

For a release candidate, supply `--cover chosen.jpg --license recipe-terms.txt --cover-notice cover-credit.txt` to the wrapper. Use separate UTF-8 files for your contribution’s terms and for the image source, author and terms. Preserve the original node’s notices. `--release` rejects the wrapper’s trial notices.

Keep selection notes and unused candidates outside the package. Recheck the package after replacing the cover. Exclude local thumbnails, placeholders and unauthorized originals from publication.

## Check the target app

- Identify the recipient's platform, GUGU version, and key uses before selecting nodes and routes. Prefer a working export, the node library, or documentation scoped to that version. State the baseline if the version is unknown. Ask for the version if an essential capability depends on it and the available evidence is inconclusive. Visual proofs can proceed meanwhile.
- Check the G4 Level (`g4Level`), [built-in node IDs, versions, and settings](../references/official-node-capabilities.en.md), source compilation and runtime inputs for custom nodes, and the routes, input sources, and optional fields for all four uses. The public format defines what the fields mean. The target app determines which capabilities can be imported and executed.
- Start with the simplest route the target app can import. G4 Level 2 binds Live Photo through `uses.motionPhoto.route`. Check the paired key time under [rendering and delivery](../references/recipe-guide.en.md#rendering-and-delivery). The first release's `uses.motionPhoto.motion` belongs to the old format and cannot appear in a G4 Level 2 manifest.
- For independently editable Live Photo and video looks, bind separate routes and instance IDs. Both can reference the same node package. Use a target build with G4 Level 2 support for per-mode sources and shortcut targets. [Complete recipe](../references/recipe-guide.en.md#recipe-manifest-example) Keep a stateful instance in both a mode’s viewfinder and its delivery route when checkpoint inheritance is needed. [Use bindings](../references/recipe-guide.en.md#use-bindings)
- If a new compilation requirement or route lacks reliable evidence, use an authorized device, when available, to import a minimal recipe that exercises that capability before refining the look. When revising an existing recipe, carry over confirmed routes and dependencies and recheck the capabilities affected by the change.

## Quick start

**In GUGU.** In the recipe editor, add the nodes you need and connect them. For a `.cube` or PNG 3D LUT, add the built-in LUT node and select the file from the material row. Check the LUT's input and output color spaces against its documentation, then tune the strength and node order. Record any assumption about an undocumented LUT. Save, shoot a test, pick a representative cover, and export `.g4r`. Check the export on a computer if one is available.

### Start on a computer

Use Python 3.11+ from the extracted Skill root. Run the first command once, edit the new folder, then repeat just the last two commands. Keep the package outside the draft.

```sh
python3 scripts/pack_g4.py --init-recipe last-train ../my-look
python3 scripts/pack_g4.py --prepare ../my-look ../my-look.g4r
python3 scripts/g4_check.py --release ../my-look.g4r
```

Choose `last-train` (curves and soft glow), `mms` (tone, RGB split and grain) or `silver` (monochrome film). The new copy starts at revision 1 with a fresh ID, records `derivedFrom` and keeps credits and licenses. Edit both localization files and `manifest.json`. Describe your changes. Before distribution replace the sample cover with a result from your version and update its credit and license.

**Add a node.** Run `python3 scripts/pack_g4.py --instance tone light` with the node's short name and a unique instance ID. The command prints a single complete JSON object. Templates have hand-authored starting values. To preserve settings in an existing recipe, keep that instance. Use `--help` for all templates, including `curve`, `fotufilm`, `grain`, `border`, `text` and `collage`. Fill empty collage slots in the app.

To add exposure to Last Train, append this instance to `nodes`, set `routes[0].nodes` to `["light","dusk","haze"]` and add `"quickSettings":[{"instance":"light","parameter":"ev"},{"instance":"haze","property":"enabled"}]` at the root for exposure and glow toggling. Keep curve endpoints and increasing x coordinates.

```json
{"id":"light","node":{"id":"ai.oude.node.tone","version":"1.0.1"},"parameters":{"ev":0.1,"contrast":0,"highlights":0,"shadows":0,"whites":0,"blacks":0}}
```

**Use your own LUT.** For an authorized sRGB-to-sRGB file at `../my-look/materials/look.cube`, replace the contents of `nodes` with the single instance below. Set `routes[0].nodes` to `["grade"]`. Remove old shortcuts or set `quickSettings` to `[{"instance":"grade","parameter":"amount"}]`. Amount ranges from 0 to 100. Match the encodings to the actual LUT. PNG also needs a `layout` in the material reference.

```json
{"id":"grade","node":{"id":"ai.oude.node.lut","version":"1.0.1"},"parameters":{"lookup_table":{"package":"recipe","path":"materials/look.cube"},"amount":80,"input_encoding":"srgb","output_encoding":"srgb","interpolation":"tetrahedral"}}
```

**Check materials.** Packaging and preview share a 3D LUT decoder. A 512×512 PNG may be `squareTiles` or `hald`, depending on its sample order. It cannot be a `horizontalStrip`. Check the sample order even when dimensions match. A `.cube` needs the default domain and a complete 3D table whose samples remain finite in half precision.

**Prepare a shareable copy.** Move unused files out of `materials/`. Apply orientation to a copy of each photo, then remove EXIF, XMP and comments while keeping the required color profile. For existing packages, inspect `materialIssues`. Packaging, QR sharing and `--release` block those issues. Check visible private details and permissions separately. Keep the originals intact.

**Identify the tools.** Run `python3 scripts/g4_check.py --identity` to print the contents of the report's `creator` field. `releaseSHA256` identifies the release manifest covering scripts, references, instructions, workflows and examples. `checkerSHA256` and `rulesSHA256` identify the checker and rules files in use. Compare all three even when `iosVersion` and the reference date match. Keep them in reports only.

**Offline scope.** The [built-in validation rules](../references/builtin-validation.json) cover all built-in nodes for the GUGU iOS release named by `iosVersion`. Recipes and cameras use the same rules to check the level, instance parameters, material paths and conversion bindings for each exact reference. The report shows the target app in `levelSource` and the resolved compatible version in `builtin`. An unknown exact version triggers a warning and blocks `--release` even if a compatible version exists. Check the target app and installed Creator versions. Offline checks do not query devices.

The rules record `audioEntryCount` for processing and assist nodes. The limit is four declarations per path, including disabled instances. Conversions contribute the tracks on each output. A timeline may reuse one file at different times. Review `bySource` warnings. Use RAW on photo output routes and Log on viewfinder, video or Live Photo routes.

### Complete instance parameters

Write [every instance parameter](../references/recipe-guide.en.md#node-instances) for the referenced version in `nodes[].parameters`, including unchanged defaults. A list of adjustments can omit unchanged values. Start from a complete instance exported by the matching app version and edit the desired values. Reference built-in materials with `package: "node"` and the exact path. Retain the selector and omit the material chosen by its index. `--prepare` updates file tables and digests without filling in omitted parameters.

For example, Levitan uses `ai.oude.node.oil-painting` 1.1.1. Supplying only the music choice `score` leaves out the lettering and brush images. Include all three entries below. The node selects `score_file` from `score`, so omit it from the recipe.

```json
{"letters":{"package":"node","path":"materials/lettering.png"},"brushes":{"package":"node","path":"materials/brushes.png"},"score":"shore"}
```

Read `officialNodes[].parameterCheck` for each reference. The value `values` indicates static checks of parameter keys, values and material paths. The value `unverified` means the exact declaration was unavailable. In the built-in validation rules, `quickSetting: false` means that a parameter cannot be bound directly, for example when a composite control manages it. This flag is for offline checks only. Never add it to a recipe or node package. Verify eligibility in the app when an older table lacks the flag. Fix the reported instance and parameter names in the draft, then repack. Review `notChecked` and verify shortcuts and runtime behavior in the target app.

### Adapt an existing LUT recipe

You can also edit a compatible app export. Keep the confirmed keys and routes, remove unused materials and follow the identity rules below.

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

Select a plan by [input media and outlet](../references/node-guide.en.md#conversion-inputs-and-outlets). [Bind a conversion](../references/recipe-guide.en.md#conversion-node-bindings) for each applicable use. Add downstream effects with `after` and another conversion with `next`. Verify default camera results and selected workspace results, including previews, saved media, receipts and asset counts.

Declare `enabled` and `route` for all three delivery uses. Enable at least one. Verify the viewfinder, acquisition and all selected results for each available capture mode. Record the intended full effect, lighter processing or pass-through. Preserve valid connections for disabled uses. Never hide errors, reuse stale frames or disable nodes to pass a check.

| Use | What to decide and check |
| --- | --- |
| Photo | Choose `uses.photo.route` and any required multi-frame acquisition. Check the selected results and input choice. For a new multi-frame recipe, declare only `system`, omit RAW development and source branches, and verify standard SDR delivery in all uses. |
| Live Photo | Select `uses.motionPhoto.route` and verify the paired key time. Check the still and motion clip pair, its key moment, timing, and optional audio. |
| Viewfinder | Start with the node's `definition.variants.preview` plans. Set the device and frame-rate goal. Use the capture mode's `preview` route when simplified node plans are too expensive or need different composition. |
| Video | Select `uses.video.route` and check the selected results. Verify timing, orientation, playback, and audio where enabled. |
| Imported media editing | Match the original to its enabled use, source and pairing requirements. Check the export and point/layout/crop editing. Verify state progression and [runtime inputs](../references/node-interface.en.md#availability-by-use) with and without an interaction recording. Imported media has no shutter checkpoint from capture. |

Keep the viewfinder close enough to the final look to guide composition. Test the same framing and source with bright points, a face, and shadow texture. If you drop expensive full-resolution processing in the viewfinder, retain its important composition cues with a lightweight plan or route. When nodes share state, check checkpoint inheritance, rotation, and geometry. [On-device measurement](../references/review-evidence.en.md#on-device-and-performance-evidence)

## Tune and check

- Compare the candidate with the same framing, input type, source transform, crop, and settings. Test the full image and pixel-level detail. Keep difficult cases and at least one input that did not guide tuning.
- Select RAW development and any Log or system branch deliberately. GUGU bridges the declared reference domains. A node that transforms `scene` to `display` takes responsibility for that forward transition. Check LUT domain and clipping in actual saved outputs.
- Check parameter defaults, extremes, transitions, resizing, orientation, and interactions. Match visible changes to the intent of the recipe and verify that the required controls work in the editor.
- **Package structure.** Run `g4_check.py` on the final `.g4r` and read `warnings` and `notChecked`. Check its actual `g4Level`, dependencies, and routes against the [target app](#check-the-target-app). Fix problems in the draft, rebuild, and check the resulting file again.
- **Desktop previews.** The supplied browser tool previews an individual `.g4n`. When a full-chain executor is available, use representative images to check the look, consistency across scenes, and framing in different aspect ratios. Record the rendering environment.
- **Target app import.** With a device and authorization, [import the exact `.g4r`](#import-on-a-phone) being delivered and confirm it can be selected. Record the platform, app version and build if available, recipe revision, file SHA-256, and result. If the evidence is limited to a package check or desktop render, mark target app import as pending.
- **Capture and editing.** After import, verify real viewfinder, photo, Live Photo, video, and imported media results with that candidate. Check import and export of settings and dependencies and verify editor controls where applicable.

For a failed import, record the app version, message, and file hash. A generic unsupported message can indicate multiple capabilities. Check the `g4Level`, node versions and settings, source compilation, and route fields against the target app. Use diagnostics when available, isolate uncertain capabilities with a minimal valid recipe, and recheck import and affected uses with the complete corrected package.

## Packing and identity

- Choose the recipe ID and revision under the [identity rules](../references/g4.en.md#identity-and-versioning). Keep only packaged files in the staging directory. The packer includes the files in that directory.
- Include the root manifest, default language strings, authorized materials, a license for your recipe, and a complete cover source and license. Use a representative 1280 × 960 JPEG at `media/cover.jpg`. Keep it at or below 512 KiB and strip identifying metadata. For a quick candidate you may use a compliant temporary cover. Replace it with a real representative image for publication.
- Reference built-in nodes by ID and version. Supply third-party nodes under `nodes/<id>/<version>/` and use their exact digest. Package each included node before extracting its contents into a recipe staging directory. `--prepare` fills the recipe's file inventory and included node references. The packer does not regenerate the file inventories or sources of included nodes.
- Remove current capture data and review material such as EXIF, location, face analysis, and unlicensed test photos. Keep materials and license notices that belong to the recipe.

## Import on a phone

Open the `.g4r` using Files or AirDrop. To use a QR code, keep the phone and computer on the same trusted local network and use `qrencode` or Swift/CoreImage on macOS.

```sh
python3 scripts/serve_import_qr.py out.g4r --qr import.png --port 0
```

Scan `import.png` from the GUGU viewfinder or with the system camera and follow the prompts. Imports from the viewfinder or by opening the file in the system select the recipe after adding it. Select it manually after importing from the recipe management page. For a download QR code, add `--download-qr download.png`. Stop the server with Ctrl-C after transferring.

## Handoff and release

- [ ] **Quick trial.** Include the `.g4r`, key settings, dependencies, and what to try. State the target app and give the results or pending checks for package validation, target app import, and real capture separately.
- [ ] **Approval.** For the same candidate, record photo, Live Photo, viewfinder, video, and imported media editing results and pending tests. Include the intended look, inputs, exact dependencies, license sources, and known limits. [Recipe checklist](review.en.md#recipe-checklist)
- [ ] **Authorized publication.** Freeze the final candidate. Verify built-ins in the app. Maintainers also check against the matching catalog. Run `g4_check.py --release` with zero warnings and validate the cover and any included node covers. Record ID, revision, `digest`, `sha256`, and `bytes` in the README. Generate `SHA256SUMS.txt` with `shasum -a 256` or `sha256sum`. Publish the final `.g4r` and checksum as Release assets. Keep source, terms, and rebuild steps in Git.

If you find a defect in a node, return its package identity and evidence to the node workflow. Update the recipe revision and recheck the affected routes after a fix.
