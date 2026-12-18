// SPDX-License-Identifier: MIT
// Smart Collage GPU compositor (WGSL, G4 Level 2).
// Keeps program.parameters well within the 64-parameter host limit (45 params)
// by computing the exact 1..9 cell rectangles in-shader identically to prepare.c.

@group(0) @binding(0) var<uniform> frame: G4Frame;
@group(0) @binding(1) var<storage, read> params: array<f32>;
@group(0) @binding(2) var outputTexture: texture_storage_2d<rgba16float, write>;
@group(0) @binding(4) var linearSampler: sampler;

@group(1) @binding(0) var<storage, read> regions: array<G4Region>;
@group(1) @binding(1) var inputTexture: texture_2d<f32>;

@group(2) @binding(0) var photo2Texture: texture_2d<f32>;
@group(2) @binding(1) var photo3Texture: texture_2d<f32>;
@group(2) @binding(2) var photo4Texture: texture_2d<f32>;
@group(2) @binding(3) var photo5Texture: texture_2d<f32>;
@group(2) @binding(4) var photo6Texture: texture_2d<f32>;
@group(2) @binding(5) var photo7Texture: texture_2d<f32>;
@group(2) @binding(6) var photo8Texture: texture_2d<f32>;
@group(2) @binding(7) var photo9Texture: texture_2d<f32>;

// Parameter layout in `params` (45 parameters -> 48 floats):
//   0:      layout (0..5)
//   1:      hero_ratio (40..75 %)
//   2:      flip_layout (0/1)
//   3:      first_photo (0..8)
//   4:      fit_mode (0=cover, 1=contain)
//   5:      gap (0..8 %)
//   6:      margin (0..12 %)
//   7:      corner_radius (0..25 %)
//   8..11:  background (r, g, b, a) linear Rec.2020 unpremultiplied
//  12..35:  for k=2..9: (pan_x [-100..100], pan_y [-100..100], zoom [1..2.5]) -> 3 floats each
//  36..43:  photo_2 .. photo_9 selected flags (0/1, emitted by runWhenUnselected)
//  44..47:  content_x, content_y, content_w, content_h

fn split_2_cols(area: vec4<f32>, w0: f32, w1: f32, gap_in: f32) -> array<vec4<f32>, 2> {
    let total = max(w0 + w1, 1e-5);
    var gap = gap_in;
    var usable = area.z - gap;
    if usable < 2.0 {
        gap = max(0.0, area.z - 2.0);
        usable = area.z - gap;
    }
    let a = max(1.0, usable * (w0 / total));
    let b = max(1.0, area.z - a - gap);
    return array<vec4<f32>, 2>(
        vec4<f32>(area.x, area.y, a, max(1.0, area.w)),
        vec4<f32>(area.x + a + gap, area.y, b, max(1.0, area.w))
    );
}

fn split_2_rows(area: vec4<f32>, w0: f32, w1: f32, gap_in: f32) -> array<vec4<f32>, 2> {
    let total = max(w0 + w1, 1e-5);
    var gap = gap_in;
    var usable = area.w - gap;
    if usable < 2.0 {
        gap = max(0.0, area.w - 2.0);
        usable = area.w - gap;
    }
    let a = max(1.0, usable * (w0 / total));
    let b = max(1.0, area.w - a - gap);
    return array<vec4<f32>, 2>(
        vec4<f32>(area.x, area.y, max(1.0, area.z), a),
        vec4<f32>(area.x, area.y + a + gap, max(1.0, area.z), b)
    );
}

fn split_3_cols(area: vec4<f32>, w0: f32, w1: f32, w2: f32, gap_in: f32) -> array<vec4<f32>, 3> {
    let total = max(w0 + w1 + w2, 1e-5);
    var gap = gap_in;
    var usable = area.z - 2.0 * gap;
    if usable < 3.0 {
        gap = max(0.0, (area.z - 3.0) * 0.5);
        usable = area.z - 2.0 * gap;
    }
    let a = max(1.0, usable * (w0 / total));
    let b = max(1.0, usable * (w1 / total));
    let c = max(1.0, area.z - a - b - 2.0 * gap);
    return array<vec4<f32>, 3>(
        vec4<f32>(area.x, area.y, a, max(1.0, area.w)),
        vec4<f32>(area.x + a + gap, area.y, b, max(1.0, area.w)),
        vec4<f32>(area.x + a + b + 2.0 * gap, area.y, c, max(1.0, area.w))
    );
}

