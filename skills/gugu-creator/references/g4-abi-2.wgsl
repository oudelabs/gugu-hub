// SPDX-License-Identifier: MIT
// Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
//
// G4 node runtime interface, G4 Level 2 (35 frame structures).
//
// Canonical binary layouts for node programs and the app, shared by the GPU (WGSL) and CPU (WASM).
// See node-interface.en.md for field semantics and binding rules. Prepend this file to the node source when compiling each GPU program.
// Node source identifiers must not start with G4, g4_, or G4_.
//
// Layout conventions:
// - Little-endian. Scalar types are u32, i32, and f32. Vectors are vec2<f32> and vec4<f32>. Do not use vec3.
// - Fixed-size structs and headers of variable-size structs are multiples of 16 bytes. Include only actual tail-array elements in the logical length. Write reserved fields as zero and ignore them when reading.
// - WASM linear memory uses the same offsets. Align the start of each struct to 16 bytes.
// - Published G4 Levels freeze struct sizes, field offsets, array strides, header sizes, and tail-array offsets.
//   Keep existing layouts fixed. The app provides layouts according to the structures and bindings the node explicitly selects.
// - To add a capability, use a new explicit structure, binding, or semantic and raise g4Level. Keep published layouts and behavior fixed.
//   The exception is a reserved field enabled by a higher G4 Level. For host-written structs, higher levels enable reserved fields
//   only for nodes declaring that level or higher (using a present bitmask when the field may be absent), writing zero for lower levels.
//   Older nodes ignore unknown bits and continue to treat those fields as reserved. Existing fields and bits retain their meaning.
// - G4 Level 2 is the compatibility baseline (35 structures, including subject.bounds). Known platform builds of g4Level 2 nodes must match this file's normalized SHA-256 in toolchain.abi.
// - Field comments give byte offsets. Bits in present mark fields that exist. Absent fields are zero.

// ---------------------------------------------------------------------------
// Enumeration constants.

const G4_EVENT_TOUCH: u32 = 1u;
const G4_EVENT_SHAKE: u32 = 2u;
const G4_EVENT_AUDIO_ONSET: u32 = 3u;
const G4_AUDIO_DISCONTINUITY: u32 = 1u;
const G4_AUDIO_MICROPHONE: u32 = 2u;

const G4_PHASE_BEGAN: u32 = 0u;
const G4_PHASE_MOVED: u32 = 1u;
const G4_PHASE_ENDED: u32 = 2u;
const G4_PHASE_CANCELLED: u32 = 3u;

const G4_SIGNAL_SDR: u32 = 1u;
const G4_SIGNAL_HDR: u32 = 2u;
const G4_SIGNAL_SCENE: u32 = 3u;

const G4_PRIMARIES_UNKNOWN: u32 = 0u;
const G4_PRIMARIES_BT709: u32 = 1u;
const G4_PRIMARIES_DISPLAY_P3: u32 = 2u;
const G4_PRIMARIES_BT2020: u32 = 3u;

const G4_CAMERA_UNKNOWN: u32 = 0u;
const G4_CAMERA_BACK: u32 = 1u;
const G4_CAMERA_FRONT: u32 = 2u;
const G4_CAMERA_EXTERNAL: u32 = 3u;

const G4_FLASH_OFF: u32 = 0u;
const G4_FLASH_ON: u32 = 1u;
const G4_FLASH_AUTO: u32 = 2u;

const G4_DEPTH_METRIC: u32 = 1u;
const G4_DEPTH_RELATIVE: u32 = 2u;

// ---------------------------------------------------------------------------
// Frame information at @group(0) @binding(0), written through frame_ptr in WASM. 64 bytes.

