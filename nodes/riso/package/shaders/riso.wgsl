// SPDX-License-Identifier: MIT
// Copyright (c) 2026 OUDE

// Convert between the linear image and the display colors used for ink coverage.
fn ink_unpremultiply(color: vec4<f32>) -> vec4<f32> {
    if color.a <= 0.0 {
        return vec4<f32>(0.0);
    }
    return vec4<f32>(color.rgb / color.a, color.a);
}

// The nonlinear branches have positive bases. Use base-2 intrinsics for the
// same sRGB exponents, keeping the linear toes and the original cutoffs.
fn ink_srgb_decode(value: f32) -> f32 {
    let x = abs(value);
    var y = x / 12.92;
    if x > 0.04045 {
        y = exp2(log2((x + 0.055) / 1.055) * 2.4);
    }
    return sign(value) * y;
}

fn ink_srgb_encode(value: f32) -> f32 {
    let x = abs(value);
    var y = x * 12.92;
    if x > 0.0031308 {
        y = 1.055 * exp2(log2(x) * (1.0 / 2.4)) - 0.055;
    }
    return sign(value) * y;
}

fn ink_srgb_decode3(rgb: vec3<f32>) -> vec3<f32> {
    return vec3<f32>(ink_srgb_decode(rgb.r), ink_srgb_decode(rgb.g), ink_srgb_decode(rgb.b));
}

fn ink_srgb_encode3(rgb: vec3<f32>) -> vec3<f32> {
    return vec3<f32>(ink_srgb_encode(rgb.r), ink_srgb_encode(rgb.g), ink_srgb_encode(rgb.b));
}

// Linear D65 matrices from ITU-R BT.2087.
fn ink_rec2020_to_rec709(rgb: vec3<f32>) -> vec3<f32> {
    return mat3x3<f32>(
        vec3<f32>(1.660491001525, -0.124550473829, -0.018150763632),
        vec3<f32>(-0.587641137907, 1.132899896972, -0.100578898110),
        vec3<f32>(-0.072849863618, -0.008349423143, 1.118729661742)) * rgb;
}

fn ink_rec709_to_rec2020(rgb: vec3<f32>) -> vec3<f32> {
    return mat3x3<f32>(
        vec3<f32>(0.627403895935, 0.069097289358, 0.016391438875),
        vec3<f32>(0.329283038378, 0.919540395075, 0.088013307877),
        vec3<f32>(0.043313065687, 0.011362315567, 0.895595253248)) * rgb;
}

// PCG RXS-M-XS permutation (Jarzynski and Olano, 2020).
// Fixed image coordinates keep grain stationary between frames.
fn ink_pcg(value: u32) -> u32 {
    let state = value * 747796405u + 2891336453u;
    let word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}

fn ink_hash(pixel: vec2<u32>, seed: u32, stream: u32) -> u32 {
    return ink_pcg(pixel.x ^ ink_pcg(pixel.y ^ ink_pcg(seed ^ ink_pcg(stream))));
}

fn ink_random01(pixel: vec2<u32>, seed: u32, stream: u32) -> f32 {
    return f32(ink_hash(pixel, seed, stream) >> 8u) / 16777216.0;
}

fn ink_value_noise(point: vec2<f32>, seed: u32) -> f32 {
    let cell = floor(point);
    let f = point - cell;
    let s = f * f * (vec2<f32>(3.0) - 2.0 * f);
    let base = vec2<i32>(cell);
    let a = ink_random01(bitcast<vec2<u32>>(base), seed, 0u);
    let b = ink_random01(bitcast<vec2<u32>>(base + vec2<i32>(1, 0)), seed, 0u);
    let c = ink_random01(bitcast<vec2<u32>>(base + vec2<i32>(0, 1)), seed, 0u);
    let d = ink_random01(bitcast<vec2<u32>>(base + vec2<i32>(1, 1)), seed, 0u);
    return mix(mix(a, b, s.x), mix(c, d, s.x), s.y);
}

@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(0) @binding(2) var destination: texture_storage_2d<rgba16float, write>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;
@group(1) @binding(1) var source: texture_2d<f32>;

