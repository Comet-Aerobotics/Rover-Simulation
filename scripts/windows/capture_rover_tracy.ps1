[CmdletBinding()]
param(
    [int]$Seconds = 45,
    [string]$IsaacRoot,
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
if ($Seconds -lt 5) { throw 'Capture must last at least 5 seconds.' }
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
if (-not $IsaacRoot) {
    $IsaacRoot = if ($env:ISAAC_SIM_ROOT) { $env:ISAAC_SIM_ROOT } else {
        'C:\isaac-sim\_build\windows-x86_64\release'
    }
}
$traceExtension = Get-ChildItem -LiteralPath (Join-Path $IsaacRoot 'extscache') `
    -Directory -Filter 'omni.kit.profiler.tracy*' |
    Sort-Object Name -Descending | Select-Object -First 1
if (-not $traceExtension) { throw 'Isaac Sim Tracy extension is missing.' }
$capture = Join-Path $traceExtension.FullName 'bin\capture.exe'
$csvexport = Join-Path $traceExtension.FullName 'bin\csvexport.exe'
if (-not (Test-Path -LiteralPath $capture) -or -not (Test-Path -LiteralPath $csvexport)) {
    throw 'Tracy capture/export binaries are missing.'
}
$kit = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'kit.exe' -and $_.CommandLine -like '*--/app/profilerBackend=tracy*'
}
if (@($kit).Count -ne 1) {
    throw 'Start exactly one rover Isaac Sim process with -Tracy before capturing.'
}
if (-not $OutputPath) {
    $outputDir = Join-Path $repo 'work\benchmarks'
    New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
    $OutputPath = Join-Path $outputDir ("rover_" + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.tracy')
}
$OutputPath = [IO.Path]::GetFullPath($OutputPath)
if (Test-Path -LiteralPath $OutputPath) { throw "Trace already exists: $OutputPath" }
Write-Host "Capturing Isaac Sim CPU/GPU zones for $Seconds seconds: $OutputPath"
& $capture -f -o $OutputPath -s $Seconds
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $OutputPath)) {
    throw 'Tracy capture failed; check that the fresh Kit process enabled Tracy.'
}
$csvPath = [IO.Path]::ChangeExtension($OutputPath, '.csv')
& $csvexport -s "`t" $OutputPath | Set-Content -LiteralPath $csvPath -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw "Tracy CSV export failed: $csvPath" }
$selfPath = [IO.Path]::ChangeExtension($OutputPath, '.self.csv')
& $csvexport -s "`t" --self $OutputPath | Set-Content -LiteralPath $selfPath -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw "Tracy self-time CSV export failed: $selfPath" }
Write-Host "Trace: $OutputPath"
Write-Host "Zone summary: $csvPath"
Write-Host "Self-time summary: $selfPath"
