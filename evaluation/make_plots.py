"""Generate presentation-ready reconstruction evaluation plots."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from plyfile import PlyData
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]


def read_xyz(path: Path) -> np.ndarray:
    vertex = PlyData.read(str(path))["vertex"].data
    xyz = np.column_stack([vertex[k] for k in ("x", "y", "z")]).astype(np.float64)
    return xyz[np.isfinite(xyz).all(axis=1)]


def compute_errors(
    gt: np.ndarray,
    recon: np.ndarray,
    radius_m: float = 0.05,
    max_z_m: float = 0.25,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict]:
    xy_tree = cKDTree(gt[:, :2])
    dists, idx = xy_tree.query(recon[:, :2], workers=-1)
    dz = recon[:, 2] - gt[idx, 2]
    keep = (dists <= radius_m) & (np.abs(dz) <= max_z_m)
    acc = recon[keep]
    err = dz[keep]

    acc_tree = cKDTree(acc[:, :2])
    covered = acc_tree.query(gt[:, :2], workers=-1)[0] <= radius_m
    ref = gt[covered]

    fwd = cKDTree(ref).query(acc, workers=-1)[0]
    bwd = cKDTree(acc).query(ref, workers=-1)[0]
    metrics = {
        "ground_truth_points": int(len(gt)),
        "reconstructed_points": int(len(recon)),
        "accepted_terrain_points": int(len(acc)),
        "covered_ground_truth_points": int(len(ref)),
        "chamfer_mean_m": float((fwd.mean() + bwd.mean()) / 2.0),
        "elevation_rmse_m": float(np.sqrt(np.mean(err ** 2))),
        "elevation_bias_m": float(err.mean()),
        "within_5cm_pct": float(100.0 * np.mean(np.abs(err) <= 0.05)),
        "within_10cm_pct": float(100.0 * np.mean(np.abs(err) <= 0.10)),
    }
    return acc, err, ref, dz, metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, default=ROOT / "work/ground_truth.ply")
    parser.add_argument("--reconstructed", type=Path, default=ROOT / "ros2/cometbot_ws/reconstructed_cloud.ply")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "work/eval_out")
    args = parser.parse_args()

    gt = read_xyz(args.ground_truth)
    recon = read_xyz(args.reconstructed)
    acc, err, ref, _, metrics = compute_errors(gt, recon)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    plt.rcParams.update({"font.size": 11, "figure.dpi": 180})

    # Zoom bounds around the reconstructed region (+0.5 m margin)
    x_lo, x_hi = float(acc[:, 0].min()) - 0.5, float(acc[:, 0].max()) + 0.5
    y_lo, y_hi = float(acc[:, 1].min()) - 0.5, float(acc[:, 1].max()) + 0.5
    gt_zoom = gt[(gt[:, 0] >= x_lo) & (gt[:, 0] <= x_hi) & (gt[:, 1] >= y_lo) & (gt[:, 1] <= y_hi)]

    # 1. Side-by-side Ground Truth vs Reconstructed Elevation (zoomed)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), constrained_layout=True)
    vmin, vmax = np.percentile(gt_zoom[:, 2], [2, 98])
    sc0 = axes[0].scatter(gt_zoom[:, 0], gt_zoom[:, 1], c=gt_zoom[:, 2], s=8, cmap="terrain", vmin=vmin, vmax=vmax)
    axes[0].set_xlim(x_lo, x_hi)
    axes[0].set_ylim(y_lo, y_hi)
    axes[0].set_title("Ground Truth LunaLab DEM (Zoomed)")
    axes[0].set_xlabel("X (m)")
    axes[0].set_ylabel("Y (m)")
    axes[0].set_aspect("equal")

    sc1 = axes[1].scatter(acc[:, 0], acc[:, 1], c=acc[:, 2], s=18, cmap="terrain", vmin=vmin, vmax=vmax)
    axes[1].set_xlim(x_lo, x_hi)
    axes[1].set_ylim(y_lo, y_hi)
    axes[1].set_title(f"RTAB-Map Reconstructed Terrain ({len(acc):,} pts)")
    axes[1].set_xlabel("X (m)")
    axes[1].set_ylabel("Y (m)")
    axes[1].set_aspect("equal")
    fig.colorbar(sc0, ax=axes, label="Elevation Z (m)", shrink=0.85)
    fig.savefig(args.output_dir / "1_terrain_vs_reconstructed_zoomed.png")
    plt.close(fig)

    # 2. Spatial Elevation Error Heatmap (zoomed)
    fig, ax = plt.subplots(figsize=(8.5, 6.2), constrained_layout=True)
    ax.scatter(gt_zoom[:, 0], gt_zoom[:, 1], c="#e6e6e6", s=6, label="Unobserved Ground Truth")
    lim = max(0.15, float(np.percentile(np.abs(err), 98)))
    sc = ax.scatter(acc[:, 0], acc[:, 1], c=err * 100.0, s=22, cmap="coolwarm", vmin=-lim * 100, vmax=lim * 100)
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_lo, y_hi)
    fig.colorbar(sc, ax=ax, label="Elevation Error (cm) = Z_recon - Z_gt")
    ax.set_title("Spatial Elevation Error Heatmap (RTAB-Map vs. Ground Truth)")
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_aspect("equal")
    summary = (
        f"Chamfer: {metrics['chamfer_mean_m']*100:.2f} cm\n"
        f"RMSE_z:  {metrics['elevation_rmse_m']*100:.2f} cm\n"
        f"Bias_z:  {metrics['elevation_bias_m']*100:+.2f} cm\n"
        f"<=5 cm:  {metrics['within_5cm_pct']:.1f}%"
    )
    ax.text(0.02, 0.98, summary, transform=ax.transAxes, va="top", family="monospace",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.9))
    fig.savefig(args.output_dir / "2_elevation_error_heatmap_zoomed.png")
    plt.close(fig)

    # 3. Error Histogram + Cumulative Distribution (CDF)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    err_cm = err * 100.0
    axes[0].hist(err_cm, bins=40, color="#3b82f6", edgecolor="white", alpha=0.9)
    axes[0].axvline(0.0, color="black", linestyle="--", linewidth=1)
    axes[0].axvline(err_cm.mean(), color="red", linestyle="-", linewidth=1.5, label=f"Bias {err_cm.mean():+.1f} cm")
    axes[0].set_title("Signed Elevation Error Distribution")
    axes[0].set_xlabel("Z_recon - Z_gt (cm)")
    axes[0].set_ylabel("Point Count")
    axes[0].legend()

    abs_cm = np.sort(np.abs(err_cm))
    cdf = np.linspace(0, 100, len(abs_cm))
    axes[1].plot(abs_cm, cdf, color="#10b981", linewidth=2)
    axes[1].axvline(5.0, color="gray", linestyle="--", label=f"5 cm ({metrics['within_5cm_pct']:.1f}%)")
    axes[1].axvline(10.0, color="orange", linestyle="--", label=f"10 cm ({metrics['within_10cm_pct']:.1f}%)")
    axes[1].set_title("Cumulative Absolute Elevation Error")
    axes[1].set_xlabel("|Z_recon - Z_gt| (cm)")
    axes[1].set_ylabel("Percentage of Points (%)")
    axes[1].set_xlim(0, 25)
    axes[1].set_ylim(0, 100)
    axes[1].grid(alpha=0.3)
    axes[1].legend()
    fig.savefig(args.output_dir / "3_error_distribution.png")
    plt.close(fig)

    # 4. Crater Cross-Section Slice (y in [-1.18, -0.98])
    fig, ax = plt.subplots(figsize=(10, 4.5), constrained_layout=True)
    gt_slice = gt[(gt[:, 1] >= -1.13) & (gt[:, 1] <= -1.03) & (gt[:, 0] <= 1.5)]
    acc_slice = acc[(acc[:, 1] >= -1.25) & (acc[:, 1] <= -0.90) & (acc[:, 0] <= 1.5)]
    order = np.argsort(gt_slice[:, 0])
    ax.scatter(gt_slice[order, 0], gt_slice[order, 2], s=3, color="#1f2937", alpha=0.6, label="Ground Truth Slice (y ≈ -1.08 m)")
    if len(acc_slice) > 0:
        ax.scatter(acc_slice[:, 0], acc_slice[:, 2], s=14, color="#ef4444", alpha=0.75, label="RTAB-Map Reconstructed")
    ax.set_title("Terrain & Crater Cross-Section Profile (Y ≈ -1.08 m)")
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Elevation Z (m)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.savefig(args.output_dir / "4_crater_cross_section.png")
    plt.close(fig)

    # 5. Single 2x2 Summary Collage
    fig, axes = plt.subplots(2, 2, figsize=(14, 10.5), constrained_layout=True)

    # Top-Left: Reconstructed vs GT (zoomed)
    sc_tl = axes[0, 0].scatter(acc[:, 0], acc[:, 1], c=acc[:, 2], s=14, cmap="terrain", vmin=vmin, vmax=vmax)
    axes[0, 0].set_xlim(x_lo, x_hi)
    axes[0, 0].set_ylim(y_lo, y_hi)
    axes[0, 0].set_title(f"RTAB-Map Reconstructed Terrain ({len(acc):,} pts)")
    axes[0, 0].set_xlabel("X (m)")
    axes[0, 0].set_ylabel("Y (m)")
    axes[0, 0].set_aspect("equal")
    fig.colorbar(sc_tl, ax=axes[0, 0], label="Elevation Z (m)")

    # Top-Right: Spatial Elevation Error Heatmap (zoomed)
    axes[0, 1].scatter(gt_zoom[:, 0], gt_zoom[:, 1], c="#e6e6e6", s=5)
    sc_tr = axes[0, 1].scatter(acc[:, 0], acc[:, 1], c=err * 100.0, s=16, cmap="coolwarm", vmin=-lim * 100, vmax=lim * 100)
    axes[0, 1].set_xlim(x_lo, x_hi)
    axes[0, 1].set_ylim(y_lo, y_hi)
    axes[0, 1].set_title("Spatial Elevation Error Heatmap")
    axes[0, 1].set_xlabel("X (m)")
    axes[0, 1].set_ylabel("Y (m)")
    axes[0, 1].set_aspect("equal")
    fig.colorbar(sc_tr, ax=axes[0, 1], label="Error (cm)")
    axes[0, 1].text(0.02, 0.98, summary, transform=axes[0, 1].transAxes, va="top", family="monospace",
                    fontsize=9, bbox=dict(boxstyle="round", facecolor="white", alpha=0.9))

    # Bottom-Left: Signed Error Histogram
    axes[1, 0].hist(err_cm, bins=40, color="#3b82f6", edgecolor="white", alpha=0.9)
    axes[1, 0].axvline(0.0, color="black", linestyle="--", linewidth=1)
    axes[1, 0].axvline(err_cm.mean(), color="red", linestyle="-", linewidth=1.5, label=f"Bias {err_cm.mean():+.1f} cm")
    axes[1, 0].set_title("Signed Elevation Error Distribution")
    axes[1, 0].set_xlabel("Z_recon - Z_gt (cm)")
    axes[1, 0].set_ylabel("Point Count")
    axes[1, 0].legend()

    # Bottom-Right: Crater Cross-Section
    axes[1, 1].scatter(gt_slice[order, 0], gt_slice[order, 2], s=3, color="#1f2937", alpha=0.6, label="Ground Truth (Y ≈ -1.08 m)")
    if len(acc_slice) > 0:
        axes[1, 1].scatter(acc_slice[:, 0], acc_slice[:, 2], s=12, color="#ef4444", alpha=0.75, label="RTAB-Map Reconstructed")
    axes[1, 1].set_title("Terrain & Crater Cross-Section Profile")
    axes[1, 1].set_xlabel("X (m)")
    axes[1, 1].set_ylabel("Elevation Z (m)")
    axes[1, 1].grid(alpha=0.3)
    axes[1, 1].legend()

    fig.suptitle("Rover Simulation — RTAB-Map 3D Reconstruction Evaluation", fontsize=14, fontweight="bold")
    fig.savefig(args.output_dir / "0_summary_collage.png")
    plt.close(fig)

    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
