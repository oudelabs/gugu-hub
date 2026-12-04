// SPDX-License-Identifier: MIT
// Step 2 (per pixel, height grid): horizontal Gaussian blur, with fine and coarse scales written into x and y.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var height: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn em_blur_x(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let sigma = em_sigma(regions[0].wholeSize);
    let result = em_gaussian_axis4(height, regions[0], vec2<i32>(pixel), vec2<i32>(1, 0), sigma,
                                    i32(ceil(3.0 * sigma.y)), true);
    textureStore(destination, pixel, vec4<f32>(result.xy, 0.0, 1.0));
}
