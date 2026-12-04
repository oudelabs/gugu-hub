// SPDX-License-Identifier: MIT
// Step 2 (per pixel, node output size): Timothy Lottes's public-domain CRT reconstruction from libretro crt-lottes.glsl.
// After warping the screen, sample five rows and seven columns: three narrow Gaussian rows form the scanline and five wide rows form the glow.
// Each virtual pixel has three RGB phosphor stripes. Integrate the Gaussian, scanline, and mask over each output pixel's footprint.
// This limits moiré near the viewfinder Nyquist frequency and approaches point sampling for full-size photos.
// Normalize the scanline and mask to unit mean. In highlights, widen each channel's beam and reduce mask modulation.
// For source values up to 1, the result peaks at no more than 1 without highlight clipping or hue shifts. The raster is linear Rec.709.
// Each channel represents its phosphor primary. Convert back to Rec.2020 on output.
// Parameters: amount, curvature, mask.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;
@group(1) @binding(2) var raster: texture_2d<f32>;

const CRT_LN2 = 0.6931471805599453;
const CRT_PI = 3.141592653589793;
// Gaussian hardness in exp2(hard·d²), from crt-lottes. Horizontal: -3 sharp, -1.5 glow. Vertical: -8 sharp, -2 glow.
const CRT_HARD_SCAN = -8.0;
const CRT_HARD_PIX = -3.0;
const CRT_HARD_BLOOM_SCAN = -2.0;
const CRT_HARD_BLOOM_PIX = -1.5;
// In the brightest areas, relax sharp scanline hardness to -2.0, about 0.2% above the mean. Glow weight is 0.15.
// Screen curvature uses the crt-lottes landscape defaults warpX 0.031 and warpY 0.041 when curvature = 1.
const CRT_WARP_LONG = 0.031;
const CRT_WARP_SHORT = 0.041;
// Dark and light phosphor mask levels from crt-lottes, maskDark and maskLight.
const CRT_MASK_DARK = 0.5;
const CRT_MASK_LIGHT = 1.5;
// Precompute from constants to avoid per-pixel square roots and exponentials.
const CRT_RATE_DARK = 5.545177444479562;
const CRT_RATE_BRIGHT = 1.386294361119891;
const CRT_SHARP_SHARE = 0.769230769230769;
const CRT_BLOOM_SHARE = 0.230769230769231;
const CRT_BLOOM_PEAK = 1.001618480583286;
const CRT_SCAN_PEAK = 1.261099922251266;

// Abramowitz–Stegun 7.1.26 approximation of erf, with absolute error below 1.5e-7.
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

// Average exp2(hard·x²) over an interval of width centered at distance, in virtual pixels.
// For very narrow intervals, use the midpoint to avoid cancellation. Relative error is about width²·abs(hard)·ln2 / 12.
fn crt_gaussian_average(distance: f32, hard: f32, width: f32) -> f32 {
    if width < 0.05 {
        return exp2(hard * distance * distance);
    }
    let a = sqrt(-hard * CRT_LN2);
    return 0.886226925452758 * (crt_erf((distance + 0.5 * width) * a) - crt_erf((distance - 0.5 * width) * a)) / (a * width);
}

// Same average with separate channel decay rates, rate = -hard·ln2 in exp(-rate·x²).
fn crt_gaussian_average3(distance: f32, rate: vec3<f32>, width: f32) -> vec3<f32> {
    if width < 0.05 {
        return exp(-rate * distance * distance);
    }
    let a = sqrt(rate);
    return 0.886226925452758 * (crt_erf3((distance + 0.5 * width) * a) - crt_erf3((distance - 0.5 * width) * a)) / (a * width);
}

// Average the periodic scanline sum Σₙ exp(-rate·(d+n)²) over the output footprint. Normalize by its mean √(π/rate).
// Poisson summation gives harmonics weighted by a box-filter sinc. At rate up to 8·ln2, omitted harmonics n ≥ 4 are below 1e-12.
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

// Glow scanlines use rate = 2·ln2. Harmonics n ≥ 2 are below 1e-12, so retain the first harmonic only.
fn crt_bloom_profile(distance: f32, width: f32) -> f32 {
    let angle = CRT_PI * width;
    var box = 1.0;
    if abs(angle) > 0.0001 {
        box = sin(angle) / angle;
    }
    return max(1.0 + 0.001618480583286 * (cos(2.0 * CRT_PI * distance) * box), 0.0);
}

// Cumulative mask coverage for the first stripe of width 1 in a three-subpixel period.
fn crt_grille_integral(x: f32) -> f32 {
    let cycle = floor(x / 3.0);
    return cycle + clamp(x - cycle * 3.0, 0.0, 1.0);
}

// Virtual pixel color was unpremultiplied in step 1. Outside the raster is black.
fn crt_fetch(cell: vec2<i32>, size: vec2<i32>) -> vec3<f32> {
    if any(cell < vec2<i32>(0)) || any(cell >= size) {
        return vec3<f32>(0.0);
    }
    return g4_load(raster, regions[1], cell).rgb;
}

