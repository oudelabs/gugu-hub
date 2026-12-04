// SPDX-License-Identifier: GPL-3.0-only
// Steps 7 and 8: separable Gaussian on the DIR coupler grid. build.py substitutes AXIS and ENTRY.

@group(1) @binding(1) var src: texture_2d<f32>;

fn sf_gaussian_axis(tex: texture_2d<f32>, region: G4Region, center: vec2<i32>, axis: vec2<i32>, sigma: f32, radius: i32) -> vec4<f32> {
    let inv_2s2 = 0.5 / max(sigma * sigma, 1.0e-4);
    var acc = g4_load(tex, region, center);
    var wsum = 1.0;
    for (var k = 1; k <= radius; k += 1) {
        let fk = f32(k);
        let w = exp(-(fk * fk) * inv_2s2);
        let off = axis * k;
        acc += w * (g4_load(tex, region, center - off) + g4_load(tex, region, center + off));
        wsum += 2.0 * w;
    }
    return acc / wsum;
}

@compute @workgroup_size(16, 16, 1)
fn __ENTRY__(@builtin(global_invocation_id) gid: vec3<u32>) {
    let extent = vec2<u32>(frame.outputExtent);
    if gid.x >= extent.x || gid.y >= extent.y {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + gid.xy;
    let sigma = max(params[0], 0.1);
    let radius = clamp(i32(round(params[1])), 0, 12);
    if radius <= 0 {
        textureStore(outputTexture, pixel, g4_load(src, regions[0], vec2<i32>(pixel)));
        return;
    }
    let blurred = sf_gaussian_axis(src, regions[0], vec2<i32>(pixel), __AXIS__, sigma, radius);
    textureStore(outputTexture, pixel, vec4<f32>(blurred.rgb, 1.0));
}
