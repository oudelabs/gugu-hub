/*
 * SPDX-License-Identifier: MIT
 *
 * Smart Collage prepare (WASM):
 * Computes output canvas dimensions, affine mapping for the primary input photo,
 * and exact pixel rectangles for 1..9 active photos across 6 adaptive layouts.
 */
#define NL_HEAP_BYTES 2048
#include "g4_node.h"

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

enum {
    LAYOUT_SMART_GRID = 0,
    LAYOUT_HERO_LEFT  = 1,
    LAYOUT_HERO_TOP   = 2,
    LAYOUT_STRIP_H    = 3,
    LAYOUT_STRIP_V    = 4,
    LAYOUT_MOSAIC     = 5
};

enum {
    ASPECT_AUTO = 0,
    ASPECT_1_1  = 1,
    ASPECT_4_5  = 2,
    ASPECT_3_4  = 3,
    ASPECT_4_3  = 4,
    ASPECT_9_16 = 5,
    ASPECT_16_9 = 6
};

typedef struct {
    float x, y, w, h;
} Rect;

static float fminf_s(float a, float b) { return a < b ? a : b; }
static float fmaxf_s(float a, float b) { return a > b ? a : b; }
static float clampf_s(float v, float lo, float hi) { return fminf_s(hi, fmaxf_s(lo, v)); }
static float round_px(float v) { return __builtin_floorf(v + 0.5f); }

static void split_cols(Rect area, const float *weights, int count, float gap, Rect *out) {
    float total_w = 0.0f;
    for (int i = 0; i < count; ++i) total_w += weights[i];
    if (total_w <= 0.0f) total_w = 1.0f;
    float usable = area.w - gap * (float)(count - 1);
    if (usable < (float)count) {
        gap = fmaxf_s(0.0f, (area.w - (float)count) / (float)fmaxf_s(1.0f, (float)(count - 1)));
        usable = area.w - gap * (float)(count - 1);
    }
    float cursor = area.x;
    for (int i = 0; i < count; ++i) {
        float w = (i == count - 1) ? (area.x + area.w - cursor) : (usable * (weights[i] / total_w));
        out[i] = (Rect){ cursor, area.y, fmaxf_s(1.0f, w), fmaxf_s(1.0f, area.h) };
        cursor += w + gap;
    }
}

static void split_rows(Rect area, const float *weights, int count, float gap, Rect *out) {
    float total_w = 0.0f;
    for (int i = 0; i < count; ++i) total_w += weights[i];
    if (total_w <= 0.0f) total_w = 1.0f;
    float usable = area.h - gap * (float)(count - 1);
    if (usable < (float)count) {
        gap = fmaxf_s(0.0f, (area.h - (float)count) / (float)fmaxf_s(1.0f, (float)(count - 1)));
        usable = area.h - gap * (float)(count - 1);
    }
    float cursor = area.y;
    for (int i = 0; i < count; ++i) {
        float h = (i == count - 1) ? (area.y + area.h - cursor) : (usable * (weights[i] / total_w));
        out[i] = (Rect){ area.x, cursor, fmaxf_s(1.0f, area.w), fmaxf_s(1.0f, h) };
        cursor += h + gap;
    }
}

static void split_equal_cols(Rect area, int count, float gap, Rect *out) {
    float w[9];
    for (int i = 0; i < count; ++i) w[i] = 1.0f;
    split_cols(area, w, count, gap, out);
}

static void split_equal_rows(Rect area, int count, float gap, Rect *out) {
    float w[9];
    for (int i = 0; i < count; ++i) w[i] = 1.0f;
    split_rows(area, w, count, gap, out);
}

/* Fill rows with explicit per-row column counts. */
static void layout_row_counts(Rect area, const int *counts, int num_rows, float gap, Rect *cells) {
    float rw[9];
    for (int r = 0; r < num_rows; ++r) rw[r] = 1.0f;
    Rect rows[9];
    split_rows(area, rw, num_rows, gap, rows);
    int idx = 0;
    for (int r = 0; r < num_rows; ++r) {
        split_equal_cols(rows[r], counts[r], gap, &cells[idx]);
        idx += counts[r];
    }
}

