# GUGU built-in nodes

English · [简体中文](official-node-capabilities.md)

GUGU iOS 1.0.0 ships with these 43 nodes (G4 ABI 1). Use the IDs and versions below in recipe references. The default node package version is `1.0.0` unless noted. For capabilities introduced later, check the node library and exported recipes in your target app version.

## Start with built-in nodes

1. Break the look down into visible effects and choose nodes that provide them. Tune the recipe's parameters, node order, and materials first.
2. Add and tune nodes in the target app and export a `.g4r`. When editing a recipe on a computer, use an export from the target app to confirm node IDs, versions, parameter keys, and values. Reference built-in nodes using `id` and `version`. Bundle LUTs, photos, and fonts that you have permission to redistribute. [Dependencies and upgrades](recipe-guide.en.md#dependencies-and-upgrades)
3. For nodes that use analysis or interaction, check which inputs the capture use provides. Makeup needs face data, text behind a subject needs person segmentation, reactive grains need audio, and auto exposure meters only static RAW photos. Test the target app to see how the effect behaves when an input is absent. Develop a new node if you still need a capability, then [test the recipe's routes](../workflows/recipe.en.md#routes-and-viewfinder-performance).

| Goal | Start here |
| --- | --- |
| Shoot using a `.cube` or PNG 3D LUT | Add LUT and set the input and output color spaces. Add Curves or Film Grain as needed. |
| Diffuse bright points in a night scene and add a warm edge | Soft Glow diffuses highlights. Halation adds a red-orange fringe. |
| Create a film look | Tune the grain and halation in Film before adding separate effects. |
| Put a title behind a person and make a photo card | Use Text to place the title behind the subject. Add Border, Date Stamp, or Image Stamp as needed. |
| Keep a person in color against a black-and-white background | Use People in Color to desaturate the background, then adjust overall tone with Curves. |

## Color and composition

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Crop | `ai.oude.node.crop-rotate` | Select a crop, change the aspect ratio, or rotate the frame |
| Auto Exposure | `ai.oude.node.auto-exposure` | Overall, center-weighted, or highlight-priority metering for static RAW photos. Passes through in the viewfinder and motion uses. |
| Tone | `ai.oude.node.tone` | Set exposure, contrast, highlights, shadows, whites, and blacks manually |
| White Balance | `ai.oude.node.white-balance` | Adjust temperature and green-to-magenta tint |
| Curves | `ai.oude.node.curve` | Use control points on the composite RGB curve or the red, green, and blue channels |
| HSL | `ai.oude.node.hsl` | Adjust hue, saturation, and lightness by color range |
| Saturation | `ai.oude.node.saturation` | Adjust global saturation and vibrance |
| LUT | `ai.oude.node.lut` | Load a `.cube` or PNG 3D LUT. Set strength, input and output color spaces, and interpolation. Specify the correct grid layout for PNG. |

## Film and optics

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Film | `ai.oude.node.fotufilm` | Choose a built-in film stock and adjust grain and halation |
| Film Grain | `ai.oude.node.grain` | Add grain separately and adjust strength, size, and color |
| Film Artifacts | `ai.oude.node.film-accident` | Add light leaks, dust, scratches, or static marks. Control their probability and dust amount. |
| VHS | `ai.oude.node.vhs` | Simulate worn tape, horizontal streaks, and lateral jitter. Set strength and saturation. |
| Vignette | `ai.oude.node.vignette` | Darken edges. Set intensity, range, and falloff. |
| Soft Glow | `ai.oude.node.soft-glow` | Simulate highlight diffusion through a soft filter. Choose a filter and density. |
| Halation | `ai.oude.node.halation` | Add red-orange glow to bright areas. Set strength and spread. |
| Tilt-Shift | `ai.oude.node.tilt-shift` | Define a sharp band or circle. Set its size, transition, and defocus. |
| Glass | `ai.oude.node.glass` | Simulate fluted, rippled, or folded glass. Adjust strength, scale, and direction. |
| Starburst | `ai.oude.node.starburst` | Add diffraction spikes to bright point sources. Choose a style and adjust strength, length, and angle. |

## Portraits, type, and decorations

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Makeup | `ai.oude.node.makeup` | Use face data to adjust contour, foundation, eyes and brows, lip color, and blush |
| People in Color | `ai.oude.node.person-color` | Keep the person in color and adjust background saturation using person segmentation |
| Border | `ai.oude.node.border` | Add white borders, frames, instant-film and negative styles, or a floating print. Set paper color, width, corners, and shadows. Some styles show capture information. |
| Date | `ai.oude.node.date-stamp` | Typeset the capture date. Set color, position, size, and rotation. |
| Image Stamp | `ai.oude.node.image-stamp` | Overlay a signature or image. Set layout and opacity. |
| Text | `ai.oude.node.text-behind` | The `1.0.0` node bundled in GUGU iOS 1.0.0 places text behind a segmented person. Set text, typeface, color, and layout. Standard text overlays are supported from node `1.1.0`. |
| Before & After | `ai.oude.node.compare` | Compare recipe input with the current result side by side or in a split view, with optional side swapping |

## Motion, interaction, and overlays

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| Water Surface | `ai.oude.node.water-surface` | Refract the image with ripples. Set waves, rain, and device shake response. Swipe to make ripples. |
| Rain on Glass | `ai.oude.node.rain` | Simulate drops and mist on glass. Set density, size, speed, and mist. Wipe it clear in the viewfinder. |
| Falling Snow | `ai.oude.node.snow` | Overlay fine snow, large flakes, or blowing snow. Set amount and speed. |
| Subject Particles | `ai.oude.node.subject-particles` | Scatter and reassemble particles from a person's outline. Set size, spread, recovery speed, and colors. |
| Scene Reassembly | `ai.oude.node.scene-scatter` | Tap, swipe, or shake to scatter the scene. Reassemble the viewfinder image or a selected photo. |
| Sound Grains | `ai.oude.node.sound-grains` | Scatter and reassemble image grains in response to available audio. Set style, particle size, spread, and return time. |
| Double Exposure | `ai.oude.node.double-exposure` | Blend a selected photo with the current image. Set the blend mode and strength. |
| Burn Reveal | `ai.oude.node.burn-reveal` | Tap to burn through to a backing image or black. Set the image and burn duration. |

Touch, shake, and sound depend on the capture use and inputs. Test activation, steady-state appearance, and missing-input behavior in the target app. [Runtime inputs and events](node-interface.en.md#runtime-inputs-and-events)

## Digital looks, drawing, and print

| Node | Recipe reference ID | Capability and main controls |
| --- | --- | --- |
| ASCII Art | `ai.oude.node.ascii` | Reconstruct tone with characters. Set palette, density, and contrast. |
| Dot Illustration | `ai.oude.node.vector-dots` | Draw the image with dots and contours. Set density, contour strength, and colors. |
| Glitch | `ai.oude.node.glitch` | Add digital displacement and color tearing. Set mode, strength, block size, and color shift. |
| RGB Split | `ai.oude.node.rgb-split` | Create ghosts from separated color channels. Set offset and direction. |
| Cyanotype | `ai.oude.node.cyanotype` | Simulate a cyanotype print. Set strength and printing exposure. |
| Oil Paint | `ai.oude.node.oil-paint` | Recast the image as painted strokes. Set strength, stroke size, detail, and saturation. |
| Stippling | `ai.oude.node.stipple` | Render tone with ink dots. Set size, paper color, ink color, and gradients. |
| Halftone | `ai.oude.node.halftone` | Simulate a printed dot screen. Set density, contrast, paper color, and ink color. |
| Woodcut | `ai.oude.node.woodcut` | Use parallel cuts to render tone. Set density, contrast, angle, and paper and ink colors. |
| One Line | `ai.oude.node.one-line` | Trace image structure with a continuous line. Set background and line colors or sample the line color from the image. |

Duotone, Spektranode, Pixelate, Emboss, and CRT are open-source nodes distributed through GUGU Hub. Include them with recipes according to the [dependency rules](recipe-guide.en.md#dependencies-and-upgrades).
