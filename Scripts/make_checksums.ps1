$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
foreach ($name in @("ExternalMergeTools.exe", "ExternalMergeTools-lite.exe")) {
    if (-not (Test-Path -LiteralPath $name)) { throw "未找到 $name" }
    $hash = (Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $name" | Set-Content -LiteralPath "$name.sha256" -Encoding ASCII
    Write-Host "$name $hash"
}
