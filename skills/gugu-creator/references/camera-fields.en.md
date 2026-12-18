# G4C camera level 1 field reference

See the [guide](camera-guide.en.md) and [full schema](camera.schema.json). An asterisk marks a required field in that object. Alternatives follow schema order. Use the schema and checker for exclusions, conditional requirements and references. Lengths use design points, angles use degrees, times use milliseconds and opacity uses 0…1.

## manifest.json

| Field | Type and values |
| --- | --- |
| `type*` | `ai.oude.camera` |
| `cameraLevel*` | `integer minimum=1 maximum=1` |
| `id*` | `uuid` |
| `version*` | `version` |
| `defaultLanguage*` | `name` |
| `title*` | `name` |
| `description*` | `name` |
| `localizations*` | `{ key → string pattern=^localizations/.+\.json$ } minProperties=1` |
| `cover*` | `media/cover.jpg` |
| `license*` | `string pattern=^licenses/.+$` |
| `captureModes*` | `[photo / motionPhoto / video] minItems=1 maxItems=3 uniqueItems=True` |
| `recipes*` | `[reference] maxItems=16` |
| `body*` | `body` |
| `files*` | `{ key → file } minProperties=1 maxProperties=9999` |
| `allowsTimer` | `boolean` |
| `allowsLight` | `boolean` |
| `fixedFraming` | `4:3 / 16:9 / 1:1` |
| `lensPolicy` | `automatic / physical` |
| `photoCycleMs` | `integer minimum=1 maximum=2500` |
| `author` | `{ name* = string pattern=\S, url = string pattern=^https?://.+ }` |
| `derivedFrom` | `[reference] minItems=1 maxItems=32` |
| `tags` | `[name] minItems=1 maxItems=16` |

## name

- `string minLength=1`

## positive

- `number exclusiveMinimum=0 maximum=65536`

## count

- `integer minimum=1 maximum=65536`

## distance

- `number minimum=0 maximum=65536`

## fraction

- `number minimum=0 maximum=1`

## hex

- `string pattern=^[0-9A-Fa-f]{6}$`

## color

- `string pattern=^(background|surface|primary|secondary|accent|divider|[0-9A-Fa-f]{6})$`

## theme

| Field | Type and values |
| --- | --- |
| `background*` | `hex` |
| `surface*` | `hex` |
| `primary*` | `hex` |
| `secondary*` | `hex` |
| `accent*` | `hex` |
| `divider*` | `hex` |

## frame

- `[number minimum=-65536 maximum=65536, number minimum=-65536 maximum=65536, positive, positive] minItems=4 maxItems=4`

## plan

| Field | Type and values |
| --- | --- |
| `rows*` | `[band] minItems=1` |
| `rail` | `band` |
| `pane` | `band` |
| `fullBleed` | `boolean` |
| `align` | `top / center / bottom` |
| `minWidth` | `positive` |
| `maxWidth` | `positive` |
| `top` | `distance` |
| `bottom` | `distance` |
| `extraGap` | `distance` |

## layout

| Field | Type and values |
| --- | --- |
| `standard*` | `plan` |
| `side` | `plan` |
| `split` | `plan` |

## band

| Field | Type and values |
| --- | --- |
| `id*` | `name` |
| `includes` | `[name]` |
| `frame*` | `frame` |
| `gap` | `distance` |
| `inset` | `distance` |
| `maxWidth` | `positive` |
| `flexible` | `boolean` |
| `safeTop` | `boolean` |

## component

| Field | Type and values |
| --- | --- |
| `width*` | `positive` |
| `height*` | `positive` |
| `layers*` | `[layer] maxItems=512` |

## page

- `object`

## id

- `string pattern=^[a-z][a-zA-Z0-9_-]{0,63}$`

## uuid

- `string pattern=^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`

## digest

- `string pattern=^[0-9a-f]{64}$`

## version

- `integer minimum=1 maximum=9007199254740991`

## reference

| Field | Type and values |
| --- | --- |
| `id*` | `uuid` |
| `version*` | `version` |
| `digest*` | `digest` |

## file

| Field | Type and values |
| --- | --- |
| `bytes*` | `integer minimum=1 maximum=536870912` |
| `sha256*` | `digest` |

## componentPath

- `string pattern=^body/.+\.json$`

## componentSource

- `component`
- `componentPath`

## image

- `string pattern=^body/.+\.(png|jpeg|jpg)$`

## mask

- `string pattern=^body/.+\.png$`

## audio

- `string pattern=^body/.+\.wav$`

## param

- `ev / temperature / iso / shutterSpeed / zoom`

