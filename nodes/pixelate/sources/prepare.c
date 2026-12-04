/*
 * SPDX-License-Identifier: MIT
 * 像素化的格子，只随“像素大小”与输入尺寸变化。
 * 格边长 block = size% × 输入短边（实数像素，正方格），不小于 1 像素。格网以画面中心为准：中心落在一格的中心，
 * 向两侧铺满，首尾为边格（左右、上下对称）；边格窄于半格时两侧同时并入相邻格，边格宽度在 0.5–1.5 格之间，
 * 画边不出现 1–2 像素的细条。格边长与格网位置都按输入尺寸成比例，同一构图的取景与成片是同一张格网，滑杆连续。
 * 每轴按对称一次算出：中心格左界到画边的距离 half = 长度/2 − block/2，t = half / block，一侧格数 n = ⌈t⌉，
 * 边格宽 e = t − (n − 1) 格（0 < e ≤ 1）。e < 0.499 时两侧边格同时并入相邻格（n 减一，边格宽变为 1 + e 格）；
 * 容差使恰好半格时（像素大小整除 50 时常见）不受 f32 舍入影响，取景与成片、左右两侧判断一致。
 * origin = half − n × block（第 0 格起点，并入时 > 0，之前的像素由着色器夹取归入第 0 格），格数 = 2n + 1，
 * 超过 8192 时截到 8192（防止极端细长裁切在 8192 纹理上限的设备上越界）。画面比一格还窄时只有一格。
 * 输出 block、origin_x、origin_y、cols、rows，以及按行平均层的高 input_height。
 */
#define NL_HEAP_BYTES 256
#include "g4_node.h"

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

/* 一个轴的第 0 格起点与格数。 */
static void px_axis(float length, float block, float *origin, float *count) {
    float half = length * 0.5f - block * 0.5f;
    float t = half / block, n = 0.0f;
    if (t > 0.0f) {
        n = __builtin_ceilf(t);
        if (t - (n - 1.0f) < 0.499f) n -= 1.0f;
    }
    *origin = half - n * block;
    *count = 2.0f * n + 1.0f > 8192.0f ? 8192.0f : 2.0f * n + 1.0f;
}

NL_STAGE(prepare) {
    float w = nl_frame->inputSize[0], h = nl_frame->inputSize[1], size = nl_params[0];
    if (!(w >= 1.0f && h >= 1.0f && w <= 16384.0f && h <= 16384.0f && size > 0.0f && size <= 100.0f)) return 1;
    float block = size * 0.01f * (w < h ? w : h);
    if (block < 1.0f) block = 1.0f;
    nl_output[0] = block;
    px_axis(w, block, &nl_output[1], &nl_output[3]);
    px_axis(h, block, &nl_output[2], &nl_output[4]);
    nl_output[5] = h;
    return 0;
}
