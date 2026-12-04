// SPDX-License-Identifier: MIT
// Final step: each output pixel receives its cell average, with hard cell edges. Parameters: block, origin_x, origin_y, cols, rows.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var cells: texture_2d<f32>;

@compute @workgroup_size(8, 8, 1)
fn px_paint(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<i32>(vec2<u32>(frame.outputOrigin) + id.xy);
    let cell = vec2<i32>(px_cell(pixel.x, params[1], params[0], u32(params[3])),
                         px_cell(pixel.y, params[2], params[0], u32(params[4])));
    textureStore(destination, vec2<u32>(pixel), g4_load(cells, regions[0], cell));
}
