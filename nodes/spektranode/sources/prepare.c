/*
 * SPDX-License-Identifier: GPL-3.0-only
 * Spektranode 1.0.0 的 WASM prepare：
 * 根据选定胶卷、光晕开关与输入尺寸（按短边 = 35mm 画幅 24 mm 换算 pixel_size_um），
 * 推出光晕与 DIR 耦合剂扩散的等比降采样网格尺寸、网格上高斯 σ、截断半径与像素微米尺度。
 *
 * 仅绑定实际使用的 ["film", "halation"]，调节曝光与颗粒不触发 prepare 重算。
 * 用 -DSF_REALTIME 编译出取景实时计划用的 prepare_rt.wasm。
 */
#define NL_HEAP_BYTES 16384
#include "g4_node.h"
#include "stock_data.h"

#ifdef SF_REALTIME
#define SF_HAL_MAX_SIGMA_GRID 3.2f
#define SF_HAL_MIN_STRIDE 2
#define SF_DIR_MAX_SIGMA_GRID 3.0f
#define SF_DIR_MIN_STRIDE 2
#define SF_RADIUS_MULT 2.5f
#define SF_MAX_RADIUS 8
#else
#define SF_HAL_MAX_SIGMA_GRID 4.0f
#define SF_HAL_MIN_STRIDE 2
#define SF_DIR_MAX_SIGMA_GRID 4.0f
#define SF_DIR_MIN_STRIDE 2
#define SF_RADIUS_MULT 3.0f
#define SF_MAX_RADIUS 12
#endif

#define SF_MAX_GRID_DIM 4096

NL_EXPORT_FRAME
NL_EXPORT_PARAMS
NL_EXPORT_OUTPUT

