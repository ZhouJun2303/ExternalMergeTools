@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
set "RUN_TEST=1"
set "PUBLISH=0"
set "PAUSE_AT_END=1"
:parse
if "%~1"=="" goto parsed
if /i "%~1"=="--release" set "PUBLISH=1"
if /i "%~1"=="--dist" set "RUN_TEST=0"
if /i "%~1"=="--no-pause" set "PAUSE_AT_END=0"
shift
goto parse
:parsed
if "%RUN_TEST%"=="1" (
  python -m unittest discover -s Tests -v
  if !ERRORLEVEL! neq 0 exit /b 1
)
pyinstaller --clean --noconfirm ExternalMergeTools.spec
if %ERRORLEVEL% neq 0 exit /b 1
copy /Y dist\ExternalMergeTools.exe ExternalMergeTools.exe >nul
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\build_lite_exe.ps1 -SelfTest
if %ERRORLEVEL% neq 0 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\make_checksums.ps1
if %ERRORLEVEL% neq 0 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\make_distribution_zip.ps1 -Kind full
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\make_distribution_zip.ps1 -Kind lite
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\make_python_zip.ps1
if "%PUBLISH%"=="1" powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\publish-release.ps1
if "%PAUSE_AT_END%"=="1" pause
