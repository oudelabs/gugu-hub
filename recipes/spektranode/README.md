# Spektranode Recipe (`recipes/spektranode`)

English · [简体中文](README.zh-CN.md)

Open-source film simulation recipe (`e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95`, revision `4`, G4 Level 2, category `vintage`) powered by the open-source [Spektranode G4 node](../../nodes/spektranode/README.md).

## Pipeline Overview

- **Input sources**: `linear-raw`, `raw`, `log`, `system`
  - `linear-raw` and `raw` use `custom` scene-linear RAW development (`overrides: {}`), followed by GUGU's built-in `ai.oude.node.auto-exposure` (`1.0.1`, `metering: "overall"`) and `ai.oudelabs.node.spektranode` (`2.0.0`).
  - `log` and `system` pass directly into `ai.oudelabs.node.spektranode` (`2.0.0`).
- **Default preset**: `P400` (`portra-400`), `exposure = 0.0 EV`, `halation = 1.0×`, `grain = 1.0×`. All 8 film stocks (`P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64`) can be switched directly inside the recipe editor in GUGU.
- **Four-use coverage**:
  - **Photo**: `main` route (`film_plan` with `hdr: "discard"`).
  - **Live Photo**: `main` route (`film_plan`, keyframe taken from rendered motion clip).
  - **Viewfinder**: `main` route (`realtime_plan` for interactive preview).
  - **Video**: `main` route (`film_plan`, post-capture render with deterministic frame-seeded grain).

**Known limitation.** In some scenes, still photos can differ noticeably in tone or color from the viewfinder and Live Photo.

## Pack From Source

Requires Python 3.11+ (standard library only) and the portable node package `spektranode.g4n` v2.0.0 built from `nodes/spektranode/`:

Creator can check the exact auto-exposure 1.0.1 reference offline. Run `g4_check.py --release /path/to/spektranode.g4r` and stop on any warning. Check availability and rendering in the app.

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

The source here builds revision 4. The table identifies the reference build. For an earlier package, use the [revision 3 source and checksums](https://github.com/oudelabs/gugu-hub/tree/c243b942a87a09c70db1baf08733423b70be904a/recipes/spektranode).

| File | Recipe ID & Revision | Package Digest (`manifest.json`) | Release SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `spektranode.g4r` | `e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95` (rev `4`) | `17eafb802d3d9de945effc7e68924d925d9246d78838b6cbff2afaaee7fa5ce8` | `cd160466353fa7030a72d670896e5267cca4e77e0871cb5e7715d6fa87817ace` | `7,017,174` bytes |

## License

- Recipe definition (`manifest.json`, `localizations/`): **CC BY 4.0** — see [licenses/license.txt](licenses/license.txt).
- Packaging script (`build.py`): **MIT**.
- Bundled node (`ai.oudelabs.node.spektranode`): **GPL-3.0-only** (software) and **CC BY-SA 4.0** (baked spectral profiles).
- Cover image (`media/cover.jpg`): **CC BY-SA 4.0** — derivative of Basile Morin's photograph rendered with Spektranode `P400`, see [licenses/cover.txt](licenses/cover.txt).
