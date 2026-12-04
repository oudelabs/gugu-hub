// SPDX-License-Identifier: MIT
// 第 1 步（逐像素，虚拟栅格尺寸）：把输入按面积平均到虚拟栅格，每个虚拟像素是输入上一块
// 输入宽/栅格宽 × 输入高/栅格高 的矩形，边缘像素按覆盖长度加权。在预乘线性 Rec.2020 中平均，
// Alpha 随之平均；使用处再反预乘。照片尺寸下每格几十像素，点采样会只取到其中一个像素而闪烁或出摩尔纹。
// 栅格存为线性 Rec.709：第 2 步的荧光栅格与扫描线按通道计算，子像素取 Rec.709 原色（接近 CRT 荧光粉，
// 落在 Display P3 与 sRGB 之内），通道不超过 1 时交付不越色域；Rec.709 之外的颜色为负值通道，原样参与线性运算。
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(1) @binding(1) var source: texture_2d<f32>;

// 每轴最多读取的像素数：栅格短边至少 120、输入边长至多 16384，单格不超过 137 像素，另加两端的部分像素。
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
