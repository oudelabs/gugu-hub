// SPDX-License-Identifier: GPL-3.0-only
// Step 1：扩展线性 Rec.2020 输入 -> CAT16 到胶卷参考光源 XYZ -> hanatos2025 2D 光谱曝光 -> 曝光补偿。

@group(1) @binding(1) var src: texture_2d<f32>;

@compute @workgroup_size(16, 16, 1)
fn expose(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    let sample = g4_load(src, regions[0], vec2<i32>(pixel));
    let rgb = max(sf_unpremultiply(sample), vec3<f32>(0.0));

    let block = sf_block(params[0]);
    let exposure_ev = params[1];

    let xyz = sf_mat3_mul(block + SF_F_M_IN, rgb);
    let b = max(xyz.x + xyz.y + xyz.z, 0.0);
    let inv_b = 1.0 / max(b, 1.0e-10);
    let xy = xyz.xy * inv_b;

    // _tri2quad：与 spektrafilm.utils.spectral_upsampling._tri2quad 完全一致
    let one_minus_x = max(1.0 - xy.x, 1.0e-10);
    let tc = clamp(vec2<f32>((1.0 - xy.x) * (1.0 - xy.x), xy.y / one_minus_x), vec2<f32>(0.0), vec2<f32>(1.0));

    let raw = max(sf_sample_tc(block, tc) * b * exp2(exposure_ev), vec3<f32>(0.0));
    // 存入 rgba16float 安全范围（保留高光动态范围，防 f16 溢出为 inf）
    let safe_raw = min(raw, vec3<f32>(60000.0));
    textureStore(outputTexture, pixel, vec4<f32>(safe_raw, sample.a));
}