const LUMA = vec3<f32>(0.24, 0.66, 0.10);

// Project the color difference off the neutral axis. The soft denominator
// keeps separation stable when both inks are gray or very similar.
fn ink_axis(a: vec3<f32>, b: vec3<f32>) -> vec3<f32> {
    let delta = b - a;
    let chroma = delta - dot(delta, vec3<f32>(1.0 / 3.0));
    return chroma * inverseSqrt(dot(chroma, chroma) + 0.045);
}

// Swatches are straight linear Rec.2020. Transparent dye transmits white light.
fn swatch(start: u32) -> vec3<f32> {
    let rgb = vec3<f32>(params[start], params[start + 1u], params[start + 2u]);
    let dye = ink_srgb_encode3(saturate(ink_rec2020_to_rec709(rgb)));
    return mix(vec3<f32>(1.0), dye, saturate(params[start + 3u]));
}

fn separate(sample_color: vec4<f32>, axis: vec3<f32>, difference: f32) -> vec2<f32> {
    let rgb = ink_srgb_encode3(saturate(ink_rec2020_to_rec709(ink_unpremultiply(sample_color).rgb)));
    // Change the slope at midgray while keeping the endpoints fixed.
    let x = 1.0 - 2.0 * dot(rgb, LUMA);
    let c = params[4];
    let dark = saturate(0.5 + 0.5 * x * c * inverseSqrt(1.0 + (c * c - 1.0) * x * x));
    if params[0] == 4.0 {
        return vec2<f32>(mix(dark, smoothstep(0.025, 0.975, dark), 0.50), 0.0);
    }
    // Limit hue bias. Leave the highlights open and bring shadows back to the key plate.
    let hue = dot(rgb, axis);
    let tint = hue * inverseSqrt(0.30 + hue * hue);
    let pos = max(vec2<f32>(tint, -tint), vec2<f32>(0.0));
    let neg = pos.yx;
    let separation = 1.0 - smoothstep(0.60, 1.0, dark);
    let key_tone = dark + separation * (0.34 * neg - 0.32 * pos);
    let cutoff = 0.91 - 0.045 * smoothstep(0.25, 0.65, abs(difference));
    let key = smoothstep(vec2<f32>(0.17), vec2<f32>(cutoff), key_tone);
    let accent = 0.65 * smoothstep(0.09, 0.46, dark)
        - 0.40 * smoothstep(0.41, 0.76, dark) + 0.64 * smoothstep(0.73, 1.0, dark);
    let highlight = smoothstep(vec2<f32>(0.045), vec2<f32>(0.64), dark + 0.19 * pos);
    let second = mix(vec2<f32>(accent), highlight, saturate(1.28 * pos)) * (1.0 - saturate(1.85 * neg));
    // Use the darker ink for edges. Crossfade roles without swapping plate positions.
    let coverage = mix(vec2<f32>(second.y, key.y), vec2<f32>(key.x, second.x),
                       smoothstep(-0.10, 0.10, difference));
    let bias = params[18] * 0.01;
    let gain = vec2<f32>(-bias, bias);
    return coverage + gain * coverage * (1.0 - coverage);
}

// Round dots meet at the midtone. Use the complementary area for paper holes
// in shadows and blend toward diamond area near the contact point.
fn dot_threshold(grid: vec2<f32>) -> f32 {
    let d = abs(fract(grid) - 0.5);
    let r = d.x + d.y;
    let a = min(r, 1.0 - r);
    let h = select(0.5 - d, d, r < 0.5);
    let area = mix(3.14159265 * dot(h, h), 2.0 * a * a, smoothstep(0.25, 0.5, a));
    return select(1.0 - area, area, r < 0.5);
}

