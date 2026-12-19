# G4 conformance suites

English · [简体中文](README.zh-CN.md) · [GUGU Hub](../README.md)

Building a reader or a rendering backend? Use these fixed cases to compare implementations. To package, preview or check your own camera, recipe or node, start with [GUGU Creator](../skills/gugu-creator/SKILL.md).

| What are you checking? | Guide | Download |
| --- | --- | --- |
| Does a reader accept or reject the right packages and identify accepted packages correctly? | [207 reader cases](formats/README.md) | [Reader ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-conformance-1.1.0-1.zip) |
| Do Metal, Vulkan and WebGPU report the expected diagnostics and return comparable pixels? | [26 WGSL programs](wgsl/README.md) | [WGSL ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-wgsl-1.1.0-1.zip) |

The [first edition](https://github.com/oudelabs/gugu-hub/releases/tag/g4-conformance-1.1.0-1) targets GUGU 1.1.0. The final `-1` identifies the suite edition. The [public specifications](../skills/gugu-creator/references/g4.en.md) govern the formats. Each ZIP includes its own source, fixtures, expected results and bilingual instructions. Both work without installing the Creator skill.

## Verify a download

1. Save your chosen ZIP and [SHA256SUMS.txt](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/SHA256SUMS.txt) from the same release. Use the named ZIP in the table. GitHub's automatic source archives contain the repository.
2. Run the command for that ZIP in the download directory. Check all 64 SHA-256 digits against the matching filename in the release checksum file. Stop if they differ.
3. Extract only the outer ZIP to a fresh directory. With Python 3.11+, run `python3 run.py check` next to `run.py` to verify the contents. Then follow the guide above to test an implementation. Choose a fresh output path for every run.

```sh
shasum -a 256 g4-conformance-1.1.0-1.zip
shasum -a 256 g4-wgsl-1.1.0-1.zip
```

## Report a difference

[Open an issue](https://github.com/oudelabs/gugu-hub/issues) with the suite edition, implementation and version, case ID, expected result and observed result. For GPU runs, include the device, driver, compiler, rounding mode and whether you used a software adapter. Remove personal data and local paths. Report security issues [privately](../SECURITY.md).

The new suite materials use MIT. Bundled Creator files, external toolchains and dependencies retain their respective licenses. See the [license table](../LICENSE.md) and the `LICENSE` and `NOTICE.txt` in each ZIP.
