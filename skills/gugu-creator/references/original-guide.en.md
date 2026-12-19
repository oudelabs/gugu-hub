<!-- Generated reference from docs/originals.en.md. Reference set version 2026-12-19. Run commands from the skill directory. -->

# Original media specification

Version: 2026-12-19. English · [简体中文](original-guide.md)

This specification defines original media, how to capture and verify it, and how to package and license a `.g4o`. Original media is genuine input before processing. Use it to compare nodes, reproduce recipes, and investigate problems. The app calls this the original media library. See the [G4 package format](g4.en.md) for common packaging, identity, and version rules.

## What counts as original media

- Genuine input before processing includes photos (including RAW), videos, and real paired Live Photos.
- The app keeps captured DNG, HEIC, MOV, and other originals on the device. A `.g4o` export uses a copy for any original that contains location metadata, removing that metadata while retaining the original format and image quality. [Capture and export](#capture-and-export)
- Finished images, thumbnails, effect comparisons, and reference work are outside this definition. A still and an unrelated video do not form a Live Photo.

## Capture and export

Use only the phone app to capture and export original media. The app generates the original-file information, file inventory, and digests.

1. **Choose material and confirm rights.** Capture what you are willing and entitled to share. State the redistribution license. Obtain the consent of identifiable people.
2. **Capture and group.** Collect the originals in the phone app. Each group represents a scene, such as a backlit portrait, a night scene, highlights, saturated colors, or motion. Report missing RAW, Log, video, or Live Photo inputs. Renaming or synthesizing a file cannot supply a missing source type.
3. **Verify the information.** The app uses the actual capture mode and decoded original to record type, source, dimensions, orientation, duration, and color. Leave unconfirmed information unknown. The file extension and appearance are insufficient to infer it. [Original-file precedence](#original-file-precedence)
4. **Review privacy.** Check people and device details. The app writes no location data at capture. If an original contains EXIF GPS, XMP place data, or video location metadata, export MUST remove it from the export copy and verify its removal before packaging; release validation (`--release`) also scans for and rejects location metadata and sensitive privacy fields such as camera or lens serial numbers, owner, and artist (ordinary local import does not reject solely because of location metadata). The local original is preserved. An original with no location can go straight into the package. Repeated exports of the same revision MUST preserve package identity. Other metadata, such as camera serial number or photographer, may remain on app export; review and strip it as needed before sharing or publishing. Check `title`, `author`, `assets[].source`, and the cover for identifying or location details that you lack permission to publish.
5. **Export.** In the phone app's original media library, select the group and export `.g4o`. The app assigns the group an ID when it creates the group, following [ownership](g4.en.md#ownership). When you edit your own group, increment the revision by 1. [Recipe and original media revisions](g4.en.md#recipe-and-original-media-revisions)

## Original media package format

### Directory layout

```text
manifest.json            required: identity, asset descriptions, file inventory, and author if supplied
originals/               shared originals with location metadata removed
media/cover.jpg          optional cover derived from the originals
licenses/                licenses and attribution
```

- No files or directories are permitted outside the root `manifest.json`, optional `media/cover.jpg`, `originals/`, and `licenses/`.
- Location removal modifies only metadata on export copies. Preserve image encoding, still and motion pairing, orientation, timing, and information needed to interpret color. `files` records the sizes and digests of the actual packaged bytes. [Capture and export](#capture-and-export)
- Covers and thumbnails are derivative content. Do not label them as originals. If `media/cover.jpg` is present, the manifest MUST declare `"cover": "media/cover.jpg"`, and vice versa.
- Exactly one entry in `assets` references each file under `originals/`. `license` MUST reference a file under `licenses/`.

### `manifest.json`

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | Yes | `ai.oude.original` |
| `id` | Yes | Group ID, a random lowercase UUIDv4 generated at creation. [ID format](g4.en.md#id-format) |
| `version` | Yes | Revision. [Recipe and original media revisions](g4.en.md#recipe-and-original-media-revisions) |
| `title` | No | Group name or scene, such as “Backlit portrait”; non-empty after trimming whitespace when present |
| `author` | No | Photographer or contributor. [Author](g4.en.md#author) |
| `assets` | Yes | List of 1–32 originals |
| `cover` | No | `media/cover.jpg` (MUST appear if and only if `media/cover.jpg` is packaged) |
| `license` | Yes | Path to the license file under `licenses/` |
| `files` | Yes | `bytes` and `sha256` of all packaged files except the root `manifest.json`. [G4 manifest](g4.en.md#manifest) |

Original media packages use only `version` for the revision. The manifest MUST NOT include `g4Level`. Omit `abi` when creating a group or generating a manifest for a new revision. For compatibility with legacy packages, readers MUST accept manifests with `abi` absent or set to the integer `1`. Reject the entire package if `abi` has any other value or if `g4Level` is present.

Later revisions retain the manifest structure and the meaning of the original media. Resolve unknown `inputSource` values from the original file. Reject unknown fields or media kinds. Incompatible changes require a separately defined format. A larger revision number cannot signal such a change or guarantee an update prompt in older apps.

When exporting the same shared revision of your own group again, preserve the [original manifest bytes and package identity](g4.en.md#recipe-and-original-media-revisions), including any legacy `"abi": 1`. If exact reconstruction or the privacy check fails, keep the originals, stop the export, and explain why. To rewrite the manifest or replace a shared copy, first keep the group ID and increment the revision by 1. Omit both fields in the new manifest.

`title` and `assets[].source` preserve the author's text directly, without localization.

Each entry in `assets` has the following fields.

| Field | Required | Meaning |
| --- | --- | --- |
| `file` | Yes | Original file path under `originals/` |
| `kind` | Yes | `photo` (including RAW), `video`, or `embeddedMotionPhoto` (a single photo file with an embedded motion clip, such as an Android motion photo) |
| `inputSource` | No | Recipe source based on actual capture: `system`, `raw`, `linear-raw`, or `log` (`photo` MUST NOT use `log`; `video` and `embeddedMotionPhoto` MUST NOT use `raw` or `linear-raw`; reject the entire package on an invalid combination). See [inputs and outputs](recipe-guide.en.md#inputs-and-outputs) for meanings and [original-file precedence](#original-file-precedence) for import verification. See [Versions and unknown content](g4.en.md#versions-and-unknown-content) for unknown values. |
| `source` | Yes | Non-empty text (after trimming whitespace) stating the real provenance of the capture, such as device and capture method. Say when it is unknown. |
| `group` | No | Pairing object `{"id": …, "role": …}`. The `id` is a non-empty string of lowercase ASCII letters, digits, and hyphens (guidance for new packages: start with a letter or digit and keep it at most 64 characters, while readers continue accepting existing valid packages). The `role` is `still` (only `kind: "photo"`) or `motion` (only `kind: "video"`). |
| `width`, `height` | No | Positive integer dimensions in pixels. See the evidence table below. |
| `orientation` | No | EXIF orientation 1–8 for the still in `photo` and `embeddedMotionPhoto`. For `video`, the clockwise display rotation is 0, 90, 180, or 270 degrees. |
| `duration` | No | Video track duration in seconds, a finite positive number. Applies only to `video` and `embeddedMotionPhoto`. All `photo` entries must omit it, including the still in a two-file motion photo. |

### Original-file precedence

The decoded original establishes facts. Manifest values are declarations.

| Field | Evidence in the original |
| --- | --- |
| `width`, `height` | DNG `DefaultCropSize`, primary-image HEIF `ispe`, coded JPEG or PNG pixel dimensions, primary-still coded pixel dimensions for `embeddedMotionPhoto`, or coded video track dimensions. All precede application of orientation. |
| `orientation` | EXIF for JPEG, DNG, and PNG (absent orientation metadata counts as upright `1`). For HEIF, use `irot` and `imir` and ignore its EXIF orientation. For video, use rotation from the track transform (`0` when unrotated) and omit this field if the video is mirrored (processing and rendering still apply orientation and mirroring from the original track transform). |
| `duration` | Video track duration. A difference of at most one frame from the declaration (for variable frame rate, prefer the average frame interval `duration / frameCount`, falling back to the track's nominal frame interval when frame count is unavailable) counts as a match. |
| `inputSource` | A CFA DNG is `raw`, a linear DNG is `linear-raw`, a video or embedded motion clip with a supported Log curve identifiable from metadata is `log`, and media confirmed decodable as a normal image or video (subject to the unknown-Log exception below) is `system`. Leave the source unknown if the decode path cannot be determined. |

- Reject the entire import if the original establishes a fact that conflicts with a supported declaration.
- If the original cannot establish a fact, use the supported declaration. If neither establishes it, keep it unknown. File names, extensions, and descriptions do not establish decoding facts.
- Resolve `inputSource` from the original first, then from a supported declaration. Missing or unrecognized declarations leave the evidence from the original in effect. Use `system` only when correct decoding as a normal image or video is established. **Unknown-Log exception:** when a `video` or `embeddedMotionPhoto` manifest declares `inputSource: "log"` and the host cannot identify a supported Log curve from file metadata, do not treat generic video decodability as a `system` conflict; treat the file's own Log curve as undetermined, adopt the declared `log` source, and mark the asset unavailable for `log` routes (and ineligible as a `system` input) under the final rule below until a supporting decoder is available. If the source is still unknown, the app flags it as unconfirmed and the asset cannot be selected as a recipe input.
- Different decoder capabilities can make a fact verifiable on one side and unknown on the other. This alone is not a conflict.
- For a single original, select a recipe input and `bySource` sequence that match its resolved source. For a pair, follow [Motion photos](#motion-photos). The source declaration does not supply missing decode data or capabilities. If the app cannot decode the original correctly for that source, the asset is unavailable for that route.

### Motion photos

- In a two-file motion photo, such as a Live Photo, the files share one `group.id`. One has the role `still` and the other `motion`. Each group contains exactly those two entries.
- In a single-file motion photo, set `kind: "embeddedMotionPhoto"` and omit `group`.
- A grouping in the manifest is a declaration. The app must verify pairing metadata in the actual originals, such as Apple's content identifier or the XMP description of an Android motion photo. Reject the entire import if a component is missing or duplicated, pairing information is absent, or it conflicts with the declaration.
- For a verified pair, use the motion clip’s actual source to select `sources` and `bySource` for `uses.motionPhoto`. The clip provides the clock. Decode the still according to its own source and report that source in `capture.source`. The still uses the same branch and reads the motion state at the corresponding frame. If the timeline changes, [map the key time](node-guide.en.md#moving-results-and-duration) to the new timeline.
- For example, a `system` still paired with a recognized `log` clip uses the `log` branch. The still reports its SDR signal and original primaries in [`capture.source`](node-interface.en.md#image-sources). The clip reports a scene-referred signal. The motion photo use is unavailable if either component cannot be decoded correctly or if reference domains, geometry or state cannot be aligned on that branch. Never substitute the regular photo or video route or treat undecodable Log footage as `system`.

### Original file requirements

- Use genuine input before processing, with authentic pairing for motion photos.
- Include media you may share and specify redistribution rights. Keep private images belonging to other people out of the package.
- See [G4 size limits](g4.en.md#size-limits).

### After import

Assess format validity, app import support and compatibility with a specific recipe separately. The current iOS original media library cannot import packages containing two-file or single-file motion photos. The workspace can read supported Live Photos from the system photo library through a separate entry point.

The app registers originals in the original media library for use as recipe inputs during editing. They are separate from the recipe. An imported group from another creator is read-only. Different package identities with the same group ID and revision can coexist. Use the [import replacement rules](g4.en.md#import-replacement-rules) for higher revisions. Existing review inputs continue to resolve to their original references. [Revision rules](g4.en.md#recipe-and-original-media-revisions)

## Acceptance

Before sharing, verify that each original decodes and that type, dimensions, orientation, color, and source are accurate. Check authentic Live Photo pairing, licensing, and permissions. State missing information and skipped checks. Original media can be shared separately or alongside a recipe.

Before publication, run this check on the final export from the [GUGU Creator skill directory](../SKILL.md#tools-and-examples). Replace `group.g4o` with the path to your package.

```sh
python3 scripts/g4_check.py --release group.g4o
```

The release check matches the file contents to the extension and scans the entire file for known location markers, including video inside JPEGs. The check inspects EXIF and Photoshop metadata across JPEG images. Remove nonempty IPTC. It follows linked TIFF, DNG and EXIF directories and checks JPEG previews. Unverifiable directories or thumbnails block release. It checks PNG eXIf and rejects text, compressed profiles and other unverified chunks. HEIF files need a primary image with a verifiable data range. Each EXIF item is read at its declared location. Fragmented EXIF and JPEG items are unsupported. Movies need a video track and media data. A single-file motion photo must be a JPEG followed by a recognizable movie. If inspection stops, keep the original and export a verifiable copy. Check its color and orientation again.

Review any items the report marks as unchecked. Extract that same package to a temporary directory. Use ExifTool in read-only mode to inspect every packaged original, including both components of each Live Photo. Substitute the path to the extracted `originals/` directory below.

```sh
exiftool -r -a -G1 -s -ee /path/to/unpacked/originals/
```

- Match outputs against every `assets[].file`. Check EXIF GPS, XMP place fields, QuickTime locations, and camera or lens serial numbers. Author and comment fields may include only information cleared for publication. Mark files with no inspection output as unverified.
- If any fields require removal, correct the export copy, re-export, and inspect the final package. Confirm orientation, color, timing, and motion pairing remain readable.

## Example

### Ordinary photo

The current iOS original media library accepts a package like this with one decodable sRGB JPEG, verifiable color information and a license file. The ID and author are examples. The app fills in file sizes and digests from the actual files.

```json
{
  "type": "ai.oude.original",
  "id": "83eab224-e3cc-4671-84fe-2514bc22b137",
  "version": 1,
  "title": "Window light",
  "author": {"name": "Example author"},
  "assets": [
    {"file": "originals/window.jpg", "kind": "photo", "inputSource": "system",
     "source": "System camera, sRGB JPEG"}
  ],
  "license": "licenses/license.txt",
  "files": {
    "originals/window.jpg": {"bytes": 0, "sha256": "<filled by packager>"},
    "licenses/license.txt": {"bytes": 0, "sha256": "<filled by packager>"}
  }
}
```

### RAW and a two-file motion photo

This sample manifest describes a RAW photo and a paired Live Photo. The ID and author are examples. The file sizes and digests in `files` are placeholders. The app generates them from the actual files at export.

```json
{
  "type": "ai.oude.original",
  "id": "7c1e4b2a-5d3f-4e8a-b6c9-2f0a1d3e5b77",
  "version": 1,
  "title": "Backlit portrait",
  "author": {"name": "Example author"},
  "assets": [
    {"file": "originals/portrait.dng", "kind": "photo", "inputSource": "linear-raw",
     "source": "iPhone 15 Pro, 48 MP ProRAW", "width": 8064, "height": 6048, "orientation": 6},
    {"file": "originals/live.heic", "kind": "photo", "inputSource": "system",
     "source": "iPhone 15 Pro, Live Photo still", "group": {"id": "walk-1", "role": "still"}},
    {"file": "originals/live.mov", "kind": "video", "inputSource": "system",
     "source": "iPhone 15 Pro, Live Photo clip", "group": {"id": "walk-1", "role": "motion"}, "duration": 3.0}
  ],
  "license": "licenses/license.txt",
  "files": {
    "originals/portrait.dng": {"bytes": 0, "sha256": "<filled by packager>"},
    "originals/live.heic": {"bytes": 0, "sha256": "<filled by packager>"},
    "originals/live.mov": {"bytes": 0, "sha256": "<filled by packager>"},
    "licenses/license.txt": {"bytes": 0, "sha256": "<filled by packager>"}
  }
}
```