## stages

| Field | Type and values |
| --- | --- |
| `preparing*` | `{ soundDelayMs = integer minimum=0 maximum=2500, minimumMs* = integer minimum=0 maximum=2500 }` |
| `presenting*` | `{ durationMs* = integer minimum=1 maximum=2500 }` |
| `holding*` | `{ until* = dragRelease, threshold = integer minimum=1 maximum=120, returnMs = integer minimum=1 maximum=1000, autoDismissMs = integer minimum=250 maximum=30000, playback = mutedOnce / still, thumbnail = onDismissal / latest }` |
| `dismissing*` | `{ durationMs* = integer minimum=1 maximum=1000 }` |

## indicators

| Field | Type and values |
| --- | --- |
| `videoTransition*` | `standard / body` |
| `motionPhotoWaiting*` | `standard / body` |

## haptics

| Field | Type and values |
| --- | --- |
| `selectionChanged*` | `selection / light` |

## body

| Field | Type and values |
| --- | --- |
| `fonts` | `{ key → string pattern=^body/.+\.(ttf\|otf)$ } minProperties=1 maxProperties=4` |
| `states` | `{ key → { values* = [string pattern=^[a-z][a-z0-9_-]{0,31}$] minItems=2 maxItems=16 uniqueItems=True, collapseOnCapture = boolean } } minProperties=1 maxProperties=16` |
| `page*` | `componentPath` |
| `theme*` | `theme` |
| `layout` | `componentPath` |
| `gestureGuide` | `name` |
| `indicators` | `indicators` |
| `stages` | `stages` |
| `haptics` | `haptics` |
| `feedback` | `standard / symbols` |
| `shutterFlash` | `boolean` |
| `sounds` | `{ focusConfirmed = audio, shutterConfirmed = audio, arcDetent = audio, selectionChanged = audio, preparing = audio, presenting = audio, dismissing = audio }` |

## drag

| Field | Type and values |
| --- | --- |
| `axis*` | `horizontal / vertical / angular` |
| `param*` | `param` |
| `step*` | `number minimum=0.001 maximum=65536` |
| `threshold` | `integer minimum=2 maximum=48` |
| `tickLimit` | `count` |
| `dragTravel` | `number exclusiveMinimum=0 maximum=1` |
| `reversed` | `boolean` |

## action

- `{ kind* = state, state* = string pattern=^[a-z][a-z0-9_-]{0,31}$, op* = set / toggle, value* = string pattern=^[a-z][a-z0-9_-]{0,31}$ }`
- `{ kind* = state, state* = string pattern=^[a-z][a-z0-9_-]{0,31}$, op* = cycle / toggle }`
- `{ kind* = shutter / photo / cancelCapture / finishSegments }`
- `{ kind* = open, target* = settings / album / lenses }`
- `{ kind* = menu, target* = timer / aspect }`
- `{ kind* = camera, op* = flash / torch / flip / toggleManual }`
- `{ kind* = param, op* = reset / increment / decrement, param* = param }`

## interaction

| Field | Type and values |
| --- | --- |
| `tap` | `action` |
| `longPress` | `action` |
| `doubleTap` | `action` |
| `hold` | `record` |
| `holdMs` | `integer minimum=200 maximum=2000` |
| `drag` | `drag` |

## motion

- `{ kind* = rotate / slide, durationMs* = integer minimum=1 maximum=1000 }`
- `{ kind* = pulse, durationMs* = integer minimum=500 maximum=4000, minOpacity* = fraction, reducedOpacity* = fraction }`
- `{ kind* = curl }`
- `{ kind* = moveTo, target* = id }`

## atom

- `{ phase* = [idle / waiting / countdown / capturing / recording / betweenSegments / finishing / failed] minItems=1 uniqueItems=True }`
- `{ stage* = [preparing / presenting / holding / dismissing] minItems=1 uniqueItems=True }`
- `{ configuration* = [ready / configuring / restoring / failed] minItems=1 uniqueItems=True }`
- `{ configurationTarget* = [lens / mode / recipe] minItems=1 uniqueItems=True }`
- `{ itemKey* = live / photo / video / negative / zero / positive / lower / higher }`
- `{ tickEvery* = count }`
- `{ host* = configuring / motionPhoto / recording / preparingRecording / focusLocked / canFlip / frontFacing / timerSet / manualPanelExpanded / shutterPulse / stoppable / canCancel / canFinish / hasProgress / horizonAvailable / manualExposure }`
- `{ item* = selected / pending / highlighted / hasSymbol / optical }`
- `{ control* = pressed / enabled }`
- `{ param* = param, is* = supported / adjustable / unavailable / adjusting }`
- `{ state* = string pattern=^[a-z][a-z0-9_-]{0,31}$, is* = string pattern=^[a-z][a-z0-9_-]{0,31}$ }`
- `{ state* = string pattern=^[a-z][a-z0-9_-]{0,31}$, in* = [string pattern=^[a-z][a-z0-9_-]{0,31}$] minItems=1 maxItems=16 uniqueItems=True }`

