[CmdletBinding()]
param(
    [string]$IsaacRoot,
    [string]$Scene,
    [switch]$SandDeformation,
    [switch]$CpuPhysics,
    [switch]$GpuPhysics,
    [switch]$NoOak,
    [switch]$VisualOdom,
    [switch]$Headless,
    [switch]$Mcp,
    [switch]$Tracy,
    [string]$OakResolution,
    [string]$OakTickRateHz,
    [ValidateSet('MinimalTextured', 'RealTime')]
    [string]$RenderMode,
    [string]$McpRoot,
    [ValidateSet('jazzy', 'humble')]
    [string]$RosDistro = 'humble'
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

$envFile = Join-Path $repo '.env'
if (Test-Path -LiteralPath $envFile) {
    Get-Content -LiteralPath $envFile | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim(), 'Process')
        }
    }
}
if ($CpuPhysics -and $GpuPhysics) {
    throw 'Choose either -CpuPhysics or -GpuPhysics, not both.'
}
if ($VisualOdom -and ($NoOak -or $env:ROVER_OAK_ENABLED -eq '0')) {
    throw 'Visual odometry needs OAK RGB and depth; remove -NoOak and set ROVER_OAK_ENABLED=1.'
}
if ($env:ROVER_CPU_PHYSICS -and $env:ROVER_CPU_PHYSICS -notin @('0', '1')) {
    throw 'ROVER_CPU_PHYSICS must be 1 (CPU) or 0 (GPU).'
}
$cpuPhysicsEnabled = if ($GpuPhysics) { $false } elseif ($CpuPhysics) { $true } else {
    $env:ROVER_CPU_PHYSICS -ne '0'
}

if (-not $IsaacRoot) {
    $IsaacRoot = if ($env:ISAAC_SIM_ROOT) {
        $env:ISAAC_SIM_ROOT
    } else {
        'C:\isaac-sim\_build\windows-x86_64\release'
    }
}
$kitExe = Join-Path $IsaacRoot 'kit\kit.exe'
$appKit = Join-Path $IsaacRoot 'apps\isaacsim.exp.full.kit'
if (-not (Test-Path -LiteralPath $kitExe)) {
    throw "Isaac Sim Kit executable not found: $kitExe. Set ISAAC_SIM_ROOT or pass -IsaacRoot."
}
if (-not (Test-Path -LiteralPath $appKit)) {
    throw "Isaac Sim full application definition not found: $appKit"
}
$existing = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match '(?i)^isaac-sim(\.exe)?$|^kit(\.exe)?$' }
if ($existing) {
    $requestedDomain = if ($env:ROS_DOMAIN_ID) { $env:ROS_DOMAIN_ID } else { '0' }
    Write-Host 'Isaac Sim/Kit is already running; leaving the open stage untouched.' -ForegroundColor Yellow
    $existing | Select-Object Name, ProcessId | Format-Table -AutoSize
    Write-Warning "The running Isaac Sim process keeps its original ROS environment and physics mode. Restart it to apply ROS $RosDistro / Fast DDS / domain $requestedDomain and the selected physics mode."
    if ($SandDeformation -or $env:ROVER_SAND_DEFORMATION -eq '1') {
        Write-Warning 'Sand deformation cannot attach to an already running Isaac Sim process. Save any open scene changes, close Isaac Sim, and relaunch with -SandDeformation.'
    }
    if ($NoOak -or $env:ROVER_OAK_ENABLED -eq '0') {
        Write-Warning 'The OAK camera mode cannot be changed in an already running Isaac Sim process. Save and relaunch to apply -NoOak.'
    }
    if ($VisualOdom) {
        Write-Warning 'Visual odometry TF ownership cannot be changed in an already running Isaac Sim process. Save and relaunch.'
    }
    return
}

