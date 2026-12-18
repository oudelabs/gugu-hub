/* SPDX-License-Identifier: MIT
 * Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
 */
/*
 * Shared header for CPU node programs (WASM): G4 Level 2 structs, per-phase linear allocation, and standard pointer exports.
 * See g4-abi-2.wgsl for the layouts and the WASM Programs section of node-interface.en.md for call order.
 *
 * Optionally define NL_HEAP_BYTES (default 1 MiB) before including this header. Use one macro for each required export, for example:
 *     #include "g4_node.h"
 *     NL_EXPORT_FRAME
 *     NL_EXPORT_PARAMS
 *     NL_EXPORT_OUTPUT
 *     NL_STAGE(prepare) { nl_output[0] = nl_frame->inputSize[0]; return 0; }
 * Compile with clang --target=wasm32 -nostdlib -Wl,--no-entry -Wl,--export-memory and set initial and maximum memory.
 * See the node workflow in the Skill (workflows/node.en.md) for complete commands and memory budgets.
 * For a 64 KiB linear-memory example, reduce NL_HEAP_BYTES to leave room for the stack and other static data.
 * Export only declared pointers. See Unused content in nodes.en.md (node-guide.en.md in the creator skill).
 * For timeline programs, define NL_HEAP_BYTES to at least (10 << 20) and use NL_EXPORT_TIMELINE_PARAMS, NL_EXPORT_TIMELINE, and NL_STAGE(map_timeline).
 */
#ifndef G4_NODE_H
#define G4_NODE_H

typedef unsigned int nl_u32;
typedef int nl_i32;
typedef unsigned long long nl_u64;
typedef long long nl_i64;

/* Enumeration constants shared with the WGSL layout. */
#define G4_EVENT_TOUCH 1u
#define G4_EVENT_SHAKE 2u
#define G4_EVENT_AUDIO_ONSET 3u
#define G4_AUDIO_DISCONTINUITY 1u
#define G4_AUDIO_MICROPHONE 2u
#define G4_PHASE_BEGAN 0u
#define G4_PHASE_MOVED 1u
#define G4_PHASE_ENDED 2u
#define G4_PHASE_CANCELLED 3u
#define G4_SIGNAL_SDR 1u
#define G4_SIGNAL_HDR 2u
#define G4_SIGNAL_SCENE 3u
#define G4_PRIMARIES_UNKNOWN 0u
#define G4_PRIMARIES_BT709 1u
#define G4_PRIMARIES_DISPLAY_P3 2u
#define G4_PRIMARIES_BT2020 3u
#define G4_CAMERA_UNKNOWN 0u
#define G4_CAMERA_BACK 1u
#define G4_CAMERA_FRONT 2u
#define G4_CAMERA_EXTERNAL 3u
#define G4_FLASH_OFF 0u
#define G4_FLASH_ON 1u
#define G4_FLASH_AUTO 2u
#define G4_DEPTH_METRIC 1u
#define G4_DEPTH_RELATIVE 2u

/* Timeline program limits and timescale (separate from per-frame ABI). */
#define G4_TIMELINE_MAX_INPUTS 200000u
#define G4_TIMELINE_CAPACITY 400000u
#define G4_TIMELINE_TIMESCALE 600000u
#define G4_TIMELINE_MAX_END_TICK 51840000000ULL

/* G4Frame, 64 bytes. */
typedef struct {
    float inputSize[2];
    float outputSize[2];
    float outputOrigin[2];
    float maximumOutputSize[2];
    float time;
    float deltaTime;
    float takeTime;
    nl_u32 substep;
    nl_u32 frameIndex;
    nl_u32 seed;
    float outputExtent[2];
} G4Frame;

/* G4EventHeader and G4Event. Advance by eventSize and skip unknown kinds. */
typedef struct { nl_u32 count, eventSize, reset, reserved0; } G4EventHeader;
typedef struct {
    nl_u32 kind, phase, pointer;
    float pressure;
    union {
        struct { float start[2]; float end[2]; };
        struct { float onsetLow, onsetMid, onsetHigh, onsetReserved; };
    };
    float startTime, endTime, magnitude;
    nl_u32 reserved0;
} G4Event;

