// SPDX-License-Identifier: MIT
// Step 5 (per pixel, output size): derive normals from interpolated slope, shade the relief with one directional light, and multiply by source alpha.
// At 0 degrees the light points right; positive azimuth turns clockwise. Elevation is measured above the image plane.
// Brightness is 0.18 + 0.67 × diffuse / sin(elevation), then scaled by recess occlusion. A flat surface stays at 0.85.
// A small Blinn–Phong highlight suggests matte plaster or clay. Material alpha controls overlay opacity.
// Parameters: relief, light_angle, light_height, color.
@group(0) @binding(2) var destination: texture_storage_2d<rgba32float, write>;
@group(0) @binding(4) var linear_clamp: sampler;
@group(1) @binding(1) var source: texture_2d<f32>;
@group(1) @binding(2) var slope: texture_2d<f32>;

// Slope multiplier at unit relief and strength of recess occlusion.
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
    // Preserve the flat value (0.85) and shadows. Roll off bright slopes under grazing light to avoid hard clipping.
    let brightness = min(raw_brightness, 1.0) + 0.35 * excess / (excess + 0.35);
    let rgb = material * brightness + specular * occlusion;
    // Material alpha determines how much of the underlying image shows through, with 1 as full coverage.
    let straight = original.rgb / original.a;
    textureStore(destination, pixel, vec4<f32>(mix(straight, rgb, params[6]) * original.a, original.a));
}
