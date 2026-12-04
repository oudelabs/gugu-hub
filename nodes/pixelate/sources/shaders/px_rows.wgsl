// SPDX-License-Identifier: MIT
// Step 1: Write cols by input height, averaging the source pixels belonging to cell x on each row. Parameters: block, origin_x, cols.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn px_rows(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let span = px_span(pixel.x, params[1], params[0], u32(params[2]), i32(frame.inputSize.x));
    var sum = vec4<f32>(0.0);
    for (var x = span.x; x < span.y; x++) {
        sum += g4_load(source, regions[0], vec2<i32>(x, i32(pixel.y)));
    }
    textureStore(destination, pixel, px_mean(sum, span));
}
