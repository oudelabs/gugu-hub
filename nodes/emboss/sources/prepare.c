/*
 * SPDX-License-Identifier: MIT
 * 浮雕 prepare，只随输入尺寸变化。
 *
 * 高度网格：短边 960（每参考像素 1 格），取景与全尺寸成片用同一网格，起伏的细节尺度相同；
 * 输入短边小于 960 时按输入尺寸（不放大）。长边按宽高比四舍五入，至少 1。
 * 网格密度兼顾宿主执行内存预算：成片时输入、输出各占一张全尺寸 rgba32float，网格中间图须留在余量内。
 * 输出 grid_width、grid_height。
 */
#define NL_HEAP_BYTES 256
#include "g4_node.h"

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

NL_STAGE(prepare) {
    float w = nl_frame->inputSize[0], h = nl_frame->inputSize[1];
    if (!(w >= 1.0f && h >= 1.0f && w <= 16384.0f && h <= 16384.0f)) return 1;
    nl_fit_short(w, h, 960.0f, &nl_output[0], &nl_output[1]);
    return 0;
}
