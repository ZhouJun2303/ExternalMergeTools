param([string]$OutputPath = "dist\ExternalMergeTools-python.zip")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$stage = Join-Path $env:TEMP ("ExternalMergeTools-python-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    Copy-Item -LiteralPath "ExternalMergeTools.py", "ExternalMergeTools-python.cmd", "README.md", "requirements.txt" -Destination $stage
    $scriptStage = Join-Path $stage "Scripts"
    New-Item -ItemType Directory -Path $scriptStage | Out-Null
    Get-ChildItem -LiteralPath "Scripts" -File | Where-Object { $_.Extension -in @(".py", ".ps1") } | Copy-Item -Destination $scriptStage
    Copy-Item -LiteralPath "Assets" -Destination (Join-Path $stage "Assets") -Recurse
    $target = Join-Path $root $OutputPath
    $targetDir = Split-Path -Parent $target
    if ($targetDir -and -not (Test-Path -LiteralPath $targetDir)) { New-Item -ItemType Directory -Path $targetDir | Out-Null }
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Force }
    Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $target -Force
    Write-Host "Generated $target"
}
finally {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
}
