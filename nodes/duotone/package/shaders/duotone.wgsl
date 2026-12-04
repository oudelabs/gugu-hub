// SPDX-License-Identifier: MIT
// Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
//
// 纯 WGSL 零依赖参考节点：双色调（Duotone）。
// 不需要 WASM、不需要 LLVM/Clang，直接用 pack_g4.py --prepare 打包并用 preview_g4.py 预览。
//
// 绑定布局（见 docs/node-interface.md#绑定）：
//   @group(0) @binding(0) frame: G4Frame（由 ABI 布局文件定义）
//   @group(0) @binding(1) params: [amount, contrast, shadow.rgba (4), highlight.rgba (4)]
//   @group(0) @binding(2) outputTexture: 写入预乘线性 Rec.2020 RGBA Float32
//   @group(1) @binding(0) regions: array<G4Region>
//   @group(1) @binding(1) inputTexture: 节点输入（预乘线性 Rec.2020 RGBA Float32）

@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(0) @binding(2) var outputTexture: texture_storage_2d<rgba32float, write>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;
@group(1) @binding(1) var inputTexture: texture_2d<f32>;

// ITU-R BT.2020 线性亮度系数。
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

    // 将线性亮度映射到感知空间，叠加保端点平滑 S 曲线，再平方回线性权重，避免中间调发灰。
    let luma = clamp(dot(max(rgb, vec3<f32>(0.0)), DUO_LUMA_2020), 0.0, 1.0);
    let perceptual = pow(luma, 1.0 / 2.2);
    let smooth_s = perceptual * perceptual * (3.0 - 2.0 * perceptual);
    let toned = clamp(mix(perceptual, smooth_s, contrast * 2.0), 0.0, 1.0);

    let mapped = mix(shadow_rgb, highlight_rgb, toned * toned);
    let out_rgb = mix(rgb, mapped, amount);
    textureStore(outputTexture, dst, vec4<f32>(out_rgb * alpha, alpha));
}
