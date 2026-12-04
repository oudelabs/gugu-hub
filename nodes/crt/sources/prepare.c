/*
 * SPDX-License-Identifier: MIT
 * The virtual raster has density scanlines on the short edge. Round the long edge by aspect ratio to keep virtual pixels square.
 * This gives matching scanline scales in portrait and landscape. Preserve the aspect ratio when capping the long edge at 8192.
 * Input: density (integer, 120…420). Output: raster_width and raster_height for temp.raster.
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
