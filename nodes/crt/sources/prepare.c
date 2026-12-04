/*
 * SPDX-License-Identifier: MIT
 * CRT 虚拟栅格尺寸：短边为 density 条扫描线，长边按宽高比四舍五入，虚拟像素为正方形，
 * 横竖构图的扫描线尺度一致（规范的空间尺度）。长边超过 8192 时按长边 8192 等比缩放。
 * 输入参数：density（整数，120…420）。输出 raster_width、raster_height，供 temp.raster 的尺寸使用。
 */
#define NL_HEAP_BYTES 256
#include "g4_node.h"

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

static nl_u32 scaled(nl_u32 value, nl_u32 to, nl_u32 from) {
    nl_u32 result = (nl_u32)(((unsigned long long)value * to + from / 2u) / from);
    return result < 1u ? 1u : result;
}

NL_STAGE(prepare) {
    float w = nl_frame->inputSize[0], h = nl_frame->inputSize[1], density = nl_params[0];
    if (!(w >= 1.0f && h >= 1.0f && w <= 16384.0f && h <= 16384.0f)) return 1;
    if (!(density >= 120.0f && density <= 420.0f)) return 2;
    nl_u32 width = (nl_u32)w, height = (nl_u32)h, lines = (nl_u32)density;
    nl_u32 shorter = width < height ? width : height, longer = width < height ? height : width;
    nl_u32 to = lines, from = shorter;
    if (scaled(longer, lines, shorter) > 8192u) { to = 8192u; from = longer; }
    nl_output[0] = (float)scaled(width, to, from);
    nl_output[1] = (float)scaled(height, to, from);
    return 0;
}
