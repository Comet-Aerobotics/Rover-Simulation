[CmdletBinding()]
param(
    [switch]$NoNav2,
    [int]$TimeoutSeconds = 60
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$distro = if ($env:WSL_DISTRO) { $env:WSL_DISTRO } else { 'Ubuntu' }
$container = if ($env:ROS_CONTAINER) { $env:ROS_CONTAINER } else { 'aiaa_rover_dev' }

$linuxRepo = (& wsl.exe -d $distro --exec wslpath -a $repo).Trim()
if ($LASTEXITCODE -ne 0 -or -not $linuxRepo) {
    throw 'Could not map the repository path into WSL.'
}
$wslGateway = @(& wsl.exe -d $distro -- ip -4 route show default)
$ddsPeer = [regex]::Match(($wslGateway -join ' '), '\bdefault via ((?:\d{1,3}\.){3}\d{1,3})\b').Groups[1].Value
$wslAddresses = @(& wsl.exe -d $distro -- hostname -I)
$ddsLocal = [regex]::Match(($wslAddresses -join ' '), '\b(?:\d{1,3}\.){3}\d{1,3}\b').Value
if (-not $ddsPeer -or -not $ddsLocal) { throw 'Could not resolve Windows/WSL DDS addresses.' }

Write-Host "Ensuring $container is running..."
& wsl.exe -d $distro --exec bash -lc "cd '$linuxRepo' && ROVER_DDS_PEER_IP='$ddsPeer' ROVER_DDS_LOCAL_IP='$ddsLocal' docker compose -f docker/compose.yaml up -d"
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to start Docker container.'
}

Write-Host 'Waiting for colcon workspace build (/tmp/rover_colcon_ready)...'
& wsl.exe -d $distro --exec docker exec $container bash -lc 'for i in $(seq 1 180); do test -f /tmp/rover_colcon_ready && exit 0; sleep 1; done; exit 1'
if ($LASTEXITCODE -ne 0) {
    throw 'ROS workspace build did not finish within 180 seconds.'
}

Write-Host 'Ensuring foxglove_bridge uses the same dynamic TCP DDS profile...'
$foxgloveProfile = '/tmp/aiaa_foxglove_fastdds.xml'
& wsl.exe -d $distro --exec docker cp "${container}:/tmp/fastdds.xml" $foxgloveProfile
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the active rover DDS profile for Foxglove.' }
& wsl.exe -d $distro --exec docker rm -f foxglove_bridge 2>$null | Out-Null
$domain = if ($env:ROS_DOMAIN_ID) { $env:ROS_DOMAIN_ID } else { '0' }
& wsl.exe -d $distro --exec docker run -d --name foxglove_bridge --network host -e "ROS_DOMAIN_ID=$domain" -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp -e FASTRTPS_DEFAULT_PROFILES_FILE=/etc/foxglove/fastdds.xml -v "${foxgloveProfile}:/etc/foxglove/fastdds.xml:ro" husarion/foxglove-bridge:humble-0.7.7-20240708 ros2 launch foxglove_bridge foxglove_bridge_launch.xml port:=8765 | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not start foxglove_bridge; Foxglove Studio may not connect.' }

$rosEnv = 'source /opt/ros/humble/setup.bash && source /workspace/install/setup.bash'

$existingMappingLaunches = @(& wsl.exe -d $distro --exec docker exec $container bash -lc 'ps -eo args= | grep -E "[r]os2 launch cometbot_control (mapping|navigation)\.launch\.py" || true')
if ($LASTEXITCODE -ne 0) {
    throw 'Could not check for existing mapping/navigation launches.'
}
if ($existingMappingLaunches.Count -gt 0) {
    throw 'A mapping or navigation launch is already running in the container. Run stop_mapping.ps1 before starting another demo to avoid duplicate camera consumers and competing /cmd_vel publishers.'
}

function Start-DemoWindow([string]$Title, [string]$ContainerCmd, [string]$PostPsCmd = '') {
    $inner = "echo '=== $Title ==='; $rosEnv && $ContainerCmd"
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($inner))
    $psCmd = "`$Host.UI.RawUI.WindowTitle = '$Title'; wsl.exe -d $distro --exec docker exec -it $container bash -lc 'source <(printf %s $b64 | base64 -d)'"
    if ($PostPsCmd) {
        $psCmd += "; $PostPsCmd"
    }
    $psEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($psCmd))
    Start-Process powershell.exe -ArgumentList @('-NoExit', '-EncodedCommand', $psEncoded) | Out-Null
}

Start-DemoWindow '1. RTAB-Map' 'mkdir -p /workspace/work && ros2 launch cometbot_control mapping.launch.py database_path:=/workspace/work/rtabmap.db'

if (-not $NoNav2) {
    Start-DemoWindow '2. Nav2' 'ros2 launch cometbot_control navigation.launch.py'
    $surveyCmd = "python3 /workspace/src/cometbot_control/cometbot_control/fixed_trajectory.py --timeout-s $TimeoutSeconds; echo '=== Exporting cloud from rtabmap.db ==='; rtabmap-export --cloud --output reconstructed --output_dir /workspace /workspace/work/rtabmap.db"
    $postEval = "Set-Location '$repo'; if (-not (Test-Path 'work\ground_truth.ply')) { py -3.12 evaluation\export_ground_truth.py }; if (Test-Path 'ros2\cometbot_ws\reconstructed_cloud.ply') { py -3.12 evaluation\compare_clouds.py --ground-truth work\ground_truth.ply --reconstructed ros2\cometbot_ws\reconstructed_cloud.ply --output-dir work\eval_out --assume-aligned; Get-ChildItem 'work\eval_out\*.png' | ForEach-Object { Start-Process `$_.FullName } }"
    Start-DemoWindow '3. Survey Waypoints (W1->W2->W3)' $surveyCmd $postEval
}

Write-Host "Launched demo windows (timeout: ${TimeoutSeconds}s). Connect Foxglove to ws://localhost:8765 and make sure Isaac Sim is playing!"
