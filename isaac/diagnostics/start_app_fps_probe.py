"""Sample the running Kit update loop without blocking it, via MCP execute_script."""

import builtins
import json
from pathlib import Path
import time

import carb
import omni.kit.app
import omni.timeline
import omni.usd

label = globals().get("AIAA_PROBE_LABEL", "baseline")
if not label.replace("_", "").isalnum():
    raise ValueError("Probe label must contain only letters, digits, and underscores")
duration = 30.0 if label.endswith("_30s") else 10.0
stage = omni.usd.get_context().get_stage()
timeline = omni.timeline.get_timeline_interface()
if not timeline.is_playing():
    raise RuntimeError("Timeline must be playing before an application FPS probe")
output = Path(stage.GetRootLayer().identifier).parent.parent / "work" / f"live_fps_{label}.json"
camera = stage.GetPrimAtPath("/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB")
graph_path = "/CameraActionGraph" if stage.GetPrimAtPath("/CameraActionGraph/CreateRP").IsValid() else "/ActionGraph"
render_product = stage.GetPrimAtPath(graph_path + "/CreateRP")
settings = carb.settings.get_settings()
metadata = {
    "label": label,
    "scene": stage.GetRootLayer().identifier,
    "camera_graph_active": stage.GetPrimAtPath(graph_path).IsActive(),
    "camera_tick_hz": camera.GetAttribute("omni:sensor:tickRate").Get(),
    "width": render_product.GetAttribute("inputs:width").Get() if render_product.IsValid() else None,
    "height": render_product.GetAttribute("inputs:height").Get() if render_product.IsValid() else None,
    "stage_time_codes_per_second": stage.GetTimeCodesPerSecond(),
    "fast_mode": settings.get("/app/player/useFastMode"),
}
start_wall = time.monotonic()
start_sim = timeline.get_current_time()
timestamps = []


def on_update(_event):
    now = time.monotonic()
    timestamps.append(now)
    if now - start_wall < duration:
        return
    builtins._aiaa_perf_subscription.unsubscribe()
    elapsed = now - start_wall
    intervals = [right - left for left, right in zip(timestamps, timestamps[1:])]
    intervals.sort()
    data = {
        **metadata,
        "wall_seconds": elapsed,
        "sim_seconds": timeline.get_current_time() - start_sim,
        "updates": len(timestamps),
        "app_fps": len(timestamps) / elapsed,
        "mean_update_ms": 1000 * sum(intervals) / len(intervals) if intervals else None,
        "p95_update_ms": 1000 * intervals[int(0.95 * (len(intervals) - 1))] if intervals else None,
    }
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    builtins._aiaa_perf_subscription = None


old_subscription = getattr(builtins, "_aiaa_perf_subscription", None)
if old_subscription is not None:
    raise RuntimeError("An application FPS probe is already running")
builtins._aiaa_perf_subscription = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(on_update)
print("Application FPS probe started", label, "output", output)
