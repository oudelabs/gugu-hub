// SPDX-License-Identifier: MIT
// Pixelation averages premultiplied linear Rec.2020 across each cell, grouping pixels by row first and merging the means by column.
// A pixel belongs to the cell containing its center. Use px_cell for both membership and cell bounds.
@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;

// Cell of full-image pixel x, by pixel center. origin starts cell zero and count is the cell count for this axis.
fn px_cell(x: i32, origin: f32, block: f32, count: u32) -> i32 {
    return clamp(i32(floor((f32(x) + 0.5 - origin) / block)), 0, i32(count) - 1);
}

// Estimate the first pixel at the cell boundary, then correct by one with px_cell.
fn px_start(index: u32, origin: f32, block: f32, count: u32, length: i32) -> i32 {
    if index == 0u {
        return 0;
    }
    if index >= count {
        return length;
    }
    var start = clamp(i32(ceil(origin + f32(index) * block - 0.5)), 0, length);
    if start < length && px_cell(start, origin, block, count) < i32(index) {
        start += 1;
    } else if start > 0 && px_cell(start - 1, origin, block, count) >= i32(index) {
        start -= 1;
    }
    return start;
}

// Half-open pixel range [start, end) of a cell. Interior cells at least one pixel wide are nonempty. Empty cells have no readers.
fn px_span(index: u32, origin: f32, block: f32, count: u32, length: i32) -> vec2<i32> {
    return vec2<i32>(px_start(index, origin, block, count, length), px_start(index + 1u, origin, block, count, length));
}

// Average the interval. An unused empty interval returns zero.
fn px_mean(sum: vec4<f32>, span: vec2<i32>) -> vec4<f32> {
    return select(vec4<f32>(0.0), sum / f32(max(span.y - span.x, 1)), span.y > span.x);
}
