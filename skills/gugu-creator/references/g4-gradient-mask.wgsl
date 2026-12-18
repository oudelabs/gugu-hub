// SPDX-License-Identifier: MIT
// Reference implementation for G4 mask controls (G4 Level 2).
// Uses node-input UV and dimensions. Angle is clockwise from the horizontal boundary.
const MASK_SHAPE_BAND: f32 = 0.0;
const MASK_SHAPE_RADIAL: f32 = 1.0;
const MASK_SHAPE_LINEAR: f32 = 2.0;

fn gradient_mask_weight(uv: vec2<f32>, input_size: vec2<f32>, center: vec2<f32>,
                           shape: f32, range_percent: f32, transition_percent: f32,
                           angle_degrees: f32, inverted: bool) -> f32 {
    let p = (uv - center) * input_size / min(input_size.x, input_size.y);
    var from_edge: f32;
    if shape == MASK_SHAPE_RADIAL {
        from_edge = length(p) - range_percent * 0.01;
    } else {
        let angle = radians(angle_degrees);
        let normal_distance = dot(p, vec2<f32>(-sin(angle), cos(angle)));
        if shape == MASK_SHAPE_BAND {
            from_edge = abs(normal_distance) - range_percent * 0.01;
        } else {
            from_edge = normal_distance;
        }
    }
    let feather = transition_percent * 0.01;
    var weight = select(0.0, 1.0, from_edge > 0.0);
    if from_edge > 0.0 && from_edge < feather {
        weight = smoothstep(0.0, 1.0, from_edge / feather);
    }
    return select(weight, 1.0 - weight, inverted);
}
