// SPDX-License-Identifier: MIT
// 第 2 步（逐像素，节点输出尺寸）：Timothy Lottes 的 CRT 扫描重建（公共领域，libretro crt-lottes.glsl）。
// 屏幕弯曲后在虚拟栅格上取 5 行 × 7 列：3 行窄高斯为清晰扫描线，5 行宽高斯为辉光；
// RGB 荧光栅格每个虚拟像素 3 条。高斯权重、扫描线与栅格都按输出像素的覆盖宽度积分，
// 预览尺寸接近奈奎斯特时不产生摩尔纹，照片尺寸下与点采样一致。
// 扫描线与栅格都按均值为 1 归一，平均亮度与原图相同；亮处每个颜色通道的光束随亮度变宽、栅格随之变浅，
// 峰值不超过 1（原图不超过 1 时），亮部不截断、不偏色。虚拟栅格为线性 Rec.709（见第 1 步），
// 各通道即荧光粉原色，输出时换回 Rec.2020。
// 参数：amount、curvature、mask。
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;
@group(1) @binding(2) var raster: texture_2d<f32>;

const CRT_LN2 = 0.6931471805599453;
const CRT_PI = 3.141592653589793;
// 高斯陡度（exp2(hard·d²)），沿用 crt-lottes：横向清晰 -3、辉光 -1.5，纵向清晰扫描线 -8、辉光 -2。
const CRT_HARD_SCAN = -8.0;
const CRT_HARD_PIX = -3.0;
const CRT_HARD_BLOOM_SCAN = -2.0;
const CRT_HARD_BLOOM_PIX = -1.5;
// 最亮处清晰扫描线放宽到陡度 -2.0（峰值只比均值高约 0.2%，与辉光一样近乎平坦），辉光比例 0.15。
// 屏幕弯曲：crt-lottes 的默认参数 warpX 0.031、warpY 0.041（按横向画面写），curvature = 1 为原值。
const CRT_WARP_LONG = 0.031;
const CRT_WARP_SHORT = 0.041;
// 荧光栅格暗、亮两档（crt-lottes 的 maskDark、maskLight）。
const CRT_MASK_DARK = 0.5;
const CRT_MASK_LIGHT = 1.5;
// 由上述常量确定的编译期预计算量（避免每像素重复 sqrt / exp）。
const CRT_RATE_DARK = 5.545177444479562;
const CRT_RATE_BRIGHT = 1.386294361119891;
const CRT_SHARP_SHARE = 0.769230769230769;
const CRT_BLOOM_SHARE = 0.230769230769231;
const CRT_BLOOM_PEAK = 1.001618480583286;
const CRT_SCAN_PEAK = 1.261099922251266;

// erf 的 Abramowitz–Stegun 7.1.26 近似，绝对误差 < 1.5e-7。
fn crt_erf(x: f32) -> f32 {
    let a = abs(x);
    let t = 1.0 / (1.0 + 0.3275911 * a);
    let p = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t;
    return sign(x) * (1.0 - p * exp(-a * a));
}

fn crt_erf3(x: vec3<f32>) -> vec3<f32> {
    let a = abs(x);
    let t = 1.0 / (1.0 + 0.3275911 * a);
    let p = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t;
    return sign(x) * (1.0 - p * exp(-a * a));
}

// exp2(hard·x²) 在以 distance 为中心、宽 width 的区间上的平均值（单位：虚拟像素）。
// 宽度很小时两个 erf 相减会丢失有效位，改用中点值（相对误差约 width²·|hard|·ln2 / 12）。
fn crt_gaussian_average(distance: f32, hard: f32, width: f32) -> f32 {
    if width < 0.05 {
        return exp2(hard * distance * distance);
    }
    let a = sqrt(-hard * CRT_LN2);
    return 0.886226925452758 * (crt_erf((distance + 0.5 * width) * a) - crt_erf((distance - 0.5 * width) * a)) / (a * width);
}

// 同上，按颜色通道各自的衰减率 rate = -hard·ln2（exp(-rate·x²)）。
fn crt_gaussian_average3(distance: f32, rate: vec3<f32>, width: f32) -> vec3<f32> {
    if width < 0.05 {
        return exp(-rate * distance * distance);
    }
    let a = sqrt(rate);
    return 0.886226925452758 * (crt_erf3((distance + 0.5 * width) * a) - crt_erf3((distance - 0.5 * width) * a)) / (a * width);
}

// 周期为 1 的扫描线强度 Σₙ exp(-rate·(d+n)²) 在输出像素宽度上的平均，按均值 √(π/rate) 归一（均值为 1）：
// 泊松求和后乘方波的 sinc。rate 不小于 -8·ln2 时省略的 n ≥ 4 谐波小于 1e-12；一个输出像素覆盖多条扫描线时趋于 1。
fn crt_scan_profile(distance: f32, rate: vec3<f32>, width: f32) -> vec3<f32> {
    var result = vec3<f32>(1.0);
    for (var n = 1; n <= 3; n += 1) {
        let k = f32(n);
        let angle = CRT_PI * k * width;
        var box = 1.0;
        if abs(angle) > 0.0001 {
            box = sin(angle) / angle;
        }
        result += 2.0 * exp(-CRT_PI * CRT_PI * k * k / rate) * (cos(2.0 * CRT_PI * k * distance) * box);
    }
    return max(result, vec3<f32>(0.0));
}

