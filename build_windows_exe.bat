@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if errorlevel 1 goto no_python
py -3.12 --version >nul 2>&1
if errorlevel 1 goto no_python

if not exist ".venv-build\Scripts\python.exe" (
    echo Creating the Windows build environment...
    py -3.12 -m venv .venv-build
    if errorlevel 1 goto failed
)

echo Installing the app and packaging dependencies. This may take several minutes...
".venv-build\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv-build\Scripts\python.exe" -m pip install -r requirements-build-windows.txt
if errorlevel 1 goto failed

echo Building the Windows application...
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller ImageEnhancer.spec
if errorlevel 1 goto failed

echo Creating a zip archive for distribution...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\ImageEnhancer\*' -DestinationPath 'dist\ImageEnhancer-Windows.zip' -Force"
if errorlevel 1 goto failed

echo Build complete. Run dist\ImageEnhancer\ImageEnhancer.exe or share dist\ImageEnhancer-Windows.zip.
pause
goto end

:no_python
echo Python 3.12 64-bit and the Python Launcher were not found. Install them, then run this file again.
goto pause

:failed
echo Build failed. Read the error above, fix it, then run this file again.

:pause
pause

:end
endlocal