/* Headers for data_ptr entries and advance buffers. */
typedef struct { nl_u32 byteLength, reserved0, reserved1, reserved2; } G4DataItemHeader;
typedef struct { nl_u32 byteLength, reserved0, reserved1, reserved2; } G4AdvanceBufferHeader;

/* Texture-free data entries that advance can read. See field definitions in the WGSL layout. */
typedef struct {
    nl_u32 available, present;
    nl_i32 utcOffsetSeconds;
    nl_u32 reserved0;
    nl_u32 unixSecondsLow;
    nl_i32 unixSecondsHigh;
    nl_u32 nanosecond;
    nl_i32 year;
    nl_u32 month, day, hour, minute, second, weekday, reserved1, reserved2;
} G4CaptureDatetime;
typedef struct { nl_u32 available, reserved0, reserved1, reserved2; float values[4]; } G4CaptureRandom;
typedef struct {
    nl_u32 available, present, reserved0, reserved1;
    float iso, exposureSeconds, fNumber, focalLengthMM, focalLength35mmMM;
    nl_u32 flashFired, reserved2, reserved3;
} G4CaptureExif;
typedef struct {
    nl_u32 available, present, reserved0, reserved1;
    float compensationEV, renderedLuminance;
    nl_u32 reserved2, reserved3;
} G4CaptureExposure;
typedef struct { nl_u32 available, signal, primaries, reserved0; float whiteLevel; nl_u32 reserved1, reserved2, reserved3; } G4CaptureSource;
typedef struct {
    nl_u32 available, present;
    float altitudeMeters, verticalAccuracyMeters, latitude, longitude, accuracyMeters, ageSeconds;
    nl_u32 reserved0, reserved1, reserved2, reserved3;
} G4CaptureLocation;
typedef struct {
    nl_u32 available, present, position, reserved0;
    float cameraToImage[2][4];
    float focusPoint[2];
    float zoomFactor, iso, exposureSeconds, fNumber, whiteBalanceKelvin, whiteBalanceTint;
    nl_u32 flashMode, torchActive, reserved1, reserved2;
} G4CameraState;
typedef struct { nl_u32 available, reserved0; float down[2]; } G4ImagePresentation;
typedef struct { nl_u32 available, sceneReferred, reserved0, reserved1; } G4ImageInputDomain;
typedef struct { nl_u32 available; float headroom; nl_u32 reserved0, reserved1; } G4ImageHeadroom;
typedef struct { nl_u32 available, reserved0, reserved1, reserved2; float down[2]; float reserved3[2]; } G4DeviceGravity;
typedef struct { nl_u32 available, reserved0, reserved1, reserved2; float value[4]; } G4DeviceAcceleration;
typedef struct { nl_u32 available, reserved0, reserved1, reserved2; float value[4]; } G4DeviceRotationRate;
typedef struct { nl_u32 available, reserved0, reserved1, reserved2; float rotation[4]; } G4DeviceAttitude;
typedef struct { nl_u32 available; float developmentEV; nl_u32 reserved0, reserved1; } G4RecipeRawExposure;
typedef struct {
    nl_u32 available, present, reserved0, reserved1;
    float trueDegrees, magneticDegrees, accuracyDegrees;
    nl_u32 reserved2;
} G4DeviceHeading;
typedef struct {
    nl_u32 available, flags, sampleRateLow, sampleRateHigh, channelCount, frameCount;
    nl_u32 firstSampleLow, firstSampleHigh, sourceTimeNanosLow;
    nl_i32 sourceTimeNanosHigh;
    nl_u32 frameZeroSourceNanosLow;
    nl_i32 frameZeroSourceNanosHigh;
    float sampleRate;
    nl_u32 reserved0, reserved1, reserved2;
    nl_u32 words[]; /* Channel tags followed by interleaved f32 PCM. */
} G4AudioSamples;
typedef struct { float time, rms, peak; nl_u32 reserved0; float bandPower[64]; } G4AudioLevel;
typedef struct { nl_u32 available, flags, count, stride; G4AudioLevel entries[]; } G4AudioLevels;
_Static_assert(sizeof(G4AudioSamples) == 64 && __builtin_offsetof(G4AudioSamples, sampleRate) == 48
               && __builtin_offsetof(G4AudioSamples, words) == 64
               && sizeof(G4AudioLevels) == 16 && sizeof(G4AudioLevel) == 272, "audio");
