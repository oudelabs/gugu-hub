// SPDX-License-Identifier: GPL-3.0-only
// Step 2: box-downsample linear exposure to the halation grid. Output zero when hal_on is 0.

@group(1) @binding(1) var raw_tex: texture_2d<f32>;

fn sf_box_downsample(tex: texture_2d<f32>, region: G4Region, dst_pixel: vec2<u32>, dst_size: vec2<f32>) -> vec4<f32> {
    let safe_dst = max(dst_size, vec2<f32>(1.0));
    let src_size = max(region.wholeSize, vec2<f32>(1.0));
    let scale = src_size / safe_dst;
    let nx = clamp(i32(ceil(scale.x * 0.5)), 1, 8);
    let ny = clamp(i32(ceil(scale.y * 0.5)), 1, 8);
    let u0 = vec2<f32>(dst_pixel) / safe_dst;
    let du = vec2<f32>(1.0) / (safe_dst * vec2<f32>(f32(nx), f32(ny)));
    var acc = vec4<f32>(0.0);
    for (var j = 0; j < ny; j += 1) {
        for (var i = 0; i < nx; i += 1) {
            let uv = u0 + (vec2<f32>(f32(i), f32(j)) + vec2<f32>(0.5)) * du;
            acc += g4_bilinear(tex, region, uv);
        }
    }
    return acc / f32(nx * ny);
}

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
    let avg = sf_box_downsample(raw_tex, regions[0], pixel, frame.outputSize);
    textureStore(outputTexture, pixel, vec4<f32>(max(avg.rgb, vec3<f32>(0.0)), 1.0));
}
