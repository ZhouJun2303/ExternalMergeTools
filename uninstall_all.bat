@echo off
setlocal
cd /d "%~dp0"
if exist ExternalMergeTools.exe (
  ExternalMergeTools.exe --uninstall-all
) else if exist ExternalMergeTools-lite.exe (
  ExternalMergeTools-lite.exe --uninstall-all
) else (
  ExternalMergeTools-python.cmd --uninstall-all
)
pause
