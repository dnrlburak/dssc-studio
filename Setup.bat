@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3.12 -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        py -3.12 "%~dp0launcher.py" setup
        if errorlevel 1 goto failed
        goto success
    )
)
where python >nul 2>nul
if errorlevel 1 goto missing
python "%~dp0launcher.py" setup
if errorlevel 1 goto failed
goto success
:missing
echo Python was not found. Install Python 3.12 64-bit from https://www.python.org/downloads/
echo Enable Add Python to PATH, then try again.
goto failed
:failed
echo.
echo Setup or launch failed. Please share the error shown above.
pause
exit /b 1
:success
pause
exit /b 0