fn split_3_rows(area: vec4<f32>, w0: f32, w1: f32, w2: f32, gap_in: f32) -> array<vec4<f32>, 3> {
    let total = max(w0 + w1 + w2, 1e-5);
    var gap = gap_in;
    var usable = area.w - 2.0 * gap;
    if usable < 3.0 {
        gap = max(0.0, (area.w - 3.0) * 0.5);
        usable = area.w - 2.0 * gap;
    }
    let a = max(1.0, usable * (w0 / total));
    let b = max(1.0, usable * (w1 / total));
    let c = max(1.0, area.w - a - b - 2.0 * gap);
    return array<vec4<f32>, 3>(
        vec4<f32>(area.x, area.y, max(1.0, area.z), a),
        vec4<f32>(area.x, area.y + a + gap, max(1.0, area.z), b),
        vec4<f32>(area.x, area.y + a + b + 2.0 * gap, max(1.0, area.z), c)
    );
}

fn equal_col(area: vec4<f32>, i: i32, count: i32, gap_in: f32) -> vec4<f32> {
    if count <= 1 {
        return area;
    }
    let cf = f32(count);
    var gap = gap_in;
    var usable = area.z - gap * (cf - 1.0);
    if usable < cf {
        gap = max(0.0, (area.z - cf) / (cf - 1.0));
        usable = area.z - gap * (cf - 1.0);
    }
    let step_w = usable / cf;
    let x0 = area.x + f32(i) * (step_w + gap);
    let w = select(step_w, area.x + area.z - x0, i == count - 1);
    return vec4<f32>(x0, area.y, max(1.0, w), max(1.0, area.w));
}

fn equal_row(area: vec4<f32>, i: i32, count: i32, gap_in: f32) -> vec4<f32> {
    if count <= 1 {
        return area;
    }
    let cf = f32(count);
    var gap = gap_in;
    var usable = area.w - gap * (cf - 1.0);
    if usable < cf {
        gap = max(0.0, (area.w - cf) / (cf - 1.0));
        usable = area.w - gap * (cf - 1.0);
    }
    let step_h = usable / cf;
    let y0 = area.y + f32(i) * (step_h + gap);
    let h = select(step_h, area.y + area.w - y0, i == count - 1);
    return vec4<f32>(area.x, y0, max(1.0, area.z), max(1.0, h));
}

fn fill_row_grid(area: vec4<f32>, r0: i32, r1: i32, r2: i32, r3: i32, num_rows: i32, gap: f32, start_idx: i32, out_cells: ptr<function, array<vec4<f32>, 9>>) {
    let counts = array<i32, 4>(r0, r1, r2, r3);
    var idx = start_idx;
    for (var r: i32 = 0; r < 4; r = r + 1) {
        if r >= num_rows {
            break;
        }
        let row_rect = equal_row(area, r, num_rows, gap);
        let c_cnt = counts[r];
        for (var c: i32 = 0; c < 4; c = c + 1) {
            if c >= c_cnt || idx >= 9 {
                break;
            }
            (*out_cells)[idx] = equal_col(row_rect, c, c_cnt, gap);
            idx = idx + 1;
        }
    }
}

