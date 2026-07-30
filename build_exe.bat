@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
python -m unittest discover -s Tests -v
if %ERRORLEVEL% neq 0 exit /b 1
pyinstaller --clean --noconfirm ExternalMergeTools.spec
if %ERRORLEVEL% neq 0 exit /b 1
copy /Y dist\ExternalMergeTools.exe ExternalMergeTools.exe >nul
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts\build_lite_exe.ps1 -SelfTest
exit /b %ERRORLEVEL%
