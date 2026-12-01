# Agentic harness prototype

`agentic/sitl_harness.py` is an offline harness prototype. In its current
default CLI configuration it **does not inspect or control the live Isaac
stage**, publish ROS topics, or validate the live sensor pipeline. Its bridge
returns deterministic mock state. Treat its JSON report as a software-path
check only, not simulation acceptance. For live ROS/Isaac checks, use
[`docs/interfaces.md`](../docs/interfaces.md), the relevant subsystem guide,
and the runtime procedures in [`docs/setup/launch.md`](../docs/setup/launch.md).

## What the code currently does

| Component | Implementation | Output and limitation |
| --- | --- | --- |
| CLI/task selection | `sitl_harness.py`, `tasks/{wheel_motion,onboarding,camera_sync}.py` | Runs a task and writes JSON to `work/sitl_test_report.json` by default. |
| Simulated Isaac tool bridge | `base.py:IsaacSimMCPBridge` | `--mock-sim` is an `argparse store_true` flag whose default is already `true`; the current CLI therefore has no supported way to turn mock mode off. No ROS topic is published. |
| Mock environment | `IsaacSimMCPBridge._mock_tool_execution` | Synthesizes position, joint velocities, stage properties, and camera metadata in Python. These values do not come from USD, PhysX, a camera, or ROS. |
| Model choice | `base.py:LocalLlmAgent` | Attempts an OpenAI-compatible chat-completions request at `--endpoint`; when unavailable it falls back to a local heuristic planner. An LLM response selects a hard-coded tool name but does not make the mock bridge live. |
| Report | `GenericAgenticHarness.run_task` | Records task metrics and pass/fail from whichever bridge ran; verify the bridge mode before interpreting it. |

`IsaacSimMCPBridge` contains a custom HTTP POST path to
`http://127.0.0.1:8211/mcp/call` when constructed outside mock mode, but the
checked-in CLI currently forces mock mode and silently falls back to mock
results after a connection error. That path has not been accepted as an
end-to-end MCP integration. The available tool schema is hard-coded in
`base.py`; the harness does not currently discover a standard MCP server's
tools through protocol negotiation.

## Run the offline prototype

From the repository root:

```powershell
py agentic/sitl_harness.py --task wheel_motion
py agentic/sitl_harness.py --task onboarding
py agentic/sitl_harness.py --task camera_sync
```

The supported choices are the keys printed by `--help`. The current code uses
`wheel_motion`, `onboarding_audit`, and `camera_sync`; it does not use the
short names `drive`, `onboarding`, or `camera` shown in older notes. Configure
a local model with `--endpoint` and `--model` if desired; that affects the
planner request only. The mock tool results remain synthetic. Do not use
`--mock-sim=false`: `argparse` defines this as a boolean store-true option, so
that spelling is not supported.

Run the harness unit tests with:

```powershell
py -m pytest tests/test_agentic_harness.py
```

The JSON report contains the task name, attempts, chosen tool actions, task
metrics, and success status. In mock mode, metrics such as displacement or
camera FPS are fixed fixture behavior from `base.py` and cannot establish
rover motion or a published stream.

## What is required for live acceptance

The harness would need a verified live Isaac bridge with a documented protocol,
an explicit CLI switch that cannot silently fall back to mock results, and
tests that fail closed when live telemetry is missing. Live camera cadence and
ROS topic payloads should be measured with the dedicated ROS probes, not this
mock harness. See the [interface acceptance criteria](../docs/interfaces.md#acceptance-criteria-and-current-evidence).
