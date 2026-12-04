// SPDX-License-Identifier: MIT
// Step 2: Write cols by rows. All row segments in a column have equal width, so averaging their means gives the cell area average.
// Parameters: block, origin_y, rows.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var row_means: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn px_cells(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let span = px_span(pixel.y, params[1], params[0], u32(params[2]), i32(frame.inputSize.y));
    var sum = vec4<f32>(0.0);
    for (var y = span.x; y < span.y; y++) {
        sum += g4_load(row_means, regions[0], vec2<i32>(i32(pixel.x), y));
    }
    textureStore(destination, pixel, px_mean(sum, span));
}
