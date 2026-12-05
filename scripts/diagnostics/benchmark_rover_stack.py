#!/usr/bin/env python3
"""Benchmark one playing Isaac Sim/WSL ROS stack with aligned Kit, ROS, and GPU samples.

Run with the Python environment that has the MCP client installed. The ROS
container must already be launched in teleop or mapping/Nav2 mode. Results are
written to ignored work/benchmarks; this script does not edit the USD stage.
"""

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import threading
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "isaac/diagnostics/start_app_fps_probe.py"
GPU_FIELDS = ("utilization.gpu", "utilization.memory", "memory.used", "power.draw", "temperature.gpu",
              "clocks.sm", "clocks.mem")


async def mcp_call(url, name, arguments=None):
    async with streamablehttp_client(url) as (reader, writer, _):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments or {})
    payload = (result.structuredContent or {}).get("result")
    data = json.loads(payload) if isinstance(payload, str) else payload
    if result.isError or not isinstance(data, dict) or data.get("status") != "success":
        raise RuntimeError(f"Isaac MCP {name} failed: {data or result.model_dump()}")
    return data


def docker_python(distro, container, program, *args):
    command = "source /opt/ros/humble/setup.bash && source /workspace/install/setup.bash && "
    command += "python3 /opt/rover/scripts/" + program
    command += " " + " ".join(str(arg) for arg in args)
    duration = float(args[args.index("--seconds") + 1])
    warmup = float(args[args.index("--warmup-seconds") + 1])
    result = subprocess.run(["wsl.exe", "-d", distro, "--exec", "docker", "exec",
                             container, "bash", "-lc", command], capture_output=True,
                            text=True, timeout=duration + warmup + 30)
    try:
        data = json.loads(result.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{program} returned no JSON (exit {result.returncode}): "
                           f"{result.stdout[-1000:]} {result.stderr[-1000:]}") from exc
    data["exit_code"] = result.returncode
    if result.stderr.strip():
        data["stderr_tail"] = result.stderr[-1000:]
    return data