_Static_assert(sizeof(G4DeviceHeading) == 32 && __builtin_offsetof(G4DeviceHeading, trueDegrees) == 16, "heading");
_Static_assert(__builtin_offsetof(G4CaptureExif, flashFired) == 36 && __builtin_offsetof(G4CameraState, flashMode) == 80
               && __builtin_offsetof(G4CaptureLocation, altitudeMeters) == 8
               && __builtin_offsetof(G4CaptureDatetime, unixSecondsLow) == 16
               && __builtin_offsetof(G4CaptureDatetime, unixSecondsHigh) == 20, "capture extensions");
/* One face. bounds is x, y, width, height. pose is roll, yaw, pitch, confidence. transform is a row-major 4×4 matrix. */
typedef struct { float bounds[4]; float pose[4]; float transform[16]; } G4Face;
typedef struct { nl_u32 available, faceCount, reserved0, reserved1; G4Face faces[32]; } G4FaceLandmarks;
/* face.mesh points contains faceCount × pointCount entries of x, y, z, 0. */
typedef struct { nl_u32 available, faceCount, reserved0, pointCount; G4Face faces[32]; float points[][4]; } G4FaceMesh;
/* G4 Level 2. One subject: box is x, y, width, height normalized to the node input. */
typedef struct { float box[4]; nl_u32 track; float coverage; nl_u32 reserved0, reserved1; } G4SubjectBound;
typedef struct { nl_u32 available, count, reserved0, reserved1; G4SubjectBound subjects[32]; } G4SubjectBounds;

/* G4 Level 2 timeline program structures (separate from per-frame structs). */
typedef struct { nl_u32 inputCount, outputCapacity, outputTimescale, outputCount; } G4TimelineHeader;
typedef struct { nl_i64 value; nl_u32 timescale, reserved0; } G4TimelineInput;
typedef struct { nl_u32 sourceIndex, reserved0; nl_u64 endTick; } G4TimelineOutput;

_Static_assert(sizeof(G4Frame) == 64, "G4Frame");
_Static_assert(sizeof(G4EventHeader) == 16 && sizeof(G4Event) == 48
               && __builtin_offsetof(G4Event, start) == 16 && __builtin_offsetof(G4Event, end) == 24
               && __builtin_offsetof(G4Event, onsetLow) == 16 && __builtin_offsetof(G4Event, onsetMid) == 20
               && __builtin_offsetof(G4Event, onsetHigh) == 24, "G4Event");
_Static_assert(sizeof(G4CaptureDatetime) == 64 && sizeof(G4CaptureRandom) == 32 && sizeof(G4CaptureExif) == 48, "capture");
_Static_assert(sizeof(G4CaptureExposure) == 32 && sizeof(G4CaptureSource) == 32 && sizeof(G4CaptureLocation) == 48, "capture");
_Static_assert(sizeof(G4CameraState) == 96 && __builtin_offsetof(G4CameraState, focusPoint) == 48
               && __builtin_offsetof(G4CameraState, whiteBalanceKelvin) == 72, "camera");