// 辉光扫描线（固定 rate = 2·ln2）：n ≥ 2 谐波小于 1e-12，仅需首项谐波。
fn crt_bloom_profile(distance: f32, width: f32) -> f32 {
    let angle = CRT_PI * width;
    var box = 1.0;
    if abs(angle) > 0.0001 {
        box = sin(angle) / angle;
    }
    return max(1.0 + 0.001618480583286 * (cos(2.0 * CRT_PI * distance) * box), 0.0);
}

// 栅格条纹的累积覆盖：周期 3 个子像素中第一个子像素宽 1。
fn crt_grille_integral(x: f32) -> f32 {
    let cycle = floor(x / 3.0);
    return cycle + clamp(x - cycle * 3.0, 0.0, 1.0);
}

// 虚拟像素颜色（已在第 1 步完成反预乘）；栅格之外为黑。
fn crt_fetch(cell: vec2<i32>, size: vec2<i32>) -> vec3<f32> {
    if any(cell < vec2<i32>(0)) || any(cell >= size) {
        return vec3<f32>(0.0);
    }
    return g4_load(raster, regions[1], cell).rgb;
}

// 屏幕弯曲：按长边写 crt-lottes 的式子，竖拍与横拍的弯曲形状相同。
fn crt_warp(uv: vec2<f32>, size: vec2<f32>, curvature: f32) -> vec2<f32> {
    let q = uv * 2.0 - 1.0;
    let landscape = size.x >= size.y;
    let warpX = select(CRT_WARP_SHORT, CRT_WARP_LONG, landscape) * curvature;
    let warpY = select(CRT_WARP_LONG, CRT_WARP_SHORT, landscape) * curvature;
    return q * vec2<f32>(1.0 + q.y * q.y * warpX, 1.0 + q.x * q.x * warpY) * 0.5 + 0.5;
}

