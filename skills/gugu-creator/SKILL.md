---
name: gugu-creator
description: Build, edit, package, or review G4 imaging nodes (.g4n) and camera recipes (.g4r) for GUGU. Use for turning a look, .cube LUT, or PNG 3D LUT into a shootable recipe, developing WGSL or WASM nodes, or validating and sharing G4 work.
---

# GUGU Creator

English · [简体中文](SKILL.zh-CN.md)

Turn an imaging idea into a recipe that can run in the GUGU viewfinder and produce photos, Live Photos, and video. Respond in the user's language and check their GUGU version and intended uses.

## Choose a workflow

- **Make or edit a recipe.** Check the [built-in nodes](references/official-node-capabilities.en.md) and combine the nodes, parameters, and materials available in the target app. For a standard `.cube` or PNG 3D LUT, use the built-in LUT node and follow the [recipe quick start](workflows/recipe.en.md#quick-start).
- **Develop a node.** Follow the [node quick start](workflows/node.en.md#quick-start) when the user asks for a node or the available nodes cannot provide a required effect or interaction. Wrap a single-node candidate as a `.g4r` to shoot a test quickly. Deliver a `.g4n` when the user wants a node.
- **Review existing work.** For package structure, run `g4_check.py` and report `warnings` and `notChecked`. For image quality, real capture results, or performance, follow the [review checklist](workflows/review.en.md).
- **Collect original media.** Capture and export a `.g4o` in GUGU. Follow the [original media guide](references/original-guide.en.md#capture-and-export).

## Set the deliverable

- **Quick trial (default).** Confirm the look and key settings. Deliver a statically validated candidate and explain what to look at on the phone. When the device, permissions, or runtime are unavailable, deliver the completed work and identify the checks still needed.
- **Refine or approve.** Follow the [recipe workflow](workflows/recipe.en.md) or [node workflow](workflows/node.en.md) to define the look, compare renders, and verify the intended uses. When refining existing work, reproduce the issue with the original settings and recheck both difficult cases and previously approved images. Record a result for the exact candidate. [Review evidence](references/review-evidence.en.md)
- **Publish.** Check the final candidate, cover, licenses, and digest using the [node handoff](workflows/node.en.md#handoff-and-release) or [recipe handoff](workflows/recipe.en.md#handoff-and-release). Validate a `.g4o` with `--release` and use `exiftool` to review the privacy metadata of the originals. Publish only with authorization for the current task. For GUGU Hub contributions, submit source, small assets, and licenses as described in the repository's `CONTRIBUTING.md`. Finished packages go in Releases.

Operate a phone only within the authorization for the current task.

## Tools and examples

Run commands from the skill directory with Python 3.11+. WebGPU preview listens locally. An import QR code temporarily serves the specified package to devices on the local network. Files and AirDrop are also available.

| Task | Tool |
| --- | --- |
| Check a package | `python3 scripts/g4_check.py <package>`. For a release, use `--release` and read the unverified items in the report. |
| Pack draft files | `python3 scripts/pack_g4.py --prepare package out.g4n`. Use `out.g4r` when packing a recipe draft. See the [node source layout](workflows/node.en.md#source-layout) or [recipe package layout](workflows/recipe.en.md#packing-and-identity). |
| Preview or try a single node | Use the [node quick start](workflows/node.en.md#quick-start) for commands and tuning steps. |
| Import on a phone | See [Files, AirDrop, and QR import](workflows/recipe.en.md#import-on-a-phone). |

Look up fields and behavior as needed in the [G4 package format](references/g4.en.md), [recipe guide](references/recipe-guide.en.md), [node guide](references/node-guide.en.md), and [node runtime interface](references/node-interface.en.md). In the [source manifest](references/source-manifest.json), `source` identifies the specification, `snapshot` is the path under `references/`, and `snapshotSHA256` verifies it. The paths in `tools[].source` start at the GUGU Hub root. For a standalone skill, match the filenames and SHA-256 digests in `scripts/`.
