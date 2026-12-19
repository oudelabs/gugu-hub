# GUGU Hub

English · [简体中文](README.zh-CN.md)

**Choose a camera for the way you like to shoot and a recipe for the look you want.** Try shooting with the buttons on a flip phone and a film recipe. Keep that recipe when you switch cameras.

GUGU Hub brings together cameras, recipes, nodes and original media for **GUGU for iOS 1.1.0**. OUDE maintains the examples, the Creator skill and the tools for checking compatibility.

| What would you like to make? | Start here | What you can change |
| --- | --- | --- |
| Camera `.g4c` | [Customize a camera](#make-your-own-camera) | Viewfinder, shutter, dials and print animation. Optionally include recipes |
| Recipe `.g4r` | [Turn a LUT into a recipe](skills/gugu-creator/workflows/recipe.en.md) | Capture settings, node parameters and separate routes for the viewfinder, photos, Live Photos and video |
| Node `.g4n` | [Write a two-tone effect in WGSL](nodes/duotone/README.md) | One processing step that other recipes can reuse |

To try a finished camera, [compare the four cameras and download one](cameras/README.md). For other packages, look in [Releases](https://github.com/oudelabs/gugu-hub/releases) for G4 Level 2 nodes and recipes. Check the file against the accompanying `SHA256SUMS.txt`. GUGU handles focus, exposure, capture, RAW development, color management and saving.

[gugu.cam](https://gugu.cam/) · [Choose a camera](cameras/README.md) · [Start shooting](#start-shooting) · [Specifications and tools](#specifications-and-tools) · [Conformance](conformance/README.md)

## See a recipe in action

![A Seoul street with the Spektranode P400 film look](recipes/spektranode/media/cover.jpg)

*The Spektranode P400 look. Photograph by Basile Morin, cropped and processed with film simulation. The adapted image is licensed under CC BY-SA 4.0.* [Source and license](recipes/spektranode/licenses/cover.txt)

## Start shooting

- **Try the film look above.** Look for Spektranode recipe revision 4 in [Releases](https://github.com/oudelabs/gugu-hub/releases) or [pack it from source](recipes/spektranode/README.md#pack-from-source). Open the recipe in GUGU from Files or AirDrop and choose P400. Still photos can differ in tone or color from the viewfinder and Live Photos in some scenes. For older app versions, [download revision 3](https://github.com/oudelabs/gugu-hub/releases/download/recipe/spektranode/v3/spektranode.g4r).
- **Make a recipe.** In GUGU's recipe editor, add, connect, and tune existing nodes. For example, add the built-in LUT node, import your `.cube`, check the input and output color spaces, shoot a test, and export a `.g4r`. [Built-in nodes](skills/gugu-creator/references/official-node-capabilities.en.md) · [Recipe workflow](skills/gugu-creator/workflows/recipe.en.md)
- **Write a node.** Start with Duotone, a pure WGSL example. Tune the two-tone effect in your browser, pack it as a `.g4n`, and import it into GUGU. Add the node to a recipe and shoot a test. Run the command below from the repository root with Python 3.11+ and a WebGPU-capable browser. [Duotone source and instructions](nodes/duotone/README.md)

  ```sh
  python3 skills/gugu-creator/scripts/preview_g4.py nodes/duotone/package
  ```

For AI-assisted authoring, install the entire `skills/gugu-creator/` folder in your tool's Skills directory. Try asking “Build a two-dial camera based on FIELD M that uses shared recipes” or “Help me turn this LUT into a recipe I can shoot with in GUGU.” [GUGU Creator skill](skills/gugu-creator/SKILL.md) · [Skill license](skills/gugu-creator/LICENSE.md)

Import with Files, AirDrop, or a QR code on your local network. GUGU imports without an account. On iOS, GUGU compiles a third-party node's WGSL on the device when you import it. For Android, check third-party node support in your target GUGU version. [Import and export](skills/gugu-creator/references/g4.en.md#import-and-export)

## Make your own camera

A G4C camera (`.g4c`) defines the viewfinder, controls and capture feedback. It can use shared recipes or include its own. The [GUGU Creator skill](skills/gugu-creator/SKILL.md) includes the checker and all four editable examples. On macOS with Python 3.11+ and Swift command line tools, run from the repository root.

```sh
python3 skills/gugu-creator/scripts/camera_package.py init ../my-camera --from after-school --title "Blue Hour"
python3 skills/gugu-creator/scripts/camera_package.py build --trial 1 --index-files ../my-camera ../blue-trial.g4c
python3 skills/gugu-creator/scripts/camera_package.py check ../blue-trial.g4c
python3 skills/gugu-creator/scripts/camera_package.py preview ../blue-trial.g4c ../blue.html
```

Build from the original directory with `--trial N` for a stable, separate trial ID at revision N. Only the output root manifest changes. Increase N when updating an installed trial. For distribution, rebuild from the original directory without this flag to use the source ID and revision. The `--release` check rejects trial IDs and cannot be combined with `--trial`.

The browser preview uses a cover image in place of a live viewfinder. Open `blue-trial.g4c` from Files or AirDrop, or import it in Settings → Switch Camera. For QR import, connect both devices to the same trusted network and scan the import code with GUGU or the system camera. **Select the imported camera in Switch Camera.** Verify gestures, animation and saving on the phone.

Start with Starter for a single shot. FIELD M demonstrates two dials and manual exposure, MMS 03 has a flip cover and two recipes, and After School shows focus lock, lens switching and a print animation.

[Camera workflow](skills/gugu-creator/workflows/camera.en.md) · [Camera format](skills/gugu-creator/references/camera-guide.en.md) · [Starter, FIELD M, MMS 03 and After School](skills/gugu-creator/assets/cameras/)

## GUGU file formats and examples

Use `camera_package.py` for cameras and `g4_check.py` for the other three formats.

| Resource | Purpose | Examples |
| --- | --- | --- |
| Camera `.g4c` | Viewfinder, controls and feedback with optional recipes | [Compare and download cameras](cameras/README.md) · [Reference builds and hashes](skills/gugu-creator/workflows/camera-starter.md) |
| Node `.g4n` | Defines an image-processing step, such as grading, halation, or makeup | [Smart Collage](nodes/collage/README.md), [Duotone](nodes/duotone/README.md), [Spektranode](nodes/spektranode/README.md), [Pixelate](nodes/pixelate/README.md), [Emboss](nodes/emboss/README.md), [CRT](nodes/crt/README.md), [Riso Print](nodes/riso/README.md) |
| Recipe `.g4r` | Combines nodes, settings, and materials into routes for different capture uses | The [Spektranode recipe](recipes/spektranode/README.md) combines built-in auto exposure with an open-source film node. Switch among eight film stocks in GUGU. |
| Original media group `.g4o` | Holds original capture inputs for tuning and reproducing a look | [Autumn Ginkgo](originals/autumn-ginkgo/README.md) includes `linear-raw`, `raw`, `log`, and `system` inputs. |

[Browse released packages](https://github.com/oudelabs/gugu-hub/releases)

## Specifications and tools

### Specifications

The complete specifications are available in English and Simplified Chinese. They include manifest field tables, runtime behavior, and the [WGSL ABI layout](skills/gugu-creator/references/g4-abi-2.wgsl) and [C header](skills/gugu-creator/references/g4_node.h).

- [Camera specification](skills/gugu-creator/references/camera-guide.en.md) · [Camera fields](skills/gugu-creator/references/camera-fields.en.md)
- [G4 package format and versioning](skills/gugu-creator/references/g4.en.md)
- [Node specification](skills/gugu-creator/references/node-guide.en.md) · [Node runtime interface](skills/gugu-creator/references/node-interface.en.md)
- [Recipe specification](skills/gugu-creator/references/recipe-guide.en.md) · [Original media specification](skills/gugu-creator/references/original-guide.en.md)

GUGU ships with built-in nodes. The `ai.oude.node.` prefix is reserved for them. Use your own IDs for new nodes and reference built-in nodes in recipes by ID and version. [Built-in node rules](skills/gugu-creator/references/g4.en.md#built-in-nodes)

### Tools

Run these commands from the repository root. Use Python 3.11+ for packing and validation. Packages with `.m4a` audio also require FFmpeg to verify decoding. Node previews require a WebGPU browser. Camera layout previews open as local HTML. To generate a local-network import QR code, use `qrencode` or Swift and CoreImage on macOS.

```sh
# Pack the example node and fill in the manifest digests.
python3 skills/gugu-creator/scripts/pack_g4.py --prepare nodes/duotone/package duotone.g4n

# Validate a node package. The same tool also checks recipes and original media.
python3 skills/gugu-creator/scripts/g4_check.py --release duotone.g4n

# Generate a phone import QR code for an existing recipe package.
python3 skills/gugu-creator/scripts/serve_import_qr.py path/to/recipe.g4r --qr import.png --port 0
```

Review `digest`, `warnings`, and `notChecked` in the validation report. To reproduce a check, run `python3 skills/gugu-creator/scripts/g4_check.py --identity` and compare the Creator release, checker and rules hashes. Test image quality, performance, and delivery for all four capture uses on a phone. [Review checklist](skills/gugu-creator/workflows/review.en.md)

### For reader and GPU backend developers

Use the [conformance suites](conformance/README.md) to [compare a package reader](conformance/formats/README.md) or [check WGSL diagnostics and pixel output](conformance/wgsl/README.md). To check your own work, use the Creator tools above.

## Share and contribute

- **Share your work.** Share files, use AirDrop, or generate a local-network import QR code. Check the cover, licenses, and package digest before publication. [Build, distribute, and check](skills/gugu-creator/references/g4.en.md#build-distribute-and-check)
- **Contribute.** Open a pull request with an open-source node or recipe, a redistributable original media group, or an improvement to an existing example. Maintainers review contributions and publish the packages. You can also distribute your own work independently. [Submission checklist](CONTRIBUTING.md#submit-your-work)
- **Licensing and security.** Follow the applicable license for each specification, tool, example, and piece of media. Report security issues privately by email. [Licensing](LICENSE.md) · [Security policy](SECURITY.md)
