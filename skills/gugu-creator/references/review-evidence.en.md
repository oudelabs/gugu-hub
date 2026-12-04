# Review evidence

English · [简体中文](review-evidence.md)

Bind every conclusion to the exact package, settings, device, source, and uses examined. The [review checklist](../workflows/review.en.md) defines what to record for a node or recipe.

## Freeze the candidate and evidence

- Use a frozen copy and record exact package SHA-256 and manifest digest, resource ID and version, source, dependency identities, parameters, input file hashes, and camera and delivery settings.
- Record the app, device, dimensions, orientation, color interpretation, timeline and seed, commands, unedited output, and timing boundaries. Keep input media you can lawfully use. Remove identifying paths, device identifiers, and location from any public report.
- For an independent final review, use a reader that did not implement or tune the candidate. Re-evaluate after changing the candidate. Label a creator's own review accordingly.
- Judge whole final images and representative 100% crops. Inspect output with a person for final visual approval. Keep visual checks pending human approval as `not_run`, and mark observed violations of required visual criteria as `failed`. Composites are an index to captures. Use real outputs as evidence.

## Pick representative comparisons

| Change | Compare |
| --- | --- |
| Drag, water, or particles | Similar gesture and cadence on a phone. Check placement, distance, density, fade, and behavior when the active-object limit is exceeded. |
| Audio-driven effect | Live and imported audio, soft and strong beats, continuous sound, pauses, silence, and absent audio. Check timing against a saved still, Live Photo, and video. |
| Grain or texture | Shadows, midtones, and highlights. Inspect clumping, boundaries, repeated patterns, and tone with grain off. Match frame and seed. |
| Tone or mask | Sweep the main control over a face with light and shadow. Check clipping, reversals, color jumps, and what happens when a subject exits and returns. |
| Lower-resolution or precision work | Keep settings and framing stable. Compare the viewfinder and delivered image at the same displayed size, then inspect fine structure, edges, and seams at native pixels. Record resource and timing differences. |

For a recipe, use the same final parameters and materials across relevant light, subjects, skin, highlights, shadows, saturated colors, textures, and straight edges. Keep difficult cases and some inputs that were not used for tuning. Record what you saw in each file and tie it to the intended look.

## Color and precision evidence

Trace decode, arithmetic and accumulation, intermediate storage, sampling, and final encoding. Record color primaries, white point, transfer, range, alpha, and conversions. Keep unobservable internal details marked unknown. For a LUT, follow its documented input and monitor conditions, compute a separate reference from the original table, and compare on both real images and ramps.

Compare precision changes to f32 with matched size, settings, and seed. Report the single-node and chained error as well as measured resource savings. Test shadows, values outside SDR, gradients, alpha boundaries, accumulation, and quantization. Make the final file and native-pixel differences available to the reviewer.

## On-device and performance evidence

Set targets before testing. Record device, app version, source frame rate, viewfinder and delivered sizes, duration, latency, and budget. About 30 fps (everyday), 24 fps (complex), or 20 fps (heavier effects still usable to compose) can serve as design goals. Choose actual thresholds for the device, capture settings, and work.

Match device, lens, source, development, composition, capture, and delivery when disabling the effect for a control comparison. Measure startup and steady state separately and repeat to capture variability. If a baseline uses different capture or delivery settings, report the total difference at the route level.

| Use | Measure |
| --- | --- |
| Viewfinder | Time to the first new source frame after selection. In steady state, report the slowest 10-second new-frame window and longest gap between new frames. Record stalls during changes or capture separately. |
| Photo | Accepted shutter to saved photo ready to open. Record when the viewfinder resumes and the next capture is available. |
| Live Photo | Accepted shutter to a saved, playable pair. Record capture and render time, key moment, frames, and audio as applicable. |
| Video | Stop to final saved, playable file. Record source timing and dimensions and check output frame count and sync. |
| Sustained use | Match initial thermal state and test duration. Record changes in smoothness and thermal behavior. If memory data is available, report peak, trend, and remaining use after the observation window. |

For a quick trial, run at least a 60-second continuous viewfinder session and complete one delivery of each required output. For approval, predefine duration, repetitions, and difficult cases, then keep failed and interrupted runs. Report sample count, median and slowest delay, and P95 when sample size supports it. A screen recording can show visible stalls. Mark source frame timing or memory metrics that it cannot establish as `not_run`.

## Result rules

| Status | Meaning |
| --- | --- |
| `passed` | The exact candidate was checked and met the stated criterion. An intentional rejection can pass a negative test. |
| `failed` | A requirement failed, required dependencies were invalid, or an observed required visual criterion was not met. |
| `not_run` | Evidence could not be collected because inputs, permissions, device, runtime, or a criterion were unavailable. State what is needed. |
| `not_applicable` | Outside the declared scope and all required checks. Finished nodes and recipes require viewfinder, photo, Live Photo, and video checks. |

Aggregate a required failure as `failed`, missing mandatory evidence as `incomplete`, and a full set of required passes as `passed`. Include the review mode, scope, evidence location, thresholds, observations, pending work, and reproduction steps. Only reuse existing evidence for the same applicable candidate, inputs, and scope.
