// SPDX-License-Identifier: MIT
// Step 3 (per pixel, height grid): vertical Gaussian blur at both scales from the previous step.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var blurred: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn em_blur_y(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let sigma = em_sigma(regions[0].wholeSize);
    let result = em_gaussian_axis4(blurred, regions[0], vec2<i32>(pixel), vec2<i32>(0, 1), sigma,
                                    i32(ceil(3.0 * sigma.y)), false);
    textureStore(destination, pixel, vec4<f32>(result.xy, 0.0, 1.0));
}
