# GUGU built-in nodes

English · [简体中文](official-node-capabilities.md)

This guide lists built-in node capabilities and where to connect each node. Check the target iOS version, node references and parameter constraints in the [bundled rules](builtin-validation.json) under `iosVersion` and `rules`. The default node package version is `1.0.0` unless noted. For capabilities introduced later, check the node library and exported recipes in your target app version.

## Start with built-in nodes

1. Break the look down into visible effects and choose nodes that provide them. Tune the recipe's parameters, node order, and materials first.
2. Add and tune nodes in the target app and export a `.g4r`. On a computer, start with a [bundled example](../workflows/recipe.en.md#start-on-a-computer) without an app export. For nodes or settings outside these examples, confirm IDs, versions, parameter keys and values with a target app export. Reference built-in nodes using `id` and `version`. Bundle LUTs, photos, and fonts that you have permission to redistribute. [Dependencies and upgrades](recipe-guide.en.md#dependencies-and-upgrades)
3. For nodes that use analysis or interaction, check which inputs the capture use provides. Makeup needs face data, text behind a subject needs person segmentation, reactive grains need audio, and auto exposure meters only static RAW photos. Test the target app to see how the effect behaves when an input is absent. Develop a new node if you still need a capability, then [test the recipe's routes](../workflows/recipe.en.md#routes-and-viewfinder-performance).

| Goal | Start here |
| --- | --- |
| Shoot using a `.cube` or PNG 3D LUT | Add LUT and set the input and output color spaces. Add Curves or Film Grain as needed. |
| Diffuse bright points in a night scene and add a warm edge | Soft Glow diffuses highlights. Halation adds a red-orange fringe. |
| Create a film look | Tune the grain and halation in Film before adding separate effects. |
| Put a title behind a person and make a photo card | Use Text to place the title behind the subject. Add Border, Date Stamp, or Image Overlay as needed. |
| Keep a person in color against a black-and-white background | Use People in Color to desaturate the background, then adjust overall tone with Curves. |

## Color and composition

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Crop | `ai.oude.node.crop-rotate` (`1.0.1`) | Select a crop, change the aspect ratio, or rotate the frame |
| Auto Exposure | `ai.oude.node.auto-exposure` (`1.0.1`) | Overall, center-weighted, or highlight-priority metering for static RAW photos. Passes through in the viewfinder and motion uses. |
| Tone | `ai.oude.node.tone` (`1.0.1`) | Set exposure, contrast, highlights, shadows, whites, and blacks manually |
| White Balance | `ai.oude.node.white-balance` (`1.0.1`) | Adjust temperature and green-to-magenta tint |
| Curves | `ai.oude.node.curve` (`1.0.1`) | Use control points on the composite RGB curve or the red, green, and blue channels |
| HSL | `ai.oude.node.hsl` (`1.0.1`) | Adjust hue, saturation, and lightness by color range |
| Saturation | `ai.oude.node.saturation` (`1.0.1`) | Adjust global saturation and vibrance |
| LUT | `ai.oude.node.lut` (`1.0.1`) | Load a `.cube` or PNG 3D LUT. Set strength, input and output color spaces, and interpolation. Specify the correct grid layout for PNG. |

## Film and optics

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Film | `ai.oude.node.fotufilm` (`1.1.0`) | Choose a built-in film stock and adjust grain and halation |
| Film Grain | `ai.oude.node.grain` (`1.0.1`) | Add grain separately and adjust strength, size, and color |
| Film Artifacts | `ai.oude.node.film-accident` (`1.0.1`) | Set the probability of light leaks, dust, scratches and static marks independently. |
| VHS | `ai.oude.node.vhs` (`1.0.1`) | Simulate worn tape, horizontal streaks, and lateral jitter. Set strength and saturation. |
| Vignette | `ai.oude.node.vignette` (`1.0.1`) | Darken or brighten the edges. Adjust intensity, range and falloff. |
| Soft Glow | `ai.oude.node.soft-glow` (`1.1.0`) | Simulate highlight diffusion through a soft filter. Choose a filter and density. |
| Halation | `ai.oude.node.halation` (`1.1.0`) | Add a red-orange halo around highlights. Adjust intensity, spread and highlight threshold. |
| Tilt-Shift | `ai.oude.node.tilt-shift` (`1.0.1`) | Define a sharp band or circle. Set its size, transition, and defocus. |
| Glass | `ai.oude.node.glass` (`1.1.0`) | Simulate refraction and reflections in patterned glass. Choose a style and adjust strength, pattern size, direction and reflections. |
| Starburst | `ai.oude.node.starburst` (`1.1.0`) | Add diffraction spikes or anamorphic streaks to point lights. Choose a style and adjust intensity, highlight threshold, length and angle. |

## Portraits, type, and decorations

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Makeup | `ai.oude.node.makeup` (`1.0.1`) | Use face data to adjust contour, foundation, eyes and brows, lip color, and blush |
| People in Color | `ai.oude.node.person-color` (`1.1.0`) | Keep people in color against a black-and-white background. Add an optional outline and shadow. Requires person segmentation. |
| Border | `ai.oude.node.border` (`1.1.0`) | Choose print, instant, XPAN, floating, watermark, darkroom, gallery or film-strip framing. Adjust aspect ratio, margins, background or framing where supported. The first five styles support custom text, fonts and shooting details. Location and altitude are off by default and available only in Split Bar, Minimal Line and Centered layouts. |
| Collage | `ai.oude.node.collage` | Combine the current image with photos from the library. Choose an aspect ratio and template, pan, zoom or swap cells, and set spacing, corner radius and background. |
| Date | `ai.oude.node.date-stamp` (`1.0.1`) | Stamp the capture date in dot-matrix digits. Choose from five date formats and adjust color, layout and opacity. |
| Image Overlay | `ai.oude.node.image-overlay` (`1.1.0`) | Overlay an image with custom layout, opacity, and blend mode, or place it behind a segmented person (requires person segmentation). |
| Text | `ai.oude.node.text` | Add text and set the font, color, layout, opacity, blend mode, shadow and outline. Use Behind Subject to place the text behind a person. Requires person segmentation for that option. |
| Before & After | `ai.oude.node.compare` (`1.0.1`) | Compare recipe input with the current result side by side or in a split view, with optional side swapping |

## Motion, interaction, and overlays

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Water Surface | `ai.oude.node.water-surface` (`1.0.1`) | Refract the image with ripples. Set waves, rain, and device shake response. Swipe to make ripples. |
| Rain on Glass | `ai.oude.node.rain` (`1.1.0`) | Simulate drops, mist, and optional rain audio on glass. Set density, size, speed, and mist. Wipe it clear in the viewfinder. |
| Falling Snow | `ai.oude.node.snow` (`1.1.0`) | Choose fine snow, large flakes or a snowstorm. Adjust density and fall speed, and optionally enable accumulation. |
| Subject Particles | `ai.oude.node.subject-particles` (`1.0.1`) | Swipe to move nearby particles or give the phone a firm shake to scatter the whole subject. Particles return when the phone is still. |
| Sound Neon | `ai.oude.node.sound-neon` (`1.0.2`) | Change the neon style and colors of the subject on sound onsets such as claps or drumbeats. Adjust strength. The effect responds to an available audio source. With no subject detected, only the dark textured background is visible. |
| Double Exposure | `ai.oude.node.double-exposure` (`1.0.1`) | Blend a second photo into the current image. Set the position, scale, rotation, blend mode and strength of the overlay. |
| Burn Reveal | `ai.oude.node.burn-reveal` (`1.0.1`) | Tap to burn through to a backing image or black. Set the image and burn duration. |

Touch, shake, and sound depend on the capture use and inputs. Test activation, steady-state appearance, and missing-input behavior in the target app. [Runtime inputs and events](node-interface.en.md#runtime-inputs-and-events)

## Digital looks, drawing, and print

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| ASCII Art | `ai.oude.node.ascii` (`1.1.0`) | Recreate the image with characters. Set palette, character density and contrast, or restrict the effect to the subject. |
| Flat Art | `ai.oude.node.vector-dots` (`1.0.1`) | Draw shapes with flat colors and outlines, then shade them with dots. Adjust dot density, outline strength, and palette. |
| Glitch | `ai.oude.node.glitch` (`1.0.1`) | Add digital displacement and color tearing. Set mode, strength, block size, and color shift. |
| RGB Split | `ai.oude.node.rgb-split` (`1.0.1`) | Create ghosts from separated color channels. Set offset and direction. |
| Cyanotype | `ai.oude.node.cyanotype` (`1.0.1`) | Simulate a cyanotype print. Set strength and printing exposure. |
| Oil Paint | `ai.oude.node.oil-paint` (`1.0.1`) | Recast the image as painted strokes. Set strength, stroke size, detail, and saturation. |
| Stippling | `ai.oude.node.stipple` (`1.0.1`) | Build tone with ink dots. Adjust dot size, contrast, palette, ink colors and paper color. |
| Halftone | `ai.oude.node.halftone` (`1.1.0`) | Simulate a printed dot screen. Set density, contrast, paper color, and ink color. |
| Woodcut | `ai.oude.node.woodcut` (`1.0.1`) | Use parallel cuts to render tone. Set density, contrast, angle, and paper and ink colors. |
| One Line | `ai.oude.node.one-line` (`1.0.1`) | Trace image structure with a continuous line. Set background and line colors or sample the line color from the image. |

## Capture assistance, soundtracks and media conversion

Connect an assist node to the viewfinder route. Choose Soundtrack under Tools & Decoration and add it to a video delivery route. Bind a conversion under the corresponding use and choose the outputs as described in [conversion node bindings](recipe-guide.en.md#conversion-node-bindings).

| Node | Recipe reference ID | Capabilities and main controls |
| --- | --- | --- |
| Attention Sound | `ai.oude.node.cat-meow` (`1.0.1`) | Open the list while framing or recording, then tap the built-in meow or an imported sound. Playback is on the speaker only. |
| Soundtrack | `ai.oude.node.soundtrack` | Mix music into a video. Adjust clip timing, volume, looping and the original audio level. |
| Long Exposure | `ai.oude.node.long-exposure` | Combine frames from a video or motion photo into a still with light trails or smooth water. |
| Motion Photo | `ai.oude.node.photo-motion` | Create a 3-second Live Photo on the photo route, transitioning from the original to the finished image. Choose Fade, Wipe Left, Wipe Right, Wipe Up, Wipe Down or Slow Push-In. |
| Levitan | `ai.oude.node.oil-painting` (`1.1.1`) | Turn a photo into a finished painting or a painting sequence with optional music. |
| Frame Collage | `ai.oude.node.frame-grid` | Combine frames from a video or Live Photo into one still. Choose an aspect ratio, template and background. In the workspace, pick a different frame for each cell. |

Duotone, Spektranode, Pixelate, Emboss, and CRT are open-source nodes distributed through GUGU Hub. Include them with recipes according to the [dependency rules](recipe-guide.en.md#dependencies-and-upgrades).
