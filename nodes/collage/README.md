# Smart Collage

English · [简体中文](README.zh-CN.md)

A portable GUGU G4 node (`ai.oudelabs.node.collage`) for multi-photo collages in the editing pipeline. Add 1 to 8 extra photos on top of the pipeline input image; the node automatically compacts active slots (1–9 photos), adapts layout geometry to the exact photo count, and provides aspect ratios, hero-share splitting, layout mirroring, lead-photo promotion, rounded corners, background presets, and per-photo framing.

## Node Identity

| Field | Value |
| --- | --- |
| Node ID | `ai.oudelabs.node.collage` |
| Version | `1.0.0` |
| Category | `info` |
| G4 Level | `2` |
| Geometry | `affine` (stateless single-pass WGSL + WASM `prepare`) |

## Package identity

| Package | ID and version | Manifest digest | SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `collage.g4n` | `ai.oudelabs.node.collage` `1.0.0` | `cdb51c61ac3dd574d8e59f5fa43cd2b49a19ee20e67bd9c8c2e2577cc9ba7511` | `969287e9db1d9d16cbcd86977ae6b367e6e4dcceb6f9f9d087b024f17d5b2ddf` | `43,112` bytes |

## Build & Verify

Run from the repository root with Python 3.11+, Clang with `wasm32` support and `wasm-ld`.

```sh
python3 nodes/collage/sources/build.py --output nodes/collage/release-out
python3 skills/gugu-creator/scripts/g4_check.py --release nodes/collage/release-out/collage.g4n
```

Preview locally with WebGPU or wrap into a trial recipe:

```sh
python3 skills/gugu-creator/scripts/pack_g4.py --wrap-recipe \
  nodes/collage/release-out/collage.g4n \
  nodes/collage/release-out/collage.g4r

python3 skills/gugu-creator/scripts/preview_g4.py \
  nodes/collage/release-out/collage.g4n --image /path/to/photo.jpg
```

For QR import, use `qrencode` or Swift and Core Image on macOS. Share only on a trusted local network. Press Ctrl+C to stop after importing.

```sh
python3 skills/gugu-creator/scripts/serve_import_qr.py nodes/collage/release-out/collage.g4r --qr import.png --port 0
```

## License

MIT License — see [LICENSE](LICENSE).
