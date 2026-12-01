"""Sculpt a drivable crater into /Lunalab/Terrain/terrain_mesh near the rover start."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil

import numpy as np
from pxr import Gf, Usd, UsdGeom, Vt

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENE = ROOT / "scenes/CAMERASYNCSSMOETIMES.usd"
DEFAULT_BACKUP = ROOT / "work/CAMERASYNCSSMOETIMES_no_crater_backup.usd"
TERRAIN_PRIM = "/Lunalab/Terrain/terrain_mesh"


def sculpt_crater(
    world_xyz: np.ndarray,
    center_xy: tuple[float, float],
    radius_m: float,
    depth_m: float,
    rim_height_m: float,
) -> tuple[np.ndarray, int]:
    """Apply a smooth bowl crater with a gentle raised rim in world XY."""
    dx = world_xyz[:, 0] - center_xy[0]
    dy = world_xyz[:, 1] - center_xy[1]
    r = np.hypot(dx, dy)
    out = world_xyz.copy()

    # Bowl depression inside r <= radius_m
    in_bowl = r <= radius_m
    u = r[in_bowl] / radius_m
    out[in_bowl, 2] -= depth_m * (0.5 * (1.0 + np.cos(np.pi * u)))

    # Gentle rim from 0.85*R to 1.35*R
    r_inner = 0.85 * radius_m
    r_outer = 1.35 * radius_m
    in_rim = (r >= r_inner) & (r <= r_outer)
    v = (r[in_rim] - r_inner) / (r_outer - r_inner)
    out[in_rim, 2] += rim_height_m * np.sin(np.pi * v) ** 2

    modified = int(np.count_nonzero(in_bowl | in_rim))
    return out, modified


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--x", type=float, default=0.80, help="World X center (m)")
    parser.add_argument("--y", type=float, default=-1.04, help="World Y center (m)")
    parser.add_argument("--radius", type=float, default=1.10, help="Crater radius (m)")
    parser.add_argument("--depth", type=float, default=0.15, help="Crater depth (m)")
    parser.add_argument("--rim", type=float, default=0.025, help="Raised rim height (m)")
    args = parser.parse_args()

    if not DEFAULT_BACKUP.exists():
        DEFAULT_BACKUP.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.scene, DEFAULT_BACKUP)
        print(f"Backed up original scene to: {DEFAULT_BACKUP}")

    stage = Usd.Stage.Open(str(args.scene))
    if not stage:
        raise RuntimeError(f"Could not open USD stage: {args.scene}")
    prim = stage.GetPrimAtPath(TERRAIN_PRIM)
    if not prim or not prim.IsA(UsdGeom.Mesh):
        raise RuntimeError(f"Terrain mesh not found: {TERRAIN_PRIM}")

    mesh = UsdGeom.Mesh(prim)
    local_pts = np.asarray(mesh.GetPointsAttr().Get(), dtype=np.float64)
    xf = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    mat = np.array([[xf[i][j] for j in range(4)] for i in range(4)], dtype=np.float64)
    inv_mat = np.linalg.inv(mat)

    world_pts = local_pts @ mat[:3, :3] + mat[3, :3]
    new_world_pts, modified = sculpt_crater(
        world_pts, (args.x, args.y), args.radius, args.depth, args.rim
    )
    new_local_pts = new_world_pts @ inv_mat[:3, :3] + inv_mat[3, :3]

    mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(new_local_pts.astype(np.float32)))
    stage.GetRootLayer().Save()
    print(
        f"Saved crater at world ({args.x:.2f}, {args.y:.2f}), "
        f"radius={args.radius:.2f}m, depth={args.depth:.2f}m, rim={args.rim:.3f}m "
        f"({modified:,} vertices modified)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