/* Fill a grid of N items inside area, adapting orientation to area's aspect ratio. */
static void layout_smart_grid(Rect area, int n, float gap, Rect *cells) {
    int landscape = area.w >= area.h * 1.05f;
    switch (n) {
    case 1:
        cells[0] = area;
        return;
    case 2:
        if (landscape) split_equal_cols(area, 2, gap, cells);
        else split_equal_rows(area, 2, gap, cells);
        return;
    case 3:
        if (landscape) {
            float cw[2] = { 0.56f, 0.44f };
            Rect cols[2];
            split_cols(area, cw, 2, gap, cols);
            cells[0] = cols[0];
            split_equal_rows(cols[1], 2, gap, &cells[1]);
        } else {
            float rw[2] = { 0.56f, 0.44f };
            Rect rows[2];
            split_rows(area, rw, 2, gap, rows);
            cells[0] = rows[0];
            split_equal_cols(rows[1], 2, gap, &cells[1]);
        }
        return;
    case 4: {
        int rc[2] = { 2, 2 };
        layout_row_counts(area, rc, 2, gap, cells);
        return;
    }
    case 5:
        if (landscape) {
            float rw[2] = { 0.54f, 0.46f };
            Rect rows[2];
            split_rows(area, rw, 2, gap, rows);
            split_equal_cols(rows[0], 2, gap, &cells[0]);
            split_equal_cols(rows[1], 3, gap, &cells[2]);
        } else {
            float rw[2] = { 0.48f, 0.52f };
            Rect rows[2];
            split_rows(area, rw, 2, gap, rows);
            split_equal_cols(rows[0], 2, gap, &cells[0]);
            split_equal_cols(rows[1], 3, gap, &cells[2]);
        }
        return;
    case 6:
        if (landscape) {
            int rc[2] = { 3, 3 };
            layout_row_counts(area, rc, 2, gap, cells);
        } else {
            int rc[3] = { 2, 2, 2 };
            layout_row_counts(area, rc, 3, gap, cells);
        }
        return;
    case 7: {
        int rc[3] = { 2, 3, 2 };
        layout_row_counts(area, rc, 3, gap, cells);
        return;
    }
    case 8:
        if (landscape) {
            int rc[2] = { 4, 4 };
            layout_row_counts(area, rc, 2, gap, cells);
        } else {
            int rc[3] = { 2, 3, 3 };
            layout_row_counts(area, rc, 3, gap, cells);
        }
        return;
    default: {
        int rc[3] = { 3, 3, 3 };
        layout_row_counts(area, rc, 3, gap, cells);
        return;
    }
    }
}

static void layout_hero_left(Rect area, int n, float hero, float gap, Rect *cells) {
    if (n == 1) {
        cells[0] = area;
        return;
    }
    float cw[2] = { hero, 1.0f - hero };
    Rect cols[2];
    split_cols(area, cw, 2, gap, cols);
    cells[0] = cols[0];
    int rem = n - 1;
    if (rem <= 3) {
        split_equal_rows(cols[1], rem, gap, &cells[1]);
    } else if (rem == 4) {
        int rc[2] = { 2, 2 };
        layout_row_counts(cols[1], rc, 2, gap, &cells[1]);
    } else if (rem == 5) {
        int rc[3] = { 2, 2, 1 };
        layout_row_counts(cols[1], rc, 3, gap, &cells[1]);
    } else if (rem == 6) {
        int rc[3] = { 2, 2, 2 };
        layout_row_counts(cols[1], rc, 3, gap, &cells[1]);
    } else if (rem == 7) {
        int rc[4] = { 2, 2, 2, 1 };
        layout_row_counts(cols[1], rc, 4, gap, &cells[1]);
    } else {
        int rc[4] = { 2, 2, 2, 2 };
        layout_row_counts(cols[1], rc, 4, gap, &cells[1]);
    }
}