if (-not $Scene) {
    $Scene = if ($SandDeformation -or $env:ROVER_SAND_DEFORMATION -eq '1') {
        Join-Path $repo 'scenes\Rover_Simulation_SAND_CANDIDATE.usd'
    } else {
        & (Join-Path $PSScriptRoot 'select_rover_scene.ps1') -Repo $repo
    }
}
if (-not [IO.Path]::IsPathRooted($Scene)) {
    $Scene = Join-Path $repo $Scene
}
if (-not (Test-Path -LiteralPath $Scene -PathType Leaf)) {
    throw "Scene not found: $Scene"
}
if ($SandDeformation -or $env:ROVER_SAND_DEFORMATION -eq '1') {
    $canonicalScene = Join-Path $repo 'scenes\Rover_Simulation.usd'
    if ((Test-Path -LiteralPath $canonicalScene -PathType Leaf) -and
            (Get-Item -LiteralPath $Scene).LastWriteTimeUtc -lt
            (Get-Item -LiteralPath $canonicalScene).LastWriteTimeUtc) {
        throw 'Sand derivative predates the canonical scene; rebuild it with terrain/build_sand_scene.py --overwrite before launching sand mode.'
    }
}

# Prefer the bundled Humble libraries to match the Docker ROS runtime.
# Jazzy remains available for installs that do not bundle Humble.
$rosLib = Join-Path $IsaacRoot "exts\isaacsim.ros2.core\$RosDistro\lib"
if (-not (Test-Path -LiteralPath $rosLib)) {
    throw "Isaac Sim ROS 2 libraries not found for '$RosDistro': $rosLib"
}
$env:ROS_DISTRO = $RosDistro
$env:RMW_IMPLEMENTATION = 'rmw_fastrtps_cpp'
$env:ROS_DOMAIN_ID = if ($env:ROS_DOMAIN_ID) { $env:ROS_DOMAIN_ID } else { '0' }
$env:isaac_sim_package_path = $IsaacRoot
$ddsProfile = Join-Path $repo 'docker\fastdds_tcp_dynamic_windows.xml'
if (-not (Test-Path -LiteralPath $ddsProfile -PathType Leaf)) {
    throw "Fast DDS dynamic TCP profile not found: $ddsProfile"
}
$wslDistro = if ($env:WSL_DISTRO) { $env:WSL_DISTRO } else { 'Ubuntu' }
$wslAddressOutput = @(& wsl.exe -d $wslDistro -- bash -lc 'hostname -I')
if ($LASTEXITCODE -ne 0) {
    throw "Could not query WSL distro '$wslDistro' for the Fast DDS discovery peer address."
}
$wslIpv4 = [regex]::Match(($wslAddressOutput -join ' '), '\b(?:\d{1,3}\.){3}\d{1,3}\b').Value
if (-not $wslIpv4) { throw "WSL distro '$wslDistro' has no IPv4 address for Fast DDS discovery." }
$wslRouteOutput = @(& wsl.exe -d $wslDistro -- ip -4 route show default)
if ($LASTEXITCODE -ne 0) { throw "Could not query the WSL default route for Fast DDS interface selection." }
$wslGatewayIp = [regex]::Match(($wslRouteOutput -join ' '), '\bdefault via ((?:\d{1,3}\.){3}\d{1,3})\b').Groups[1].Value
if (-not $wslGatewayIp) { throw "WSL distro '$wslDistro' has no default-route IPv4 address." }
$env:ROVER_DDS_PEER_IP = $wslIpv4
$env:ROVER_DDS_LOCAL_IP = $wslGatewayIp
$resolvedDdsProfile = Join-Path $env:TEMP "aiaa_rover_fastdds_$PID.xml"
$ddsProfileText = [IO.File]::ReadAllText($ddsProfile).Replace('${ROVER_DDS_PEER_IP}', $wslIpv4).Replace('${ROVER_DDS_LOCAL_IP}', $wslGatewayIp)
[IO.File]::WriteAllText($resolvedDdsProfile, $ddsProfileText, [Text.UTF8Encoding]::new($false))
$env:FASTRTPS_DEFAULT_PROFILES_FILE = $resolvedDdsProfile
$env:FASTDDS_DEFAULT_PROFILES_FILE = $resolvedDdsProfile
Write-Host 'Fast DDS UDP discovery and dynamic TCP data transport enabled for this Isaac Sim process.' -ForegroundColor Cyan
$pathEntries = @($env:PATH -split ';' | Where-Object { $_ -and $_ -ine $rosLib })
$env:PATH = ($pathEntries + $rosLib) -join ';'

