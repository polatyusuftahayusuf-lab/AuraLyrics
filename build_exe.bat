@echo off
title AuraLyrics v9.0 Ultimate - EXE Builder
echo [1/2] Installing/updating PyInstaller and certifi...
python -m pip install --upgrade pyinstaller certifi
if errorlevel 1 (
    echo [HATA] pip install basarisiz oldu!
    pause
    exit /b 1
)
echo [2/2] Building standalone AuraLyrics.exe...
python -m PyInstaller --noconfirm --onefile --windowed --name "AuraLyrics" --collect-data certifi --hidden-import=certifi --add-data "auralyrics_v9_engine.html;." auralyrics_v9.py
if errorlevel 1 (
    echo [HATA] EXE olusturulamadi! Yukaridaki hatayi kontrol et.
    pause
    exit /b 1
)
echo.
echo [TAMAM] EXE burada: dist\AuraLyrics.exe
pause
