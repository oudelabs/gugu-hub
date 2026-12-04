// SPDX-License-Identifier: GPL-3.0-only
// Step 6: for each covered source pixel, evaluate the nonlinear characteristic curve and DIR suppression, then box-average.
// Evaluate before averaging to avoid pulling sharp dark-to-light edges into the toe of the log exposure curve.

@group(1) @binding(1) var log_tex: texture_2d<f32>;

@compute @workgroup_size(16, 16, 1)
fn dir_down(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    let region = regions[0];
    let block = sf_block(params[0]);
    let is_positive = sf_st(block + SF_F_IS_POSITIVE) > 0.5;
    let d_max = sf_vec3(block + SF_F_D_MAX);
    let r0 = sf_vec3(block + SF_F_DIR_M);
    let r1 = sf_vec3(block + SF_F_DIR_M + 3u);
    let r2 = sf_vec3(block + SF_F_DIR_M + 6u);

    let safe_dst = max(frame.outputSize, vec2<f32>(1.0));
    let footprint = region.wholeSize / safe_dst;
    let taps = vec2<u32>(clamp(ceil(footprint), vec2<f32>(1.0), vec2<f32>(8.0)));
    let origin = (vec2<f32>(pixel) / safe_dst) * region.wholeSize;
    let step = footprint / vec2<f32>(taps);

    var inhib_sum = vec3<f32>(0.0);
    for (var j = 0u; j < taps.y; j += 1u) {
        for (var i = 0u; i < taps.x; i += 1u) {
            let p = vec2<i32>(floor(origin + (vec2<f32>(f32(i), f32(j)) + vec2<f32>(0.5)) * step));
            let log_raw = g4_load(log_tex, region, p).rgb;
            let d0 = sf_sample_curve(block, SF_F_CURVE_OFFSET, log_raw);
            let d_silver = select(d0, max(d_max - d0, vec3<f32>(0.0)), is_positive);
            inhib_sum += d_silver.x * r0 + d_silver.y * r1 + d_silver.z * r2;
        }
    }
    let inhib = inhib_sum / f32(taps.x * taps.y);
    textureStore(outputTexture, pixel, vec4<f32>(inhib, 1.0));
}
