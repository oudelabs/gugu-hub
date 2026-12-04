// SPDX-License-Identifier: MIT
// Step 4 (per pixel, height grid): compute the slope and recess depth of h = 0.45·fine + 0.55·coarse in reference-pixel units.
// A positive coarse-minus-fine difference marks recessed grooves and scores. Darken these like ambient occlusion.
@group(0) @binding(2) var destination: texture_storage_2d<rgba16float, write>;
@group(1) @binding(1) var height: texture_2d<f32>;

fn em_surface(p: vec2<i32>) -> vec2<f32> {
    return g4_load(height, regions[0], p).xy;
}

@compute @workgroup_size(8, 8, 1)
fn em_slope(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let p = vec2<i32>(pixel);
    let mixing = vec2<f32>(0.45, 0.55);
    let dx = dot(em_surface(p + vec2<i32>(1, 0)) - em_surface(p - vec2<i32>(1, 0)), mixing);
    let dy = dot(em_surface(p + vec2<i32>(0, 1)) - em_surface(p - vec2<i32>(0, 1)), mixing);
    let here = em_surface(p);
    let cells = em_cells(regions[0].wholeSize);
    textureStore(destination, pixel, vec4<f32>(0.5 * vec2<f32>(dx, dy) * cells, here.y - here.x, 1.0));
}