_Static_assert(sizeof(G4ImagePresentation) == 16 && __builtin_offsetof(G4ImagePresentation, down) == 8, "image");
_Static_assert(sizeof(G4ImageInputDomain) == 16 && __builtin_offsetof(G4ImageInputDomain, sceneReferred) == 4, "image.inputDomain");
_Static_assert(sizeof(G4ImageHeadroom) == 16 && __builtin_offsetof(G4ImageHeadroom, headroom) == 4, "image.headroom");
_Static_assert(sizeof(G4DeviceGravity) == 32 && sizeof(G4DeviceAcceleration) == 32, "device");
_Static_assert(sizeof(G4DeviceRotationRate) == 32 && sizeof(G4DeviceAttitude) == 32, "device");
_Static_assert(sizeof(G4RecipeRawExposure) == 16, "recipe");
_Static_assert(sizeof(G4Face) == 96 && sizeof(G4FaceLandmarks) == 3088, "face");
_Static_assert(sizeof(G4FaceMesh) == 3088 && __builtin_offsetof(G4FaceMesh, points) == 3088, "face.mesh");
_Static_assert(sizeof(G4SubjectBound) == 32 && sizeof(G4SubjectBounds) == 1040
               && __builtin_offsetof(G4SubjectBounds, subjects) == 16, "subject.bounds");
_Static_assert(sizeof(G4TimelineHeader) == 16 && sizeof(G4TimelineInput) == 16 && sizeof(G4TimelineOutput) == 16
               && __builtin_offsetof(G4TimelineInput, timescale) == 8
               && __builtin_offsetof(G4TimelineOutput, endTick) == 8, "timeline");

/* Default linear heap: 1 MiB. For audio.samples (up to 1 MiB of PCM per batch), define at least (2 << 20) before including. */
#ifndef NL_HEAP_BYTES
#define NL_HEAP_BYTES (1 << 20)
#endif

static unsigned char nl_heap[NL_HEAP_BYTES] __attribute__((aligned(16)));
static nl_u32 nl_top;

/* 16-byte aligned linear allocation. Return 0 on overflow, which the host treats as a failure. frame_ptr (or params_ptr in timeline programs) is called first and resets the heap. */
static inline void *nl_take(nl_i32 bytes) {
    nl_u32 at = (nl_top + 15u) & ~15u;
    if (bytes < 0 || at > NL_HEAP_BYTES || (nl_u32)bytes > NL_HEAP_BYTES - at) return 0;
    nl_top = at + (nl_u32)bytes;
    return nl_heap + at;
}

/* Grid dimensions: short edge is min(target, input short edge). Round the other edge by aspect ratio. Minimum 1 per edge, with no input upscaling.
 * Uses f32 arithmetic and floor without calls to a math library. */
static inline void nl_fit_short(float w, float h, float target, float *gw, float *gh) {
    float shorter = w < h ? w : h;
    if (shorter <= 0.0f) { *gw = 1.0f; *gh = 1.0f; return; }
    if (target > shorter) target = shorter;
    float x = __builtin_floorf(w * target / shorter + 0.5f), y = __builtin_floorf(h * target / shorter + 0.5f);
    *gw = x < 1.0f ? 1.0f : x;
    *gh = y < 1.0f ? 1.0f : y;
}

static const G4Frame *nl_frame;
static const float *nl_params;
static float *nl_output;
static unsigned char *nl_state;
static const G4EventHeader *nl_events;
static const unsigned char *nl_data;
static nl_u32 nl_data_bytes;
static const float *nl_input;
static G4TimelineHeader *nl_timeline;
static nl_u32 nl_timeline_bytes;

#define NL_EXPORT(name) __attribute__((export_name(#name)))

#define NL_EXPORT_FRAME \
    NL_EXPORT(frame_ptr) nl_i32 frame_ptr(nl_i32 bytes) { nl_top = 0; nl_events = 0; nl_data = 0; nl_data_bytes = 0; nl_frame = nl_take(bytes); return (nl_i32)nl_frame; }
#define NL_EXPORT_PARAMS \
    NL_EXPORT(params_ptr) nl_i32 params_ptr(nl_i32 bytes) { nl_params = nl_take(bytes); return (nl_i32)nl_params; }
