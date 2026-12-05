[CmdletBinding()]
param(
    [ValidateSet('CameraPair', 'CameraOak', 'NovaCarterRos2')]
    [string]$Scenario = 'CameraPair',
    [int]$Frames = 600,
    [switch]$GpuFrameTime,
    [string]$IsaacRoot
)

$ErrorActionPreference = 'Stop'
if ($Frames -lt 30) { throw 'Frames must be at least 30.' }
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
if (-not $IsaacRoot) {
    $IsaacRoot = if ($env:ISAAC_SIM_ROOT) { $env:ISAAC_SIM_ROOT } else {
        'C:\isaac-sim\_build\windows-x86_64\release'
    }
}
$python = Join-Path $IsaacRoot 'python.bat'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Isaac Sim Python launcher not found: $python"
}
$kit = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '(?i)^isaac-sim(\.exe)?$|^kit(\.exe)?$'
}
if ($kit) { throw 'Close Isaac Sim first; the reference benchmark needs the GPU to itself.' }

$examples = Join-Path $IsaacRoot 'standalone_examples\benchmarks'
$script = if ($Scenario -eq 'NovaCarterRos2') {
    Join-Path $examples 'benchmark_robots_nova_carter_ros2.py'
} else {
    Join-Path $examples 'benchmark_camera.py'
}
if (-not (Test-Path -LiteralPath $script -PathType Leaf)) {
    throw "NVIDIA reference benchmark not found: $script"
}
$args = @($script, '--num-frames', "$Frames", '--num-gpus', '1',
          '--backend-type', 'LocalLogMetrics',
          '--/persistent/isaac/asset_root/default=https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.1')
switch ($Scenario) {
    'CameraPair' { $args += @('--num-cameras', '2', '--resolution', '1280', '720') }
    'CameraOak' { $args += @('--num-cameras', '1', '--resolution', '1280', '800') }
    'NovaCarterRos2' {
        $args += @('--num-robots', '1', '--enable-3d-lidar', '1',
                   '--enable-2d-lidar', '2', '--enable-hawks', '4')
    }
}
if ($GpuFrameTime) { $args += '--gpu-frametime' }
$outputDir = Join-Path $repo 'work\benchmarks'
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$log = Join-Path $outputDir "nvidia_${Scenario}_${stamp}.log"
Write-Host "Running NVIDIA $Scenario ($Frames frames); log: $log"
& $python @args *> $log
$exitCode = $LASTEXITCODE
Get-Content -LiteralPath $log | Select-String -Pattern 'Mean FPS for phase: benchmark|GPU Frametime|Runtime for phase:|ERROR|Traceback' | Select-Object -Last 25
if ($exitCode -ne 0) { throw "NVIDIA benchmark exited $exitCode; inspect $log" }
Write-Host "Completed NVIDIA $Scenario; log: $log"