struct G4Frame {
  inputSize: vec2<f32>,          //  0 Full node input dimensions in pixels
  outputSize: vec2<f32>,         //  8 Full dimensions of this step's output resource
  outputOrigin: vec2<f32>,       // 16 Top-left pixel of the write region in the full output, or zero for an untiled write
  maximumOutputSize: vec2<f32>,  // 24 Maximum output dimensions allowed by the app
  time: f32,                     // 32 Logical-frame time in seconds on the current segment clock
  deltaTime: f32,                // 36 Seconds since the last committed advance in this execution context
  takeTime: f32,                 // 40 Always 0 in advance; equals time in conversion plans; seconds since recording or motion clip start, or 0 for viewfinder and ordinary photos
  substep: u32,                  // 44 Zero-based substep index within this frame
  frameIndex: u32,               // 48 Low 32 bits of the logical-frame index on the current segment clock
  seed: u32,                     // 52 Random seed for this node instance and frame
  outputExtent: vec2<f32>,       // 56 Dimensions of the write region, or outputSize for an untiled write
}

// ---------------------------------------------------------------------------
// Image region. @group(1) @binding(0) is array<G4Region>, with one entry per image in step inputs order. 16 bytes.

struct G4Region {
  origin: vec2<f32>,             //  0 Top-left pixel of the bound texture in the full resource, or zero for a full-image binding
  wholeSize: vec2<f32>,          //  8 Full resource dimensions in pixels
}

// Region for a full-image texture binding, such as a material or data texture.
fn g4_whole(t: texture_2d<f32>) -> G4Region {
  return G4Region(vec2<f32>(0.0), vec2<f32>(textureDimensions(t)));
}

// Load using full-image pixel coordinates, clamping first to the full image and then to the bound region.
// Reads outside the step's declared reads range have unspecified results.
fn g4_load(t: texture_2d<f32>, r: G4Region, p: vec2<i32>) -> vec4<f32> {
  let whole = vec2<i32>(r.wholeSize);
  let q = clamp(p, vec2<i32>(0), whole - vec2<i32>(1));
  let dims = vec2<i32>(textureDimensions(t));
  let local = clamp(q - vec2<i32>(r.origin), vec2<i32>(0), dims - vec2<i32>(1));
  return textureLoad(t, local, 0);
}

