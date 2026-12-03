# Lesson 03: Agentic harness prototype and mock testing

## Overview

This lesson shows how the repository's Python harness selects task actions,
checks task assertions, and writes a report. It currently exercises a
deterministic **mock bridge**, not live Isaac Sim or ROS 2. Its pass result is
not evidence that a rover moved, a USD prim was inspected, or a camera topic
was received. See the [agentic implementation guide](../agentic/README.md) and
[published interface acceptance criteria](../docs/interfaces.md).

## 1. Current data flow

```mermaid
flowchart LR
    Task["Task objective"] --> Planner["Local LLM request or heuristic fallback"]
    Planner -->|"Selects hard-coded tool action"| Harness["GenericAgenticHarness"]
    Harness --> Mock["Python mock bridge"]
    Mock -->|"Synthetic pose, stage, or camera state"| Check["Task assertion"]
    Check --> Report["work/sitl_test_report.json"]
```

`agentic/sitl_harness.py` creates the task, LLM planner, and bridge. The
`--mock-sim` CLI flag is a `store_true` option with a default of `true`, so the
current CLI always runs in mock mode. A local LLM endpoint may choose a
hard-coded action; if it is unavailable the heuristic planner is used. The
bridge returns fixture values from `agentic/base.py` and does not publish ROS
topics or step the actual PhysX timeline.

## 2. Run the tasks

From the repository root:

```powershell
py agentic/sitl_harness.py --task drive
py agentic/sitl_harness.py --task onboarding
py agentic/sitl_harness.py --task camera
```

The accepted short aliases above map to `wheel_motion`, `onboarding_audit`, and
`camera_sync`. Each task makes assertions against mock responses. The JSON
report defaults to `work/sitl_test_report.json`; pass `--output-report` to
choose another path. To check the harness code itself:

```powershell
py -m pytest tests/test_agentic_harness.py
```

## 3. Inspect the report

Open `work/sitl_test_report.json` and review the task name, planner action,
bridge result, metrics, and pass/fail reasons. In the wheel task, for example,
the mock bridge computes a synthetic displacement from the requested wheel
speed. That number is useful for checking task logic, but it is not a physical
measurement. The onboarding task reads preloaded mock properties; the camera
task reads mock render-product metadata, not image messages or header stamps.

## 4. Know what a live test would require

A live integration would need a verified Isaac bridge, a switch that genuinely
disables mock mode, and failure behavior that refuses to replace missing live
telemetry with fixtures. The current custom HTTP fallback has not met that
criterion. Use the ROS topic probes and Isaac runtime checks in the subsystem
guides for current acceptance; do not describe this harness as a live MCP
verification tool.

**Question:** Why can a passing mock assertion not close a camera or motion
acceptance criterion?

<details>
<summary>Answer</summary>

The assertion consumes values synthesized by Python rather than messages from
the camera graph or state from PhysX. A live check must receive the topic
payload, validate its frame/time/content, and confirm the downstream behavior.
</details>