## predicate

- `atom`
- `{ not* = atom }`
- `{ all* = [atom] minItems=2 maxItems=8 }`
- `{ any* = [atom] minItems=2 maxItems=8 }`

## when

- `atom`
- `{ not* = predicate }`
- `{ all* = [predicate] minItems=2 maxItems=8 }`
- `{ any* = [predicate] minItems=2 maxItems=8 }`

## bindingSource

- `{ capture* = progress }`
- `{ stage* = progress }`
- `{ param* = param, unit* = normalized / tick }`
- `{ sensor* = horizonTilt }`
- `{ meter* = exposureOffset }`
- `{ option* = lenses / rearLenses / modes }`
- `{ control* = pressed }`

## binding

| Field | Type and values |
| --- | --- |
| `source*` | `bindingSource` |
| `property*` | `trim / offsetX / offsetY / rotation / scale / scaleX / scaleY / opacity` |
| `from*` | `[number] minItems=2 maxItems=2` |
| `to*` | `[number] minItems=2 maxItems=2` |
| `clamp` | `boolean` |

## albumFrame

| Field | Type and values |
| --- | --- |
| `side*` | `positive` |
| `imageSide*` | `positive` |
| `strokeWidth*` | `positive` |
| `strokeOpacity*` | `fraction` |
| `imageOpacity*` | `fraction` |
| `pulseSeconds*` | `number minimum=1 maximum=10` |
| `monochrome*` | `boolean` |
| `mask` | `mask` |

## arc

| Field | Type and values |
| --- | --- |
| `start*` | `number minimum=-360 maximum=360` |
| `end*` | `number minimum=-360 maximum=360` |
| `radius*` | `positive` |
| `innerRadius*` | `positive` |
| `rotor` | `image` |
| `fullRing` | `boolean` |

## slide

| Field | Type and values |
| --- | --- |
| `state` | `string pattern=^[a-z][a-z0-9_-]{0,31}$` |
| `axis*` | `horizontal / vertical` |
| `from*` | `number minimum=-65536 maximum=65536` |
| `to*` | `number minimum=-65536 maximum=65536` |
| `threshold` | `number exclusiveMinimum=0 exclusiveMaximum=1` |

## tap

| Field | Type and values |
| --- | --- |
| `spacing` | `distance` |
| `columns` | `count` |
| `limit` | `count` |
| `footer` | `componentSource` |

## cycle

| Field | Type and values |
| --- | --- |
| `limit` | `count` |

## release

| Field | Type and values |
| --- | --- |
| `limit` | `count` |
| `arc` | `arc` |

## snap

| Field | Type and values |
| --- | --- |
| `spacing` | `distance` |
| `threshold` | `number exclusiveMinimum=0 maximum=1` |
| `sideScale` | `fraction` |
| `sideOpacity` | `fraction` |
| `edgeFade` | `distance` |
| `centerAction` | `{ kind* = photo / shutter }` |

## linear

| Field | Type and values |
| --- | --- |
| `step*` | `number minimum=0.001 maximum=65536` |
| `sideOpacity` | `fraction` |

## radial

| Field | Type and values |
| --- | --- |
| `degreesPerStep*` | `number minimum=-65536 exclusiveMaximum=0 ∨ number exclusiveMinimum=0 maximum=65536` |

## layer

- `groupLayer`
- `shapeLayer`
- `imageLayer`
- `textLayer`
- `finderLayer`
- `quickLayer`
- `repeatLayer`
- `scaleLayer`

## groupLayer

| Field | Type and values |
| --- | --- |
| `type*` | `group` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `radius` | `distance` |
| `stroke` | `color` |
| `strokeWidth` | `positive` |
| `shadow` | `distance` |
| `mirrorX` | `boolean` |
| `disabledOpacity` | `fraction` |
| `rotation` | `number minimum=-65536 maximum=65536` |
| `mask` | `mask` |
| `bindings` | `[binding] minItems=1 maxItems=8` |
| `interaction` | `interaction` |
| `motion` | `motion` |
| `children` | `component` |
| `component` | `componentPath` |
| `slide` | `slide` |

