/*
 * SPDX-License-Identifier: MIT
 * Emboss preparation depends only on the input dimensions.
 *
 * Use a short edge of 960 for the height grid, one cell per reference pixel, for the same relief scale in viewfinder and final images.
 * Use the input size below 960. Round the long edge by aspect ratio to at least one cell.
 * The grid must fit in the memory left after allocating the full-size rgba32float input and output.
 * Outputs: grid_width and grid_height.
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
