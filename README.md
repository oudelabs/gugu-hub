# GUGU Hub

English · [简体中文](README.zh-CN.md)

**GUGU is a camera app that opens up smartphone imaging to creators.** Develop RAW photos, grade Apple Log footage, capture light trails at night, or fine-tune foundation, lip color, and blush in a portrait. Pick a built-in recipe and shoot, or make one of your own.

GUGU handles capture, focus, exposure, RAW development, color management, and delivery. A recipe sets up capture and connects nodes, which define how the image is processed. Tune existing nodes or write new effects in WGSL. The same recipe can use different processing routes for the live viewfinder, photos, Live Photos, and video. You can export it to share.

OUDE maintains GUGU Hub. Here you can find the GUGU file format specifications, authoring tools, the GUGU Creator skill, and examples you can rebuild.

[gugu.cam](https://gugu.cam/) · [Start shooting](#start-shooting) · [Specifications and tools](#specifications-and-tools)

## See a recipe in action

![A Seoul street with the Spektranode P400 film look](recipes/spektranode/media/cover.jpg)

*The Spektranode P400 look. Photograph by Basile Morin, cropped and processed with film simulation. The adapted image is licensed under CC BY-SA 4.0.* [Source and license](recipes/spektranode/licenses/cover.txt)

## Start shooting

The first examples work with **GUGU for iOS 1.0.0 (G4 ABI 1)**. Recipe viewfinder shortcuts (`quickSettings`) require a GUGU version that supports ABI 2.

- **Try a recipe.** Download Spektranode and open it in GUGU using Files or AirDrop. Then shoot with the look shown above. [Download spektranode.g4r](https://github.com/oudelabs/gugu-hub/releases/download/recipe/spektranode/v3/spektranode.g4r) · [Pack from source](recipes/spektranode/README.md#pack-from-source)
- **Make a recipe.** In GUGU's recipe editor, add, connect, and tune existing nodes. For example, add the built-in LUT node, import your `.cube`, check the input and output color spaces, shoot a test, and export a `.g4r`. [Built-in nodes](skills/gugu-creator/references/official-node-capabilities.en.md) · [Recipe workflow](skills/gugu-creator/workflows/recipe.en.md)
- **Write a node.** Start with Duotone, a pure WGSL example. Tune the two-tone effect in your browser, pack it as a `.g4n`, and import it into GUGU. Add the node to a recipe and shoot a test. Run the command below from the repository root with Python 3.11+ and a WebGPU-capable browser. [Duotone source and instructions](nodes/duotone/README.md)

  ```sh
  python3 skills/gugu-creator/scripts/preview_g4.py nodes/duotone/package
  ```

For AI-assisted authoring, install the entire `skills/gugu-creator/` folder in your tool's Skills directory. Try asking “Help me turn this LUT into a recipe I can shoot with in GUGU.” [GUGU Creator skill](skills/gugu-creator/SKILL.md) · [Skill license](skills/gugu-creator/LICENSE.md)

Import with Files, AirDrop, or a QR code on your local network. GUGU imports without an account. On iOS, GUGU compiles a third-party node's WGSL on the device when you import it. For Android, check third-party node support in your target GUGU version. [Import and export](skills/gugu-creator/references/g4.en.md#import-and-export)

## GUGU file formats and examples

G4 is the collective name for these three file formats.

| Resource | Purpose | Examples |
| --- | --- | --- |
| Node `.g4n` | Defines an image-processing step, such as grading, halation, or makeup | [Duotone](nodes/duotone/README.md), [Spektranode](nodes/spektranode/README.md), [Pixelate](nodes/pixelate/README.md), [Emboss](nodes/emboss/README.md), [CRT](nodes/crt/README.md) |
| Recipe `.g4r` | Combines nodes, settings, and materials into routes for different capture uses | The [Spektranode recipe](recipes/spektranode/README.md) combines built-in auto exposure with an open-source film node. Switch among eight film stocks in GUGU. |
| Original media group `.g4o` | Holds original capture inputs for tuning and reproducing a look | [Autumn Ginkgo](originals/autumn-ginkgo/README.md) includes `linear-raw`, `raw`, `log`, and `system` inputs. |

[Browse released packages](https://github.com/oudelabs/gugu-hub/releases)

## Specifications and tools

### Specifications

The complete specifications are available in English and Simplified Chinese. They include manifest field tables, runtime behavior, and the [WGSL ABI layout](skills/gugu-creator/references/g4-abi-1.wgsl) and [C header](skills/gugu-creator/references/g4_node.h).

- [G4 package format and versioning](skills/gugu-creator/references/g4.en.md)
- [Node specification](skills/gugu-creator/references/node-guide.en.md) · [Node runtime interface](skills/gugu-creator/references/node-interface.en.md)
- [Recipe specification](skills/gugu-creator/references/recipe-guide.en.md) · [Original media specification](skills/gugu-creator/references/original-guide.en.md)

GUGU ships with built-in nodes. The `ai.oude.node.` prefix is reserved for them. Use your own IDs for new nodes and reference built-in nodes in recipes by ID and version. [Built-in node rules](skills/gugu-creator/references/g4.en.md#built-in-nodes)

### Tools

Run these commands from the repository root. Packing and validation only require the Python 3.11+ standard library. Preview runs in a local browser with WebGPU. To generate a local-network import QR code, use `qrencode` or Swift and CoreImage on macOS.

```sh
# Pack the example node and fill in the manifest digests.
python3 skills/gugu-creator/scripts/pack_g4.py --prepare nodes/duotone/package duotone.g4n

# Validate a node package. The same tool also checks recipes and original media.
python3 skills/gugu-creator/scripts/g4_check.py duotone.g4n

# Generate a phone import QR code for an existing recipe package.
python3 skills/gugu-creator/scripts/serve_import_qr.py path/to/recipe.g4r --qr import.png --port 0
```

Review `digest`, `warnings`, and `notChecked` in the validation report. Test image quality, performance, and delivery for all four capture uses on a phone. [Review checklist](skills/gugu-creator/workflows/review.en.md)

## Share and contribute

- **Share your work.** Share files, use AirDrop, or generate a local-network import QR code. Check the cover, licenses, and package digest before publication. [Build, distribute, and check](skills/gugu-creator/references/g4.en.md#build-distribute-and-check)
- **Contribute.** Open a pull request with an open-source node or recipe, a redistributable original media group, or an improvement to an existing example. Maintainers review contributions and publish the packages. You can also distribute your own work independently. [Submission checklist](CONTRIBUTING.md#submit-your-work)
- **Licensing and security.** Follow the applicable license for each specification, tool, example, and piece of media. Report security issues privately by email. [Licensing](LICENSE.md) · [Security policy](SECURITY.md)
