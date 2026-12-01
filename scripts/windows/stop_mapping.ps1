[CmdletBinding()]
param()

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
$distro = if ($env:WSL_DISTRO) { $env:WSL_DISTRO } else { 'Ubuntu' }
$container = if ($env:ROS_CONTAINER) { $env:ROS_CONTAINER } else { 'aiaa_rover_dev' }
$rows = @(& wsl.exe -d $distro --exec docker exec $container ps -eo pid=,args=)
if ($LASTEXITCODE -ne 0) { throw "Could not inspect processes in $container." }
$pids = @()
foreach ($row in $rows) {
    if ($row -match '^\s*(\d+)\s+(.+)$') {
        $processId = [int]$matches[1]
        $arguments = $matches[2]
        if ($arguments -match 'ros2 launch cometbot_control (mapping|navigation)\.launch\.py') {
            $pids += $processId
        }
    }
}
if ($pids.Count -eq 0) {
    Write-Host 'No mapping or navigation launch process is running in the rover container.'
    return
}
& wsl.exe -d $distro --exec docker exec $container kill -INT @pids
if ($LASTEXITCODE -ne 0) { throw 'Could not signal mapping/navigation launch processes.' }
Write-Host "Sent SIGINT to mapping/navigation launch process IDs: $($pids -join ', ')"
Write-Host 'Wait for /tmp/aiaa_rover_mapping.log to show a clean shutdown before exporting the database.'
