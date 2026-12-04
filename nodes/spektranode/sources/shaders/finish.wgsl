// SPDX-License-Identifier: GPL-3.0-only
// Step 9: subtract DIR suppression, invert the characteristic curve, add correlated silver-halide grain, and apply the tetrahedral 33³ print/scan LUT.

@group(1) @binding(1) var log_tex: texture_2d<f32>;
@group(1) @binding(2) var dir_tex: texture_2d<f32>;

// Deterministic PCG hash and Irwin–Hall(4) normal approximation, stable across platforms and tiles without transcendental functions.
fn sf_hash_u32(x: u32) -> u32 {
    let v = x * 747796405u + 2891336453u;
    let word = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (word >> 22u) ^ word;
}

// Split a 32-bit hash into four uniform 8-bit samples and normalize their sum to zero mean and unit variance, with support [-3.46, +3.46].
fn sf_ih4_normal(h: u32) -> f32 {
    let s = f32(h & 255u) + f32((h >> 8u) & 255u) + f32((h >> 16u) & 255u) + f32(h >> 24u);
    return (s * (1.0 / 255.0) - 2.0) * 1.7320508;
}

// Gaussian-filter a 3×3 full-image neighborhood at sigma = 0.65 with normalized weights to match the upstream single-layer grain RMS.
fn sf_correlated_noise_rgb(pixel: vec2<i32>, seed: u32) -> vec3<f32> {
    // At sigma = 0.65, the 1D Gaussian center is 1.0 and the side weight exp(-0.5 / 0.65^2) is 0.306220.
    let side = 0.306220;
    let inv_sum = 1.0 / ((1.0 + 2.0 * side) * (1.0 + 2.0 * side));
    let seed_h = sf_hash_u32(seed ^ 0x517cc1b7u);
    var acc = vec3<f32>(0.0);
    for (var dy = -1; dy <= 1; dy += 1) {
        let wy = select(side, 1.0, dy == 0);
        let qy = bitcast<u32>(pixel.y + dy);
        let hy = sf_hash_u32(qy ^ seed_h);
        for (var dx = -1; dx <= 1; dx += 1) {
            let wx = select(side, 1.0, dx == 0);
            let qx = bitcast<u32>(pixel.x + dx);
            let hp = sf_hash_u32(qx ^ hy);
            let n = vec3<f32>(
                sf_ih4_normal(hp),
                sf_ih4_normal(sf_hash_u32(hp ^ 0x9e3779b9u)),
                sf_ih4_normal(sf_hash_u32(hp ^ 0x85ebca6bu)),
            );
            acc += (wx * wy) * n;
        }
    }
    return acc * inv_sum;
}

@compute @workgroup_size(16, 16, 1)
fn __ENTRY__(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    let p_i = vec2<i32>(pixel);
    let uv = sf_uv(pixel, frame.outputSize);

    let log_sample = g4_load(log_tex, regions[0], p_i);
    let log_raw = log_sample.rgb;
    let dir_blur = g4_bilinear(dir_tex, regions[1], uv).rgb;

    let block = sf_block(params[0]);
    let grain_amt = max(params[1], 0.0);
    let px_um = max(params[2], 0.5);

    // Film density after DIR suppression.
    let log_raw_0 = log_raw - dir_blur;
    var cmy = sf_sample_curve(block, SF_F_CURVE0_OFFSET, log_raw_0);

    // Silver-halide grain: use the upstream thinned Poisson model's analytic deviation and Gaussian dye-cloud correlation at sigma = 0.65.
    if grain_amt > 1.0e-4 {
        let d_max_curves = sf_vec3(block + SF_F_D_MAX);
        let d_min = sf_vec3(block + SF_F_GRAIN_DMIN);
        let unif = sf_vec3(block + SF_F_GRAIN_UNIF);
        let p_scale = sf_vec3(block + SF_F_GRAIN_SCALE);
        let area_um2 = sf_st(block + SF_F_GRAIN_AREA);

        // Use physical pixel area from px_um, derived from the input short edge, for consistent grain scale in viewfinder and final media.
        let px_area = px_um * px_um;
        let d_max_tot = d_max_curves + d_min;
        let d_eff = max(cmy + d_min, vec3<f32>(1.0e-5));
        let prob = clamp(d_eff / max(d_max_tot, vec3<f32>(1.0e-4)), vec3<f32>(1.0e-5), vec3<f32>(1.0 - 1.0e-5));
        let sat = max(vec3<f32>(1.0) - prob * unif, vec3<f32>(0.02));
        let n_particles = max(vec3<f32>(px_area) / (vec3<f32>(area_um2) * p_scale), vec3<f32>(1.0));
        let std_d = sqrt(d_max_tot * d_eff * sat / n_particles) * grain_amt;

        let noise = sf_correlated_noise_rgb(p_i, frame.seed);
        cmy = max(cmy + std_d * noise, -d_min);
    }

    // Tetrahedral 33³ print/scan transform to linear Rec.2020. Paper and slide highlights remain in the SDR display range.
    let out_rgb = max(sf_sample_print_scan(block, cmy), vec3<f32>(0.0));
    let alpha = max(log_sample.a, 0.0);
    textureStore(outputTexture, pixel, vec4<f32>(out_rgb * alpha, alpha));
}
