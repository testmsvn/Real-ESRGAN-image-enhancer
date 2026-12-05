@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\.requirements-installed" goto launch
goto setup

:create_environment
echo Creating the Python 3.12 environment...
py -3.12 -m venv .venv
if errorlevel 1 goto failed
goto install_dependencies

:setup
where py >nul 2>&1
if errorlevel 1 goto no_python
py -3.12 --version >nul 2>&1
if errorlevel 1 goto no_python
if not exist ".venv\Scripts\python.exe" goto create_environment

:install_dependencies
echo Installing application dependencies. This may take several minutes...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo installed>".venv\.requirements-installed"
goto launch

:launch
echo Starting Image Enhancer at http://localhost:8501
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
goto end

:no_python
echo Python 3.12 was not found. Install 64-bit Python 3.12 and enable the Python Launcher, then run this file again.
goto pause

:failed
echo The application could not start. Read the error above, fix it, then run this file again.

:pause
pause

:end
endlocal