static void layout_hero_top(Rect area, int n, float hero, float gap, Rect *cells) {
    if (n == 1) {
        cells[0] = area;
        return;
    }
    float rw[2] = { hero, 1.0f - hero };
    Rect rows[2];
    split_rows(area, rw, 2, gap, rows);
    cells[0] = rows[0];
    int rem = n - 1;
    if (rem <= 3) {
        split_equal_cols(rows[1], rem, gap, &cells[1]);
    } else if (rem == 4) {
        int rc[2] = { 2, 2 };
        layout_row_counts(rows[1], rc, 2, gap, &cells[1]);
    } else if (rem == 5) {
        int rc[2] = { 2, 3 };
        layout_row_counts(rows[1], rc, 2, gap, &cells[1]);
    } else if (rem == 6) {
        int rc[2] = { 3, 3 };
        layout_row_counts(rows[1], rc, 2, gap, &cells[1]);
    } else if (rem == 7) {
        int rc[2] = { 3, 4 };
        layout_row_counts(rows[1], rc, 2, gap, &cells[1]);
    } else {
        int rc[2] = { 4, 4 };
        layout_row_counts(rows[1], rc, 2, gap, &cells[1]);
    }
}

static void layout_mosaic(Rect area, int n, float hero, float gap, Rect *cells) {
    float a = hero;
    float b = 1.0f - hero;
    switch (n) {
    case 1:
        cells[0] = area;
        return;
    case 2: {
        float w[2] = { a, b };
        split_cols(area, w, 2, gap, cells);
        return;
    }
    case 3: {
        float rw[2] = { 0.56f, 0.44f };
        Rect rows[2];
        split_rows(area, rw, 2, gap, rows);
        float cw[2] = { a, b };
        split_cols(rows[0], cw, 2, gap, &cells[0]);
        cells[2] = rows[1];
        return;
    }
    case 4: {
        Rect rows[2];
        split_equal_rows(area, 2, gap, rows);
        float w0[2] = { a, b };
        float w1[2] = { b, a };
        split_cols(rows[0], w0, 2, gap, &cells[0]);
        split_cols(rows[1], w1, 2, gap, &cells[2]);
        return;
    }
    case 5: {
        float rw[2] = { 0.54f, 0.46f };
        Rect rows[2];
        split_rows(area, rw, 2, gap, rows);
        float w0[2] = { a, b };
        split_cols(rows[0], w0, 2, gap, &cells[0]);
        float w1[3] = { b, a * 0.6f, b };
        split_cols(rows[1], w1, 3, gap, &cells[2]);
        return;
    }
    case 6: {
        Rect rows[3];
        split_equal_rows(area, 3, gap, rows);
        float w0[2] = { a, b };
        float w1[2] = { b, a };
        split_cols(rows[0], w0, 2, gap, &cells[0]);
        split_cols(rows[1], w1, 2, gap, &cells[2]);
        split_cols(rows[2], w0, 2, gap, &cells[4]);
        return;
    }
    case 7: {
        Rect rows[3];
        float rw[3] = { 0.35f, 0.30f, 0.35f };
        split_rows(area, rw, 3, gap, rows);
        float w0[2] = { a, b };
        float w2[2] = { b, a };
        split_cols(rows[0], w0, 2, gap, &cells[0]);
        split_equal_cols(rows[1], 3, gap, &cells[2]);
        split_cols(rows[2], w2, 2, gap, &cells[5]);
        return;
    }
    case 8: {
        Rect rows[3];
        float rw[3] = { 0.36f, 0.32f, 0.32f };
        split_rows(area, rw, 3, gap, rows);
        float w0[2] = { a, b };
        split_cols(rows[0], w0, 2, gap, &cells[0]);
        float w1[3] = { b, a * 0.55f, b };
        split_cols(rows[1], w1, 3, gap, &cells[2]);
        float w2[3] = { a * 0.55f, b, b };
        split_cols(rows[2], w2, 3, gap, &cells[5]);
        return;
    }
    default: {
        Rect rows[3];
        float rw[3] = { 0.36f, 0.32f, 0.32f };
        split_rows(area, rw, 3, gap, rows);
        float w0[3] = { a * 0.65f, b * 0.55f, b * 0.55f };
        float w1[3] = { b * 0.55f, a * 0.65f, b * 0.55f };
        float w2[3] = { b * 0.55f, b * 0.55f, a * 0.65f };
        split_cols(rows[0], w0, 3, gap, &cells[0]);
        split_cols(rows[1], w1, 3, gap, &cells[3]);
        split_cols(rows[2], w2, 3, gap, &cells[6]);
        return;
    }
    }
}

