"""Compare a reconstructed terrain cloud with the world-frame terrain mesh."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def read_cloud(path: Path) -> tuple[np.ndarray, np.ndarray | None]:
    from plyfile import PlyData

    vertex = PlyData.read(str(path))["vertex"].data
    names = vertex.dtype.names or ()
    if not {"x", "y", "z"}.issubset(names):
        raise ValueError(f"PLY has no XYZ vertex fields: {path}")
    xyz = np.column_stack([vertex[name] for name in ("x", "y", "z")]).astype(np.float64)
    finite = np.isfinite(xyz).all(axis=1)
    color_names = next((names for names in (("red", "green", "blue"), ("r", "g", "b"))
                        if set(names).issubset(vertex.dtype.names or ())), None)
    colors = None
    if color_names:
        colors = np.column_stack([vertex[name] for name in color_names]).astype(np.float64)
        colors = colors[finite]
        if not np.isfinite(colors).all():
            raise ValueError(f"PLY has nonfinite RGB vertex fields: {path}")
        if colors.size and colors.max() <= 1.0:
            colors *= 255.0
        colors = np.clip(colors, 0.0, 255.0)
    return xyz[finite], colors


def read_xyz(path: Path) -> np.ndarray:
    return read_cloud(path)[0]


def apply_transform(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    if matrix.shape != (4, 4) or not np.allclose(matrix[3], [0, 0, 0, 1]):
        raise ValueError("Expected a column-vector rigid 4 x 4 transform")
    if not np.allclose(matrix[:3, :3].T @ matrix[:3, :3], np.eye(3), atol=1e-3):
        raise ValueError("Transform rotation must be orthonormal")
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def compare(ground: np.ndarray, reconstructed: np.ndarray, *,
            coverage_radius_m: float = 0.05,
            max_vertical_error_m: float = 0.25) -> tuple[dict, np.ndarray, np.ndarray]:
    from scipy.spatial import cKDTree

    if len(ground) == 0 or len(reconstructed) == 0:
        raise ValueError("Both point sets need valid XYZ vertices")
    if coverage_radius_m <= 0 or max_vertical_error_m <= 0:
        raise ValueError("Coverage radius and vertical error limit must be positive")
    xy_tree = cKDTree(ground[:, :2])
    xy_distance, xy_index = xy_tree.query(reconstructed[:, :2], workers=-1)
    elevation_error = reconstructed[:, 2] - ground[xy_index, 2]
    keep = (xy_distance <= coverage_radius_m) & (np.abs(elevation_error) <= max_vertical_error_m)
    recon = reconstructed[keep]
    error = elevation_error[keep]
    if len(recon) == 0:
        raise ValueError("No reconstructed terrain points overlap the ground truth within filters")
    # Restrict the reference to the observed part of the terrain.
    recon_xy_tree = cKDTree(recon[:, :2])
    covered = recon_xy_tree.query(ground[:, :2], workers=-1)[0] <= coverage_radius_m
    reference = ground[covered]
    if len(reference) == 0:
        raise ValueError("No ground-truth vertices fall inside the observed area")
    recon_tree = cKDTree(recon)
    reference_tree = cKDTree(reference)
    forward = reference_tree.query(recon, workers=-1)[0]
    backward = recon_tree.query(reference, workers=-1)[0]
    metrics = {
        "ground_truth_points": int(len(ground)),
        "reconstructed_points": int(len(reconstructed)),
        "accepted_terrain_points": int(len(recon)),
        "covered_ground_truth_points": int(len(reference)),
        "rejected_reconstructed_points": int(len(reconstructed) - len(recon)),
        "coverage_radius_m": coverage_radius_m,
        "max_vertical_error_m": max_vertical_error_m,
        "chamfer_mean_m": float((forward.mean() + backward.mean()) / 2.0),
        "elevation_rmse_m": float(np.sqrt(np.mean(error ** 2))),
        "elevation_bias_m": float(error.mean()),
    }
    return metrics, recon, error


def compare_color(ground: np.ndarray, reconstructed: np.ndarray,
                  ground_rgb: np.ndarray, reconstructed_rgb: np.ndarray, *,
                  coverage_radius_m: float = 0.05,
                  max_vertical_error_m: float = 0.25) -> tuple[dict, np.ndarray, np.ndarray]:
    """Compare RGB for the same XY/elevation matches accepted by terrain scoring."""
    from scipy.spatial import cKDTree

    if len(ground_rgb) != len(ground) or len(reconstructed_rgb) != len(reconstructed):
        raise ValueError("RGB arrays must correspond one-to-one with their XYZ vertices")
    xy_distance, xy_index = cKDTree(ground[:, :2]).query(reconstructed[:, :2], workers=-1)
    elevation_error = reconstructed[:, 2] - ground[xy_index, 2]
    keep = ((xy_distance <= coverage_radius_m) &
            (np.abs(elevation_error) <= max_vertical_error_m))
    if not keep.any():
        raise ValueError("No RGB point matches remain after terrain overlap filtering")
    delta = reconstructed_rgb[keep] - ground_rgb[xy_index[keep]]
    absolute = np.abs(delta)
    mae_per_point = absolute.mean(axis=1)
    return ({
        "color_metric": "mean absolute RGB channel error (0-255)",
        "color_matched_points": int(keep.sum()),
        "color_mae_0_255": float(absolute.mean()),
        "color_rmse_0_255": float(np.sqrt(np.mean(delta ** 2))),
    }, reconstructed[keep], mae_per_point)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--reconstructed", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--scene-from-map", type=Path,
                        help="JSON with 4x4 column-vector matrix mapping /map XYZ to USD world XYZ")
    parser.add_argument("--assume-aligned", action="store_true",
                        help="Use only when both PLYs are already in the same frame")
    parser.add_argument("--coverage-radius-m", type=float, default=0.05)
    parser.add_argument("--max-vertical-error-m", type=float, default=0.25)
    args = parser.parse_args()
    if bool(args.scene_from_map) == args.assume_aligned:
        parser.error("Provide exactly one of --scene-from-map or --assume-aligned")
    ground, ground_rgb = read_cloud(args.ground_truth)
    recon, recon_rgb = read_cloud(args.reconstructed)
    if args.scene_from_map:
        data = json.loads(args.scene_from_map.read_text(encoding="utf-8"))
        matrix = np.asarray(data["matrix"], dtype=np.float64)
        recon = apply_transform(recon, matrix)
    metrics, accepted, error = compare(
        ground, recon, coverage_radius_m=args.coverage_radius_m,
        max_vertical_error_m=args.max_vertical_error_m)
    color_error = None
    color_points = None
    if ground_rgb is not None and recon_rgb is not None:
        color_metrics, color_points, color_error = compare_color(
            ground, recon, ground_rgb, recon_rgb,
            coverage_radius_m=args.coverage_radius_m,
            max_vertical_error_m=args.max_vertical_error_m)
        metrics.update(color_metrics)
    else:
        metrics["color_evaluation"] = (
            "skipped: both PLYs must contain per-vertex RGB fields")
    metrics["alignment"] = (str(args.scene_from_map) if args.scene_from_map else "assume_aligned")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sample = np.arange(len(accepted))
    if len(sample) > 100000:
        sample = np.linspace(0, len(accepted) - 1, 100000, dtype=np.int64)
    fig, ax = plt.subplots(figsize=(8, 5))
    limit = max(float(np.quantile(np.abs(error), 0.95)), 0.001)
    dots = ax.scatter(accepted[sample, 0], accepted[sample, 1], c=error[sample],
                      s=2, cmap="coolwarm", vmin=-limit, vmax=limit, rasterized=True)
    ax.set(xlabel="World X (m)", ylabel="World Y (m)", title="Elevation error: reconstructed − terrain (m)")
    ax.set_aspect("equal")
    fig.colorbar(dots, ax=ax, label="Elevation error (m)")
    fig.tight_layout()
    fig.savefig(args.output_dir / "elevation_error.png", dpi=180)
    plt.close(fig)
    if color_error is not None and color_points is not None:
        fig, ax = plt.subplots(figsize=(8, 5))
        dots = ax.scatter(color_points[:, 0], color_points[:, 1], c=color_error,
                          s=2, cmap="magma", vmin=0, vmax=max(float(np.quantile(color_error, 0.95)), 1.0),
                          rasterized=True)
        ax.set(xlabel="World X (m)", ylabel="World Y (m)",
               title="Mean absolute RGB channel error (0–255)")
        ax.set_aspect("equal")
        fig.colorbar(dots, ax=ax, label="RGB error (0–255)")
        fig.tight_layout()
        fig.savefig(args.output_dir / "color_error.png", dpi=180)
        plt.close(fig)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
