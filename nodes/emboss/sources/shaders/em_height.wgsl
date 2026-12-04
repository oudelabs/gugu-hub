// SPDX-License-Identifier: MIT
// Step 1 (per pixel, height grid): box-filter the source to the grid and use perceptual luminance as height. Clamp superwhites to 1.
@group(0) @binding(2) var destination: texture_storage_2d<r32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn em_height(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let color = em_unpremultiply(em_box_downsample(source, regions[0], pixel, frame.outputSize));
    textureStore(destination, pixel, vec4<f32>(em_srgb_encode(clamp(em_luma(color.rgb), 0.0, 1.0)), 0.0, 0.0, 1.0));
}
