/*
 * SPDX-License-Identifier: MIT
 * The pixelation grid depends only on pixel size and input dimensions.
 * Square cells are at least one pixel wide. Compute block as the size percentage of the short edge and center a cell on the frame center.
 * Extend symmetrically to the edges. Merge both edge cells into their neighbors when narrower than half a cell.
 * Edge cells then span 0.5–1.5 cells, avoiding thin strips. The grid scales with input dimensions for matching viewfinder and photo framing.
 * For each axis, half = length/2 - block/2, t = half / block, and the count on either side is n = ceil(t).
 * The edge cell width e = t - (n - 1) is in (0, 1]. If e < 0.499, merge both sides by reducing n by one.
 * The tolerance avoids inconsistent f32 rounding when the edge is exactly half a cell, common when pixel size divides 50.
 * Cell zero starts at origin = half - n × block. With a merge, preceding pixels clamp to cell zero. The count is 2n + 1.
 * Cap at 8192 for textures on devices with that limit, even for extremely narrow crops. An image thinner than a cell has one cell.
 * Outputs: block, origin_x, origin_y, cols, rows, and input_height for the row-average pass.
 */
#define NL_HEAP_BYTES 256
#include "g4_node.h"

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

/* Start coordinate and cell count on one axis. */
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
