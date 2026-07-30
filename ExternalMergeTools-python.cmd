@echo off
setlocal
cd /d "%~dp0"
python ExternalMergeTools.py %*
exit /b %ERRORLEVEL%
