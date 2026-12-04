// SPDX-License-Identifier: MIT
// Shared emboss declarations and self-contained helpers.
// The fixed-size height grid has a short edge of at most 960. See prepare.c. Height is perceptual luminance encoded as sRGB.
@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;

const EM_REC2020_LUMA = vec3<f32>(0.2627, 0.6780, 0.0593);

// Two detail scales in reference pixels: the fine scale preserves texture and edges, and the coarse scale rounds the relief.
const EM_FINE: f32 = 1.0;
const EM_BROAD: f32 = 6.0;

fn em_short_side(size: vec2<f32>) -> f32 {
    return min(size.x, size.y);
}

fn em_uv(pixel: vec2<u32>, size: vec2<f32>) -> vec2<f32> {
    return (vec2<f32>(pixel) + vec2<f32>(0.5)) / size;
}

fn em_luma(rgb: vec3<f32>) -> f32 {
    return dot(rgb, EM_REC2020_LUMA);
}

fn em_unpremultiply(color: vec4<f32>) -> vec4<f32> {
    if color.a <= 0.0 {
        return vec4<f32>(0.0);
    }
    return vec4<f32>(color.rgb / color.a, color.a);
}

fn em_srgb_encode(value: f32) -> f32 {
    let x = abs(value);
    var y = x * 12.92;
    if x > 0.0031308 {
        y = 1.055 * pow(x, 1.0 / 2.4) - 0.055;
    }
    return sign(value) * y;
}

fn em_box_downsample(t: texture_2d<f32>, r: G4Region, pixel: vec2<u32>, size: vec2<f32>) -> vec4<f32> {
    let footprint = r.wholeSize / size;
    let taps = vec2<u32>(clamp(ceil(footprint * 0.5), vec2<f32>(1.0), vec2<f32>(8.0)));
    let center = em_uv(pixel, size);
    var sum = vec4<f32>(0.0);
    for (var j = 0u; j < taps.y; j++) {
        for (var i = 0u; i < taps.x; i++) {
            let offset = (vec2<f32>(f32(i), f32(j)) + 0.5) / vec2<f32>(taps) - 0.5;
            sum += g4_bilinear(t, r, center + offset / size);
        }
    }
    return sum / f32(taps.x * taps.y);
}

fn em_gaussian_axis4(t: texture_2d<f32>, r: G4Region, pixel: vec2<i32>, axis: vec2<i32>, sigma: vec4<f32>,
                     radius: i32, spread: bool) -> vec4<f32> {
    let k = 0.5 / (sigma * sigma);
    var g = vec4<f32>(1.0);
    var q = exp(-k);
    let c = exp(-2.0 * k);
    let center = g4_load(t, r, pixel);
    var sum = select(center, center.xxxx, spread);
    var weights = vec4<f32>(1.0);
    for (var i = 1; i <= radius; i++) {
        g *= q;
        q *= c;
        let a = g4_load(t, r, pixel + axis * i);
        let b = g4_load(t, r, pixel - axis * i);
        sum += (select(a, a.xxxx, spread) + select(b, b.xxxx, spread)) * g;
        weights += 2.0 * g;
    }
    return sum / weights;
}

// Grid cells per reference pixel.
fn em_cells(grid: vec2<f32>) -> f32 {
    return em_short_side(grid) / 960.0;
}

// Put fine and coarse sigma in x and y and repeat the coarse value in z and w. The 960-cell short-edge limit keeps the radius at most 18 cells.
fn em_sigma(grid: vec2<f32>) -> vec4<f32> {
    let cells = em_cells(grid);
    return max(vec4<f32>(EM_FINE, EM_BROAD, EM_BROAD, EM_BROAD) * cells, vec4<f32>(0.5));
}