typedef struct {
    int p;
    int q;
} Ratio;

static Ratio resolve_canvas_ratio(int aspect_mode, int layout_mode, int count, float in_aspect) {
    switch (aspect_mode) {
    case ASPECT_1_1:  return (Ratio){ 1, 1 };
    case ASPECT_4_5:  return (Ratio){ 4, 5 };
    case ASPECT_3_4:  return (Ratio){ 3, 4 };
    case ASPECT_4_3:  return (Ratio){ 4, 3 };
    case ASPECT_9_16: return (Ratio){ 9, 16 };
    case ASPECT_16_9: return (Ratio){ 16, 9 };
    default: break;
    }
    /* ASPECT_AUTO: exact small-integer photography ratios so preview/photo share zero aspect drift. */
    if (count <= 1) {
        return (Ratio){ 0, 0 }; /* Match input dimensions directly */
    }
    if (layout_mode == LAYOUT_STRIP_H) {
        if (count == 2) return (Ratio){ 3, 2 };
        if (count == 3) return (Ratio){ 2, 1 };
        if (count == 4) return (Ratio){ 5, 2 };
        return (Ratio){ 3, 1 };
    }
    if (layout_mode == LAYOUT_STRIP_V) {
        if (count == 2) return (Ratio){ 2, 3 };
        if (count == 3) return (Ratio){ 1, 2 };
        if (count == 4) return (Ratio){ 2, 5 };
        return (Ratio){ 1, 3 };
    }
    if (layout_mode == LAYOUT_HERO_LEFT) {
        return (Ratio){ 4, 3 };
    }
    if (layout_mode == LAYOUT_HERO_TOP) {
        return (Ratio){ 4, 5 };
    }
    if (layout_mode == LAYOUT_MOSAIC) {
        return count == 2 ? (Ratio){ 1, 1 } : (Ratio){ 4, 5 };
    }
    /* LAYOUT_SMART_GRID */
    if (count == 2) return in_aspect >= 1.05f ? (Ratio){ 4, 5 } : (Ratio){ 4, 3 };
    if (count == 3) return in_aspect >= 1.05f ? (Ratio){ 4, 3 } : (Ratio){ 4, 5 };
    if (count == 4) {
        if (in_aspect >= 1.08f) return (Ratio){ 4, 3 };
        if (in_aspect <= 0.92f) return (Ratio){ 3, 4 };
        return (Ratio){ 1, 1 };
    }
    if (count == 5 || count == 6) return in_aspect >= 1.15f ? (Ratio){ 4, 3 } : (Ratio){ 4, 5 };
    return (Ratio){ 1, 1 };
}

/*
 * Parameters order (19 floats total):
 *  0..7:  photo_2 .. photo_9 selected flags (0 or 1)
 *  8:     layout (choice code 0..5)
 *  9:     aspect (choice code 0..6)
 * 10:     hero_ratio (40..75 %)
 * 11:     flip_layout (0 or 1)
 * 12:     first_photo (choice code 0..8)
 * 13:     fit_mode (0=cover, 1=contain)
 * 14:     gap (0..8 %)
 * 15:     margin (0..12 %)
 * 16..17: p1_focus (x, y in 0..1)
 * 18:     p1_zoom (1.0..2.5)
 *
 * Outputs (6 floats total):
 *  0..1:   canvas_w, canvas_h
 *  2..5:   content_x, content_y, content_w, content_h
 */
