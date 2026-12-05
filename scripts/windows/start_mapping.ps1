[CmdletBinding()]
param(
    [switch]$NoNav2,
    [switch]$Headless,
    [switch]$Mcp,
    [switch]$Tracy,
    [string]$MappingDatabase = '/workspace/work/rtabmap.db'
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
if ($env:ROVER_OAK_ENABLED -eq '0') {
    throw 'Mapping needs OAK RGB and depth; set ROVER_OAK_ENABLED=1 in .env.'
}
$distro = if ($env:WSL_DISTRO) { $env:WSL_DISTRO } else { 'Ubuntu' }
$container = if ($env:ROS_CONTAINER) { $env:ROS_CONTAINER } else { 'aiaa_rover_dev' }
$wslGateway = @(& wsl.exe -d $distro --exec bash -lc 'ip route show default | awk ''$1 == "default" { print $3; exit }''')
if ($LASTEXITCODE -ne 0) { throw "Could not query WSL distro '$distro' for its Windows DDS gateway." }
$ddsPeer = [regex]::Match(($wslGateway -join ' '), '\b(?:\d{1,3}\.){3}\d{1,3}\b').Value
if (-not $ddsPeer) { throw "WSL distro '$distro' has no IPv4 default gateway for Fast DDS discovery." }
$wslAddresses = @(& wsl.exe -d $distro --exec bash -lc 'hostname -I')
if ($LASTEXITCODE -ne 0) { throw "Could not query WSL distro '$distro' for its local DDS address." }
$ddsLocal = [regex]::Match(($wslAddresses -join ' '), '\b(?:\d{1,3}\.){3}\d{1,3}\b').Value
if (-not $ddsLocal) { throw "WSL distro '$distro' has no IPv4 address for local DDS discovery." }
$scene = Join-Path $repo 'scenes\CAMERASYNCSSMOETIMES.usd'
if (-not (Test-Path -LiteralPath $scene -PathType Leaf)) {
    throw "Canonical scene is missing: $scene"
}
$existingKit = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match '(?i)^isaac-sim(\.exe)?$|^kit(\.exe)?$' }
if ($existingKit) {
    throw 'Close the running Isaac Sim process after saving its work; mapping must launch a fresh Kit process with visual-odometry TF ownership.'
}

function Invoke-WslBash([string]$Command) {
    $payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Command))
    & wsl.exe -d $distro --exec bash -lc "source <(printf %s $payload | base64 -d)"
    if ($LASTEXITCODE -ne 0) { throw "WSL command failed with exit code $LASTEXITCODE" }
}

$linuxRepo = (& wsl.exe -d $distro --exec wslpath -a $repo).Trim()
if ($LASTEXITCODE -ne 0 -or -not $linuxRepo) { throw 'Could not map the repository into WSL.' }
$runningContainers = @(& wsl.exe -d $distro --exec docker ps --format '{{.Names}}')
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect WSL Docker containers.' }
if ($container -in $runningContainers) {
    $existingProcesses = @(& wsl.exe -d $distro --exec docker exec $container ps -eo args=)
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect processes in $container." }
    if (@($existingProcesses | Where-Object { $_ -match 'teleop_publisher|teleop_twist_keyboard|ros2 launch cometbot_control (mapping|navigation)\.launch\.py' }).Count -gt 0) {
        throw 'Teleop or mapping/navigation is already running. Stop those nodes before rebuilding the container for mapping.'
    }
}
Invoke-WslBash "cd '$linuxRepo' && ROVER_DDS_PEER_IP='$ddsPeer' ROVER_DDS_LOCAL_IP='$ddsLocal' docker compose -f docker/compose.yaml up -d --build"
& wsl.exe -d $distro --exec docker exec $container bash -lc 'for i in {1..180}; do test -f /tmp/rover_colcon_ready && exit 0; sleep 1; done; exit 1'
if ($LASTEXITCODE -ne 0) {
    throw 'ROS workspace build did not finish within 180 seconds; inspect docker logs aiaa_rover_dev.'
}
$processes = @(& wsl.exe -d $distro --exec docker exec $container ps -eo args=)
if ($LASTEXITCODE -ne 0) { throw "Could not inspect processes in $container." }
if (@($processes | Where-Object { $_ -match 'teleop_publisher|teleop_twist_keyboard|ros2 launch cometbot_control (mapping|navigation)\.launch\.py' }).Count -gt 0) {
    throw 'Teleop or mapping/navigation is already running in the container. Stop those nodes before starting a new mapping session.'
}

$isaacArgs = @{ Scene = $scene; VisualOdom = $true }
if ($Headless) { $isaacArgs.Headless = $true }
if ($Mcp) { $isaacArgs.Mcp = $true }
if ($Tracy) { $isaacArgs.Tracy = $true }
& (Join-Path $PSScriptRoot 'start_isaac_sim.ps1') @isaacArgs
$mapping = "source /opt/ros/humble/setup.bash && source /workspace/install/setup.bash && mkdir -p /workspace/work && ros2 launch cometbot_control mapping.launch.py database_path:=$MappingDatabase > /tmp/aiaa_rover_mapping.log 2>&1"
Invoke-WslBash "docker exec -d $container bash -lc '$mapping'"
if (-not $NoNav2) {
    $navigation = 'source /opt/ros/humble/setup.bash && source /workspace/install/setup.bash && ros2 launch cometbot_control navigation.launch.py > /tmp/aiaa_rover_navigation.log 2>&1'
    Invoke-WslBash "docker exec -d $container bash -lc '$navigation'"
}
if ($Headless) {
    Write-Host 'Headless Isaac Sim starts playing automatically. Mapping logs: /tmp/aiaa_rover_mapping.log in the ROS container.'
} else {
    Write-Host 'Press Play in Isaac Sim. Mapping logs: /tmp/aiaa_rover_mapping.log in the ROS container.'
}
if (-not $NoNav2) { Write-Host 'Navigation logs: /tmp/aiaa_rover_navigation.log in the ROS container.' }