#define NL_EXPORT_STATE \
    NL_EXPORT(state_ptr) nl_i32 state_ptr(nl_i32 bytes) { nl_state = nl_take(bytes); return (nl_i32)nl_state; }
#define NL_EXPORT_EVENTS \
    NL_EXPORT(events_ptr) nl_i32 events_ptr(nl_i32 bytes) { nl_events = nl_take(bytes); return (nl_i32)nl_events; }
#define NL_EXPORT_DATA \
    NL_EXPORT(data_ptr) nl_i32 data_ptr(nl_i32 bytes) { \
        void *p = nl_take(bytes); nl_data = p; nl_data_bytes = p ? (nl_u32)bytes : 0u; return (nl_i32)p; }
#define NL_EXPORT_INPUT \
    NL_EXPORT(input_ptr) nl_i32 input_ptr(nl_i32 bytes) { nl_input = nl_take(bytes); return (nl_i32)nl_input; }
#define NL_EXPORT_OUTPUT \
    NL_EXPORT(output_ptr) nl_i32 output_ptr(nl_i32 bytes) { nl_output = nl_take(bytes); return (nl_i32)nl_output; }

/* Advance buffers. count is the declared buffer count. Each nl_buffers[i] points to its G4AdvanceBufferHeader followed by payload. */
#define NL_EXPORT_BUFFERS(count) \
    static unsigned char *nl_buffers[count]; \
    NL_EXPORT(buffer_ptr) nl_i32 buffer_ptr(nl_i32 index, nl_i32 bytes) { \
        if (index < 0 || index >= (count)) return 0; \
        nl_buffers[index] = nl_take(bytes); return (nl_i32)nl_buffers[index]; }

/* Timeline programs export only params_ptr, timeline_ptr, and map_timeline (no frame_ptr).
 * Define NL_HEAP_BYTES to at least (10 << 20) before including this header. */
#define NL_EXPORT_TIMELINE_PARAMS \
    NL_EXPORT(params_ptr) nl_i32 params_ptr(nl_i32 bytes) { \
        nl_top = 0; nl_timeline = 0; nl_timeline_bytes = 0; nl_params = nl_take(bytes); return (nl_i32)nl_params; }
#define NL_EXPORT_TIMELINE \
    _Static_assert(NL_HEAP_BYTES >= (10 << 20), "timeline programs require NL_HEAP_BYTES >= (10 << 20)"); \
    NL_EXPORT(timeline_ptr) nl_i32 timeline_ptr(nl_i32 bytes) { \
        void *p = nl_take(bytes); nl_timeline = (G4TimelineHeader *)p; nl_timeline_bytes = p ? (nl_u32)bytes : 0u; return (nl_i32)p; }

static inline const G4TimelineInput *nl_timeline_inputs(void) {
    if (!nl_timeline || nl_timeline_bytes < (nl_u32)sizeof(G4TimelineHeader)) return 0;
    nl_u32 count = nl_timeline->inputCount;
    if (count == 0u || count > G4_TIMELINE_MAX_INPUTS) return 0;
    nl_u32 inputs_end = (nl_u32)sizeof(G4TimelineHeader) + (count + 1u) * (nl_u32)sizeof(G4TimelineInput);
    if (inputs_end > nl_timeline_bytes) return 0;
    return (const G4TimelineInput *)(const void *)(nl_timeline + 1);
}
static inline G4TimelineOutput *nl_timeline_outputs(void) {
    if (!nl_timeline_inputs()) return 0;
    nl_u32 cap = nl_timeline->outputCapacity;
    if (cap > G4_TIMELINE_CAPACITY) return 0;
    nl_u32 out_offset = (nl_u32)sizeof(G4TimelineHeader) + (nl_timeline->inputCount + 1u) * (nl_u32)sizeof(G4TimelineInput);
    if (cap * (nl_u32)sizeof(G4TimelineOutput) > nl_timeline_bytes - out_offset) return 0;
    return (G4TimelineOutput *)(void *)((unsigned char *)nl_timeline + out_offset);
}

