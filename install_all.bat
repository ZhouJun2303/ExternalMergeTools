@echo off
setlocal
cd /d "%~dp0"
if exist ExternalMergeTools.exe (
  ExternalMergeTools.exe --install-all
) else if exist ExternalMergeTools-lite.exe (
  ExternalMergeTools-lite.exe --install-all
) else (
  ExternalMergeTools-python.cmd --install-all
)
pause
