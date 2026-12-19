# G4 package readers

English · [简体中文](README.zh-CN.md) · [All suites](../README.md)

[Download the reader ZIP](https://github.com/oudelabs/gugu-hub/releases/download/g4-conformance-1.1.0-1/g4-conformance-1.1.0-1.zip) and [verify it](../README.md#verify-a-download). The suite ID in reports is `g4-readers-1.1.0-1`. Run commands in the extracted `g4-conformance/` directory.

**Keep each case isolated.** Some ZIPs and manifests are deliberately malformed. Read each original package with fresh state. Do not unpack, install, execute or redistribute individual fixtures.

| Format | Cases | What the reader checks |
| --- | ---: | --- |
| Camera `.g4c` | 38 | Camera Level 1, controls, pages and embedded recipes |
| Recipe `.g4r` | 65 | G4 Level 2, processing routes, settings and embedded nodes |
| Node `.g4n` | 50 | G4 Level 2, parameters, shader declarations and build inventories |
| Original media `.g4o` | 54 | Sources, orientation, groups and legacy `abi` handling |

## Try the bundled Creator

On macOS with Swift and `xcrun`, record the bundled Creator identity and run all 207 cases offline. The built-in node declarations target GUGU for iOS 1.1.1. The file formats under test remain those of 1.1.0.

```sh
python3 gugu-creator/scripts/g4_check.py --identity
python3 run.py verify --report creator.json
```

The expected results are 45 acceptances, 9 acceptances with warnings and 153 rejections. Creator must also match the prescribed diagnostics. Without Swift, run `python3 run.py verify --format g4r --format g4n --format g4o` for the 169 non-camera cases.

## Compare another reader

Read `cases.json` and pass each original file to your reader. Write the observed results to `reader.json` following the example in the ZIP's README. Compute the catalog and package hashes from their original bytes. For each acceptance, also hash the raw root `manifest.json` bytes. Do not count skips, exceptions, crashes or timeouts as rejections.

```sh
python3 run.py compare reader.json --report comparison.json
```

The comparator scores decisions and identities. Each selected case must appear exactly once. Match the format filters on both sides. Comparing `creator.json` again only demonstrates the report format.

The media are synthetic. For example, `g4o-pair` has a valid group declaration but lacks real pairing metadata and should fail full import. Test publication checks, import, rendering, capture and saving separately.
