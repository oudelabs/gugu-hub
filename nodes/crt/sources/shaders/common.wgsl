// SPDX-License-Identifier: MIT
// Fixed bindings and self-contained color and coordinate helpers shared by all programs.
@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(1) @binding(0) var<storage, read> regions: array<G4Region>;

fn crt_uv(pixel: vec2<u32>, size: vec2<f32>) -> vec2<f32> {
    return (vec2<f32>(pixel) + vec2<f32>(0.5)) / size;
}

// Linear Rec.2020 to and from linear Rec.709 (D65, ITU-R BT.2087).
fn crt_rec2020_to_rec709(rgb: vec3<f32>) -> vec3<f32> {
    return mat3x3<f32>(
        vec3<f32>(1.660491001525, -0.124550473829, -0.018150763632),
        vec3<f32>(-0.587641137907, 1.132899896972, -0.100578898110),
        vec3<f32>(-0.072849863618, -0.008349423143, 1.118729661742)) * rgb;
}

fn crt_rec709_to_rec2020(rgb: vec3<f32>) -> vec3<f32> {
    return mat3x3<f32>(
        vec3<f32>(0.627403895935, 0.069097289358, 0.016391438875),
        vec3<f32>(0.329283038378, 0.919540395075, 0.088013307877),
        vec3<f32>(0.043313065687, 0.011362315567, 0.895595253248)) * rgb;
}
