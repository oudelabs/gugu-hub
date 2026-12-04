/* SPDX-License-Identifier: MIT
 * Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
 */
/*
 * 节点 CPU 程序（WASM）的公用头文件：abi 1 结构、按阶段复位的线性分配，以及标准指针导出。
 * 布局见 g4-abi-1.wgsl，调用顺序见《节点运行接口规范》的「WASM 程序」。
 *
 * 用法：在 include 前可定义 NL_HEAP_BYTES（默认 1 MiB），再按阶段用到的导出写宏，例如
 *     #include "g4_node.h"
 *     NL_EXPORT_FRAME
 *     NL_EXPORT_PARAMS
 *     NL_EXPORT_OUTPUT
 *     NL_STAGE(prepare) { nl_output[0] = nl_frame->inputSize[0]; return 0; }
 * 用 clang --target=wasm32 -nostdlib -Wl,--no-entry -Wl,--export-memory 编译，并设定 initial／max memory。
 * 完整命令和堆预算见 Skill 的 workflows/node.md 中「GPU（WGSL）与 CPU（WASM）程序」。
 * 使用 64 KiB 线性内存的示例时须缩小 NL_HEAP_BYTES，为栈和其余静态数据留出空间。
 * 只导出声明了的指针，不含其它导出，见《节点规范》的「不含无用内容」。
 */
#ifndef G4_NODE_H
#define G4_NODE_H

typedef unsigned int nl_u32;
typedef int nl_i32;

/* 枚举常量，与布局文件相同。 */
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

/* G4Frame，64 字节。 */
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

/* G4EventHeader 与 G4Event，按 eventSize 跨到下一条，跳过不认识的 kind。 */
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

/* data_ptr 中每项前的头，以及推进缓冲的头。 */
typedef struct { nl_u32 byteLength, reserved0, reserved1, reserved2; } G4DataItemHeader;
typedef struct { nl_u32 byteLength, reserved0, reserved1, reserved2; } G4AdvanceBufferHeader;

/* advance 可读的数据项：全部不带贴图的 data。字段含义见布局文件。 */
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
    nl_u32 words[]; /* 声道标签，随后为交错 f32 PCM。 */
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
/* 一张脸：bounds 为 x、y、宽、高；pose 为 roll、yaw、pitch、confidence；transform 为 4×4，按行存放。 */
typedef struct { float bounds[4]; float pose[4]; float transform[16]; } G4Face;
typedef struct { nl_u32 available, faceCount, reserved0, reserved1; G4Face faces[32]; } G4FaceLandmarks;
/* face.mesh：points 共 faceCount × pointCount 项，每项 x、y、z、0。 */
typedef struct { nl_u32 available, faceCount, reserved0, pointCount; G4Face faces[32]; float points[][4]; } G4FaceMesh;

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

/* 默认线性堆为 1 MiB；读取 audio.samples（单批 PCM 负载最高 1 MiB）时应在 include 前至少定义为 (2 << 20)。 */
#ifndef NL_HEAP_BYTES
#define NL_HEAP_BYTES (1 << 20)
#endif

static unsigned char nl_heap[NL_HEAP_BYTES] __attribute__((aligned(16)));
static nl_u32 nl_top;

/* 16 字节对齐的线性分配；超出返回 0，宿主按失败处理。frame_ptr 是每次执行的第一个调用，在那里复位。 */
static inline void *nl_take(nl_i32 bytes) {
    nl_u32 at = (nl_top + 15u) & ~15u;
    if (bytes < 0 || at > NL_HEAP_BYTES || (nl_u32)bytes > NL_HEAP_BYTES - at) return 0;
    nl_top = at + (nl_u32)bytes;
    return nl_heap + at;
}

/* 网格尺寸：短边为 min(target, 输入短边)，长边按宽高比四舍五入，各至少 1（不放大输入）。
 * 只用 f32 加法、乘除与 floor，不引入数学库调用。 */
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

/* 推进缓冲：count 为 buffers 声明的项数；nl_buffers[i] 指向 G4AdvanceBufferHeader，数据紧随其后。 */
#define NL_EXPORT_BUFFERS(count) \
    static unsigned char *nl_buffers[count]; \
    NL_EXPORT(buffer_ptr) nl_i32 buffer_ptr(nl_i32 index, nl_i32 bytes) { \
        if (index < 0 || index >= (count)) return 0; \
        nl_buffers[index] = nl_take(bytes); return (nl_i32)nl_buffers[index]; }

/* 阶段函数：prepare、advance 或 analyze，返回 0 表示成功。 */
#define NL_STAGE(name) NL_EXPORT(name) nl_i32 name(void)

/* 第 index 条事件（不检查 kind）；无事件头或越界返回 0。 */
static inline const G4Event *nl_event(nl_u32 index) {
    if (!nl_events || index >= nl_events->count || nl_events->eventSize < sizeof(G4Event)) return 0;
    return (const G4Event *)((const unsigned char *)nl_events + sizeof(G4EventHeader) + index * nl_events->eventSize);
}

/* 读取 G4AudioSamples 的 IEEE 754 binary64 采样率与第 frame 帧、channel 声道的 PCM 样本（避免严格别名 UB）。 */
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

/* 定位 data_ptr 中按 advance.inputs 顺序的第 index 项头；越界或损坏返回 0。 */
static inline const G4DataItemHeader *nl_data_header(nl_u32 index) {
    if (!nl_data || nl_data_bytes < sizeof(G4DataItemHeader)) return 0;
    nl_u32 offset = 0;
    /* byteLength 不含补齐；下一项从 16 字节对齐处开始（r32float 的 history 可能不是 16 的倍数）。 */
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

/* data_ptr 中按 advance.inputs 顺序的第 index 项数据，越界返回 0。 */
static inline const void *nl_data_item(nl_u32 index) {
    const G4DataItemHeader *header = nl_data_header(index);
    return header ? (const void *)(header + 1) : 0;
}

/* data_ptr 中第 index 项的有效字节数（不含 16 字节对齐填充），越界返回 0。 */
static inline nl_u32 nl_data_item_bytes(nl_u32 index) {
    const G4DataItemHeader *header = nl_data_header(index);
    return header ? header->byteLength : 0u;
}

/* PCG 哈希（Jarzynski & Olano 2020），可供 CPU 程序生成与 GPU 同公式的确定性随机数。 */
static inline nl_u32 nl_pcg(nl_u32 value) {
    nl_u32 state = value * 747796405u + 2891336453u;
    nl_u32 word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}

#endif
