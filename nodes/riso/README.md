# Riso Print

English · [简体中文](README.zh-CN.md)

Turn a photograph into a single- or two-ink print. Try a sunlit flower against dark leaves. With the default blue and pink inks, the shadows print blue, warm petals pick up pink and overlapping dots turn violet. Bright highlights show the paper.

![Illustration of two overlapping halftone screens](package/media/cover.jpg)

## Try it

Open `riso.g4n` in GUGU and add **Riso Print** to the desired routes in your recipe. Start with **Custom Pair** to pick both inks and the paper. Use **Single Ink** for a tonal print. The three fixed pairs override the two ink pickers. Switch back to Custom Pair to use your own colors again.

| Subject | Fixed pair | Halftone mix | Density | Misregistration | Contrast |
| --- | --- | ---: | ---: | ---: | ---: |
| Flower in sunlight | Blue × Fluorescent Pink | 42% | 200 | 36% | 1.25× |
| Mist over hills | Teal × Orange | 4% | 175 | 14% | 1.20× |
| Performer against black | Black × Yellow | 80% | 132 | 52% | 1.05× |

Keep the default warm paper, ink balance at 0 and strength at 100%. These are starting points within one node.

## Controls

| Key | Default | How it affects the print |
| --- | --- | --- |
| `inks` | `custom` | Choose `custom`, `mono`, `blue-pink`, `teal-orange` or `black-yellow`. |
| `ink_a`, `ink_b` | Blue, pink | Pick a swatch or a custom color. Single Ink uses only the first. |
| `paper` | Warm white | Sets the unprinted color. Dark stock reduces contrast. |
| `balance` | 0 | −100 favors the first ink, +100 the second. Only active with two plates. |
| `screen` | 60% | 0–100% blends irregular grain into regular dots. Reduce it if fine fabrics show moiré. |
| `density` | 128 | 48–240 screen cells across the short edge. Higher values give finer texture. |
| `offset` | 28% | 0–100% shifts plate two up and right. Horizontal travel is capped at 1% of the short edge or 95 px, whichever is smaller. |
| `contrast` | 1.20× | 0.70–1.80× in steps of 0.05. Lower it to open up dense shadows. |
| `strength` | 100% | 0–100%. Zero passes the input through. |

## How it works

The [single WGSL pass](package/shaders/riso.wgsl) separates tones along the hue difference of the inks. Similar inks rely more on brightness. The darker ink carries edges. Two screens at ±15° combine with fine grain and pressure variation. Paper fibers stay fixed when the second plate shifts. The transmittance of both inks multiplies the paper color.

G4 Level 2 · creative processing · display-referred SDR. Preview, photo and video share one plan. The effect preserves alpha and outputs a composite image. Fluorescent inks are screen approximations. The node does not generate print masters or preserve HDR highlights.

## Build from source

Run the first two commands from this directory with Python 3.11 or later. For an optional live preview, run the last command and open the local URL in a WebGPU browser.

```sh
python3 ../../skills/gugu-creator/scripts/pack_g4.py --prepare package release-out/riso.g4n
python3 ../../skills/gugu-creator/scripts/g4_check.py --release release-out/riso.g4n
python3 ../../skills/gugu-creator/scripts/preview_g4.py package
```

## Package

| File | Node ID and version | Package digest | SHA-256 | Size |
| --- | --- | --- | --- | --- |
| `riso.g4n` | `ai.oudelabs.node.riso` `1.0.0` | `2b9b5c09fe161b9022e054ef55b4e73309d9ce4dd69f9dc27493e63079eab50e` | `091a744737ceaf14462a99159c1d51478082546cd2aa6aa43ef1b066870d54b7` | `149,943` bytes |

## License

The shader, manifest, localizations and documentation use the [MIT License](LICENSE). The cover is an original illustration of the screens by OUDE, licensed separately under [CC BY 4.0](package/licenses/cover.txt).
