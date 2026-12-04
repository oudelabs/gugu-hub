// SPDX-License-Identifier: GPL-3.0-only
// Step 5: combine halation using (E + a_tot * hal_b) / (1 + a_tot) when enabled, then compute log10(max(E, 0) + 1e-10).

@group(1) @binding(1) var raw_tex: texture_2d<f32>;
@group(1) @binding(2) var hal_tex: texture_2d<f32>;

@compute @workgroup_size(16, 16, 1)
fn __ENTRY__(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    let raw_sample = g4_load(raw_tex, regions[0], vec2<i32>(pixel));
    var e = max(raw_sample.rgb, vec3<f32>(0.0));

    let block = sf_block(params[0]);
    let halation = max(params[1], 0.0);
    let hal_on = params[2] > 0.5;
    if hal_on && halation > 1.0e-4 {
        let uv = sf_uv(pixel, frame.outputSize);
        let hal_blur = max(g4_bilinear(hal_tex, regions[1], uv).rgb, vec3<f32>(0.0));
        let a_tot = sf_vec3(block + SF_F_HAL_STR) * halation;
        e = (e + a_tot * hal_blur) / (vec3<f32>(1.0) + a_tot);
    }

    // Use log10(x) = log2(x) * log10(2) and pass source alpha to the finish step.
    let log_raw = log2(max(e, vec3<f32>(0.0)) + vec3<f32>(1.0e-10)) * 0.3010299956639812;
    textureStore(outputTexture, pixel, vec4<f32>(log_raw, raw_sample.a));
}
