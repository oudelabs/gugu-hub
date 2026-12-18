// SPDX-License-Identifier: MIT
// Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
//
// Duotone is a dependency-free reference node written in WGSL.
// Use pack_g4.py --prepare to package it and preview_g4.py to preview it.
//
// Binding layout (see the node runtime interface, Bindings):
//   @group(0) @binding(0) frame: G4Frame (defined by the ABI layout)
//   @group(0) @binding(1) params: [amount, contrast, shadow.rgba (4), highlight.rgba (4)]
//   @group(0) @binding(2) outputTexture: premultiplied linear Rec.2020 RGBA16Float storage, f32 arithmetic
//   @group(1) @binding(0) regions: array<G4Region>
//   @group(1) @binding(1) inputTexture: premultiplied linear Rec.2020 RGBA16Float storage, f32 arithmetic

@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(0) @binding(2) var outputTexture: texture_storage_2d<rgba16float, write>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;
@group(1) @binding(1) var inputTexture: texture_2d<f32>;

// ITU-R BT.2020 linear luminance coefficients.
const DUO_LUMA_2020 = vec3<f32>(0.2627, 0.6780, 0.0593);

@compute @workgroup_size(8, 8, 1)
fn duotone(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }

    let dst = vec2<u32>(frame.outputOrigin) + id.xy;
    let src = g4_load(inputTexture, regions[0], vec2<i32>(dst));
    let alpha = clamp(src.a, 0.0, 1.0);
    let rgb = select(vec3<f32>(0.0), src.rgb / alpha, alpha > 1e-6);

    let amount = clamp(params[0], 0.0, 1.0);
    let contrast = clamp(params[1], -0.5, 0.5);
    let shadow_rgb = vec3<f32>(params[2], params[3], params[4]);
    let highlight_rgb = vec3<f32>(params[6], params[7], params[8]);

    // Map luminance into a perceptual space, reshape it with an endpoint-preserving S-curve, then square it back to a linear weight.
    let luma = clamp(dot(max(rgb, vec3<f32>(0.0)), DUO_LUMA_2020), 0.0, 1.0);
    let perceptual = pow(luma, 1.0 / 2.2);
    let smooth_s = perceptual * perceptual * (3.0 - 2.0 * perceptual);
    let toned = clamp(mix(perceptual, smooth_s, contrast * 2.0), 0.0, 1.0);

    let mapped = mix(shadow_rgb, highlight_rgb, toned * toned);
    let out_rgb = mix(rgb, mapped, amount);
    textureStore(outputTexture, dst, vec4<f32>(out_rgb * alpha, alpha));
}
