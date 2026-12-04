# Spektranode Recipe (`recipes/spektranode`)

English · [简体中文](README.zh-CN.md)

Open-source film simulation recipe (`e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95`, revision `3`, ABI `1`, category `vintage`) powered by the open-source [Spektranode G4 node](../../nodes/spektranode/README.md).

## Pipeline Overview

- **Input sources**: `linear-raw`, `raw`, `log`, `system`
  - `linear-raw` and `raw` use `custom` scene-linear RAW development (`overrides: {}`), followed by GUGU's built-in `ai.oude.node.auto-exposure` (`1.0.0`, `metering: "overall"`) and `ai.oudelabs.node.spektranode` (`1.0.1`).
  - `log` and `system` pass directly into `ai.oudelabs.node.spektranode` (`1.0.1`).
- **Default preset**: `P400` (`portra-400`), `exposure = 0.0 EV`, `halation = 1.0×`, `grain = 1.0×`. All 8 film stocks (`P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64`) can be switched directly inside the recipe editor in GUGU.
- **Four-use coverage**:
  - **Photo**: `main` route (`film_plan` with `hdr: "discard"`).
  - **Live Photo**: `main` route (`film_plan`, keyframe taken from rendered motion clip).
  - **Viewfinder**: `main` route (`realtime_plan` for interactive preview).
  - **Video**: `main` route (`film_plan`, post-capture render with deterministic frame-seeded grain).

**Known limitation.** In some scenes, still photos can differ noticeably in tone or color from the viewfinder and Live Photo.

## Pack From Source

Requires Python 3.11+ (standard library only) and the portable node package `spektranode.g4n` v1.0.1 built from `nodes/spektranode/`:

```bash
python3 build.py \
  --node /path/to/spektranode.g4n \
  --output /path/to/spektranode.g4r

python3 ../../skills/gugu-creator/scripts/g4_check.py --release /path/to/spektranode.g4r
```

To try on iPhone over LAN:

```bash
python3 ../../skills/gugu-creator/scripts/serve_import_qr.py /path/to/spektranode.g4r --qr import.png --port 0
```

## Release Package

The source here builds revision 3. The table records this candidate build. For the previous package, use the [revision 2 source and checksums](https://github.com/oudelabs/gugu-hub/tree/a2994970450a60ba4485eede1652034c9f4034c9/recipes/spektranode).

| File | Recipe ID & Revision | Package Digest (`manifest.json`) | Release SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `spektranode.g4r` | `e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95` (rev `3`) | `252bff9cb980a119840331eacd043b82970b12b3b436a35beedd727898f52c74` | `6a6563bd15cc79fd37b59e8f438d7122f11fe0d73385fde323af70c33a94a613` | `7,014,085` bytes |

## License

- Recipe definition (`manifest.json`, `localizations/`): **CC BY 4.0** — see [licenses/license.txt](licenses/license.txt).
- Packaging script (`build.py`): **MIT**.
- Bundled node (`ai.oudelabs.node.spektranode`): **GPL-3.0-only** (software) and **CC BY-SA 4.0** (baked spectral profiles).
- Cover image (`media/cover.jpg`): **CC BY-SA 4.0** — derivative of Basile Morin's photograph rendered with Spektranode `P400`, see [licenses/cover.txt](licenses/cover.txt).