def gpu_sample(stop, interval):
    rows = []
    fields = ",".join(GPU_FIELDS)
    while not stop.is_set():
        result = subprocess.run(["nvidia-smi", f"--query-gpu={fields}",
                                 "--format=csv,noheader,nounits"],
                                capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            try:
                values = [float(value.strip()) for value in result.stdout.splitlines()[0].split(",")]
                rows.append({"wall_time": time.time(), **dict(zip(GPU_FIELDS, values))})
            except (IndexError, ValueError):
                pass
        stop.wait(interval)
    return rows


def summarize_gpu(rows):
    summary = {"samples": len(rows)}
    for key in GPU_FIELDS:
        values = [row[key] for row in rows]
        if values:
            ordered = sorted(values)
            summary[key] = {"mean": round(statistics.mean(values), 2),
                            "p95": ordered[int(0.95 * (len(ordered) - 1))],
                            "max": max(values)}
    return summary


def required_nodes(nodes):
    return {"rgbd_sync": any("rgbd_sync" in name for name in nodes),
            "rtabmap": any(name.endswith("/rtabmap") for name in nodes),
            "wheel_odometry": any("wheel_odometry" in name for name in nodes),
            "controller_server": any("controller_server" in name for name in nodes),
            "planner_server": any("planner_server" in name for name in nodes),
            "bt_navigator": any("bt_navigator" in name for name in nodes)}


def container_log(distro, container, path):
    result = subprocess.run(["wsl.exe", "-d", distro, "--exec", "docker", "exec",
                             container, "cat", path], capture_output=True, timeout=15)
    return result.stdout if result.returncode == 0 else b""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("teleop", "full"), required=True)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--warmup-seconds", type=int, default=2)
    parser.add_argument("--gpu-interval", type=float, default=0.5)
    parser.add_argument("--distro", default="Ubuntu")
    parser.add_argument("--container", default="aiaa_rover_dev")
    parser.add_argument("--mcp-url", default="http://127.0.0.1:8000/mcp")
    parser.add_argument("--play", action="store_true", help="Start the paused timeline through MCP")
    args = parser.parse_args()
    if args.seconds <= 0 or args.warmup_seconds < 0 or args.gpu_interval <= 0:
        parser.error("seconds and GPU interval must be positive; warmup must be nonnegative")

    scene = asyncio.run(mcp_call(args.mcp_url, "get_scene_info"))
    state = asyncio.run(mcp_call(args.mcp_url, "get_simulation_state"))
    if args.play and state.get("timeline_state") != "playing":
        asyncio.run(mcp_call(args.mcp_url, "play_simulation"))
        state = asyncio.run(mcp_call(args.mcp_url, "get_simulation_state"))
    if state.get("timeline_state") != "playing":
        parser.error("Isaac timeline must be playing; use --play to start it")
    if Path(scene["stage_path"]).name != "CAMERASYNCSSMOETIMES.usd":
        parser.error("Benchmark expects the canonical saved stage")
    with Path(scene["stage_path"]).open("rb") as stage_file:
        stage_hash = hashlib.file_digest(stage_file, "sha256").hexdigest()
    gpu_info = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,power.limit",
         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
    repo_revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   capture_output=True, text=True, timeout=10)

    label = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + args.mode
    output_dir = ROOT / "work/benchmarks"
    output_dir.mkdir(parents=True, exist_ok=True)
    fps_path = ROOT / "work" / f"live_fps_{label}.json"
    if fps_path.exists():
        raise RuntimeError(f"Refusing to reuse existing Kit FPS result: {fps_path}")
    code = (f"AIAA_PROBE_LABEL = {label!r}\n"
            f"AIAA_PROBE_SECONDS = {float(args.seconds)!r}\n"
            f"AIAA_PROBE_WARMUP_SECONDS = {float(args.warmup_seconds)!r}\n"
            + PROBE.read_text(encoding="utf-8"))
    nav_log_before = (container_log(args.distro, args.container,
                                    "/tmp/aiaa_rover_navigation.log")
                      if args.mode == "full" else b"")
    asyncio.run(mcp_call(args.mcp_url, "execute_script", {"code": code}))

    stop = threading.Event()
    started = time.time()
    with ThreadPoolExecutor(max_workers=3) as pool:
        gpu_future = pool.submit(gpu_sample, stop, args.gpu_interval)
        camera_future = pool.submit(docker_python, args.distro, args.container,
                                    "check_camera_sync.py", "--seconds", args.seconds,
                                    "--warmup-seconds", args.warmup_seconds,
                                    "--target-profile")
        stack_future = pool.submit(docker_python, args.distro, args.container,
                                   "benchmark_ros_stack.py", "--seconds", args.seconds,
                                   "--warmup-seconds", args.warmup_seconds)
        try:
            camera = camera_future.result()
            stack = stack_future.result()
        finally:
            stop.set()
        gpu_rows = gpu_future.result()

    deadline = time.monotonic() + 10
    while not fps_path.exists() and time.monotonic() < deadline:
        time.sleep(0.2)
    if not fps_path.exists():
        raise RuntimeError(f"Kit FPS probe did not write {fps_path}")
    kit = json.loads(fps_path.read_text(encoding="utf-8"))
    nav_log_after = (container_log(args.distro, args.container,
                                   "/tmp/aiaa_rover_navigation.log")
                     if args.mode == "full" else b"")
    nav_delta = (nav_log_after[len(nav_log_before):] if nav_log_after.startswith(nav_log_before)
                 else nav_log_after).decode("utf-8", errors="replace")
    nav_rate_warnings = len(re.findall(r"missed its desired rate", nav_delta))
    nav_timeout_warnings = len(re.findall(r"timed out|Timed out", nav_delta))
    node_checks = required_nodes(stack["nodes"]) if args.mode == "full" else {}
    checks = {
        "kit_fps_at_least_30": kit["app_fps"] >= 30,
        "camera_1280x800_30hz_and_pairs": camera.get("target_profile_pass") is True,
        "clock_realtime": (stack["real_time_factor"] or 0) >= 1,
        "scan_present": stack["topics"]["scan"]["count"] > 0,
        "odom_present": stack["topics"]["odom"]["count"] > 0,
    }
    if args.mode == "full":
        checks.update({"joint_states_present": stack["topics"]["joint_states"]["count"] > 0,
                       "map_present": stack["topics"]["map"]["count"] > 0,
                       "scan_wall_hz_at_least_9_5": stack["topics"]["scan"]["wall_hz"] >= 9.5,
                       **node_checks})
    result = {
        "label": label, "mode": args.mode, "stage": scene["stage_path"],
        "stage_sha256": stage_hash,
        "repo_commit": repo_revision.stdout.strip() if repo_revision.returncode == 0 else None,
        "gpu_identity": gpu_info.stdout.strip() if gpu_info.returncode == 0 else None,
        "started_unix": started, "seconds": args.seconds,
        "warmup_seconds": args.warmup_seconds,
        "kit": kit, "camera": camera, "ros_stack": stack,
        "gpu": summarize_gpu(gpu_rows), "gpu_samples": gpu_rows,
        "nav2_rate_warnings": nav_rate_warnings,
        "nav2_timeout_warnings": nav_timeout_warnings,
        "checks": checks, "pass": all(checks.values()),
        "note": "NVIDIA GPU utilization is sampled activity, not an isolated render-time measurement; WDDM does not report per-process VRAM here.",
    }
    output = output_dir / f"{label}.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"result": str(output), "pass": result["pass"],
                      "checks": checks, "kit_fps": kit["app_fps"],
                      "camera_rgb_hz": camera["streams"]["rgb"]["wall_hz"],
                      "camera_depth_hz": camera["streams"]["depth"]["wall_hz"],
                      "clock_rtf": stack["real_time_factor"],
                      "gpu": result["gpu"]}, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
