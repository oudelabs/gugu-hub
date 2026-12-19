# Contributing to GUGU Hub

English · [简体中文](CONTRIBUTING.zh-CN.md)

Contribute an open-source node or recipe, an original media group you can publicly distribute, or an improvement to an existing example.

**Sharing cameras.** Follow the [camera workflow](skills/gugu-creator/workflows/camera.en.md) to build and distribute your own `.g4c`. Check rights to artwork, audio, covers and bundled recipes, then verify import, controls and saving on a phone. The [camera guide](cameras/README.md) links to the four sources in GUGU Creator. Update both languages together and reference the existing source, cover and release. Suggest improvements in an issue or proposal PR. We currently accept no separate submissions of third-party camera packages.

**Testing an implementation.** Use the [conformance guide](conformance/README.md) to select a suite and report a discrepancy. The guides in `conformance/` link to versioned releases. Keep test packages out of contributions and Creator installations.

## Get started

- **Contribute work.** Prepare the files below, run the checks, and open a pull request.
- **Report a problem or suggest an improvement.** Open an issue with the tool or GUGU version, steps, and actual result. Pull requests that change the specifications, tools, or Creator skill are handled as proposals. Maintainers sync approved changes. Maintainers submit changes to `.github/` and the copy of `g4_check.py` used by CI from a protected `maintenance/*` branch in this repository.
- **Distribute independently.** Host your work on your own site or repository and share it by file, AirDrop, or local-network QR code. [Build, distribute, and check](skills/gugu-creator/references/g4.en.md#build-distribute-and-check)
- **Report security issues privately.** Follow the [security policy](SECURITY.md).

## Submit your work

Use English for source code, comments, docstrings, and tool messages. Write public documentation in English with a matching Simplified Chinese version. Keep node and recipe UI translations in localization files and preserve copyright and license notices as supplied.

Include a `README.md` at the root of each contribution. Explain its purpose, how to rebuild or get it, and which licenses apply.

| Directory | Required files and information |
| --- | --- |
| `nodes/<name>/` | Complete source, node license, and a landscape 640 × 480 JPEG with its source and license. Use actual output or a thematic illustration that accurately represents the node. Put pure WGSL drafts in `package/`. Use `sources/` for projects with WASM or build scripts. Use your own node ID. GUGU reserves the `ai.oude.node.` prefix for built-in nodes. |
| `recipes/<name>/` | `manifest.json`, strings for the default language, `media/cover.jpg` (landscape 1280 × 960 JPEG), `licenses/license.txt`, `licenses/cover.txt`, and the dependencies needed to rebuild. Reference built-in nodes by ID and version. |
| `originals/<name>/` | `cover.jpg` (landscape 1280 × 960 JPEG) and `licenses/license.txt`. List the device, capture inputs, package identity, and SHA-256 in `README.md`. Include a download link to the `.g4o` exported from GUGU in the pull request. |

Place the files that belong in a recipe package in `package/` or directly in the contribution directory. For a flat layout, copy the files that belong in the package to a clean staging directory, then run `pack_g4.py --prepare`. If the recipe bundles a third-party node, provide a `build.py` that prepares the staging directory and dependencies. [Flat recipe example](recipes/spektranode/README.md#pack-from-source)

Git holds source and small assets, with a limit of 1 MiB per file. Binary files are restricted to allowed formats such as covers without EXIF and small LUTs. `.rs`, `Cargo.toml`, `Cargo.lock`, and `NOTICE` must be UTF-8. Compiled artifacts and finished packages go in GitHub Releases. See `manifest.json` for package identity, version, and file inventory. Record the release package SHA-256 in the contribution's README.

## Check locally

Run the repository audit from the root and check finished packages with `--release`. Creator uses the [bundled rules](skills/gugu-creator/references/builtin-validation.json) to check G4 levels, instance parameters, material paths, audio counts and conversion bindings offline for every built-in node in the specified GUGU iOS version. Release checks stop if the exact version of a referenced node is missing. Verify availability in the target app. Include node IDs, versions, warnings and unchecked items in your PR. Maintainers recheck with the matching private catalog. Publication requires zero warnings.

```sh
python3 .github/scripts/audit_repo.py --repo .
python3 skills/gugu-creator/scripts/g4_check.py --release path/to/node.g4n
```

- **Licenses.** State the license you chose for your work. Keep third-party license texts, required `NOTICE` files, and attribution. Obtain consent for any identifiable person in media, and obtain a guardian's consent for minors. [License table](LICENSE.md)
- **Recipe materials.** Check `materialIssues` for standalone and bundled recipes. Remove unused files and sensitive photo metadata from the copy you share, then review what the images show. Include the output of `g4_check.py --identity` when reporting issues. Keep private originals off the issue tracker.
- **Covers and privacy.** Keep covers at or below 512 KiB. Remove EXIF, XMP, IPTC, non-empty comments, APP11/C2PA, MPF, embedded thumbnails, and trailing data. You may retain the ICC profile. Use `exiftool` to check original media for location or other sensitive metadata. Remove any staged Python bytecode, private media, logs, secrets, and local paths from the contribution. [Cover rules](skills/gugu-creator/references/g4.en.md#covers-and-samples) · [Original media review](skills/gugu-creator/references/original-guide.en.md#acceptance)
- **On-device tests.** Before a node or recipe is accepted, the final candidate must pass the required checks for viewfinder, photo, Live Photo, and video on a phone. [Review checklist](skills/gugu-creator/workflows/review.en.md)

## Open a pull request

Describe the intended effect, how to rebuild and try it, the device and GUGU version tested, and which capture uses you tested or left untested. For improvements, list the changes and the capture uses they affect.

Use `git commit -s` for each contribution commit to add a `Signed-off-by: Name <email>` trailer. By signing under [DCO 1.1](https://developercertificate.org), you certify that you have the right to submit the contribution and agree to provide it under the [license](LICENSE.md) applicable to its path. Maintainers merge after CI and a review of licensing, privacy, and effects, then publish a Release for each asset.

## Rights concerns and contact

If content in this repository concerns your copyright, likeness rights, or privacy, send the relevant path or resource ID and version, a description of the concern, proof of your rights, and your contact information. [support@oude.ai](mailto:support@oude.ai)
