// SPDX-License-Identifier: GPL-3.0-only
// Steps 3 and 4: separable per-channel Gaussian on the halation grid. build.py substitutes AXIS and ENTRY.

@group(1) @binding(1) var src: texture_2d<f32>;

@compute @workgroup_size(16, 16, 1)
fn __ENTRY__(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    if params[0] < 0.5 {
        textureStore(outputTexture, pixel, vec4<f32>(0.0));
        return;
    }
    let radius = clamp(i32(round(params[4])), 0, 12);
    if radius <= 0 {
        textureStore(outputTexture, pixel, g4_load(src, regions[0], vec2<i32>(pixel)));
        return;
    }
    let sigmas = max(vec3<f32>(params[1], params[2], params[3]), vec3<f32>(0.1));
    let inv2s2 = vec3<f32>(0.5) / (sigmas * sigmas);
    let axis = __AXIS__;
    let p = vec2<i32>(pixel);

    var sum = g4_load(src, regions[0], p).rgb;
    var wsum = vec3<f32>(1.0);
    for (var i = 1; i <= radius; i += 1) {
        let fi = f32(i);
        let w = exp(-fi * fi * inv2s2);
        let a = g4_load(src, regions[0], p + axis * i).rgb;
        let b = g4_load(src, regions[0], p - axis * i).rgb;
        sum += (a + b) * w;
        wsum += 2.0 * w;
    }
    textureStore(outputTexture, pixel, vec4<f32>(sum / wsum, 1.0));
}
