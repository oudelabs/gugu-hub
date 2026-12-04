# Spektranode Recipe (`recipes/spektranode`)

Open-source film simulation recipe (`e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95`, revision `2`, ABI `1`, category `vintage`) powered by the open-source [Spektranode G4 node](../../nodes/spektranode/README.md).

## Pipeline Overview

- **Input sources**: `linear-raw`, `raw`, `log`, `system`
  - `linear-raw` and `raw` use `custom` scene-linear RAW development (`overrides: {}`), followed by GUGU's built-in `ai.oude.node.auto-exposure` (`1.0.0`, `metering: "overall"`) and `ai.oudelabs.node.spektranode` (`1.0.0`).
  - `log` and `system` pass directly into `ai.oudelabs.node.spektranode` (`1.0.0`).
- **Default preset**: `P400` (`portra-400`), `exposure = 0.0 EV`, `halation = 1.0×`, `grain = 1.0×`. All 8 film stocks (`P400`, `G200`, `EK100`, `250D`, `500T`, `400H`, `V100`, `K64`) can be switched directly inside the recipe editor in GUGU.
- **Four-use coverage**:
  - **Photo**: `main` route (`film_plan` with `hdr: "discard"`).
  - **Live Photo**: `main` route (`film_plan`, keyframe taken from rendered motion clip).
  - **Viewfinder**: `main` route (`realtime_plan` for interactive preview).
  - **Video**: `main` route (`film_plan`, post-capture render with deterministic frame-seeded grain).

**Known limitation.** In some scenes, still photos can differ noticeably in tone or color from the viewfinder and Live Photo.

## Pack From Source

Requires Python 3.11+ (standard library only) and the portable node package `spektranode.g4n` (built from `nodes/spektranode/` or downloaded from Releases):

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

Prebuilt `.g4r` recipe packages are distributed as GitHub Release assets (not committed to Git):

| File | Recipe ID & Revision | Package Digest (`manifest.json`) | Release SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `spektranode.g4r` | `e7c4d9a2-5b18-4f63-9c84-1d6f2a3e8b95` (rev `2`) | `724d182c385d0412ce248e7e2c8b511c625115a19a44e52b9342d777ad559377` | `13b2322a54ea79bf3c057d951e104b954a44e45969d506ae631a8444f212d148` | `7,016,353` bytes |

## License

- Recipe definition (`manifest.json`, `localizations/`): **CC BY 4.0** — see [licenses/license.txt](licenses/license.txt).
- Packaging script (`build.py`): **MIT**.
- Bundled node (`ai.oudelabs.node.spektranode`): **GPL-3.0-only** (software) and **CC BY-SA 4.0** (baked spectral profiles).
- Cover image (`media/cover.jpg`): **CC BY-SA 4.0** — derivative of Basile Morin's photograph rendered with Spektranode `P400`, see [licenses/cover.txt](licenses/cover.txt).
