---
name: gugu-creator
description: Create, package, preview and check GUGU cameras, viewfinder skins, controls and capture animations (.g4c). Build, edit, package, or review G4 imaging nodes (.g4n) and camera recipes (.g4r) for GUGU. Use for turning a look, .cube LUT, or PNG 3D LUT into a shootable recipe, developing WGSL or WASM nodes, or validating and sharing G4 work.
---

# GUGU Creator

English · [简体中文](SKILL.zh-CN.md)

## Target versions

| Target app | Nodes and recipes | Cameras |
| --- | --- | --- |
| GUGU iOS version in [bundled rules](references/builtin-validation.json) (`iosVersion`) | G4 Level 2 | Camera level 1 |
| GUGU iOS 1.0.0 | First-release format, use the original examples | Unsupported |

These are authoring targets. Verify import, capture and saving in the target app. Check Android version support separately.

Create a camera body for the shooting experience or a recipe for the resulting image. Respond in the user's language and check their GUGU version and intended uses.

## Choose a workflow

- **Design or review a camera.** For custom viewfinders, shutter controls, lens switching or print animations, use the [G4C camera workflow](workflows/camera.en.md). Run the included `scripts/camera_package.py` on macOS with Python 3.11+ and Swift. Use the camera workflow for all `.g4c` checks and delivery steps.
- **Make or edit a recipe.** When several interpretations would produce visibly different results, follow [Align on the look](workflows/recipe.en.md#align-on-the-look). [Check the target app](workflows/recipe.en.md#check-the-target-app) before committing to nodes and routes. Start with the nodes, parameters, and materials available in that version. For a standard `.cube` or PNG 3D LUT, use the built-in LUT node and follow the [recipe quick start](workflows/recipe.en.md#quick-start).
- **Develop a node.** Follow the [node quick start](workflows/node.en.md#quick-start) when the user asks for a node or the available nodes cannot provide a required effect or interaction. Wrap a single-node candidate as a `.g4r` to shoot a test quickly. Deliver a `.g4n` when the user wants a node.
- **Design a node cover.** For a new node with no style specified, use the [optical illustration style](workflows/node.en.md#node-cover-style) on charcoal. Use an actual render from the current recipe for its own cover.
- **Review nodes, recipes or original media.** For package structure, run `g4_check.py` and report `warnings` and `notChecked`. For image quality, real capture results, or performance, follow the [review checklist](workflows/review.en.md).
- **Collect original media.** Capture and export a `.g4o` in GUGU. Follow the [original media guide](references/original-guide.en.md#capture-and-export).

For standalone and camera recipes, [check the complete instance](workflows/recipe.en.md#complete-instance-parameters) against the exact referenced version. Include default values and material references. Omit materials selected by a node index. Report parameter coverage, app import and actual capture separately.

When making a recipe, offer [optional choices](workflows/recipe.en.md#optional-choices) for the cover, name, language, category, controls and shooting hint. Honor choices already made. If the user delegates these details, choose sensible defaults and continue.

## Set the deliverable

For a camera, follow [camera delivery](workflows/camera.en.md). The following steps cover nodes, recipes and original media.

- **Quick trial (default).** Confirm the look and key settings. Deliver the candidate and explain what to try. Report [package validation, import in the target app, and real capture results](workflows/recipe.en.md#tune-and-check) separately. Verify the final candidate when the device and authorization are available. Identify checks still needed.
- **Refine or approve.** Follow the [recipe workflow](workflows/recipe.en.md) or [node workflow](workflows/node.en.md) to define the look, compare renders, and verify the intended uses. When refining existing work, reproduce the issue with the original settings and recheck both difficult cases and previously approved images. Record a result for the exact candidate. [Review evidence](references/review-evidence.en.md)
- **Publish.** Check the final candidate, cover, licenses, and digest using the [node handoff](workflows/node.en.md#handoff-and-release) or [recipe handoff](workflows/recipe.en.md#handoff-and-release). Validate a `.g4o` with `--release` and use `exiftool` to review the privacy metadata of the originals. Publish only with authorization for the current task. For GUGU Hub contributions, submit source, small assets, and licenses as described in the repository's `CONTRIBUTING.md`. Finished packages go in Releases.

Operate a phone only within the authorization for the current task.

## Tools and examples

For a recipe with a conversion node, [bind it to a use](references/recipe-guide.en.md#conversion-node-bindings) and pack it with `pack_g4.py --prepare`. Verify built-in photo conversion by taking a photo in the target iOS app. Verify workspace conversion by previewing and saving the bound video or Live Photo in the media workspace. Checking or packing AAC-LC `.m4a` material requires FFmpeg.

Run commands from the skill directory with Python 3.11+. WebGPU preview listens locally. An import QR code temporarily serves the specified package to devices on the local network. Files and AirDrop are also available.

| Task | Tool |
| --- | --- |
| Camera | [Build and import a camera](workflows/camera.en.md) |
| Check a node, recipe or original media | `python3 scripts/g4_check.py <package>`. [Check offline](workflows/recipe.en.md#complete-instance-parameters) for the level, instance parameters, material paths and conversion bindings of all built-in nodes in the target release. Review warnings and unchecked items. Verify availability in the target app. |
| Identify Creator | `python3 scripts/g4_check.py --identity`. Compare the release manifest, checker and rules digests with `creator` in the package report. |
| Add a built-in instance | `python3 scripts/pack_g4.py --instance tone light`. Append the result to `nodes` and use `light` in a route. Use `--help` for available templates. |
| Start a recipe with built-ins | `python3 scripts/pack_g4.py --init-recipe last-train ../my-look`. Also accepts `mms` or `silver`. See [desktop creation](workflows/recipe.en.md#start-on-a-computer). |
| Pack draft files | `python3 scripts/pack_g4.py --prepare package out.g4n`. Use `out.g4r` when packing a recipe draft. See the [node source layout](workflows/node.en.md#source-layout) or [recipe package layout](workflows/recipe.en.md#packing-and-identity). |
| Preview or try a single node | Use the [node quick start](workflows/node.en.md#quick-start) for commands and tuning steps. |
| Import on a phone | See [Files, AirDrop, and QR import](workflows/recipe.en.md#import-on-a-phone). |

Developing a package reader or GPU backend? The [GUGU Hub conformance suites](https://github.com/oudelabs/gugu-hub/tree/main/conformance) provide fixed test inputs and expected results. You can create and check your own packages without downloading either suite.

Look up fields and behavior as needed in the [G4 package format](references/g4.en.md), [recipe guide](references/recipe-guide.en.md), [node guide](references/node-guide.en.md), and [node runtime interface](references/node-interface.en.md). In the [source manifest](references/source-manifest.json), `source` identifies the specification, `snapshot` is the path under `references/`, and `snapshotSHA256` verifies it. The paths in `tools[].source` start at the GUGU Hub root. For a standalone skill, remove the `skills/gugu-creator/` prefix and match each SHA-256 digest.
