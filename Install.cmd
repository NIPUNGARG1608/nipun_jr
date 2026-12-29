@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Nipun Jr. desktop companion
cd /d "%~dp0"
set "PIPROOT=%LOCALAPPDATA%\PipCompanion"
set "PIPENV=%PIPROOT%\runtime"
set "PIPFILES=%PIPROOT%\app"
set "PIPWIN=%PIPENV%\Scripts\pythonw.exe"
set "PIPCON=%PIPENV%\Scripts\python.exe"
set "PYTHONHOME="
set "PYTHONPATH="
if not exist "%~dp0NipunJr.pyz" goto :extract
if not exist "%~dp0launch.py" goto :extract
if not exist "%PIPFILES%" mkdir "%PIPFILES%"
if not exist "%PIPFILES%" goto :fail
if exist "%PIPCON%" goto :packages
echo Nipun Jr. needs 64-bit Python 3.10 to 3.14 and the PySide6 desktop library.
echo Setup installs Nipun Jr. for this Windows user in "%PIPROOT%".
echo Your notes and reminders stay here even if you delete this download.
echo.
call :python
if defined FOUND goto :makeenv
echo Supported Python not found.
where winget.exe >nul 2>&1
if errorlevel 1 goto :getpython
choice /M "Install Python 3.12 for your account through Windows Package Manager"
if errorlevel 2 goto :getpython
winget install --exact --id Python.Python.3.12 --scope user --source winget
if errorlevel 1 goto :getpython
call :python
if not defined FOUND goto :getpython
:makeenv
echo Preparing the separate Nipun Jr. environment...
"%FOUND%" -m venv "%PIPENV%"
if errorlevel 1 goto :fail
:packages
"%PIPCON%" -I -c "from PySide6.QtWidgets import QApplication; import PySide6; assert PySide6.__version__=='6.10.3'" >nul 2>&1
if not errorlevel 1 goto :copy
echo Downloading the desktop library from PyPI...
"%PIPCON%" -I -m pip install --only-binary=:all: --disable-pip-version-check PySide6-Essentials==6.10.3
if errorlevel 1 goto :fail
:copy
"%PIPCON%" -s "%~dp0NipunJr.pyz" --install
if errorlevel 1 goto :fail
copy /Y "%~dp0launch.py" "%PIPFILES%\pip_pet.py" >nul
if errorlevel 1 goto :fail
"%PIPCON%" -s "%PIPFILES%\pip_pet.py" --check
if errorlevel 1 goto :fail
powershell.exe -NoProfile -NonInteractive -Command "$w=New-Object -ComObject WScript.Shell; $ln=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Nipun Jr.lnk')); $ln.TargetPath=$env:PIPWIN; $ln.Arguments='-s '+[char]34+(Join-Path $env:PIPFILES 'pip_pet.py')+[char]34; $ln.WorkingDirectory=$env:PIPFILES; $ln.IconLocation=(Join-Path $env:PIPFILES 'pip.ico'); $ln.Save()"
if errorlevel 1 echo Start menu shortcut unavailable. Run this launcher to open Nipun Jr. again.
start "Pip" /D "%PIPFILES%" "%PIPWIN%" -s "%PIPFILES%\pip_pet.py"
exit /b 0

:python
set "FOUND="
for %%P in (312 313 314 311 310) do (
    if not defined FOUND if exist "%LOCALAPPDATA%\Programs\Python\Python%%P\python.exe" call :probe "%LOCALAPPDATA%\Programs\Python\Python%%P\python.exe"
)
if not defined FOUND for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do call :probe "%%P"
if not defined FOUND for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /i /v WindowsApps') do call :probe "%%P"
exit /b
:probe
if defined FOUND exit /b
"%~1" -I -c "import sys,struct,venv;assert (3,10)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 set "FOUND=%~1"
exit /b
:extract
echo Right-click the Nipun Jr. ZIP and choose Extract All, then run Install.cmd in the extracted folder.
pause
exit /b 1
:getpython
echo Install Python 3.12 64-bit from https://www.python.org/downloads/windows/
echo Then close this window and run Install.cmd again.
pause
exit /b 1
:fail
echo Setup failed. Quit any running copy of Pip or Nipun Jr. and retry. Check the error above and your internet connection.
echo You can run this file again. Existing memories will be preserved.
pause
exit /b 1
