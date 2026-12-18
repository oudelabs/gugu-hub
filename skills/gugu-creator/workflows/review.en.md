# Quality review checklist

English · [简体中文](review.md)

Bind results to the exact node or recipe and the actual uses tested. A static check, a successful compile, and a set of visually pleasing crops each provide evidence for their own checks. See [review evidence](../references/review-evidence.en.md) for measurement and pass criteria.

## Freeze the candidate

- [ ] Identify **creator self-check** or **independent final review**. Independent review uses a read-only session that did not implement or tune this candidate. Send defects back to the appropriate workflow and repeat affected checks on the updated candidate.
- [ ] Record package ID, version or revision, digest, file SHA-256, dependencies, parameters, materials, device, capture settings, and app build. Use the same candidate for viewing images and reviewing final files.
- [ ] Use `g4_check.py --release` for the release candidate. Read `warnings` and `notChecked`. Check actual provenance, license terms, and privacy of every asset.

## Node checklist

- **Package and interface.** Confirm ID, version, ABI, source and materials, localized defaults, node variants, permitted inputs, and 640 × 480 cover. Nodes may use actual output or a thematic illustration. Recipe covers must show the current recipe’s actual output. Verify portable WGSL and bundled WASM where declared. Make a clean rebuild and check the release digest.
- **Code and resource cost.** Review reachable choices and states, pass outputs and lifetime, sizing and formats, repeated work, fallback handling, and size and dispatch limits. Check actual resources in high-resolution and sustained runs. [Node workflow](node.en.md#review-implementation-and-resources)
- **Visual and numeric behavior.** Check original, prior release, and candidate at matched framing and settings. Review whole images and 100% crops for subjects, skin, highlights, shadows, edges, seams, banding, scale, and temporal stability. Compare reduced precision and sampling against the documented baseline. An approved visual check needs human review of actual results.
- **Capture and editing.** Exercise the declared plans in viewfinder, photo, Live Photo, and video and with imported media. Verify output and playback, rotation, mirroring, and state continuity. Check each real runtime input, plus missing and empty cases. Review still and motion pairing, important frame timing, and discontinuities where declared.
- **Device performance.** Compare the effect enabled and disabled on the same device, app, source, and settings. Record startup and steady state, frame rate, stalls, waits after shutter/stop, and sustained performance. Compare with the prior version when upgrading.

## Recipe checklist

- **Package and dependencies.** Check structure, identity, category, localization, capture routes, `rawDevelopment`, `firstUseHint`, and 1280 × 960 cover. Check every dependency against the exact package used, including built-in version availability in the target app. Exclude unreferenced nodes.
- **Target app import.** Follow the [recipe workflow](recipe.en.md#tune-and-check) to confirm that the exact candidate can be imported and selected. When the app rejects a structurally valid package, mark import `failed`. When target app evidence is missing, mark it `not_run`. Check import and export of settings, source-specific routes, disabled nodes, and materials.
- **Capture routes and editing.** Verify `enabled`, `route` and optional `preview` for photo, Live Photo and video. Follow [conversion node bindings](../references/recipe-guide.en.md#conversion-node-bindings) to check automatic capture results and selected workspace results for matching originals. Verify geometry, checkpoints, timing, orientation, pairing, audio, media types, asset counts and receipts. Confirm that unselected outlets retain their connections across export and reimport. Check [missing, pending, empty and failed inputs](../references/node-interface.en.md#handling-unavailable-inputs) separately.
- **Camera photo conversion.** Take a photo and check each selected output's media type, downstream effects, and delivery to Photos. Confirm that saving and re-exporting the recipe preserve the output selection and downstream routes.
- **Visual consistency.** Compare the same parameters and materials under varied lighting and scenes. Include difficult and untuned inputs. View the actual delivered files. Attribute node defects with evidence and mark prior acceptance for that node as affected.
- **Viewfinder and sustained performance.** Compare complete processing against matched capture and delivery settings with creative effects disabled. Check the target frame rate, relative look of viewfinder and deliverable, wait times, and heat. [On-device and performance evidence](../references/review-evidence.en.md#on-device-and-performance-evidence)
- **Changes.** For a text or cover-only edit, check the changed content and resulting package. For a changed dependency, retest all applicable uses, affected visuals, and device performance where execution changed. Reuse evidence only where candidate identity and check scope remain valid.

## Record the result

Use `passed`, `failed`, `not_run`, and `not_applicable` per check. A required failure makes the result `failed`. Missing required evidence leaves it `incomplete`. Report `passed` after all required checks pass. Include exact evidence, observed limits, failed or pending uses, and the changes needed for another attempt. [Result rules](../references/review-evidence.en.md#result-rules)
