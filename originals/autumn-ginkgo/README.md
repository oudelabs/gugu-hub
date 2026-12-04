# Autumn Ginkgo (`originals/autumn-ginkgo`)

English · [简体中文](README.zh-CN.md)

Reference original capture asset group (`f8071100-73e2-4bcd-89db-a39de243df91`, revision `1`, ABI `1`) captured on iPhone 15 Pro for proofing nodes and recipes across all four G4 input sources (`linear-raw`, `raw`, `log`, and `system`).

## Scene & Coverage

- **Scene**: Sunlit autumn ginkgo trees against a clear blue sky with shaded grass and dark tree trunks — useful for evaluating sky hues, foliage rendition, highlight roll-off, halation, and grain across RAW, Log, and SDR pipelines.
- **Included originals (untouched capture bytes)**:

| Package Path | Kind | `inputSource` | Capture Details | Encoded Size | Orientation | Duration |
| --- | --- | --- | --- | --- | --- | --- |
| `originals/proraw.dng` | `photo` | `linear-raw` | iPhone 15 Pro, Apple ProRAW 12MP (1x main camera) | `4032×3024` | EXIF `6` | — |
| `originals/bayer.dng` | `photo` | `raw` | iPhone 15 Pro, Bayer RAW 12MP (1x main camera) | `4032×3024` | EXIF `6` | — |
| `originals/system.jpg` | `photo` | `system` | iPhone 15 Pro, system JPEG Display P3 (1x main camera) | `4032×3024` | EXIF `6` | — |
| `originals/system.mov` | `video` | `system` | iPhone 15 Pro, H.264 SDR 30fps Display P3 (1x main camera) | `1440×1080` | `90°` | `2.998 s` |
| `originals/apple-log.mov` | `video` | `log` | iPhone 15 Pro, Apple ProRes 422 10-bit Apple Log 30fps Rec.2020 (1x main camera) | `1920×1080` | `90°` | `3.000 s` |

- **Not included**: Live Photo still/motion pair and Apple Log 2 capture are not part of this group.
- **Privacy verification**: Verified free of EXIF GPS, XMP location tags, QuickTime ISO 6709 coordinates, camera serial numbers, and identifiable close-up portraits.

## Release Package

The full `.g4o` archive is distributed as a GitHub Release asset (not committed to Git):

| File | Original ID & Revision | Package Digest (`manifest.json`) | Release SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `autumn-ginkgo.g4o` | `f8071100-73e2-4bcd-89db-a39de243df91` (rev `1`) | `6393ccde6822c1992183009ab0d751d5a2c87b32c21b39ca2175f6bc6136eab8` | `90243432afec15324abef6ca8b9044d86eeeefee4b7ce4fcaf5df4f75ecdc15d` | `109,321,529` bytes |

Validate after downloading:

```bash
python3 ../../skills/gugu-creator/scripts/g4_check.py --release /path/to/autumn-ginkgo.g4o
```

Import to GUGU on iPhone via AirDrop, Files, or LAN QR:

```bash
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py /path/to/autumn-ginkgo.g4o --qr import.png --port 0
```

## License

All files in this original asset group (including `cover.jpg` and the Release `.g4o` originals) are licensed under **CC BY-NC 4.0** — see [licenses/license.txt](licenses/license.txt).
