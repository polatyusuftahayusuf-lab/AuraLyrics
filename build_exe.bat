@echo off
setlocal
title AuraLyrics v11 - Tauri + AuraMedia
pushd "%~dp0" || exit /b 1
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo [1/4] Checking development dependencies...
"%PY%" -m pip install -r requirements.txt "pyinstaller>=6.0,<7"
if errorlevel 1 goto failed
echo [2/4] Building the Windows media service...
"%PY%" -m PyInstaller --noconfirm --onefile --console --name AuraMedia --exclude-module webview --collect-data certifi --hidden-import=certifi auralyrics_v10.py
if errorlevel 1 goto failed
echo [3/4] Building the Tauri window and embedded interface...
set "CARGO_TARGET_DIR=%CD%\src-tauri\target"
cargo build --release --locked --manifest-path src-tauri\Cargo.toml
if errorlevel 1 goto failed
echo [4/4] Preparing the portable application...
copy /Y "src-tauri\target\release\auralyrics.exe" "dist\AuraLyrics-v11.exe" >nul
if errorlevel 1 goto failed
copy /Y "LICENSE" "dist\LICENSE.txt" >nul
if errorlevel 1 goto failed
copy /Y "studio\PHOSPHOR-LICENSE.txt" "dist\PHOSPHOR-LICENSE.txt" >nul
if errorlevel 1 goto failed
echo Keep dist\AuraMedia.exe and dist\AuraLyrics-v11.exe together.
copy /Y "studio\NOTO-CREDITS.txt" "dist\NOTO-CREDITS.txt" >nul
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo Build failed. Check the error above before using the files in dist.
popd
exit /b 1
