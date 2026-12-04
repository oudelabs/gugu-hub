// SPDX-License-Identifier: GPL-3.0-only
// Step 9：扣除 DIR 扩散抑制 -> 反解特性曲线 -> 物理银盐颗粒（零超越函数 3×3 高斯相关）-> 33³ 四面体印放与扫描。

@group(1) @binding(1) var log_tex: texture_2d<f32>;
@group(1) @binding(2) var dir_tex: texture_2d<f32>;

// 确定性 PCG 整数哈希 + Irwin-Hall(4) 近似正态（纯整数与加乘，0 次超越函数，跨平台与分块边界逐帧可复现）
fn sf_hash_u32(x: u32) -> u32 {
    let v = x * 747796405u + 2891336453u;
    let word = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (word >> 22u) ^ word;
}

// 从单次 32-bit 哈希拆分 4 个独立 8-bit 均匀数，求和归一化至均值 0、单位方差（分段三次平滑分布，支撑 [-3.46, +3.46]）。
fn sf_ih4_normal(h: u32) -> f32 {
    let s = f32(h & 255u) + f32((h >> 8u) & 255u) + f32((h >> 16u) & 255u) + f32(h >> 24u);
    return (s * (1.0 / 255.0) - 2.0) * 1.7320508;
}

// 在整图坐标的 3×3 邻域做 σ = 0.65 高斯滤波（权重和归一化，匹配上游单层颗粒 + grain.blur = 0.65 的物理 RMS）。
fn sf_correlated_noise_rgb(pixel: vec2<i32>, seed: u32) -> vec3<f32> {
    // 1D 高斯权重 (σ = 0.65)：center = 1.0, side = exp(-0.5 / 0.65^2) = 0.306220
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

    // 1. DIR 抑制后的最终胶片密度
    let log_raw_0 = log_raw - dir_blur;
    var cmy = sf_sample_curve(block, SF_F_CURVE0_OFFSET, log_raw_0);

    // 2. 物理银盐颗粒（上游薄化泊松模型的解析标准差 + σ = 0.65 染料云高斯相关）
    if grain_amt > 1.0e-4 {
        let d_max_curves = sf_vec3(block + SF_F_D_MAX);
        let d_min = sf_vec3(block + SF_F_GRAIN_DMIN);
        let unif = sf_vec3(block + SF_F_GRAIN_UNIF);
        let p_scale = sf_vec3(block + SF_F_GRAIN_SCALE);
        let area_um2 = sf_st(block + SF_F_GRAIN_AREA);

        // 按输入短边（px_um）对应的物理微米像素面积计算单像素颗粒数，使取景与成片保持同一物理尺度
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

    // 3. 33³ 四面体印放＋扫描到线性 Rec.2020（相纸／幻灯片片基上限位于 SDR 显示域）
    let out_rgb = max(sf_sample_print_scan(block, cmy), vec3<f32>(0.0));
    let alpha = max(log_sample.a, 0.0);
    textureStore(outputTexture, pixel, vec4<f32>(out_rgb * alpha, alpha));
}
