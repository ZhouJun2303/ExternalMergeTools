param([ValidateSet("full", "lite")][string]$Kind = "full")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$exeName = if ($Kind -eq "lite") { "ExternalMergeTools-lite.exe" } else { "ExternalMergeTools.exe" }
$output = if ($Kind -eq "lite") { "dist\ExternalMergeTools-lite-package.zip" } else { "dist\ExternalMergeTools-package.zip" }
if (-not (Test-Path -LiteralPath $exeName)) { throw "未找到 $exeName" }
$stage = Join-Path $env:TEMP ("ExternalMergeTools-package-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    Copy-Item -LiteralPath $exeName, "README.md", "install_all.bat", "uninstall_all.bat" -Destination $stage
    if (Test-Path -LiteralPath "$exeName.sha256") { Copy-Item -LiteralPath "$exeName.sha256" -Destination $stage }
    if ($Kind -eq "lite") { Copy-Item -LiteralPath "requirements.txt" -Destination $stage }
    $target = Join-Path $root $output
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Force }
    Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $target -Force
    Write-Host "Generated $target"
}
finally { if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