fn compute_cells(work: vec4<f32>, count: i32, layout_mode: i32, hero: f32, gap: f32, flip_layout: bool) -> array<vec4<f32>, 9> {
    var cells = array<vec4<f32>, 9>(
        vec4<f32>(0.0), vec4<f32>(0.0), vec4<f32>(0.0),
        vec4<f32>(0.0), vec4<f32>(0.0), vec4<f32>(0.0),
        vec4<f32>(0.0), vec4<f32>(0.0), vec4<f32>(0.0)
    );
    if count <= 1 {
        cells[0] = work;
        return cells;
    }

    let landscape = work.z >= work.w * 1.05;
    let a = hero;
    let b = 1.0 - hero;

    if layout_mode == 1 {
        // hero-left
        let cols = split_2_cols(work, a, b, gap);
        cells[0] = cols[0];
        let rem = count - 1;
        if rem <= 3 {
            for (var i: i32 = 0; i < 3; i = i + 1) {
                if i >= rem { break; }
                cells[1 + i] = equal_row(cols[1], i, rem, gap);
            }
        } else if rem == 4 {
            fill_row_grid(cols[1], 2, 2, 0, 0, 2, gap, 1, &cells);
        } else if rem == 5 {
            fill_row_grid(cols[1], 2, 2, 1, 0, 3, gap, 1, &cells);
        } else if rem == 6 {
            fill_row_grid(cols[1], 2, 2, 2, 0, 3, gap, 1, &cells);
        } else if rem == 7 {
            fill_row_grid(cols[1], 2, 2, 2, 1, 4, gap, 1, &cells);
        } else {
            fill_row_grid(cols[1], 2, 2, 2, 2, 4, gap, 1, &cells);
        }
    } else if layout_mode == 2 {
        // hero-top
        let rows = split_2_rows(work, a, b, gap);
        cells[0] = rows[0];
        let rem = count - 1;
        if rem <= 3 {
            for (var i: i32 = 0; i < 3; i = i + 1) {
                if i >= rem { break; }
                cells[1 + i] = equal_col(rows[1], i, rem, gap);
            }
        } else if rem == 4 {
            fill_row_grid(rows[1], 2, 2, 0, 0, 2, gap, 1, &cells);
        } else if rem == 5 {
            fill_row_grid(rows[1], 2, 3, 0, 0, 2, gap, 1, &cells);
        } else if rem == 6 {
            fill_row_grid(rows[1], 3, 3, 0, 0, 2, gap, 1, &cells);
        } else if rem == 7 {
            fill_row_grid(rows[1], 3, 4, 0, 0, 2, gap, 1, &cells);
        } else {
            fill_row_grid(rows[1], 4, 4, 0, 0, 2, gap, 1, &cells);
        }
    } else if layout_mode == 3 {
        // strip-h
        for (var i: i32 = 0; i < 9; i = i + 1) {
            if i >= count { break; }
            cells[i] = equal_col(work, i, count, gap);
        }
    } else if layout_mode == 4 {
        // strip-v
        for (var i: i32 = 0; i < 9; i = i + 1) {
            if i >= count { break; }
            cells[i] = equal_row(work, i, count, gap);
        }
    } else if layout_mode == 5 {
        // mosaic
        if count == 2 {
            let c2 = split_2_cols(work, a, b, gap);
            cells[0] = c2[0];
            cells[1] = c2[1];
        } else if count == 3 {
            let r2 = split_2_rows(work, 0.56, 0.44, gap);
            let c2 = split_2_cols(r2[0], a, b, gap);
            cells[0] = c2[0];
            cells[1] = c2[1];
            cells[2] = r2[1];
        } else if count == 4 {
            let r0 = equal_row(work, 0, 2, gap);
            let r1 = equal_row(work, 1, 2, gap);
            let c0 = split_2_cols(r0, a, b, gap);
            let c1 = split_2_cols(r1, b, a, gap);
            cells[0] = c0[0]; cells[1] = c0[1];
            cells[2] = c1[0]; cells[3] = c1[1];
        } else if count == 5 {
            let r2 = split_2_rows(work, 0.54, 0.46, gap);
            let c0 = split_2_cols(r2[0], a, b, gap);
            let c1 = split_3_cols(r2[1], b, a * 0.6, b, gap);
            cells[0] = c0[0]; cells[1] = c0[1];
            cells[2] = c1[0]; cells[3] = c1[1]; cells[4] = c1[2];
        } else if count == 6 {
            let r0 = equal_row(work, 0, 3, gap);
            let r1 = equal_row(work, 1, 3, gap);
            let r2 = equal_row(work, 2, 3, gap);
            let c0 = split_2_cols(r0, a, b, gap);
            let c1 = split_2_cols(r1, b, a, gap);
            let c2 = split_2_cols(r2, a, b, gap);
            cells[0] = c0[0]; cells[1] = c0[1];
            cells[2] = c1[0]; cells[3] = c1[1];
            cells[4] = c2[0]; cells[5] = c2[1];
        } else if count == 7 {
            let rs = split_3_rows(work, 0.35, 0.30, 0.35, gap);
            let c0 = split_2_cols(rs[0], a, b, gap);
            let c2 = split_2_cols(rs[2], b, a, gap);
            cells[0] = c0[0]; cells[1] = c0[1];
            cells[2] = equal_col(rs[1], 0, 3, gap);
            cells[3] = equal_col(rs[1], 1, 3, gap);
            cells[4] = equal_col(rs[1], 2, 3, gap);
            cells[5] = c2[0]; cells[6] = c2[1];
        } else if count == 8 {
            let rs = split_3_rows(work, 0.36, 0.32, 0.32, gap);
            let c0 = split_2_cols(rs[0], a, b, gap);
            let c1 = split_3_cols(rs[1], b, a * 0.55, b, gap);
            let c2 = split_3_cols(rs[2], a * 0.55, b, b, gap);
            cells[0] = c0[0]; cells[1] = c0[1];
            cells[2] = c1[0]; cells[3] = c1[1]; cells[4] = c1[2];
            cells[5] = c2[0]; cells[6] = c2[1]; cells[7] = c2[2];
        } else {
            let rs = split_3_rows(work, 0.36, 0.32, 0.32, gap);
            let c0 = split_3_cols(rs[0], a * 0.65, b * 0.55, b * 0.55, gap);
            let c1 = split_3_cols(rs[1], b * 0.55, a * 0.65, b * 0.55, gap);
            let c2 = split_3_cols(rs[2], b * 0.55, b * 0.55, a * 0.65, gap);
            cells[0] = c0[0]; cells[1] = c0[1]; cells[2] = c0[2];
            cells[3] = c1[0]; cells[4] = c1[1]; cells[5] = c1[2];
            cells[6] = c2[0]; cells[7] = c2[1]; cells[8] = c2[2];
        }
    } else {
        // smart-grid
        if count == 2 {
            if landscape {
                cells[0] = equal_col(work, 0, 2, gap);
                cells[1] = equal_col(work, 1, 2, gap);
            } else {
                cells[0] = equal_row(work, 0, 2, gap);
                cells[1] = equal_row(work, 1, 2, gap);
            }
        } else if count == 3 {
            if landscape {
                let cols = split_2_cols(work, 0.56, 0.44, gap);
                cells[0] = cols[0];
                cells[1] = equal_row(cols[1], 0, 2, gap);
                cells[2] = equal_row(cols[1], 1, 2, gap);
            } else {
                let rows = split_2_rows(work, 0.56, 0.44, gap);
                cells[0] = rows[0];
                cells[1] = equal_col(rows[1], 0, 2, gap);
                cells[2] = equal_col(rows[1], 1, 2, gap);
            }
        } else if count == 4 {
            fill_row_grid(work, 2, 2, 0, 0, 2, gap, 0, &cells);
        } else if count == 5 {
            let rw0 = select(0.48, 0.54, landscape);
            let rw1 = 1.0 - rw0;
            let rows = split_2_rows(work, rw0, rw1, gap);
            cells[0] = equal_col(rows[0], 0, 2, gap);
            cells[1] = equal_col(rows[0], 1, 2, gap);
            cells[2] = equal_col(rows[1], 0, 3, gap);
            cells[3] = equal_col(rows[1], 1, 3, gap);
            cells[4] = equal_col(rows[1], 2, 3, gap);
        } else if count == 6 {
            if landscape {
                fill_row_grid(work, 3, 3, 0, 0, 2, gap, 0, &cells);
            } else {
                fill_row_grid(work, 2, 2, 2, 0, 3, gap, 0, &cells);
            }
        } else if count == 7 {
            fill_row_grid(work, 2, 3, 2, 0, 3, gap, 0, &cells);
        } else if count == 8 {
            if landscape {
                fill_row_grid(work, 4, 4, 0, 0, 2, gap, 0, &cells);
            } else {
                fill_row_grid(work, 2, 3, 3, 0, 3, gap, 0, &cells);
            }
        } else {
            fill_row_grid(work, 3, 3, 3, 0, 3, gap, 0, &cells);
        }
    }

    if flip_layout {
        let flip_v = (layout_mode == 2) || (layout_mode == 4);
        for (var i: i32 = 0; i < 9; i = i + 1) {
            if i >= count { break; }
            var c = cells[i];
            if flip_v {
                c.y = work.y + work.w - (c.y - work.y) - c.w;
            } else {
                c.x = work.x + work.z - (c.x - work.x) - c.z;
            }
            cells[i] = c;
        }
    }

    return cells;
}

