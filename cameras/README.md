# Choose a camera

English · [简体中文](README.zh-CN.md) · [GUGU Hub](../README.md)

Pick a camera for the way you like to shoot. Open its page to download the `.g4c`, check the file against the matching `SHA256SUMS.txt` and see how the controls work.

| Camera | What to try | Modes | Recipes |
| --- | --- | --- | --- |
| [Starter](starter/README.md) | Tap to focus and take a single shot | Photo | Shared |
| [FIELD M](field-m/README.md) | Adjust white balance and exposure with two dials | Photo, Live Photo, video | Shared |
| [MMS 03](mms-03/README.md) | Shoot with the keys of a silver flip phone | Photo | MMS and Silver included |
| [After School 17:03](after-school/README.md) | Lock focus, switch lenses and drag the print into the album | Photo, Live Photo, video | Last Train included |

These examples target **GUGU 1.1.0 on iOS** and require **Camera Level 1**. Open the file in GUGU from Files or AirDrop, then select the camera in **Settings → Switch Camera**. With Starter and FIELD M you can keep using a recipe from your collection.

## Make your own

Each page links to the [original camera files in GUGU Creator](../skills/gugu-creator/assets/cameras/). To start a new work with its own ID, run this once from the repository root on macOS with Python 3.11+ and the Swift command line tools. Use a new folder. Replace `starter` with `field-m`, `mms-03` or `after-school` to try a different body.

```sh
python3 skills/gugu-creator/scripts/camera_package.py init ../my-camera --from starter --title "My Camera"
```

Follow the [camera workflow](../skills/gugu-creator/workflows/camera.en.md) to edit, build and try it on your phone. Keep the credits, record your changes and give any modified bundled recipe its own ID. For distribution, rebuild from your source without `--trial` and check the finished package with `--release`.

You can share your camera directly. Hub welcomes improvements to these examples and currently accepts no separate third-party camera packages. [Contribution guide](../CONTRIBUTING.md) · [Reference builds and digests](../skills/gugu-creator/workflows/camera-starter.md) · [Licenses](../LICENSE.md)
