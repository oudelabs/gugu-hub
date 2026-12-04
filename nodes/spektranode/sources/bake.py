#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bake Spektranode spectral tables and curves using the upstream andreavolpato/spektrafilm engine.

Outputs:
  - stocks.f32        Float32 buffer for eight film stocks, including metadata, CAT16 matrices,
                      192×192×3 hanatos2025 tables, 256×3 characteristic and inverse DIR curves,
                      and 33³×3 print/scan LUTs.
  - stock_data.h      Physical constants for each stock used in WASM prepare.c.
  - layout.json       Offsets of the buffer fields.
  - bake-report.json  Bake parameters, ranges, error checks, and upstream commit.
"""
from __future__ import annotations

import argparse
from array import array
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types
import warnings

warnings.filterwarnings("ignore")

STOCKS = [
    ("portra-400",    "P400",  "P400",  "kodak_portra_400",    "kodak_portra_endura",             False),
    ("gold-200",      "G200",  "G200",  "kodak_gold_200",      "kodak_endura_premier",            False),
    ("ektar-100",     "EK100", "EK100", "kodak_ektar_100",     "kodak_endura_premier",            False),
    ("vision3-250d",  "250D",  "250D",  "kodak_vision3_250d",  "kodak_2383",                      False),
    ("vision3-500t",  "500T",  "500T",  "kodak_vision3_500t",  "kodak_2383",                      False),
    ("pro-400h",      "400H",  "400H",  "fujifilm_pro_400h",   "fujifilm_crystal_archive_typeii", False),
    ("velvia-100",    "V100",  "V100",  "fujifilm_velvia_100", "kodak_endura_premier",            True),
    ("kodachrome-64", "K64",   "K64",   "kodak_kodachrome_64", "kodak_endura_premier",            True),
]

TC_SIZE = 192
CURVE_SIZE = 256
LUT3D_SIZE = 33

# Scalar header fields consumed by the shaders.
HEADER_FIELDS = [
    "is_positive",             # 0: 1.0 for positive film, 0.0 for negative film
    "m_in_00", "m_in_01", "m_in_02",
    "m_in_10", "m_in_11", "m_in_12",
    "m_in_20", "m_in_21", "m_in_22",
    "log_e_min", "log_e_inv_step",
    "d_max_0", "d_max_1", "d_max_2",
    "cmy_min_0", "cmy_min_1", "cmy_min_2",
    "cmy_inv_span_0", "cmy_inv_span_1", "cmy_inv_span_2",
    "dir_m_00", "dir_m_01", "dir_m_02",
    "dir_m_10", "dir_m_11", "dir_m_12",
    "dir_m_20", "dir_m_21", "dir_m_22",
    "hal_str_0", "hal_str_1", "hal_str_2",
    "grain_dmin_0", "grain_dmin_1", "grain_dmin_2",
    "grain_unif_0", "grain_unif_1", "grain_unif_2",
    "grain_scale_0", "grain_scale_1", "grain_scale_2",
    "grain_area_um2",
    "tc_offset",
    "curve_offset",
    "curve0_offset",
    "lut3d_offset",
]
HEADER_LEN = len(HEADER_FIELDS)


def import_upstream(upstream_root: Path):
    import colour  # noqa: F401
    for mod in ("exiv2", "rawpy", "lensfunpy", "pyfftw", "OpenImageIO"):
        sys.modules[mod] = types.ModuleType(mod)
    sys.path.insert(0, str(upstream_root / "src"))


def rec2020_to_xyz_cat16_matrix(reference_illuminant: str):
    import colour
    import numpy as np
    from spektrafilm.utils.spectral_upsampling import _illuminant_to_xy

    illu_xy = _illuminant_to_xy(reference_illuminant)
    eye = np.eye(3, dtype=np.float64)
    cols = colour.RGB_to_XYZ(
        eye,
        colourspace="ITU-R BT.2020",
        apply_cctf_decoding=False,
        illuminant=illu_xy,
        chromatic_adaptation_transform="CAT16",
    )
    return cols.T


def bake_one(stock_tuple):
    import numpy as np
    from scipy.interpolate import RegularGridInterpolator
    from spektrafilm.model.couplers import (
        compute_density_curves_before_dir_couplers,
        compute_dir_couplers_matrix,
    )
    from spektrafilm.runtime.params_builder import digest_params, init_params
    from spektrafilm.runtime.pipeline import SimulationPipeline

    key, zh_name, en_name, film_name, paper_name, scan_film = stock_tuple
    p = init_params(film_name, paper_name)
    p.camera.auto_exposure = False
    p.io.input_color_space = "ITU-R BT.2020"
    p.io.input_cctf_decoding = False
    p.io.output_color_space = "ITU-R BT.2020"
    p.io.output_cctf_encoding = False
    p.io.scan_film = scan_film
    p.scanner.unsharp_mask = (0.0, 0.0)
    p.scanner.white_correction = False
    p.scanner.black_correction = False
    p.print_render.glare.active = False
    p.film_render.grain.active = False
    p.io.resize = False
    p = digest_params(p)
    pipe = SimulationPipeline(p)

    _ = pipe.process(np.full((4, 4, 3), 0.184, dtype=np.float64))
    tc_lut = np.asarray(pipe._lut_service.filming_tc_lut_memory, dtype=np.float64)
    assert tc_lut.shape == (TC_SIZE, TC_SIZE, 3), f"Unexpected tc_lut shape: {tc_lut.shape}"
    tc_lut = np.nan_to_num(tc_lut, nan=0.0, posinf=0.0, neginf=0.0)

    m_in = rec2020_to_xyz_cat16_matrix(p.film.info.reference_illuminant)

    log_e = np.asarray(p.film.data.log_exposure, dtype=np.float64)
    raw_curves = np.asarray(p.film.data.density_curves, dtype=np.float64)
    norm_curves = raw_curves - np.nanmin(raw_curves, axis=0)
    d_max = np.nanmax(norm_curves, axis=0)
    is_positive = (p.film.info.type == "positive")

    dir_p = p.film_render.dir_couplers
    m_dir = compute_dir_couplers_matrix(dir_p) * dir_p.amount
    curves_0 = compute_density_curves_before_dir_couplers(
        norm_curves, log_e, m_dir, positive=is_positive
    )

    valid_min = float(np.nanmin(log_e))
    valid_max = float(np.nanmax(log_e))
    grid_e = np.linspace(valid_min, valid_max, CURVE_SIZE, dtype=np.float64)
    curve_dense = np.zeros((CURVE_SIZE, 3), dtype=np.float64)
    curve0_dense = np.zeros((CURVE_SIZE, 3), dtype=np.float64)
    for c in range(3):
        sel = ~np.isnan(norm_curves[:, c])
        curve_dense[:, c] = np.interp(grid_e, log_e[sel], norm_curves[sel, c])
        sel0 = ~np.isnan(curves_0[:, c])
        curve0_dense[:, c] = np.interp(grid_e, log_e[sel0], curves_0[sel0, c])

    curve_err = 0.0
    for c in range(3):
        sel = ~np.isnan(norm_curves[:, c])
        reinterp = np.interp(log_e[sel], grid_e, curve_dense[:, c])
        curve_err = max(curve_err, float(np.max(np.abs(reinterp - norm_curves[sel, c]))))

    g_p = p.film_render.grain
    cmy_min = -np.asarray(g_p.density_min, dtype=np.float64) - 0.15
    cmy_max = d_max + 0.35
    axes = [np.linspace(cmy_min[c], cmy_max[c], LUT3D_SIZE, dtype=np.float64) for c in range(3)]
    zz, yy, xx = np.meshgrid(axes[2], axes[1], axes[0], indexing="ij")
    cmy_grid = np.stack([xx, yy, zz], axis=-1).reshape(LUT3D_SIZE * LUT3D_SIZE, LUT3D_SIZE, 3)

    if scan_film:
        rgb_grid = pipe._scanning_stage._density_to_rgb(cmy_grid, use_lut=False)
    else:
        log_raw_print = pipe._printing_stage._film_cmy_to_print_log_raw(cmy_grid)
        raw_print = (10.0 ** log_raw_print) * p.enlarger.print_exposure
        log_raw_print = np.log10(np.fmax(raw_print, 0.0) + 1e-10)
        cmy_print = pipe._printing_stage.develop(log_raw_print)
        rgb_grid = pipe._scanning_stage._density_to_rgb(cmy_print, use_lut=False)
    lut3d = np.nan_to_num(rgb_grid.reshape(LUT3D_SIZE, LUT3D_SIZE, LUT3D_SIZE, 3), nan=0.0, posinf=1.0, neginf=0.0)

    rng = np.random.default_rng(42)
    test_u = rng.uniform(0.05, 0.95, size=(128, 1, 3))
    test_cmy = cmy_min + test_u * (cmy_max - cmy_min)
    if scan_film:
        exact_rgb = pipe._scanning_stage._density_to_rgb(test_cmy, use_lut=False)
    else:
        lrp = pipe._printing_stage._film_cmy_to_print_log_raw(test_cmy)
        rp = (10.0 ** lrp) * p.enlarger.print_exposure
        cp = pipe._printing_stage.develop(np.log10(np.fmax(rp, 0.0) + 1e-10))
        exact_rgb = pipe._scanning_stage._density_to_rgb(cp, use_lut=False)
    interp_rgb = np.zeros_like(exact_rgb)
    for c in range(3):
        fn = RegularGridInterpolator((axes[2], axes[1], axes[0]), lut3d[:, :, :, c], method="linear")
        interp_rgb[:, 0, c] = fn(test_cmy[:, 0, ::-1])
    lut3d_max_err = float(np.max(np.abs(interp_rgb - exact_rgb)))
    lut3d_rmse = float(np.sqrt(np.mean((interp_rgb - exact_rgb) ** 2)))

    h_p = p.film_render.halation
    return {
        "key": key, "zh_name": zh_name, "en_name": en_name,
        "film_profile": film_name, "paper_profile": None if scan_film else paper_name,
        "scan_film": scan_film, "is_positive": is_positive,
        "reference_illuminant": p.film.info.reference_illuminant,
        "m_in": m_in, "tc_lut": tc_lut,
        "log_e_min": valid_min, "log_e_inv_step": (CURVE_SIZE - 1) / (valid_max - valid_min),
        "d_max": d_max, "curve": curve_dense, "curve0": curve0_dense,
        "cmy_min": cmy_min, "cmy_inv_span": 1.0 / (cmy_max - cmy_min),
        "m_dir": m_dir, "lut3d": lut3d,
        "halation_strength": [float(v) for v in h_p.halation_strength],
        "halation_first_sigma_um": [float(v) for v in h_p.halation_first_sigma_um],
        "dir_diffusion_um": float(dir_p.diffusion_size_um),
        "dir_tail_um": float(dir_p.diffusion_tail_um),
        "dir_tail_weight": float(dir_p.diffusion_tail_weight),
        "grain_area_um2": float(g_p.particle_area_um2),
        "grain_scale": [float(v) for v in g_p.particle_scale],
        "grain_dmin": [float(v) for v in g_p.density_min],
        "grain_unif": [float(v) for v in g_p.uniformity],
        "metrics": {"curve_max_err": curve_err, "lut3d_max_err": lut3d_max_err, "lut3d_rmse": lut3d_rmse},
    }


def write_outputs(output_dir: Path, baked: list[dict], upstream_commit: str):
    output_dir.mkdir(parents=True, exist_ok=True)
    data = array("f", [float(len(baked))] + [0.0] * len(baked))
    for idx, item in enumerate(baked):
        block_offset = len(data)
        data[1 + idx] = float(block_offset)
        tc_offset = block_offset + HEADER_LEN
        curve_offset = tc_offset + TC_SIZE * TC_SIZE * 3
        curve0_offset = curve_offset + CURVE_SIZE * 3
        lut3d_offset = curve0_offset + CURVE_SIZE * 3

        header = [
            1.0 if item["is_positive"] else 0.0,
            *item["m_in"].reshape(-1).tolist(),
            item["log_e_min"], item["log_e_inv_step"],
            *item["d_max"].tolist(),
            *item["cmy_min"].tolist(),
            *item["cmy_inv_span"].tolist(),
            *item["m_dir"].reshape(-1).tolist(),
            *item["halation_strength"],
            *item["grain_dmin"],
            *item["grain_unif"],
            *item["grain_scale"],
            item["grain_area_um2"],
            float(tc_offset), float(curve_offset), float(curve0_offset), float(lut3d_offset),
        ]
        assert len(header) == HEADER_LEN
        data.extend(float(v) for v in header)
        data.extend(item["tc_lut"].astype("float32").reshape(-1).tolist())
        data.extend(item["curve"].astype("float32").reshape(-1).tolist())
        data.extend(item["curve0"].astype("float32").reshape(-1).tolist())
        data.extend(item["lut3d"].astype("float32").reshape(-1).tolist())

    if sys.byteorder != "little":
        data.byteswap()
    raw_bytes = data.tobytes()
    stocks_path = output_dir / "stocks.f32"
    stocks_path.write_bytes(raw_bytes)

    layout = {name: i for i, name in enumerate(HEADER_FIELDS)}
    (output_dir / "layout.json").write_text(json.dumps(layout, indent=2) + "\n")

    # Emit only fields consumed by prepare.c.
    h_lines = [
        "/* Generated by bake.py. Physical constants per stock, in micrometers. */",
        f"#define SF_STOCK_COUNT {len(baked)}",
        "typedef struct {",
        "    float hal_str[3];",
        "    float hal_sigma_um[3];",
        "    float dir_um;",
        "    float dir_tail_um;",
        "    float dir_tail_weight;",
        "} SFStockSpatial;",
        "static const SFStockSpatial SF_SPATIAL[SF_STOCK_COUNT] = {",
    ]
    for item in baked:
        hs = item["halation_strength"]
        hg = item["halation_first_sigma_um"]
        h_lines.append(
            f"    {{ {{ {hs[0]:.6f}f, {hs[1]:.6f}f, {hs[2]:.6f}f }}, "
            f"{{ {hg[0]:.4f}f, {hg[1]:.4f}f, {hg[2]:.4f}f }}, "
            f"{item['dir_diffusion_um']:.4f}f, {item['dir_tail_um']:.4f}f, {item['dir_tail_weight']:.6f}f }},"
        )
    h_lines.append("};")
    (output_dir / "stock_data.h").write_text("\n".join(h_lines) + "\n")

    report = {
        "upstreamCommit": upstream_commit,
        "stocksFile": "stocks.f32",
        "stocksBytes": len(raw_bytes),
        "stocksSHA256": hashlib.sha256(raw_bytes).hexdigest(),
        "stockCount": len(baked),
        "stocks": [
            {
                "code": idx, "key": item["key"], "film": item["film_profile"],
                "paper": item["paper_profile"], "scanFilm": item["scan_film"],
                "illuminant": item["reference_illuminant"], "metrics": item["metrics"],
            }
            for idx, item in enumerate(baked)
        ],
    }
    (output_dir / "bake-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Baked {len(baked)} stocks -> {stocks_path} ({len(raw_bytes) / (1024*1024):.2f} MiB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    import_upstream(args.upstream.resolve())
    commit = subprocess.check_output(["git", "-C", str(args.upstream), "rev-parse", "HEAD"], text=True).strip()
    baked = [bake_one(s) for s in STOCKS]
    write_outputs(args.output.resolve(), baked, commit)


if __name__ == "__main__":
    main()
