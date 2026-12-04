// SPDX-License-Identifier: MIT
// 第 5 步（逐像素，节点输出尺寸）：按插值后的斜率求法线，单一方向光照出材质色的浮雕，乘原 Alpha。
// 光源：方向角 0° 指向右、顺时针为正（画面 y 向下），高度角为光线与画面的夹角。
// 亮度 = 0.18 + 0.67 × 漫反射 / sin(高度角)（平面处恒为 0.85，低角度光让起伏更显），再乘凹陷遮蔽，
// 加少量 Blinn-Phong 高光（石膏、陶土一类的半哑光）；材质色的 Alpha 为盖在原画上的不透明度。
// 参数：relief、light_angle、light_height、color。
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(0) @binding(4) var linear_clamp: sampler;
@group(1) @binding(1) var source: texture_2d<f32>;
@group(1) @binding(2) var slope: texture_2d<f32>;

// 起伏 1 对应的斜率放大倍数，与凹陷遮蔽的强度。
const EM_RELIEF: f32 = 22.0;
const EM_CAVITY: f32 = 9.0;

@compute @workgroup_size(8, 8, 1)
fn em_shade(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let pixel = vec2<u32>(frame.outputOrigin) + id.xy;
    let original = g4_load(source, regions[0], vec2<i32>(pixel));
    if original.a <= 0.0 {
        textureStore(destination, pixel, original);
        return;
    }
    let relief = params[0] * EM_RELIEF;
    let azimuth = radians(params[1]);
    let elevation = radians(params[2]);
    let material = vec3<f32>(params[3], params[4], params[5]);

    let surface = textureSampleLevel(slope, linear_clamp, em_uv(pixel, frame.outputSize), 0.0);
    let normal = normalize(vec3<f32>(-relief * surface.xy, 1.0));
    let light = vec3<f32>(cos(elevation) * vec2<f32>(cos(azimuth), sin(azimuth)), sin(elevation));
    let diffuse = max(dot(normal, light), 0.0);
    let occlusion = 1.0 - 0.45 * clamp(surface.z * EM_CAVITY * params[0], 0.0, 1.0);
    let halfway = normalize(light + vec3<f32>(0.0, 0.0, 1.0));
    let specular = 0.08 * pow(max(dot(normal, halfway), 0.0), 24.0) * smoothstep(0.0, 0.15, params[0]);
    let raw_brightness = (0.18 + 0.67 * diffuse / sin(elevation)) * occlusion;
    let excess = max(raw_brightness - 1.0, 0.0);
    // 平面（0.85）与暗部不变；低高度角迎光极亮处做平滑肩部压缩，避免大面积硬截断发白。
    let brightness = min(raw_brightness, 1.0) + 0.35 * excess / (excess + 0.35);
    let rgb = material * brightness + specular * occlusion;
    // 材质色的 Alpha 为浮雕盖在原画上的不透明度（1 完全覆盖）。
    let straight = original.rgb / original.a;
    textureStore(destination, pixel, vec4<f32>(mix(straight, rgb, params[6]) * original.a, original.a));
}
