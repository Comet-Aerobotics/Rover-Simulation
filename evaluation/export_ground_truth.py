"""Export the canonical composed LunaLab terrain as a world-frame PLY mesh."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENE = ROOT / "scenes/CAMERASYNCSSMOETIMES.usd"
TERRAIN_PRIM = "/Lunalab/Terrain/terrain_mesh"


def world_vertices(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    if points.ndim != 2 or points.shape[1] != 3 or matrix.shape != (4, 4):
        raise ValueError("Expected N x 3 vertices and a 4 x 4 world matrix")
    # OpenUSD Gf.Matrix4d uses row vectors, including translation in row 3.
    return points @ matrix[:3, :3] + matrix[3, :3]


def write_mesh_ply(path: Path, vertices: np.ndarray, faces: np.ndarray) -> None:
    vertices = np.asarray(vertices, dtype="<f4")
    faces = np.asarray(faces, dtype="<i4")
    if vertices.ndim != 2 or vertices.shape[1] != 3:
        raise ValueError("Expected N x 3 vertices")
    if faces.ndim != 2 or faces.shape[1] != 3:
        raise ValueError("Expected triangle faces")
    if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError("Invalid PLY geometry")
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ("ply\nformat binary_little_endian 1.0\n"
              f"element vertex {len(vertices)}\n"
              "property float x\nproperty float y\nproperty float z\n"
              f"element face {len(faces)}\n"
              "property list uchar int vertex_indices\nend_header\n")
    face_rows = np.empty(len(faces), dtype=[
        ("count", "u1"), ("a", "<i4"), ("b", "<i4"), ("c", "<i4")])
    face_rows["count"] = 3
    for field, column in (("a", 0), ("b", 1), ("c", 2)):
        face_rows[field] = faces[:, column]
    with path.open("wb") as stream:
        stream.write(header.encode("ascii"))
        stream.write(vertices.tobytes(order="C"))
        stream.write(face_rows.tobytes(order="C"))


def export(scene: Path, output: Path, *, overwrite: bool = False) -> dict:
    from pxr import Usd, UsdGeom

    if output.exists() and not overwrite:
        raise FileExistsError(f"Refusing to replace {output}; pass --overwrite")
    stage = Usd.Stage.Open(str(scene))
    if not stage:
        raise ValueError(f"Could not open USD scene: {scene}")
    prim = stage.GetPrimAtPath(TERRAIN_PRIM)
    if not prim or not prim.IsA(UsdGeom.Mesh):
        raise ValueError(f"Terrain mesh is missing: {TERRAIN_PRIM}")
    mesh = UsdGeom.Mesh(prim)
    points = np.asarray(mesh.GetPointsAttr().Get(), dtype=np.float64)
    counts = np.asarray(mesh.GetFaceVertexCountsAttr().Get(), dtype=np.int32)
    indices = np.asarray(mesh.GetFaceVertexIndicesAttr().Get(), dtype=np.int32)
    if len(points) == 0 or len(counts) == 0 or not np.all(counts == 3):
        raise ValueError("Expected the populated triangle terrain mesh")
    faces = indices.reshape(-1, 3)
    transform = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    matrix = np.array([[transform[i][j] for j in range(4)] for i in range(4)], dtype=np.float64)
    vertices = world_vertices(points, matrix)
    write_mesh_ply(output, vertices, faces)
    metadata = {
        "source_scene": str(scene.resolve()),
        "mesh_prim": TERRAIN_PRIM,
        "frame_id": "world",
        "terrain_only": True,
        "resolution_m": 0.01,
        "vertices": len(vertices),
        "triangles": len(faces),
        "usd_row_vector_local_to_world": matrix.tolist(),
        "format": "binary_little_endian triangle PLY mesh",
    }
    output.with_suffix(".json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--output", type=Path, default=ROOT / "work/ground_truth.ply")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    print(json.dumps(export(args.scene, args.output, overwrite=args.overwrite), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
