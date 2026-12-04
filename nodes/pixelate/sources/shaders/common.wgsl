// SPDX-License-Identifier: MIT
// 像素化公共部分。每格取格内全部输入像素的平均（预乘线性 Rec.2020，面积平均），先按行求每段的平均，再按列合并。
// 一个像素属于中心所在的格；格区间与像素所在格用同一判据（px_cell），二者严格一致。
@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;

// 像素 x（整图坐标）所在的格，按像素中心；origin 为第 0 格起点（≤ 0），count 为本轴格数。
fn px_cell(x: i32, origin: f32, block: f32, count: u32) -> i32 {
    return clamp(i32(floor((f32(x) + 0.5 - origin) / block)), 0, i32(count) - 1);
}

// 第 index 格的首个像素：先按格界估计，再按 px_cell 校正一位，保证与 px_cell 一致。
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

// 第 index 格覆盖的像素区间 [start, end)。边长 ≥ 1 像素保证内部格非空；空区间的格不会被任何像素引用。
fn px_span(index: u32, origin: f32, block: f32, count: u32, length: i32) -> vec2<i32> {
    return vec2<i32>(px_start(index, origin, block, count, length), px_start(index + 1u, origin, block, count, length));
}

// 区间平均；空区间返回 0（该格不会被引用）。
fn px_mean(sum: vec4<f32>, span: vec2<i32>) -> vec4<f32> {
    return select(vec4<f32>(0.0), sum / f32(max(span.y - span.x, 1)), span.y > span.x);
}