// Apply the crt-lottes warp relative to the long edge so portrait and landscape have the same curvature.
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
    // Width in virtual pixels covered by one output pixel.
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
        // Sharp: five columns in the center row and three above and below. Glow: seven in the center three rows and five in each outer row.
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
            // Use standard scanline weights for the local color that controls the beam width.
            let litV = crt_gaussian_average(dy, CRT_HARD_SCAN, width.y);
            lit += rows[j + 1] * litV;
            litMass += litV;
        }
    }
    lit /= max(litMass, 0.000001);

    // Give scan and mask patterns unit mean. Mix sharp lines and glow by their crt-lottes energy ratio and divide the mask by its mean.
    let maskAmount = params[2];
    let meanMask = 1.0 + maskAmount * ((CRT_MASK_DARK + (CRT_MASK_LIGHT - CRT_MASK_DARK) / 3.0) - 1.0);
    let maskPeak = (1.0 + maskAmount * (CRT_MASK_LIGHT - 1.0)) / meanMask;

    // For channel c the pattern peaks at c·scanPeak·maskPeak. Above 1, reduce both modulations proportionally in log space.
    // The beam widens to peak scanPeak^keep and the mask fades, both becoming flat at c = 1. Shadows and midtones retain the original pattern.
    // Negative wide-gamut channels follow the dominant positive channel's beam width to avoid color shifts.
    let lit_peak = max(lit.x, max(lit.y, lit.z));
    let lit_ref = select(lit, vec3<f32>(lit_peak), lit < vec3<f32>(0.0));
    let keep = clamp(-log(max(lit_ref, vec3<f32>(0.000001))) / log(CRT_SCAN_PEAK * maskPeak), vec3<f32>(0.0), vec3<f32>(1.0));
    let sharpTarget = (pow(vec3<f32>(CRT_SCAN_PEAK), keep) - CRT_BLOOM_SHARE * CRT_BLOOM_PEAK) / CRT_SHARP_SHARE;
    // Solve for the decay rate from the first-harmonic peak, 1 + 2e^(-π²/rate).
    let rate = clamp(CRT_PI * CRT_PI / log(2.0 / max(sharpTarget - 1.0, vec3<f32>(0.000001))), vec3<f32>(CRT_RATE_BRIGHT), vec3<f32>(CRT_RATE_DARK));

    var sharp = vec3<f32>(0.0);
    var sharpMass = vec3<f32>(0.0);
    for (var j = -1; j <= 1; j += 1) {
        let sharpV = crt_gaussian_average3(d.y + f32(j), rate, width.y);
        sharp += rows[j + 1] * sharpV;
        sharpMass += sharpV;
    }
    // Use the local three or five rows for color and integrate the full periodic field for energy, even over multiple scanlines.
    sharp *= crt_scan_profile(d.y, rate, width.y) / max(sharpMass, vec3<f32>(0.000001));
    bloom *= crt_bloom_profile(d.y, width.y) / max(bloomMass, 0.000001);
    let scan = CRT_SHARP_SHARE * sharp + CRT_BLOOM_SHARE * bloom;

    // Integrate the three phosphor stripes over at least half a subpixel to avoid abrupt transitions.
    let stripe = position.x * 3.0;
    let footprint = max(0.5, width.x * 3.0);
    var grille = vec3<f32>(0.0);
    for (var i = 0; i < 3; i += 1) {
        let centre = stripe - f32(i) - 1.0;
        let coverage = (crt_grille_integral(centre + 0.5 * footprint) - crt_grille_integral(centre - 0.5 * footprint)) / footprint;
        grille[i] = CRT_MASK_DARK + (CRT_MASK_LIGHT - CRT_MASK_DARK) * coverage;
    }
    // As in crt-lottes, add glow to the scanlines, then multiply by the mask. Reduce mask modulation to fit the scan output's remaining headroom.
    // The mask retains unit mean independently of horizontal position, and bright stripes stay at or below 1.
    let mask = mix(vec3<f32>(1.0), grille, maskAmount) / meanMask;
    var depth = vec3<f32>(1.0);
    if maskPeak > 1.0 {
        let scan_peak = max(scan.x, max(scan.y, scan.z));
        let scan_ref = select(scan, vec3<f32>(scan_peak), scan < vec3<f32>(0.0));
        depth = clamp((1.0 / max(scan_ref, vec3<f32>(0.000001)) - 1.0) / (maskPeak - 1.0), vec3<f32>(0.0), vec3<f32>(1.0));
    }
    let rgb = crt_rec709_to_rec2020(scan * (1.0 + (mask - 1.0) * depth));
    // Antialias the screen edge in output pixels. The exterior is black.
    let edge = clamp(min(at, vec2<f32>(1.0) - at) * size + vec2<f32>(0.5), vec2<f32>(0.0), vec2<f32>(1.0));
    let screen = vec4<f32>(rgb * (edge.x * edge.y) * base.a, base.a);
    textureStore(destination, pixel, mix(base, screen, amount));
}