@compute @workgroup_size(8, 8, 1)
fn crt_screen(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let base = g4_load(source, regions[0], vec2<i32>(pixel));
    let amount = params[0];
    if amount == 0.0 || base.a <= 0.0 {
        textureStore(destination, pixel, base);
        return;
    }
    let size = frame.outputSize;
    let grid = vec2<f32>(textureDimensions(raster));
    let at = crt_warp(crt_uv(pixel, size), size, params[1]);
    // 一个输出像素覆盖的虚拟像素宽度。
    let width = grid / size;
    let position = at * grid;
    let cell = vec2<i32>(floor(position));
    let d = vec2<f32>(0.5) - fract(position);

    var sharpH: array<f32, 7>;
    var bloomH: array<f32, 7>;
    for (var k = 0; k < 7; k += 1) {
        let dx = d.x + f32(k - 3);
        if k >= 1 && k <= 5 {
            sharpH[k] = crt_gaussian_average(dx, CRT_HARD_PIX, width.x);
        }
        bloomH[k] = crt_gaussian_average(dx, CRT_HARD_BLOOM_PIX, width.x);
    }
    let gridSize = vec2<i32>(grid);
    var rows: array<vec3<f32>, 3>;
    var bloom = vec3<f32>(0.0);
    var bloomMass = 0.0;
    var lit = vec3<f32>(0.0);
    var litMass = 0.0;
    for (var j = -2; j <= 2; j += 1) {
        // 清晰：中行 5 列、上下行 3 列；辉光：中间三行 7 列、外两行 5 列（crt-lottes 的 11 + 31 个采样）。
        let sharpRadius = select(1, 2, j == 0);
        let bloomRadius = select(3, 2, abs(j) == 2);
        var rowSharp = vec3<f32>(0.0);
        var rowBloom = vec3<f32>(0.0);
        var sharpWeight = 0.0;
        var bloomWeight = 0.0;
        for (var k = -3; k <= 3; k += 1) {
            if abs(k) > bloomRadius {
                continue;
            }
            let color = crt_fetch(cell + vec2<i32>(k, j), gridSize);
            rowBloom += color * bloomH[k + 3];
            bloomWeight += bloomH[k + 3];
            if abs(j) <= 1 && abs(k) <= sharpRadius {
                rowSharp += color * sharpH[k + 3];
                sharpWeight += sharpH[k + 3];
            }
        }
        let dy = d.y + f32(j);
        let bloomV = crt_gaussian_average(dy, CRT_HARD_BLOOM_SCAN, width.y);
        bloom += rowBloom / max(bloomWeight, 0.000001) * bloomV;
        bloomMass += bloomV;
        if abs(j) <= 1 {
            rows[j + 1] = rowSharp / max(sharpWeight, 0.000001);
            // 按标准扫描线加权的局部颜色，只用来决定光束宽度。
            let litV = crt_gaussian_average(dy, CRT_HARD_SCAN, width.y);
            lit += rows[j + 1] * litV;
            litMass += litV;
        }
    }
    lit /= max(litMass, 0.000001);

    // 扫描与栅格的图案都按均值 1 归一：清晰扫描线与辉光按 crt-lottes 的能量比例混合，栅格除以其均值。
    let maskAmount = params[2];
    let meanMask = 1.0 + maskAmount * ((CRT_MASK_DARK + (CRT_MASK_LIGHT - CRT_MASK_DARK) / 3.0) - 1.0);
    let maskPeak = (1.0 + maskAmount * (CRT_MASK_LIGHT - 1.0)) / meanMask;

    // 亮度自适应：颜色 c 的完整图案峰值为 c·scanPeak·maskPeak。超过 1 时按对数等比例收窄两者的起伏，
    // 扫描线变宽（峰值降到 scanPeak^keep）、栅格变浅，c = 1 时两者都趋于平坦；暗部与中间调保持 crt-lottes 原样。
    // 广色域负通道跟随主正通道的光束宽度，避免负通道满幅振荡产生色偏。
    let lit_peak = max(lit.x, max(lit.y, lit.z));
    let lit_ref = select(lit, vec3<f32>(lit_peak), lit < vec3<f32>(0.0));
    let keep = clamp(-log(max(lit_ref, vec3<f32>(0.000001))) / log(CRT_SCAN_PEAK * maskPeak), vec3<f32>(0.0), vec3<f32>(1.0));
    let sharpTarget = (pow(vec3<f32>(CRT_SCAN_PEAK), keep) - CRT_BLOOM_SHARE * CRT_BLOOM_PEAK) / CRT_SHARP_SHARE;
    // 峰值 1 + 2e^(-π²/rate)（首项谐波）反解衰减率。
    let rate = clamp(CRT_PI * CRT_PI / log(2.0 / max(sharpTarget - 1.0, vec3<f32>(0.000001))), vec3<f32>(CRT_RATE_BRIGHT), vec3<f32>(CRT_RATE_DARK));

    var sharp = vec3<f32>(0.0);
    var sharpMass = vec3<f32>(0.0);
    for (var j = -1; j <= 1; j += 1) {
        let sharpV = crt_gaussian_average3(d.y + f32(j), rate, width.y);
        sharp += rows[j + 1] * sharpV;
        sharpMass += sharpV;
    }
    // 颜色取自局部 3 行／5 行，扫描线的能量按完整周期场计算：一个输出像素覆盖多条扫描线时亮度仍正确。
    sharp *= crt_scan_profile(d.y, rate, width.y) / max(sharpMass, vec3<f32>(0.000001));
    bloom *= crt_bloom_profile(d.y, width.y) / max(bloomMass, 0.000001);
    let scan = CRT_SHARP_SHARE * sharp + CRT_BLOOM_SHARE * bloom;

    // 竖条荧光栅格：每个虚拟像素 3 个子像素，按输出像素宽度做方波积分（至少半个子像素，避免硬台阶）。
    let stripe = position.x * 3.0;
    let footprint = max(0.5, width.x * 3.0);
    var grille = vec3<f32>(0.0);
    for (var i = 0; i < 3; i += 1) {
        let centre = stripe - f32(i) - 1.0;
        let coverage = (crt_grille_integral(centre + 0.5 * footprint) - crt_grille_integral(centre - 0.5 * footprint)) / footprint;
        grille[i] = CRT_MASK_DARK + (CRT_MASK_LIGHT - CRT_MASK_DARK) * coverage;
    }
    // 与 crt-lottes 相同，辉光加到扫描线上之后整体乘荧光栅格。栅格起伏按本像素扫描输出剩下的余量收浅
    // （与横向位置无关，均值仍为 1），亮条处不超过 1。
    let mask = mix(vec3<f32>(1.0), grille, maskAmount) / meanMask;
    var depth = vec3<f32>(1.0);
    if maskPeak > 1.0 {
        let scan_peak = max(scan.x, max(scan.y, scan.z));
        let scan_ref = select(scan, vec3<f32>(scan_peak), scan < vec3<f32>(0.0));
        depth = clamp((1.0 / max(scan_ref, vec3<f32>(0.000001)) - 1.0) / (maskPeak - 1.0), vec3<f32>(0.0), vec3<f32>(1.0));
    }
    let rgb = crt_rec709_to_rec2020(scan * (1.0 + (mask - 1.0) * depth));
    // 屏幕边缘按输出像素抗锯齿，屏幕外为黑。
    let edge = clamp(min(at, vec2<f32>(1.0) - at) * size + vec2<f32>(0.5), vec2<f32>(0.0), vec2<f32>(1.0));
    let screen = vec4<f32>(rgb * (edge.x * edge.y) * base.a, base.a);
    textureStore(destination, pixel, mix(base, screen, amount));
}
