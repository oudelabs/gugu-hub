# 相机源码与参考包 · Camera sources and reference packages

[中文制作流程](camera.md) · [English workflow](camera.en.md)

从 Skill 根目录运行。直接使用以下源目录可以复建对应的相机。做自己的作品时，使用 `init --from` 加上示例名和新目录名，获得独立 ID。用 `--trial N` 从原目录生成稳定的独立试装 ID 和试装修订 N，只改输出包的根清单。更新已装试用版时提高 N。分发时从原目录去掉该选项重新制包，使用源码中的 ID 和修订。 发布检查用 `--release`，它会拒绝试装身份，与 `--trial` 互斥。试装和公开发布各从修订 1 开始。更改自带配方时，独立处理配方 ID 与修订。保留许可与署名。

Run from the Skill root. Build directly from a source directory to reproduce its camera. Use `init --from` with the example name and a new directory for an independent ID. Build from the original directory with `--trial N` for a stable, separate trial ID at revision N. Only the output root manifest changes. Increase N when updating an installed trial. For distribution, rebuild from the original directory without this flag to use the source ID and revision. The `--release` check rejects trial IDs and cannot be combined with `--trial`. Each ID starts at revision 1. Handle changed recipes separately and keep all notices.

| 示例 · Example | 学习重点 · Focus |
| --- | --- |
| [starter](../assets/cameras/starter/manifest.json) | 单拍、对焦框、忙碌指示。Photo, focus marker and busy dot. |
| [field-m](../assets/cameras/field-m/manifest.json) | 双拨盘、手动曝光、公共配方。Two dials, manual exposure and shared recipes. |
| [mms-03](../assets/cameras/mms-03/manifest.json) | 翻盖布局、按键、两份自带配方。Flip phone layout, buttons and two recipes. |
| [after-school](../assets/cameras/after-school/manifest.json) | 对焦锁定、镜头、动图、录像和收片。Focus lock, lenses, motion photos, video and print animation. |

```sh
python3 scripts/camera_package.py build --index-files assets/cameras/field-m ../field-m.g4c
python3 scripts/camera_package.py check ../field-m.g4c
python3 scripts/camera_package.py init --from field-m ../my-camera
python3 scripts/camera_package.py build --trial 1 --index-files ../my-camera ../my-trial.g4c
```

## 成品核对 · Package identities

摘要只对应原样复建的参考包。不同压缩工具可能改变 ZIP 字节，核对身份使用清单摘要。These values identify the reference builds. Compression can change archive bytes. Compare the manifest digest for package identity.

| File | Identity | Manifest SHA-256 | File SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `after-school.g4c` | `a4902e78-d834-4dd7-8b8f-2a476d633d2f` (rev `1`) | `cd770f4c232c754d0a4545dd3b2767b340fb05d6e084de367dc7d2a644095886` | `500e0cf6b368a7f4d8cbbba0a608a8592a4cb7b165411c935a32237365f89dd6` | `1,171,876` bytes |
| `field-m.g4c` | `3915bab9-08cb-4b11-a760-fec2a6058182` (rev `1`) | `4207393c1d2c14dcb838a8b09f3521eeaf42855f817b7620e96bd20b3afbeecc` | `55cd92e8c4c32610e292059c3f3f141eb2398fa052ed7b493ea1b10ccc0d8f2c` | `71,778` bytes |
| `mms-03.g4c` | `68f0b456-e6f8-4658-b927-aa30fae028bc` (rev `1`) | `53a00e9f41a99fae5b7ffc7a3ce1608568fd3e6779dda6f91aad4b5392cc7a60` | `c67a4c9d388a493cb41a21b646c30f9e4f039732119d14a8e5b62fc6825ddb2c` | `1,788,390` bytes |
| `starter.g4c` | `b2035957-dff3-42dc-ac97-1f6e45d1847c` (rev `1`) | `8c763ba072b2167e8b9f4388fa44799ac45160b5320929e066e1629c810f73fe` | `0d96ce4408a5eba266a4ebfa5df37e92c8d2ca5224ee1493c13290a27d0c84f9` | `71,147` bytes |
