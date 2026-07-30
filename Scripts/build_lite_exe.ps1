param([string]$OutputPath = "dist\ExternalMergeTools-lite.exe", [switch]$SelfTest)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Get-Command go -ErrorAction SilentlyContinue)) { throw "未找到 Go 编译器" }
$cacheRoot = Join-Path $root ".cache"
New-Item -ItemType Directory -Path $cacheRoot -Force | Out-Null
if (-not $env:GOCACHE) { $env:GOCACHE = Join-Path $cacheRoot "go-build" }
$payload = "Tools\lite_launcher\payload.zip"
& powershell -NoProfile -ExecutionPolicy Bypass -File ".\Scripts\make_python_zip.ps1" -OutputPath $payload
if ($LASTEXITCODE -ne 0) { throw "轻量版 payload 生成失败" }
$content = Get-Content -LiteralPath "Scripts\version.py" -Raw -Encoding UTF8
$major = [regex]::Match($content, 'VERSION_MAJOR\s*=\s*(\d+)').Groups[1].Value
$minor = [regex]::Match($content, 'VERSION_MINOR\s*=\s*(\d+)').Groups[1].Value
$version = "$major.$minor"
$out = Join-Path $root $OutputPath
New-Item -ItemType Directory -Path (Split-Path -Parent $out) -Force | Out-Null
Push-Location "Tools\lite_launcher"
try {
    & go build -trimpath -ldflags "-s -w -H=windowsgui -X main.appVersion=$version" -o $out .
    if ($LASTEXITCODE -ne 0) { throw "Go build failed" }
}
finally { Pop-Location }
Copy-Item -LiteralPath $out -Destination (Join-Path $root "ExternalMergeTools-lite.exe") -Force
if ($SelfTest) {
    $old = $env:LOCALAPPDATA
    $env:LOCALAPPDATA = Join-Path $cacheRoot "lite-localappdata"
    New-Item -ItemType Directory -Path $env:LOCALAPPDATA -Force | Out-Null
    try {
        & (Join-Path $root "ExternalMergeTools-lite.exe") --lite-self-test
        if ($LASTEXITCODE -ne 0) { throw "轻量版自检失败" }
    }
    finally { $env:LOCALAPPDATA = $old }
}
