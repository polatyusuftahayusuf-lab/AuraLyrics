# AuraLyrics v9.0 Ultimate

[English](README.md) · [Türkçe](README.tr.md)

AuraLyrics is a Windows desktop lyrics visualizer with synchronized lyrics, animated scenes, and beat-reactive ambient lighting.

## Features

- Reads the current track from Windows System Media Transport Controls (SMTC).
- Fetches synchronized lyrics from LRCLIB with a NetEase fallback.
- Offers animated lyric styles, album and transparent overlay modes, and customizable typography and glow.
- Reacts to system audio through WASAPI loopback when audio synchronization is available.
- Supports monitor selection, click-through overlays, and saved settings. Use `Ctrl+Shift+O` to toggle click-through.
- Migrates settings from v8 and v7 when available.

## Requirements

Windows 10 or 11 and Python 3.10 or newer are recommended. A WebView2 runtime is needed for the embedded browser interface. Internet access is required for lyric lookup and external fonts.

## Run from source

```powershell
git clone https://github.com/polatyusuftahayusuf-lab/AuraLyrics.git
cd AuraLyrics
python -m pip install -r requirements.txt
python auralyrics_v9.py
```

Start playback in a compatible media player to display lyrics. Availability depends on the player's Windows media integration and the lyric providers.

## Build an executable

Run `build_exe.bat` on Windows. It installs or updates PyInstaller and certifi, then builds `dist\AuraLyrics.exe` with the HTML engine included.

## Project files

- `auralyrics_v9.py` — application and Windows integration
- `auralyrics_v9_engine.html` — visual interface and animation engine
- `requirements.txt` — Python dependencies
- `build_exe.bat` — executable build script
- `legacy/` — previous release source retained for reference

## License

Released under the [MIT License](LICENSE).