static int sf_clamp_i(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
static float sf_maxf(float a, float b) { return a > b ? a : b; }
static int sf_ceil_pos(float x) {
    int i = (int)x;
    return (float)i < x ? i + 1 : i;
}

/*
 * 参数顺序（仅实际依赖项）：
 *   params[0] = film (choice code 0..SF_STOCK_COUNT-1)
 *   params[1] = halation (0..2)
 *
 * 输出顺序（共 12 个标量）：
 *   0: hal_on       (0 或 1)
 *   1: hal_gw       (光晕网格宽，1..4096)
 *   2: hal_gh       (光晕网格高，1..4096)
 *   3: hal_s0       (R 通道网格 σ)
 *   4: hal_s1       (G 通道网格 σ)
 *   5: hal_s2       (B 通道网格 σ)
 *   6: hal_r        (光晕高斯截断半径，0..SF_MAX_RADIUS)
 *   7: dir_gw       (DIR 网格宽，1..4096)
 *   8: dir_gh       (DIR 网格高，1..4096)
 *   9: dir_sigma    (DIR 网格 σ)
 *  10: dir_r        (DIR 高斯截断半径，0..SF_MAX_RADIUS)
 *  11: px_um        (pixel_size_um = 24000 / min(w, h))
 */
NL_STAGE(prepare) {
    if (!nl_frame || !nl_params || !nl_output) return 1;

    float raw_stock = nl_params[0];
    int stock = (raw_stock >= 0.0f) ? sf_clamp_i((int)(raw_stock + 0.5f), 0, SF_STOCK_COUNT - 1) : 0;
    float halation = nl_params[1];
    if (!(halation > 0.0f)) halation = 0.0f;

    float w = nl_frame->inputSize[0];
    float h = nl_frame->inputSize[1];
    if (!(w >= 1.0f)) w = 1.0f;
    if (!(h >= 1.0f)) h = 1.0f;
    float short_side = w < h ? w : h;
    float long_side = w > h ? w : h;
    float px_um = 24000.0f / short_side;

    /* 保证任意宽幅大图的降采样网格均等比且不超过 SF_MAX_GRID_DIM，避免各向异性模糊 */
    int dim_min_stride = sf_ceil_pos(long_side / (float)SF_MAX_GRID_DIM);
    if (dim_min_stride < 1) dim_min_stride = 1;

    const SFStockSpatial *sp = &SF_SPATIAL[stock];

    /* 1. 光晕网格（3 跳加权 [4/7, 2/7, 1/7] 对 [1, sqrt(2), sqrt(3)] 的等效标准差倍率为 1.244） */
    int hal_on = (halation > 1e-4f && (sp->hal_str[0] > 0.0f || sp->hal_str[1] > 0.0f || sp->hal_str[2] > 0.0f)) ? 1 : 0;
    int hal_gw = 1, hal_gh = 1, hal_r = 0;
    float hal_s0 = 0.0f, hal_s1 = 0.0f, hal_s2 = 0.0f;
    if (hal_on) {
        const float bounce_eff = 1.244f;
        float s0 = (sp->hal_sigma_um[0] * bounce_eff) / px_um;
        float s1 = (sp->hal_sigma_um[1] * bounce_eff) / px_um;
        float s2 = (sp->hal_sigma_um[2] * bounce_eff) / px_um;
        float max_s = sf_maxf(s0, sf_maxf(s1, s2));
        int stride = SF_HAL_MIN_STRIDE;
        if (dim_min_stride > stride) stride = dim_min_stride;
        if (max_s > SF_HAL_MAX_SIGMA_GRID) {
            int need = sf_ceil_pos(max_s / SF_HAL_MAX_SIGMA_GRID);
            if (need > stride) stride = need;
        }
        hal_gw = sf_clamp_i(sf_ceil_pos(w / (float)stride), 1, SF_MAX_GRID_DIM);
        hal_gh = sf_clamp_i(sf_ceil_pos(h / (float)stride), 1, SF_MAX_GRID_DIM);
        float scale = 1.0f / (float)stride;
        hal_s0 = sf_maxf(s0 * scale, 0.25f);
        hal_s1 = sf_maxf(s1 * scale, 0.25f);
        hal_s2 = sf_maxf(s2 * scale, 0.25f);
        float max_sg = sf_maxf(hal_s0, sf_maxf(hal_s1, hal_s2));
        hal_r = sf_clamp_i(sf_ceil_pos(max_sg * SF_RADIUS_MULT), 1, SF_MAX_RADIUS);
    }

    /* 2. DIR 耦合剂空间扩散网格 */
    float dir_eff_um = sp->dir_um * (1.0f - sp->dir_tail_weight) + (sp->dir_tail_um * 0.6f) * sp->dir_tail_weight;
    float dir_px = dir_eff_um / px_um;
    int dir_stride = SF_DIR_MIN_STRIDE;
    if (dim_min_stride > dir_stride) dir_stride = dim_min_stride;
    if (dir_px > SF_DIR_MAX_SIGMA_GRID) {
        int need = sf_ceil_pos(dir_px / SF_DIR_MAX_SIGMA_GRID);
        if (need > dir_stride) dir_stride = need;
    }
    int dir_gw = sf_clamp_i(sf_ceil_pos(w / (float)dir_stride), 1, SF_MAX_GRID_DIM);
    int dir_gh = sf_clamp_i(sf_ceil_pos(h / (float)dir_stride), 1, SF_MAX_GRID_DIM);
    float dir_scale = 1.0f / (float)dir_stride;
    float dir_sigma = sf_maxf(dir_px * dir_scale, 0.25f);
    int dir_r = sf_clamp_i(sf_ceil_pos(dir_sigma * SF_RADIUS_MULT), 1, SF_MAX_RADIUS);

    nl_output[0] = (float)hal_on;
    nl_output[1] = (float)hal_gw;
    nl_output[2] = (float)hal_gh;
    nl_output[3] = hal_s0;
    nl_output[4] = hal_s1;
    nl_output[5] = hal_s2;
    nl_output[6] = (float)hal_r;
    nl_output[7] = (float)dir_gw;
    nl_output[8] = (float)dir_gh;
    nl_output[9] = dir_sigma;
    nl_output[10] = (float)dir_r;
    nl_output[11] = px_um;
    return 0;
}