## shapeLayer

| Field | Type and values |
| --- | --- |
| `type*` | `shape` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `radius` | `distance` |
| `stroke` | `color` |
| `strokeWidth` | `positive` |
| `shadow` | `distance` |
| `mirrorX` | `boolean` |
| `disabledOpacity` | `fraction` |
| `rotation` | `number minimum=-65536 maximum=65536` |
| `mask` | `mask` |
| `bindings` | `[binding] minItems=1 maxItems=8` |
| `interaction` | `interaction` |
| `motion` | `motion` |
| `shape` | `rect / circle` |
| `dash` | `positive` |
| `fill` | `color` |

## imageLayer

| Field | Type and values |
| --- | --- |
| `tint` | `color` |
| `type*` | `image` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `radius` | `distance` |
| `stroke` | `color` |
| `strokeWidth` | `positive` |
| `shadow` | `distance` |
| `mirrorX` | `boolean` |
| `disabledOpacity` | `fraction` |
| `rotation` | `number minimum=-65536 maximum=65536` |
| `mask` | `mask` |
| `bindings` | `[binding] minItems=1 maxItems=8` |
| `interaction` | `interaction` |
| `motion` | `motion` |
| `source` | `image` |
| `preview` | `album / recipe / capture` |
| `contentMode` | `fill / tile` |
| `tileWidth` | `number minimum=0.001 maximum=65536` |
| `albumFrame` | `albumFrame` |
| `color` | `color` |

## textLayer

| Field | Type and values |
| --- | --- |
| `bindings` | `[binding] minItems=1 maxItems=8` |
| `type*` | `text` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `shadow` | `distance` |
| `mirrorX` | `boolean` |
| `disabledOpacity` | `fraction` |
| `rotation` | `number minimum=-65536 maximum=65536` |
| `mask` | `mask` |
| `interaction` | `interaction` |
| `motion` | `motion` |
| `text` | `string` |
| `localizedText` | `name` |
| `readIcon` | `flash / itemSymbol` |
| `read` | `ev / temperature / iso / shutterSpeed / zoom / lens / film / counter / mode / itemTitle / itemNumber / timer / aspect / countdown / elapsed / segments / date / time / focalLength / exposureOffset / progress` |
| `align` | `leading / center / trailing` |
| `dateFormat` | `ymd / mdy / dmy / ymd2` |
| `timeFormat` | `hms24 / hm24 / hms12` |
| `font` | `string pattern=^[a-z][a-z0-9-]{0,31}$` |
| `tracking` | `number minimum=-65536 maximum=65536` |
| `icon` | `settings / album / filters / grid / swapCamera / cameraRotate / cycle / frontCamera / original / flashOff / flashAuto / flashOn / torch / timer / locked / motionOn / motionOff / up / down / expand / pointerDown / more / waiting / confirm / cancel / failed` |
| `color` | `color` |
| `suffix` | `string` |
| `size` | `number minimum=0.001 maximum=65536` |

## finderLayer

| Field | Type and values |
| --- | --- |
| `type*` | `finder` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `when` | `when` |
| `opacity` | `fraction` |
| `radius` | `distance` |
| `stroke` | `color` |
| `strokeWidth` | `positive` |
| `allowLock` | `boolean` |
| `focusMarker` | `componentSource` |

## quickLayer

| Field | Type and values |
| --- | --- |
| `type*` | `quick` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |

## repeatLayer

| Field | Type and values |
| --- | --- |
| `type*` | `repeat` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `motion` | `motion` |
| `source*` | `lenses / rearLenses / physicalLenses / modes / timers / aspects` |
| `select*` | `tap / release / cycle / snap` |
| `item*` | `componentSource` |
| `disabledOpacity` | `fraction` |
| `tap` | `tap` |
| `release` | `release` |
| `cycle` | `cycle` |
| `snap` | `snap` |

## scaleLayer

| Field | Type and values |
| --- | --- |
| `type*` | `scale` |
| `id*` | `id` |
| `frame*` | `frame` |
| `region` | `name` |
| `pin` | `center / leading / trailing / top / bottom / bottomTrailing / fit / fill / proportional` |
| `upright` | `boolean` |
| `onFinder` | `name` |
| `inset` | `distance` |
| `when` | `when` |
| `opacity` | `fraction` |
| `param*` | `param` |
| `linear` | `linear` |
| `radial` | `radial` |
| `item*` | `componentSource` |
| `rotation` | `number minimum=-65536 maximum=65536` |

## strings

- `{ key → string }`