// Bilinear sampling in full-image normalized coordinates with edge clamping. Pixel (x, y) is centered at ((x + 0.5) / width, (y + 0.5) / height).
fn g4_bilinear(t: texture_2d<f32>, r: G4Region, uv: vec2<f32>) -> vec4<f32> {
  let p = uv * r.wholeSize - vec2<f32>(0.5);
  let base = floor(p);
  let f = p - base;
  let i = vec2<i32>(base);
  let a = g4_load(t, r, i);
  let b = g4_load(t, r, i + vec2<i32>(1, 0));
  let c = g4_load(t, r, i + vec2<i32>(0, 1));
  let d = g4_load(t, r, i + vec2<i32>(1, 1));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

// ---------------------------------------------------------------------------
// Events are written through events_ptr in WASM and delivered only to advance.
// Disabling or re-enabling touch, or losing the touch channel, sets reset = 1 on the next advance in each affected context.
// Hold the pending reset until execution resumes or the context ends. Discard events while disabled. On re-enable wait for a new physical press.
// Honor reset even when count is zero. An audio gap alone leaves active touches in place.

struct G4EventHeader {
  count: u32,                    //  0 Events in this frame, 0…128
  eventSize: u32,                //  4 Bytes per event, 48 in G4 Level 2. Use this value to advance to the next event
  reset: u32,                    //  8 When 1, end prior touches in the execution context before reading this batch
  reserved0: u32,                // 12
}

struct G4Event {                 // Immediately after G4EventHeader, with count entries of eventSize bytes
  kind: u32,                     //  0 G4_EVENT_* identifier. Skip unknown kinds
  phase: u32,                    //  4 G4_PHASE_* for touch, zero for shake or onset
  pointer: u32,                  //  8 Touch ID in 0…4, fixed for a press. Zero for shake or onset
  pressure: f32,                 // 12 0…1. Use 1 while held without pressure support, 0 for end, cancel, shake, or onset
  start: vec2<f32>,              // 16 Start of the touch segment, or low- and mid-band onset strength
  end: vec2<f32>,                // 24 End of the touch segment, or high-band onset strength and zero
  startTime: f32,                // 32 Start time on the G4Frame.time timebase, in seconds. For shake, detection window start. For onset, onset time
  endTime: f32,                  // 36 End time on the G4Frame.time timebase, in seconds. For shake, detection window end. For onset, confirmation time
  magnitude: f32,                // 40 Peak acceleration in g for shake, overall strength (0…1) for onset, or zero for touch
  reserved0: u32,                // 44
}

// ---------------------------------------------------------------------------
// Runtime inputs start with available: 0 for unavailable or disabled, 1 for ready.
// GPU: Index data, advance, and analyze together in @group(3). Bind item k's buffer at @binding(2k).
// Only texture-backed data uses @binding(2k + 1).
// WASM: Write advance.inputs to data_ptr in order, preceded by a 16-byte G4DataItemHeader per item.

struct G4DataItemHeader {
  byteLength: u32,               //  0 Payload length in bytes excluding padding. The next item starts at a 16-byte aligned address
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
}

// Advance and photo analysis buffer. Written by WASM advance or analyze and read by the GPU. 16 bytes followed by byteLength bytes of payload.
struct G4AdvanceBufferHeader {
  @align(16) byteLength: u32,    //  0 Valid data length in bytes, zero or a multiple of 16
  reserved0: u32,                //  4
  reserved1: u32,                //  8
  reserved2: u32,                // 12
}

// capture.datetime, 64 bytes. The app computes the local calendar fields using the Gregorian calendar.
// present: 1 for known absolute time (unixSeconds and nanosecond), 2 for known UTC offset.
// With local time only and no offset, present is 0 and the local calendar fields remain valid.
struct G4CaptureDatetime {
  available: u32,                //  0
  present: u32,                  //  4
  utcOffsetSeconds: i32,         //  8
  reserved0: u32,                // 12
  unixSecondsLow: u32,           // 16 Low 32 bits of signed 64-bit Unix seconds
  unixSecondsHigh: i32,          // 20 High 32 bits
  nanosecond: u32,               // 24 0…999999999
  year: i32,                     // 28
  month: u32,                    // 32 1…12
  day: u32,                      // 36 1…31
  hour: u32,                     // 40 0…23
  minute: u32,                   // 44 0…59
  second: u32,                   // 48 0…59
  weekday: u32,                  // 52 Monday = 1 through Sunday = 7 (ISO 8601)
  reserved1: u32,                // 56
  reserved2: u32,                // 60
}

// capture.random, 32 bytes.
struct G4CaptureRandom {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  values: vec4<f32>,             // 16 Four values in [0, 1), constant within a capture
}

// capture.exif, 48 bytes. present: 1 iso, 2 exposureSeconds, 4 fNumber, 8 focalLengthMM, 16 focalLength35mmMM, 32 flashFired.
struct G4CaptureExif {
  available: u32,
  present: u32,                  //  4
  reserved0: u32,
  reserved1: u32,
  iso: f32,                      // 16
  exposureSeconds: f32,          // 20
  fNumber: f32,                  // 24
  focalLengthMM: f32,            // 28
  focalLength35mmMM: f32,        // 32
  flashFired: u32,               // 36 present mask 32, 0 for no flash and 1 for fired
  reserved2: u32,
  reserved3: u32,
}

// capture.exposure, 32 bytes. present: 1 compensationEV, 2 renderedLuminance. Unavailable if both are absent.
// compensationEV is exposure relative to camera metering in stops. Negative means darker. The offset is already in the pixels.
// renderedLuminance is the median luminance of the camera rendering of the same photo within the recipe input's field of view: linear Display P3 luminance in 0…1, including exposure intent.
struct G4CaptureExposure {
  available: u32,                //  0
  present: u32,                  //  4
  reserved0: u32,
  reserved1: u32,
  compensationEV: f32,           // 16
  renderedLuminance: f32,        // 20
  reserved2: u32,
  reserved3: u32,
}

// capture.source, 32 bytes. Describes the recipe input's origin. signal uses G4_SIGNAL_* for SDR display-referred, HDR display-referred, or scene-referred.
// primaries uses G4_PRIMARIES_* for source primaries. whiteLevel is the linear clipping point in the working space: 1 for SDR, 0 for scene-referred.
struct G4CaptureSource {
  available: u32,
  signal: u32,                   //  4
  primaries: u32,                //  8
  reserved0: u32,
  whiteLevel: f32,               // 16
  reserved1: u32,
  reserved2: u32,
  reserved3: u32,
}

// capture.location, 48 bytes. WGS84 in degrees. The f32 precision is about 1 meter.
struct G4CaptureLocation {
  available: u32,
  present: u32,                  //  4 present masks 1 for altitude and 2 for vertical accuracy
  altitudeMeters: f32,           //  8 Altitude relative to mean sea level, possibly negative
  verticalAccuracyMeters: f32,   // 12
  latitude: f32,                 // 16 −90…90
  longitude: f32,                // 20 −180…180
  accuracyMeters: f32,           // 24 ≥ 0
  ageSeconds: f32,               // 28 Elapsed seconds from the location fix to capture, ≥ 0
  reserved0: u32,                // 32
  reserved1: u32,                // 36
  reserved2: u32,                // 40
  reserved3: u32,                // 44
}

// camera.state, 96 bytes. present: 1 cameraToImage, 2 focusPoint, 4 zoomFactor, 8 iso, 16 exposureSeconds,
// 32 fNumber, 64 whiteBalanceKelvin and whiteBalanceTint, 128 flashMode, 256 torchActive.
struct G4CameraState {
  available: u32,                //  0
  present: u32,                  //  4
  position: u32,                 //  8 G4_CAMERA_*
  reserved0: u32,                // 12
  cameraToImage: array<vec4<f32>, 2>, // 16 Affine transform from pinhole (x/−z, y/−z) to normalized node-input coordinates, laid out as in G4MaskData
  focusPoint: vec2<f32>,         // 48 Focus point in normalized node-input coordinates, possibly outside 0…1
  zoomFactor: f32,               // 56 Equivalent zoom: full field of view of the main wide lens at the same camera position divided by node-input field of view, including capture crop and software zoom
  iso: f32,                      // 60
  exposureSeconds: f32,          // 64
  fNumber: f32,                  // 68
  whiteBalanceKelvin: f32,       // 72 Correlated color temperature (K) of the illuminant corrected by white balance
  whiteBalanceTint: f32,         // 76 Illuminant Duv (signed distance from the Planckian locus in CIE 1960 UCS), positive toward green
  flashMode: u32,                // 80 present mask 128, G4_FLASH_* (0 off, 1 on, 2 auto)
  torchActive: u32,              // 84 present mask 256, actual continuous lamp state, 0 or 1
  reserved1: u32,                // 88
  reserved2: u32,                // 92
}

// image.presentation, 16 bytes.
struct G4ImagePresentation {
  available: u32,                //  0
  reserved0: u32,                //  4
  down: vec2<f32>,               //  8 Viewing down direction as a unit vector in the node input plane, x right, y down
}

// image.inputDomain, 16 bytes.
struct G4ImageInputDomain {
  available: u32,                //  0
  sceneReferred: u32,            //  4 0 display-referred, 1 scene-referred
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}

// image.headroom, 16 bytes. Target linear peak relative to SDR reference white (1.0 for SDR, > 1.0 for HDR headroom).
struct G4ImageHeadroom {
  available: u32,                //  0
  headroom: f32,                 //  4 Target linear peak, >= 1.0. SDR rendering uses 1.0
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}

// device.heading, 32 bytes. Clockwise azimuth in degrees for the device's natural portrait reference direction. Project the top edge direction when flat, transitioning smoothly to the back-facing normal when upright.
struct G4DeviceHeading {
  available: u32,
  present: u32,                  // present masks 1 for true north, 2 for magnetic north, 4 for accuracy
  reserved0: u32,
  reserved1: u32,
  trueDegrees: f32,
  magneticDegrees: f32,
  accuracyDegrees: f32,
  reserved2: u32,
}

// audio.samples, 64-byte header followed by channelCount speaker tags and then interleaved f32 bit patterns.
// Use channelCount and frameCount to read words. A GPU binding can contain a tail placeholder or alignment padding.
struct G4AudioSamples {
  available: u32,                //  0
  flags: u32,                    //  4 G4_AUDIO_*
  sampleRateLow: u32,            //  8 Actual sample rate in Hz, IEEE 754 binary64 as low and high 32-bit words
  sampleRateHigh: u32,           // 12
  channelCount: u32,             // 16
  frameCount: u32,               // 20
  firstSampleLow: u32,           // 24
  firstSampleHigh: u32,          // 28
  sourceTimeNanosLow: u32,       // 32
  sourceTimeNanosHigh: i32,      // 36
  frameZeroSourceNanosLow: u32,  // 40 Source media time in nanoseconds at G4Frame.time = 0
  frameZeroSourceNanosHigh: i32, // 44
  sampleRate: f32,               // 48 f32 approximation of actual sample rate, for direct GPU use
  reserved0: u32,                // 52
  reserved1: u32,                // 56
  reserved2: u32,                // 60
  words: array<u32>,             // 64
}

struct G4AudioLevel {
  time: f32,                     // End time in seconds of the short window on the G4Frame.time timebase
  rms: f32,
  peak: f32,
  reserved0: u32,
  bandPower: array<f32, 64>,
}

// audio.levels, 16-byte header and 272 bytes per observation. Use count, since arrayLength(&entries) may include padding.
struct G4AudioLevels {
  available: u32,
  flags: u32,
  count: u32,
  stride: u32,
  entries: array<G4AudioLevel>,
}

// device.gravity, 32 bytes.
struct G4DeviceGravity {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  down: vec2<f32>,               // 16 Unit direction in the node input plane, x right and y down. Horizontal mirroring negates x
  reserved3: vec2<f32>,
}

// device.acceleration, 32 bytes. Gravity-compensated, in g. x right and y down in the image plane. Horizontal mirroring negates x. z points out of the screen.
struct G4DeviceAcceleration {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  value: vec4<f32>,              // 16 x, y, z, with w set to 0
}

// device.rotationRate, 32 bytes.
struct G4DeviceRotationRate {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  value: vec4<f32>,              // 16 Angular velocity in radians per second about the camera-space x, y, and z axes, positive by the right-hand rule. w is 0
}

// device.attitude, 32 bytes.
struct G4DeviceAttitude {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  rotation: vec4<f32>,           // 16 Unit quaternion (x, y, z, w) rotating reference-frame vectors (z vertical up) into camera space
}

// One face, 96 bytes. See Faces in node-interface.en.md.
// transform stores rows and acts on column vectors: p_camera = M * vec4(p_canonical, 1).
// M maps the canonical MediaPipe face model in centimeters to camera space: x right in the image, y up, z toward the lens. The camera looks along -z.
// M = [sR t; 0 0 0 1]. s > 0 is uniform scale. R is orthogonal with determinant +1, a pure rotation without shear or reflection.
// For pose, remove s and factor R into active right-handed rotations as R = Rz(-roll) * Rx(-pitch) * Ry(yaw).
// Positive roll is clockwise in the unmirrored image, positive yaw turns toward image right, positive pitch tilts up.
// roll and yaw are in [-pi, pi), and pitch is in [-pi/2, pi/2]. Set yaw = 0 near a singularity and extract the remaining angle as specified in the runtime interface.
// Mirror 2D bounds and mesh coordinates with the node input. transform and pose remain unmirrored.
struct G4Face {
  bounds: vec4<f32>,             //  0 x, y, width, height in normalized node-input coordinates
  pose: vec4<f32>,               // 16 roll, yaw, pitch (radians), and confidence (0…1)
  transform: array<vec4<f32>, 4>,// 32 Row-major 4×4 face transform
}

// face.landmarks, 3088 bytes.
struct G4FaceLandmarks {
  available: u32,
  faceCount: u32,                //  4 0…32, up to maximumResults
  reserved0: u32,                //  8
  reserved1: u32,                // 12
  faces: array<G4Face, 32>,      // 16 First faceCount entries are valid, by descending box area
}

// face.mesh.
struct G4FaceMesh {
  available: u32,
  faceCount: u32,
  reserved0: u32,                //  8
  pointCount: u32,               // 12 Points per face, specified by the capability's topology
  faces: array<G4Face, 32>,      // 16
  points: array<vec4<f32>>,      // 3088 faceCount × pointCount entries. x and y normalized. z is 0 at the head center, scaled like x and smaller closer to the lens. w is 0
}

// person.mask, foreground.mask, skin.mask, and sky.mask: 64 bytes plus a texture. Use textureDimensions for its size.
struct G4MaskData {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  reserved3: vec4<f32>,          // 16
  imageToMask: array<vec4<f32>, 2>, // 32 Affine transform from normalized node-input coordinates (u, v) to normalized texture coordinates:
                                    //    mu = r0.x·u + r0.y·v + r0.z, mv = r1.x·u + r1.y·v + r1.z, with w set to 0
}

// depth.map, 64 bytes plus a texture (rg16float: r depth, g confidence). Same layout as G4MaskData.
struct G4DepthData {
  available: u32,
  kind: u32,                     //  4 G4_DEPTH_*
  reserved0: u32,
  reserved1: u32,
  reserved2: vec4<f32>,          // 16
  imageToDepth: array<vec4<f32>, 2>, // 32 Affine transform from normalized node-input coordinates to normalized texture coordinates, as in G4MaskData
}

// motion.vectors, 64 bytes plus a texture (rgba16float: r and g displacement, b confidence). Same layout as G4MaskData.
struct G4MotionData {
  available: u32,
  reserved0: u32,
  deltaSeconds: f32,             //  8 Source-stream time between the current and reference frames in seconds, > 0
  reserved1: u32,
  reserved2: vec4<f32>,          // 16
  imageToMotion: array<vec4<f32>, 2>, // 32 Affine transform from normalized node-input coordinates to normalized texture coordinates, as in G4MaskData
}

// text.raster, 32 bytes plus a texture. Zero size indicates an empty string, with a 1×1 zero texture.
struct G4TextRaster {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  size: vec2<f32>,               // 16 Layout dimensions in pixels
  baseline: f32,                 // 24 Baseline in pixels from the top of the texture
  reserved3: f32,
}

// recipe.input, 64 bytes plus a texture. Use textureDimensions for its size.
struct G4RecipeInput {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  reserved3: vec4<f32>,          // 16
  imageToInput: array<vec4<f32>, 2>, // 32 Affine transform from normalized node-input coordinates to normalized recipe-input coordinates, as in G4MaskData
}

// recipe.rawExposure, 16 bytes.
struct G4RecipeRawExposure {
  available: u32,                //  0
  developmentEV: f32,            //  4 Actual RAW photo development exposure offset in EV relative to the decoder's original value
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}

// ---------------------------------------------------------------------------
// G4 Level 2: subject bounds. See node-interface.en.md#subjects.

// One foreground instance in subject.bounds, 32 bytes.
struct G4SubjectBound {
  box: vec4<f32>,                //  0 x, y, width, height of the visible coverage, normalized to the node input, origin at the top left
  track: u32,                    // 16 Tracking ID, stable within a source stream. 1 or greater
  coverage: f32,                 // 20 Visible coverage area as a fraction of the node input area, 0…1
  reserved0: u32,                // 24
  reserved1: u32,                // 28
}

// subject.bounds, 1040 bytes. Entries are ordered by descending coverage. Unused entries are zero.
struct G4SubjectBounds {
  available: u32,                //  0
  count: u32,                    //  4 0…32
  reserved0: u32,                //  8
  reserved1: u32,                // 12
  subjects: array<G4SubjectBound, 32>, // 16
}
