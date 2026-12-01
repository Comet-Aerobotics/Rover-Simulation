"""Offline checks for the canonical mapping contract and evaluation geometry."""

from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ros2/cometbot_ws/src/cometbot_control"))

from cometbot_control.fixed_trajectory import load_waypoints
from cometbot_control.save_cloud import write_rgb_ply, write_xyz_ply
from evaluation.export_ground_truth import world_vertices, write_mesh_ply


def test_waypoint_config_requires_explicit_map_poses(tmp_path):
    path = tmp_path / "waypoints.yaml"
    path.write_text("enabled: true\nframe_id: map\nposes:\n"
                    "  - {name: W1, x: 0, y: 0, yaw_rad: 0}\n"
                    "  - {name: W2, x: 1, y: 0, yaw_rad: 0}\n"
                    "  - {name: W3, x: 1, y: 1, yaw_rad: 1.57}\n")
    assert [row[0] for row in load_waypoints(path)] == ["W1", "W2", "W3"]
    path.write_text(path.read_text().replace("enabled: true", "enabled: false"))
    with pytest.raises(ValueError, match="enabled"):
        load_waypoints(path)


def test_world_transform_and_ply_geometry(tmp_path):
    plyfile = pytest.importorskip("plyfile")
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=float)
    row_matrix = np.eye(4)
    row_matrix[3, :3] = [2, 3, 4]
    shifted = world_vertices(points, row_matrix)
    mesh_path = tmp_path / "mesh.ply"
    write_mesh_ply(mesh_path, shifted, np.array([[0, 1, 2]]))
    mesh = plyfile.PlyData.read(str(mesh_path))
    assert len(mesh["vertex"]) == 3 and len(mesh["face"]) == 1
    assert float(mesh["vertex"][0]["z"]) == 4.0
    cloud_path = tmp_path / "cloud.ply"
    write_xyz_ply(cloud_path, shifted)
    assert len(plyfile.PlyData.read(str(cloud_path))["vertex"]) == 3


def test_overlap_metrics_exclude_outside_points():
    pytest.importorskip("scipy")
    from evaluation.compare_clouds import compare

    ground = np.array([[x, y, 0.0] for x in (0, 0.1, 0.2) for y in (0, 0.1, 0.2)])
    reconstructed = np.vstack([ground + [0, 0, 0.02], [[9, 9, 9]]])
    metrics, accepted, error = compare(ground, reconstructed)
    assert metrics["accepted_terrain_points"] == 9
    assert metrics["rejected_reconstructed_points"] == 1
    assert metrics["elevation_rmse_m"] == pytest.approx(0.02)
    assert len(accepted) == len(error) == 9


def test_rgb_cloud_export_and_conditional_color_metrics(tmp_path):
    pytest.importorskip("plyfile")
    pytest.importorskip("scipy")
    from evaluation.compare_clouds import compare_color, read_cloud

    xyz = np.array([[0, 0, 0], [0.1, 0, 0], [0.2, 0, 0]], dtype=float)
    reference_rgb = np.array([[10, 20, 30], [50, 60, 70], [90, 100, 110]], dtype=np.uint8)
    reconstructed_rgb = reference_rgb + np.array([2, 4, 6], dtype=np.uint8)
    path = tmp_path / "colored.ply"
    write_rgb_ply(path, xyz, reconstructed_rgb)
    loaded_xyz, loaded_rgb = read_cloud(path)
    np.testing.assert_allclose(loaded_xyz, xyz)
    np.testing.assert_array_equal(loaded_rgb, reconstructed_rgb)

    metrics, accepted, per_point = compare_color(
        xyz, xyz, reference_rgb, loaded_rgb)
    assert metrics["color_mae_0_255"] == pytest.approx(4.0)
    assert metrics["color_rmse_0_255"] == pytest.approx(np.sqrt(56 / 3))
    assert len(accepted) == len(per_point) == 3
