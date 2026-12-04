// SPDX-License-Identifier: GPL-3.0-only
// Self-contained Spektranode film-data readers, LUT lookup, geometry, and HDR helpers.
// bake.py generates the stock buffer layout and build.py injects header offsets before compilation.

@group(2) @binding(0) var<storage, read> stocks: array<f32>;

fn sf_unpremultiply(sample: vec4<f32>) -> vec3<f32> {
    if sample.a <= 1.0e-6 {
        return vec3<f32>(0.0);
    }
    return sample.rgb / sample.a;
}

fn sf_uv(pixel: vec2<u32>, size: vec2<f32>) -> vec2<f32> {
    return (vec2<f32>(pixel) + vec2<f32>(0.5)) / max(size, vec2<f32>(1.0));
}

fn sf_st(i: u32) -> f32 {
    return stocks[i];
}

fn sf_block(code: f32) -> u32 {
    let count = u32(max(stocks[0u], 1.0));
    let idx = min(u32(max(round(code), 0.0)), count - 1u);
    return u32(stocks[1u + idx]);
}

fn sf_vec3(base: u32) -> vec3<f32> {
    return vec3<f32>(sf_st(base), sf_st(base + 1u), sf_st(base + 2u));
}

fn sf_mat3_mul(base: u32, v: vec3<f32>) -> vec3<f32> {
    let r0 = sf_vec3(base);
    let r1 = sf_vec3(base + 3u);
    let r2 = sf_vec3(base + 6u);
    return vec3<f32>(dot(r0, v), dot(r1, v), dot(r2, v));
}

// Bilinear hanatos2025 spectral upsampling at 192×192×3, with tx slowest, then ty, and channels fastest.
fn sf_tc_node(base: u32, ix: i32, iy: i32) -> vec3<f32> {
    let cx = clamp(ix, 0, 191);
    let cy = clamp(iy, 0, 191);
    let idx = base + u32((cx * 192 + cy) * 3);
    return sf_vec3(idx);
}

fn sf_sample_tc(block: u32, tc: vec2<f32>) -> vec3<f32> {
    let base = u32(sf_st(block + SF_F_TC_OFFSET));
    let p = clamp(tc, vec2<f32>(0.0), vec2<f32>(1.0)) * 191.0;
    let x0 = min(i32(floor(p.x)), 190);
    let y0 = min(i32(floor(p.y)), 190);
    let fx = p.x - f32(x0);
    let fy = p.y - f32(y0);
    let c00 = sf_tc_node(base, x0, y0);
    let c01 = sf_tc_node(base, x0, y0 + 1);
    let c10 = sf_tc_node(base, x0 + 1, y0);
    let c11 = sf_tc_node(base, x0 + 1, y0 + 1);
    return mix(mix(c00, c01, fy), mix(c10, c11, fy), fx);
}

// Linearly interpolate the uniform 256-point characteristic curve and clamp at its boundaries.
fn sf_sample_curve(block: u32, offset_field: u32, log_e: vec3<f32>) -> vec3<f32> {
    let base = u32(sf_st(block + offset_field));
    let e_min = sf_st(block + SF_F_LOG_E_MIN);
    let inv_step = sf_st(block + SF_F_LOG_E_INV_STEP);
    var result = vec3<f32>(0.0);
    for (var c = 0u; c < 3u; c += 1u) {
        let q = clamp((log_e[c] - e_min) * inv_step, 0.0, 255.0);
        let i0 = min(i32(floor(q)), 254);
        let f = q - f32(i0);
        let v0 = sf_st(base + u32(i0) * 3u + c);
        let v1 = sf_st(base + u32(i0 + 1) * 3u + c);
        result[c] = v0 + f * (v1 - v0);
    }
    return result;
}

// Tetrahedrally interpolate the 33³ print/scan LUT, with z slowest, then y, then x, and channels fastest overall.
fn sf_lut_node(base: u32, p: vec3<i32>) -> vec3<f32> {
    let idx = base + u32(((p.z * 33 + p.y) * 33 + p.x) * 3);
    return sf_vec3(idx);
}

fn sf_sample_print_scan(block: u32, cmy: vec3<f32>) -> vec3<f32> {
    let base = u32(sf_st(block + SF_F_LUT3D_OFFSET));
    let c_min = sf_vec3(block + SF_F_CMY_MIN);
    let inv_span = sf_vec3(block + SF_F_CMY_INV_SPAN);
    let u = clamp((cmy - c_min) * inv_span, vec3<f32>(0.0), vec3<f32>(1.0)) * 32.0;
    let x0 = min(i32(floor(u.x)), 31);
    let y0 = min(i32(floor(u.y)), 31);
    let z0 = min(i32(floor(u.z)), 31);
    let fx = u.x - f32(x0);
    let fy = u.y - f32(y0);
    let fz = u.z - f32(z0);

    let largest = max(fx, max(fy, fz));
    let smallest = min(fx, min(fy, fz));
    let middle = max(min(fx, fy), min(max(fx, fy), fz));
    let x_largest = fx >= fy && fx >= fz;
    let y_largest = !x_largest && fy >= fz;
    let x_smallest = fx <= fy && fx <= fz;
    let y_smallest = !x_smallest && fy <= fz;

    let origin = vec3<i32>(x0, y0, z0);
    let near = vec3<i32>(select(0, 1, x_largest), select(0, 1, y_largest), select(0, 1, !x_largest && !y_largest));
    let far = vec3<i32>(select(1, 0, x_smallest), select(1, 0, y_smallest), select(1, 0, !x_smallest && !y_smallest));

    let c000 = sf_lut_node(base, origin);
    let c_near = sf_lut_node(base, origin + near);
    let c_far = sf_lut_node(base, origin + far);
    let c111 = sf_lut_node(base, origin + vec3<i32>(1));
    return c000 + largest * (c_near - c000) + middle * (c_far - c_near) + smallest * (c111 - c_far);
}
