[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$Repo)

$sceneDirectory = Join-Path $Repo 'scenes'
if (-not (Test-Path -LiteralPath $sceneDirectory -PathType Container)) {
    throw "Scene directory not found: $sceneDirectory"
}

$scenes = @(Get-ChildItem -LiteralPath $sceneDirectory -File -Recurse |
    Where-Object { $_.Extension -in @('.usd', '.usda', '.usdc') } |
    Sort-Object FullName)
if ($scenes.Count -eq 0) {
    throw "No USD scenes found under $sceneDirectory"
}

Write-Host 'Available USD scenes:'
for ($i = 0; $i -lt $scenes.Count; $i++) {
    $relativePath = $scenes[$i].FullName.Substring($Repo.Length + 1)
    Write-Host "  [$($i + 1)] $relativePath"
}

while ($true) {
    $choice = Read-Host 'Choose the scene number to launch'
    if ([string]::IsNullOrWhiteSpace($choice)) {
        throw 'No scene selected.'
    }
    $number = 0
    if ([int]::TryParse($choice, [ref]$number) -and $number -ge 1 -and $number -le $scenes.Count) {
        return $scenes[$number - 1].FullName
    }
    Write-Warning "Enter a number from 1 to $($scenes.Count)."
}