/* Phase function: prepare, advance, analyze, or map_timeline. Return 0 on success. */
#define NL_STAGE(name) NL_EXPORT(name) nl_i32 name(void)

/* Event at index, without a kind check. Returns 0 if the header is missing or the index is out of bounds. */
static inline const G4Event *nl_event(nl_u32 index) {
    if (!nl_events || index >= nl_events->count || nl_events->eventSize < sizeof(G4Event)) return 0;
    return (const G4Event *)((const unsigned char *)nl_events + sizeof(G4EventHeader) + index * nl_events->eventSize);
}

/* Read G4AudioSamples binary64 sample rate and PCM at frame and channel without violating strict aliasing. */
static inline double nl_audio_sample_rate(const G4AudioSamples *s) {
    double rate = 0.0;
    if (!s) return rate;
    nl_u32 words[2] = { s->sampleRateLow, s->sampleRateHigh };
    __builtin_memcpy(&rate, words, sizeof(rate));
    return rate;
}
static inline float nl_audio_sample_f32(const G4AudioSamples *s, nl_u32 frame, nl_u32 channel) {
    float value = 0.0f;
    if (!s || s->channelCount == 0u || frame >= s->frameCount || channel >= s->channelCount) return value;
    if (s->channelCount > 0xffffffffu - channel) return value;
    if (frame > (0xffffffffu - s->channelCount - channel) / s->channelCount) return value;
    nl_u32 word = s->words[s->channelCount + frame * s->channelCount + channel];
    __builtin_memcpy(&value, &word, sizeof(value));
    return value;
}

/* Locate the header at index in data_ptr in advance.inputs order. Return 0 on out-of-bounds or corrupt data. */
static inline const G4DataItemHeader *nl_data_header(nl_u32 index) {
    if (!nl_data || nl_data_bytes < sizeof(G4DataItemHeader)) return 0;
    nl_u32 offset = 0;
    /* byteLength excludes padding. The next item is 16-byte aligned. r32float history size may not be a multiple of 16. */
    for (nl_u32 i = 0; i < index; i++) {
        if (offset > nl_data_bytes - sizeof(G4DataItemHeader)) return 0;
        nl_u32 item_bytes = ((const G4DataItemHeader *)(nl_data + offset))->byteLength;
        if (item_bytes > nl_data_bytes - offset - sizeof(G4DataItemHeader)) return 0;
        nl_u32 padded = (item_bytes + 15u) & ~15u;
        if (padded < item_bytes || padded > nl_data_bytes - offset - sizeof(G4DataItemHeader)) return 0;
        offset += (nl_u32)sizeof(G4DataItemHeader) + padded;
    }
    if (offset > nl_data_bytes - sizeof(G4DataItemHeader)) return 0;
    const G4DataItemHeader *header = (const G4DataItemHeader *)(nl_data + offset);
    if (header->byteLength > nl_data_bytes - offset - sizeof(G4DataItemHeader)) return 0;
    return header;
}

/* Payload at index in data_ptr in advance.inputs order. Return 0 if out of bounds. */
static inline const void *nl_data_item(nl_u32 index) {
    const G4DataItemHeader *header = nl_data_header(index);
    return header ? (const void *)(header + 1) : 0;
}

/* Valid payload bytes for the entry at index in data_ptr, excluding alignment padding. Return 0 if out of bounds. */
static inline nl_u32 nl_data_item_bytes(nl_u32 index) {
    const G4DataItemHeader *header = nl_data_header(index);
    return header ? header->byteLength : 0u;
}

/* PCG hash (Jarzynski & Olano 2020), for CPU random values deterministic under the same formula as the GPU. */
static inline nl_u32 nl_pcg(nl_u32 value) {
    nl_u32 state = value * 747796405u + 2891336453u;
    nl_u32 word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}

#endif
