@echo off
setlocal
cd /d "%~dp0"
"C:\Users\yigit\AppData\Local\spyder-6\envs\spyder-runtime\python.exe" -u "%~dp0ultrasonic_menu_viewer_fixed_axis.py" %*
echo.
echo Program kapandi. Kapatmak icin bir tusa basin.
pause >nul