// The screen and grain move with the plate. Paper fibers stay in image space.
fn plate(point: vec2<f32>, amount: f32, axis: vec2<f32>, pitch: f32,
         fiber: f32, stream: u32) -> f32 {
    let grid = vec2<f32>(dot(point, axis), dot(point, vec2<f32>(-axis.y, axis.x))) / pitch;
    let clump = ink_value_noise(grid * 4.3, stream + 97u) - 0.5;
    let grain = ink_random01(bitcast<vec2<u32>>(vec2<i32>(floor(point))), 41u, stream) - 0.5;
    let pressure = ink_value_noise(grid * 0.31, stream + 179u) - 0.5;
    let tooth = 0.42 * clump + 0.65 * grain + 0.18 * fiber;
    let edge = 4.0 * amount * (1.0 - amount);
    let wet = saturate(amount + edge * (0.020 + 0.075 * pressure + 0.16 * tooth));
    let threshold = dot_threshold(grid + vec2<f32>(clump, fiber) * 0.14);
    let width = min(0.48, 0.078 + 0.82 / pitch);
    let dots = smoothstep(threshold - width, threshold + width, wet);
    let scatter = smoothstep(0.19, 0.81, wet + 1.47 * tooth);
    let detail = smoothstep(1.8, 5.0, pitch);
    let pattern = mix(mix(wet, scatter, 0.43), mix(wet, dots, detail), params[1] * 0.01);
    let weight = smoothstep(0.0, 0.17, min(amount, 1.0 - amount));
    // Retain pinholes and pressure variations even in solid ink.
    let gaps = 0.16 * smoothstep(0.20, 0.47, -tooth) + 0.038 * (0.5 - pressure);
    return mix(wet, pattern, 0.84 * weight) * (1.0 - gaps);
}

@compute @workgroup_size(8, 8, 1)
fn print_inks(@builtin(global_invocation_id) invocation: vec3<u32>) {
    if any(invocation.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + invocation.xy;
    let base = g4_load(source, regions[0], vec2<i32>(pixel));
    if base.a <= 0.0 || params[5] == 0.0 {
        textureStore(destination, invocation.xy, base);
        return;
    }

    var ink_a = vec3<f32>(0.115, 0.265, 0.755);
    var ink_b = vec3<f32>(1.000, 0.218, 0.565);
    if params[0] == 1.0 {
        ink_a = vec3<f32>(0.025, 0.435, 0.475);
        ink_b = vec3<f32>(1.000, 0.395, 0.105);
    } else if params[0] == 2.0 {
        ink_a = vec3<f32>(0.125, 0.120, 0.160);
        ink_b = vec3<f32>(1.000, 0.785, 0.015);
    } else if params[0] >= 3.0 {
        ink_a = swatch(6u);
        ink_b = swatch(10u);
    }

    let short_edge = min(frame.inputSize.x, frame.inputSize.y);
    let pitch = short_edge / params[2];
    let p = vec2<f32>(pixel) + 0.5;
    let fiber = ink_value_noise(p * vec2<f32>(210.0, 840.0) / short_edge, 131u) - 0.5;
    let axis = ink_axis(ink_a, ink_b);
    let difference = dot(ink_b - ink_a, LUMA);
    // Allow one extra pixel for bilinear sampling within the declared 96 px radius.
    let offset = vec2<f32>(1.0, -0.46) * min(95.0, short_edge * params[3] * 0.00010);
    let local = separate(base, axis, difference);
    let key = plate(p, local.x, vec2<f32>(0.9659258, 0.2588190), pitch, fiber, 1u);
    var accent = 0.0;
    if params[0] != 4.0 {
        var second = local.y;
        if params[3] > 0.0 {
            let shifted = g4_bilinear(source, regions[0], (p - offset) / frame.inputSize);
            second = separate(shifted, axis, difference).y * saturate(shifted.a / base.a);
        }
        accent = plate(p - offset, second, vec2<f32>(0.9659258, -0.2588190), pitch, fiber, 2u);
    }
    let paper = saturate(swatch(14u) * (0.988 + fiber * 0.04));
    let print = paper * mix(vec3<f32>(1.0), ink_a, key) * mix(vec3<f32>(1.0), ink_b, accent);
    let result = ink_rec709_to_rec2020(ink_srgb_decode3(print)) * base.a;
    textureStore(destination, invocation.xy, vec4<f32>(mix(base.rgb, result, 0.01 * params[5]), base.a));
}