$repoAlias = Join-Path $IsaacRoot '_aiaa_rover_simulation_repo'
if (Test-Path -LiteralPath $repoAlias) {
    $aliasItem = Get-Item -LiteralPath $repoAlias
    if ($aliasItem.LinkType -ne 'Junction' -or -not $aliasItem.Target) {
        throw "Refusing to use '$repoAlias'; it exists but is not a repository junction."
    }
    $resolvedAlias = [IO.Path]::GetFullPath([string]$aliasItem.Target).TrimEnd('\')
    if (-not $resolvedAlias.Equals($repo.TrimEnd('\'), [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to use existing Isaac Sim repo alias '$repoAlias'; it resolves to '$resolvedAlias', not '$repo'."
    }
} else {
    New-Item -ItemType Junction -Path $repoAlias -Target $repo | Out-Null
}
$openSceneScript = Join-Path $repoAlias 'isaac\diagnostics\open_scene_on_start.py'
if (-not (Test-Path -LiteralPath $openSceneScript)) {
    throw "Isaac Sim stage-open helper not found through the repo alias: $openSceneScript"
}

$env:AIAA_ROVER_SCENE = $Scene
$sandEnabled = $SandDeformation -or $env:ROVER_SAND_DEFORMATION -eq '1'
$env:AIAA_ROVER_SAND_DEFORMATION = if ($sandEnabled) { '1' } else { '0' }
$env:AIAA_ROVER_CPU_PHYSICS = if ($cpuPhysicsEnabled) { '1' } else { '0' }
$oakTickRate = if ($OakTickRateHz) { $OakTickRateHz } elseif ($env:ROVER_OAK_TICK_RATE_HZ) { $env:ROVER_OAK_TICK_RATE_HZ } else { '30' }
$parsedOakTickRate = 0.0
if (-not [double]::TryParse($oakTickRate, [Globalization.NumberStyles]::Float,
        [Globalization.CultureInfo]::InvariantCulture, [ref]$parsedOakTickRate) -or
        [double]::IsNaN($parsedOakTickRate) -or
        [double]::IsInfinity($parsedOakTickRate) -or $parsedOakTickRate -lt 0) {
    throw 'ROVER_OAK_TICK_RATE_HZ must be a nonnegative number (0 keeps the saved camera cadence).'
}
$env:AIAA_ROVER_OAK_TICK_RATE_HZ = $oakTickRate
$oakResolution = if ($OakResolution) { $OakResolution } elseif ($env:ROVER_OAK_RESOLUTION) { $env:ROVER_OAK_RESOLUTION } else { '1280x800' }
if ($oakResolution -notmatch '^([1-9][0-9]{0,3})x([1-9][0-9]{0,3})$' -or
        [int]$Matches[1] -gt 4096 -or [int]$Matches[2] -gt 4096) {
    throw 'ROVER_OAK_RESOLUTION must be WIDTHxHEIGHT with each dimension from 1 to 4096.'
}
$env:AIAA_ROVER_OAK_RESOLUTION = $oakResolution
$oakEnabled = -not ($NoOak -or $env:ROVER_OAK_ENABLED -eq '0')
$env:AIAA_ROVER_OAK_ENABLED = if ($oakEnabled) { '1' } else { '0' }
$selectedRenderMode = if ($RenderMode) { $RenderMode } elseif ($env:ROVER_RENDER_MODE) { $env:ROVER_RENDER_MODE } elseif ($oakEnabled) { 'MinimalTextured' } else { 'RealTime' }
if ($selectedRenderMode -ieq 'MinimalTextured') { $selectedRenderMode = 'MinimalTextured' }
elseif ($selectedRenderMode -ieq 'RealTime') { $selectedRenderMode = 'RealTime' }
else {
    throw 'ROVER_RENDER_MODE must be MinimalTextured or RealTime.'
}
$env:AIAA_ROVER_RENDER_MODE = $selectedRenderMode
$env:AIAA_ROVER_VISUAL_ODOM = if ($VisualOdom) { '1' } else { '0' }
$env:AIAA_ROVER_HEADLESS = if ($Headless) { '1' } else { '0' }
Write-Host "Launching Isaac Sim with ROS $RosDistro / Fast DDS / domain $env:ROS_DOMAIN_ID" -ForegroundColor Cyan
Write-Host "Fast DDS discovery interface: $env:ROVER_DDS_LOCAL_IP; peer: WSL $env:ROVER_DDS_PEER_IP" -ForegroundColor Cyan
Write-Host "RTX render mode: $selectedRenderMode." -ForegroundColor Cyan
Write-Host "Opening scene: $Scene"
if ($sandEnabled) {
    Write-Host 'Wheel-driven sand deformation enabled.' -ForegroundColor Cyan
}
if ($cpuPhysicsEnabled) {
    Write-Host 'CPU physics with MBP broadphase enabled for this launch.' -ForegroundColor Cyan
} else {
    Write-Host 'GPU physics with GPU broadphase enabled for this launch.' -ForegroundColor Cyan
}
if (-not $oakEnabled) {
    Write-Host 'OAK RGB/depth render pipeline disabled for fast teleop.' -ForegroundColor Cyan
} elseif ($parsedOakTickRate -gt 0) {
    Write-Host "OAK camera tick rate: $oakTickRate Hz." -ForegroundColor Cyan
}
if ($oakEnabled) {
    Write-Host "OAK render resolution: $oakResolution." -ForegroundColor Cyan
}
if ($VisualOdom) {
    Write-Host 'RTAB-Map will own odom -> base_link; Isaac odometry moves to /sim/ground_truth/odom.' -ForegroundColor Cyan
}
$kitArgs = @($appKit)
$windowIcon = Join-Path $repoAlias 'assets\branding\isaac_window.png'
if (Test-Path -LiteralPath $windowIcon -PathType Leaf) {
    $kitArgs += "--/app/window/iconPath=`"$windowIcon`""
}
if ($Headless) {
    $kitArgs += '--no-window'
    Write-Host 'Headless mode (--no-window) enabled; timeline will auto-play.' -ForegroundColor Cyan
}
$kitArgs += @('--exec', "`"$openSceneScript`"")
if ($Tracy) {
    $kitArgs += @(
        '--enable', 'omni.kit.profiler.tracy',
        '--/profiler/enabled=true',
        '--/app/profilerBackend=tracy',
        '--/app/profileFromStart=true',
        '--/profiler/gpu=true',
        '--/profiler/gpu/tracyInject/enabled=true',
        '--/app/profilerMask=1',
        '--/profiler/channels/carb.tasking/enabled=false',
        '--/profiler/channels/carb.events/enabled=false',
        '--/plugins/carb.profiler-tracy.plugin/fibersAsThreads=false'
    )
    Write-Host 'Tracy profiling enabled from Kit startup.' -ForegroundColor Cyan
}
$mcpEnabled = $Mcp -or $env:ROVER_MCP_ENABLED -eq '1'
if ($mcpEnabled) {
    if (-not $McpRoot) {
        $McpRoot = if ($env:ISAAC_MCP_ROOT) {
            $env:ISAAC_MCP_ROOT
        } else {
            Join-Path (Split-Path $repo -Parent) 'isaacsim-mcp-server'
        }
    }
    $mcpExtDir = Join-Path $McpRoot 'isaac.sim.mcp_extension'
    if (-not (Test-Path -LiteralPath (Join-Path $mcpExtDir 'config\extension.toml'))) {
        throw "Isaac Sim MCP extension not found under '$McpRoot'. Set ISAAC_MCP_ROOT or pass -McpRoot."
    }
    # Isolate isaac.sim.mcp_extension in a dedicated folder so Kit does not scan
    # .venv, .git, scripts, etc. as extension directories.
    $mcpExtParent = Join-Path $IsaacRoot '_aiaa_mcp_exts'
    if (-not (Test-Path -LiteralPath $mcpExtParent)) {
        New-Item -ItemType Directory -Path $mcpExtParent | Out-Null
    }
    $mcpExtAlias = Join-Path $mcpExtParent 'isaac.sim.mcp_extension'
    if (Test-Path -LiteralPath $mcpExtAlias) {
        $mcpAliasItem = Get-Item -LiteralPath $mcpExtAlias
        $resolvedMcpAlias = if ($mcpAliasItem.LinkType -eq 'Junction' -and $mcpAliasItem.Target) {
            [IO.Path]::GetFullPath([string]$mcpAliasItem.Target).TrimEnd('\')
        } else { '' }
        if (-not $resolvedMcpAlias.Equals([IO.Path]::GetFullPath($mcpExtDir).TrimEnd('\'), [StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $mcpExtAlias -Force
            New-Item -ItemType Junction -Path $mcpExtAlias -Target $mcpExtDir | Out-Null
        }
    } else {
        New-Item -ItemType Junction -Path $mcpExtAlias -Target $mcpExtDir | Out-Null
    }
    $kitArgs += @('--ext-folder', "`"$mcpExtParent`"", '--enable', 'isaac.sim.mcp_extension')
    Write-Host "Isaac Sim MCP extension enabled from: $mcpExtDir" -ForegroundColor Cyan

    $mcpHttpListening = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($mcpHttpListening) {
        Write-Host 'Isaac Sim MCP HTTP server is already listening on port 8000.' -ForegroundColor Cyan
    } else {
        $mcpExe = Join-Path $McpRoot '.venv\Scripts\isaacsim-mcp-server.exe'
        $mcpPy = Join-Path $McpRoot '.venv\Scripts\python.exe'
        $mcpServerPy = Join-Path $McpRoot 'isaac_mcp\server.py'
        if (Test-Path -LiteralPath $mcpExe) {
            Start-Process -FilePath $mcpExe -WorkingDirectory $McpRoot -WindowStyle Minimized
            Write-Host "Started Isaac Sim MCP HTTP server (http://127.0.0.1:8000/mcp) from: $mcpExe" -ForegroundColor Cyan
        } elseif ((Test-Path -LiteralPath $mcpPy) -and (Test-Path -LiteralPath $mcpServerPy)) {
            Start-Process -FilePath $mcpPy -ArgumentList @('-m', 'isaac_mcp.server') -WorkingDirectory $McpRoot -WindowStyle Minimized
            Write-Host "Started Isaac Sim MCP HTTP server (http://127.0.0.1:8000/mcp) via: $mcpPy -m isaac_mcp.server" -ForegroundColor Cyan
        } else {
            Write-Warning "Isaac Sim MCP HTTP server not found under '$McpRoot\.venv\Scripts'. Start it manually so http://127.0.0.1:8000/mcp is available."
        }
    }
}
try {
    # Kit's --exec file parser splits paths at spaces even when quoted. The
    # no-space junction keeps the project itself in its original location.
    if ($env:AIAA_CAPTURE_KIT_STDIO -eq '1') {
        $captureDir = Join-Path $env:TEMP 'aiaa-isaac-stdio'
        New-Item -ItemType Directory -Path $captureDir -Force | Out-Null
        $captureStamp = Get-Date -Format 'yyyyMMdd_HHmmss'
        $stdoutCapture = Join-Path $captureDir "kit_$captureStamp.stdout.log"
        $stderrCapture = Join-Path $captureDir "kit_$captureStamp.stderr.log"
        Start-Process -FilePath $kitExe -ArgumentList $kitArgs -WorkingDirectory $IsaacRoot `
            -RedirectStandardOutput $stdoutCapture -RedirectStandardError $stderrCapture
        Write-Host "Kit stdout capture: $stdoutCapture" -ForegroundColor Cyan
        Write-Host "Kit stderr capture: $stderrCapture" -ForegroundColor Cyan
    } else {
        Start-Process -FilePath $kitExe -ArgumentList $kitArgs -WorkingDirectory $IsaacRoot
    }
} finally {
    Remove-Item Env:AIAA_ROVER_SCENE -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_SAND_DEFORMATION -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_CPU_PHYSICS -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_OAK_TICK_RATE_HZ -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_OAK_RESOLUTION -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_RENDER_MODE -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_OAK_ENABLED -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_VISUAL_ODOM -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_ROVER_HEADLESS -ErrorAction SilentlyContinue
    Remove-Item Env:ROVER_DDS_PEER_IP -ErrorAction SilentlyContinue
    Remove-Item Env:ROVER_DDS_LOCAL_IP -ErrorAction SilentlyContinue
    Remove-Item Env:FASTRTPS_DEFAULT_PROFILES_FILE -ErrorAction SilentlyContinue
    Remove-Item Env:FASTDDS_DEFAULT_PROFILES_FILE -ErrorAction SilentlyContinue
    Remove-Item Env:AIAA_CAPTURE_KIT_STDIO -ErrorAction SilentlyContinue
}
