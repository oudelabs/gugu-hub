// SPDX-License-Identifier: MIT
// Step 1 (per pixel, virtual raster size): area-average the input into the virtual raster.
// Each virtual pixel covers an input rectangle scaled by the raster dimensions. Weight edge pixels by coverage.
// Average premultiplied linear Rec.2020 with alpha, then unpremultiply at use. Point sampling photo-sized inputs would flicker or produce moiré.
// Store the raster in linear Rec.709. Step 2 uses its channels as phosphors within Display P3 and sRGB.
// Values up to 1 stay in gamut. Preserve negative channels for colors outside Rec.709 in the linear operations.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;

// With raster short edge at least 120 and source edge at most 16384, each cell spans at most 137 pixels plus partial edge pixels.
const CRT_MAX_SPAN = 140;

@compute @workgroup_size(8, 8, 1)
fn crt_raster(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let cell = vec2<u32>(frame.outputOrigin) + id.xy;
    let footprint = frame.inputSize / frame.outputSize;
    let low = vec2<f32>(cell) * footprint;
    let high = low + footprint;
    let first = vec2<i32>(floor(low));
    let span = min(vec2<i32>(ceil(high)) - first, vec2<i32>(CRT_MAX_SPAN));
    var sum = vec4<f32>(0.0);
    for (var y = 0; y < span.y; y += 1) {
        let py = first.y + y;
        let wy = min(high.y, f32(py + 1)) - max(low.y, f32(py));
        var row = vec4<f32>(0.0);
        for (var x = 0; x < span.x; x += 1) {
            let px = first.x + x;
            let wx = min(high.x, f32(px + 1)) - max(low.x, f32(px));
            row += g4_load(source, regions[0], vec2<i32>(px, py)) * wx;
        }
        sum += row * wy;
    }
    let average = sum / (footprint.x * footprint.y);
    let rgb = select(vec3<f32>(0.0), crt_rec2020_to_rec709(average.rgb / average.a), average.a > 0.000001);
    textureStore(destination, cell, vec4<f32>(rgb, average.a));
}