NL_STAGE(prepare) {
    const float in_w = nl_frame->inputSize[0];
    const float in_h = nl_frame->inputSize[1];
    const float lim_w = fminf_s(nl_frame->maximumOutputSize[0], 16384.0f);
    const float lim_h = fminf_s(nl_frame->maximumOutputSize[1], 16384.0f);

    if (!(in_w >= 1.0f && in_w <= 16384.0f && in_h >= 1.0f && in_h <= 16384.0f &&
          lim_w >= 1.0f && lim_h >= 1.0f)) {
        return 1;
    }

    int layout_mode = (int)nl_params[8];
    int aspect_mode = (int)nl_params[9];
    float hero = clampf_s(nl_params[10] * 0.01f, 0.40f, 0.75f);
    int flip_layout = nl_params[11] >= 0.5f ? 1 : 0;
    int first_photo = (int)nl_params[12];
    int fit_mode = (int)nl_params[13];
    float gap_pct = clampf_s(nl_params[14] * 0.01f, 0.0f, 0.08f);
    float margin_pct = clampf_s(nl_params[15] * 0.01f, 0.0f, 0.12f);
    float p1_fx = clampf_s(nl_params[16], 0.0f, 1.0f);
    float p1_fy = clampf_s(nl_params[17], 0.0f, 1.0f);
    float p1_zoom = clampf_s(nl_params[18], 1.0f, 2.5f);

    /* Collect active photos compactly (0 = input, 1..8 = photo_2..photo_9). */
    int active[9];
    int count = 0;
    active[count++] = 0;
    for (int i = 0; i < 8; ++i) {
        if (nl_params[i] >= 0.5f) {
            active[count++] = i + 1;
        }
    }

    /* Promote chosen first_photo to slot 0 if it is active. */
    if (first_photo > 0 && first_photo <= 8) {
        int found = -1;
        for (int i = 0; i < count; ++i) {
            if (active[i] == first_photo) { found = i; break; }
        }
        if (found > 0) {
            int chosen = active[found];
            for (int i = found; i > 0; --i) active[i] = active[i - 1];
            active[0] = chosen;
        }
    }

    const float in_aspect = in_w / in_h;
    const Ratio ratio = resolve_canvas_ratio(aspect_mode, layout_mode, count, in_aspect);

    float canvas_w, canvas_h;
    if (ratio.p == 0) {
        float k = fminf_s(1.0f, fminf_s(lim_w / in_w, lim_h / in_h));
        canvas_w = fminf_s(lim_w, fmaxf_s(1.0f, round_px(in_w * k)));
        canvas_h = fminf_s(lim_h, fmaxf_s(1.0f, round_px(in_h * k)));
    } else {
        float target_aspect = (float)ratio.p / (float)ratio.q;
        float area_side = __builtin_sqrtf(in_w * in_h);
        float boost = (count >= 4) ? 1.25f : (count >= 2 ? 1.12f : 1.0f);
        float base_side = area_side * boost;
        float req_w = base_side * __builtin_sqrtf(target_aspect);
        float req_h = base_side / __builtin_sqrtf(target_aspect);
        float k = fminf_s(1.0f, fminf_s(lim_w / req_w, lim_h / req_h));
        float max_mult = fminf_s(fminf_s(req_w * k, lim_w) / (float)ratio.p,
                                 fminf_s(req_h * k, lim_h) / (float)ratio.q);
        float mult = __builtin_floorf(max_mult);
        if (mult < 1.0f) {
            float k_fit = fminf_s(lim_w / (float)ratio.p, lim_h / (float)ratio.q);
            canvas_w = fminf_s(lim_w, fmaxf_s(1.0f, round_px((float)ratio.p * k_fit)));
            canvas_h = fminf_s(lim_h, fmaxf_s(1.0f, round_px((float)ratio.q * k_fit)));
        } else {
            canvas_w = mult * (float)ratio.p;
            canvas_h = mult * (float)ratio.q;
        }
    }

    float short_side = fminf_s(canvas_w, canvas_h);
    float m = margin_pct * short_side;
    if (m * 2.0f > canvas_w - 4.0f) m = fmaxf_s(0.0f, (canvas_w - 4.0f) * 0.5f);
    if (m * 2.0f > canvas_h - 4.0f) m = fmaxf_s(0.0f, (canvas_h - 4.0f) * 0.5f);
    float g = gap_pct * short_side;

    Rect work = { m, m, fmaxf_s(1.0f, canvas_w - 2.0f * m), fmaxf_s(1.0f, canvas_h - 2.0f * m) };
    Rect cells[9];
    for (int i = 0; i < 9; ++i) cells[i] = (Rect){ 0.0f, 0.0f, 0.0f, 0.0f };

    switch (layout_mode) {
    case LAYOUT_HERO_LEFT:
        layout_hero_left(work, count, hero, g, cells);
        break;
    case LAYOUT_HERO_TOP:
        layout_hero_top(work, count, hero, g, cells);
        break;
    case LAYOUT_STRIP_H:
        split_equal_cols(work, count, g, cells);
        break;
    case LAYOUT_STRIP_V:
        split_equal_rows(work, count, g, cells);
        break;
    case LAYOUT_MOSAIC:
        layout_mosaic(work, count, hero, g, cells);
        break;
    default:
        layout_smart_grid(work, count, g, cells);
        break;
    }

    if (flip_layout && count > 1) {
        if (layout_mode == LAYOUT_HERO_TOP || layout_mode == LAYOUT_STRIP_V) {
            for (int i = 0; i < count; ++i) {
                cells[i].y = work.y + work.h - (cells[i].y - work.y) - cells[i].h;
            }
        } else {
            for (int i = 0; i < count; ++i) {
                cells[i].x = work.x + work.w - (cells[i].x - work.x) - cells[i].w;
            }
        }
    }

    /* Compute exact affine content rectangle for input (src == 0). */
    int primary_slot = 0;
    for (int i = 0; i < count; ++i) {
        if (active[i] == 0) { primary_slot = i; break; }
    }
    Rect pcell = cells[primary_slot];
    float scale_x = pcell.w / in_w;
    float scale_y = pcell.h / in_h;
    float base_scale = (fit_mode == 0) ? fmaxf_s(scale_x, scale_y) : fminf_s(scale_x, scale_y);
    float s = base_scale * p1_zoom;
    float iw = fmaxf_s(1.0f, in_w * s);
    float ih = fmaxf_s(1.0f, in_h * s);

    float ix, iy;
    if (iw > pcell.w) {
        float min_x = pcell.x + pcell.w - iw;
        float max_x = pcell.x;
        float desired = pcell.x + 0.5f * pcell.w - p1_fx * iw;
        ix = clampf_s(desired, min_x, max_x);
    } else {
        ix = pcell.x + 0.5f * (pcell.w - iw);
    }
    if (ih > pcell.h) {
        float min_y = pcell.y + pcell.h - ih;
        float max_y = pcell.y;
        float desired = pcell.y + 0.5f * pcell.h - p1_fy * ih;
        iy = clampf_s(desired, min_y, max_y);
    } else {
        iy = pcell.y + 0.5f * (pcell.h - ih);
    }

/*
 * Outputs (6 floats total):
 *  0..1: canvas_w, canvas_h
 *  2..5: content_x, content_y, content_w, content_h
 */
    nl_output[0] = canvas_w;
    nl_output[1] = canvas_h;
    nl_output[2] = ix;
    nl_output[3] = iy;
    nl_output[4] = iw;
    nl_output[5] = ih;

    return 0;
}