fn rounded_box_sdf(p: vec2<f32>, half_size: vec2<f32>, radius: f32) -> f32 {
    let q = abs(p) - half_size + vec2<f32>(radius);
    return length(max(q, vec2<f32>(0.0))) + min(max(q.x, q.y), 0.0) - radius;
}

fn sample_photo_tex(src: i32, uv: vec2<f32>) -> vec4<f32> {
    switch src {
        case 1: { return textureSampleLevel(photo2Texture, linearSampler, uv, 0.0); }
        case 2: { return textureSampleLevel(photo3Texture, linearSampler, uv, 0.0); }
        case 3: { return textureSampleLevel(photo4Texture, linearSampler, uv, 0.0); }
        case 4: { return textureSampleLevel(photo5Texture, linearSampler, uv, 0.0); }
        case 5: { return textureSampleLevel(photo6Texture, linearSampler, uv, 0.0); }
        case 6: { return textureSampleLevel(photo7Texture, linearSampler, uv, 0.0); }
        case 7: { return textureSampleLevel(photo8Texture, linearSampler, uv, 0.0); }
        default: { return textureSampleLevel(photo9Texture, linearSampler, uv, 0.0); }
    }
}

fn photo_tex_size(src: i32) -> vec2<f32> {
    switch src {
        case 1: { return vec2<f32>(textureDimensions(photo2Texture)); }
        case 2: { return vec2<f32>(textureDimensions(photo3Texture)); }
        case 3: { return vec2<f32>(textureDimensions(photo4Texture)); }
        case 4: { return vec2<f32>(textureDimensions(photo5Texture)); }
        case 5: { return vec2<f32>(textureDimensions(photo6Texture)); }
        case 6: { return vec2<f32>(textureDimensions(photo7Texture)); }
        case 7: { return vec2<f32>(textureDimensions(photo8Texture)); }
        default: { return vec2<f32>(textureDimensions(photo9Texture)); }
    }
}

