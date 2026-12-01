[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$Repo)

$scene = Join-Path $Repo 'scenes\CAMERASYNCSSMOETIMES.usd'
if (-not (Test-Path -LiteralPath $scene -PathType Leaf)) {
    throw "Canonical scene not found: $scene"
}
Write-Host 'Opening the canonical scene: scenes\CAMERASYNCSSMOETIMES.usd'
return (Resolve-Path -LiteralPath $scene).Path
