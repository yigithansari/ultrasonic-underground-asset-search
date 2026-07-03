@echo off
setlocal
cd /d "%~dp0"
"C:\Users\yigit\AppData\Local\spyder-6\envs\spyder-runtime\python.exe" -u "%~dp0csv_25frame_compare.py" %*
echo.
echo Program kapandi. Kapatmak icin bir tusa basin.
pause >nul