fn sample_input_filtered(px: vec2<f32>, content_origin: vec2<f32>, content_size: vec2<f32>) -> vec4<f32> {
    let inv_size = vec2<f32>(1.0) / max(content_size, vec2<f32>(1.0));
    let scale_down = max(regions[0].wholeSize.x * inv_size.x, regions[0].wholeSize.y * inv_size.y);
    if scale_down > 1.6 {
        let o0 = vec2<f32>(-0.375, -0.125);
        let o1 = vec2<f32>( 0.125, -0.375);
        let o2 = vec2<f32>( 0.375,  0.125);
        let o3 = vec2<f32>(-0.125,  0.375);
        let c0 = g4_bilinear(inputTexture, regions[0], (px + o0 - content_origin) * inv_size);
        let c1 = g4_bilinear(inputTexture, regions[0], (px + o1 - content_origin) * inv_size);
        let c2 = g4_bilinear(inputTexture, regions[0], (px + o2 - content_origin) * inv_size);
        let c3 = g4_bilinear(inputTexture, regions[0], (px + o3 - content_origin) * inv_size);
        return (c0 + c1 + c2 + c3) * 0.25;
    }
    return g4_bilinear(inputTexture, regions[0], (px - content_origin) * inv_size);
}

fn sample_material_filtered(src: i32, px: vec2<f32>, img_origin: vec2<f32>, img_size: vec2<f32>, tex_size: vec2<f32>) -> vec4<f32> {
    let inv_size = vec2<f32>(1.0) / max(img_size, vec2<f32>(1.0));
    let scale_down = max(tex_size.x * inv_size.x, tex_size.y * inv_size.y);
    if scale_down > 1.6 {
        let o0 = vec2<f32>(-0.375, -0.125);
        let o1 = vec2<f32>( 0.125, -0.375);
        let o2 = vec2<f32>( 0.375,  0.125);
        let o3 = vec2<f32>(-0.125,  0.375);
        let c0 = sample_photo_tex(src, (px + o0 - img_origin) * inv_size);
        let c1 = sample_photo_tex(src, (px + o1 - img_origin) * inv_size);
        let c2 = sample_photo_tex(src, (px + o2 - img_origin) * inv_size);
        let c3 = sample_photo_tex(src, (px + o3 - img_origin) * inv_size);
        return (c0 + c1 + c2 + c3) * 0.25;
    }
    return sample_photo_tex(src, (px - img_origin) * inv_size);
}

@compute @workgroup_size(8, 8, 1)
fn compose(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= vec2<u32>(frame.outputExtent)) {
        return;
    }
    let dst = vec2<u32>(frame.outputOrigin) + id.xy;
    let p = vec2<f32>(dst) + vec2<f32>(0.5);

    let layout_mode = i32(params[0] + 0.5);
    let hero = clamp(params[1] * 0.01, 0.40, 0.75);
    let flip_layout = params[2] >= 0.5;
    let first_photo = i32(params[3] + 0.5);
    let fit_mode = i32(params[4] + 0.5);
    let gap_pct = clamp(params[5] * 0.01, 0.0, 0.08);
    let margin_pct = clamp(params[6] * 0.01, 0.0, 0.12);
    let radius_pct = clamp(params[7] * 0.01, 0.0, 0.25);
    let bg_a = clamp(params[11], 0.0, 1.0);
    let bg = vec4<f32>(params[8] * bg_a, params[9] * bg_a, params[10] * bg_a, bg_a);

    // Collect active photos compactly (0 = input, 1..8 = photo_2..photo_9).
    var slots = array<i32, 9>(0, -1, -1, -1, -1, -1, -1, -1, -1);
    var count: i32 = 1;
    for (var i: i32 = 0; i < 8; i = i + 1) {
        if params[36 + i] >= 0.5 {
            slots[count] = i + 1;
            count = count + 1;
        }
    }
    if first_photo > 0 && first_photo <= 8 {
        var found: i32 = -1;
        for (var i: i32 = 0; i < 9; i = i + 1) {
            if i >= count { break; }
            if slots[i] == first_photo { found = i; break; }
        }
        if found > 0 {
            let chosen = slots[found];
            for (var i: i32 = found; i > 0; i = i - 1) {
                slots[i] = slots[i - 1];
            }
            slots[0] = chosen;
        }
    }

    let canvas_w = frame.outputSize.x;
    let canvas_h = frame.outputSize.y;
    let short_side = min(canvas_w, canvas_h);
    var m = margin_pct * short_side;
    if m * 2.0 > canvas_w - 4.0 { m = max(0.0, (canvas_w - 4.0) * 0.5); }
    if m * 2.0 > canvas_h - 4.0 { m = max(0.0, (canvas_h - 4.0) * 0.5); }
    let g = gap_pct * short_side;
    let work = vec4<f32>(m, m, max(1.0, canvas_w - 2.0 * m), max(1.0, canvas_h - 2.0 * m));

    let cells = compute_cells(work, count, layout_mode, hero, g, flip_layout);

    // A pixel on a shared edge can belong to multiple cells. Sum premultiplied
    // contributions and leave only the uncovered fraction to the background.
    var out_color = bg;
    var remaining = 1.0;

    for (var i: i32 = 0; i < 9; i = i + 1) {
        if i >= count {
            break;
        }
        let cell = cells[i];
        let cx = cell.x;
        let cy = cell.y;
        let cw = cell.z;
        let ch = cell.w;

        if p.x < cx - 1.5 || p.x > cx + cw + 1.5 || p.y < cy - 1.5 || p.y > cy + ch + 1.5 {
            continue;
        }

        let cell_center = vec2<f32>(cx + 0.5 * cw, cy + 0.5 * ch);
        let half_size = vec2<f32>(0.5 * cw, 0.5 * ch);
        let short_edge = min(cw, ch);
        let radius = min(0.5 * short_edge, radius_pct * short_edge);
        let sdf = rounded_box_sdf(p - cell_center, half_size, radius);
        let overlap = clamp(min(p + 0.5, cell.xy + cell.zw) - max(p - 0.5, cell.xy),
                            vec2<f32>(0.0), vec2<f32>(1.0));
        var cov = min(remaining, overlap.x * overlap.y);
        if radius > 0.0 {
            cov = min(cov, clamp(0.5 - sdf, 0.0, 1.0));
        }
        if cov <= 0.0 {
            continue;
        }

        let src = slots[i];
        var sample_col = bg;
        var inside_img = true;

        if src == 0 {
            let origin = vec2<f32>(params[44], params[45]);
            let size = vec2<f32>(params[46], params[47]);
            if fit_mode != 0 {
                let img_center = origin + 0.5 * size;
                let img_sdf = rounded_box_sdf(p - img_center, 0.5 * size, 0.0);
                let img_cov = clamp(0.5 - img_sdf, 0.0, 1.0);
                if img_cov <= 0.0 {
                    inside_img = false;
                } else {
                    let fg = sample_input_filtered(p, origin, size);
                    cov = min(cov, img_cov);
                    sample_col = fg;
                }
            } else {
                sample_col = sample_input_filtered(p, origin, size);
            }
        } else if src >= 1 && src <= 8 {
            let p_idx = 12 + (src - 1) * 3;
            let fx = clamp(0.5 + 0.5 * (params[p_idx + 0] * 0.01), 0.0, 1.0);
            let fy = clamp(0.5 + 0.5 * (params[p_idx + 1] * 0.01), 0.0, 1.0);
            let zoom = clamp(params[p_idx + 2], 1.0, 2.5);
            let tex_size = max(photo_tex_size(src), vec2<f32>(1.0));
            let sx = cw / tex_size.x;
            let sy = ch / tex_size.y;
            let base_scale = select(min(sx, sy), max(sx, sy), fit_mode == 0);
            let s = base_scale * zoom;
            let iw = max(1.0, tex_size.x * s);
            let ih = max(1.0, tex_size.y * s);

            var ix: f32;
            if iw > cw {
                ix = clamp(cx + 0.5 * cw - fx * iw, cx + cw - iw, cx);
            } else {
                ix = cx + 0.5 * (cw - iw);
            }
            var iy: f32;
            if ih > ch {
                iy = clamp(cy + 0.5 * ch - fy * ih, cy + ch - ih, cy);
            } else {
                iy = cy + 0.5 * (ch - ih);
            }

            let origin = vec2<f32>(ix, iy);
            let size = vec2<f32>(iw, ih);
            if fit_mode != 0 {
                let img_center = origin + 0.5 * size;
                let img_sdf = rounded_box_sdf(p - img_center, 0.5 * size, 0.0);
                let img_cov = clamp(0.5 - img_sdf, 0.0, 1.0);
                if img_cov <= 0.0 {
                    inside_img = false;
                } else {
                    let fg = sample_material_filtered(src, p, origin, size, tex_size);
                    cov = min(cov, img_cov);
                    sample_col = fg;
                }
            } else {
                sample_col = sample_material_filtered(src, p, origin, size, tex_size);
            }
        }

        if inside_img {
            out_color += (sample_col - bg * sample_col.a) * cov;
            remaining -= cov;
            if remaining <= 0.0 {
                break;
            }
        }
    }

    textureStore(outputTexture, dst, out_color);
}
