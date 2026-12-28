# AuraLyrics

**v5.3 Pro**

[English](README.md) · [Türkçe](README.tr.md)

Open-source **synced desktop lyrics** and **beat-reactive ambient screen lighting** for Windows 10 and Windows 11. Works with Spotify, Apple Music, YouTube in browsers, and any player exposed through Windows System Media Transport Controls (SMTC).

## Features

- **16 Animated Lyric Styles:** `Wall`, `Butter`, `Native Design`, `Codestyle`, `Fisheye`, `Constellation`, `Silk`, `Slot Machine`, `Record`, `Web`, `Ship`, `Visual`, `Fisheye Visual`, `Codestyle Visual`, `Branches`, and `Magnetic Rose`.
- **Free Positioning:** Place lyrics anywhere on screen using **Drag on Screen** mode, X/Y sliders, or quick snap presets (Top, Center, Bottom, Bottom-Left, Bottom-Right).
- **Ambient Edge Lighting:** Automatically matches your album artwork colors or lets you pick two custom gradient colors, adjust thickness (20–160 px), brightness, and neon border frame.
- **Audio Beat Sync:** Reacts to system audio in real time via Windows WASAPI loopback (`soundcard` + `numpy`). No microphone access required.
- **Click-Through Overlay:** Always stays on top of games and apps without blocking mouse clicks.
- **Smart Sync Engine:** Reads `[offset:ms]` LRC tags, smoothly tracks Spotify's SMTC timeline without flicker, and remembers per-track sync offsets in `auralyrics_settings.json`.
- **Additional Controls:** Mini *Now Playing* pill, *Keep Screen Awake*, multi-monitor selection, font and opacity controls, and a clean sidebar settings UI.

- **Appearance and Language:** Choose from 21 fonts, switch between Turkish and English in the app, and customize menu theme colors. Apply a single color to all theme elements or set the lyric color independently.
- **Smooth Animation:** Delta-time animation keeps motion consistent across frame rates.

## Requirements

- Windows 10 (22H2+) or Windows 11
- Python 3.10 or newer

## Quick Start

```bash
git clone https://github.com/polatyusuftahayusuf-lab/AuraLyrics.git
cd AuraLyrics
pip install -r requirements.txt
python verci_lyrics.py
```

## Build a Standalone `.exe`

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name "AuraLyrics" verci_lyrics.py
```

The compiled executable will be generated at `dist/AuraLyrics.exe`.

## How Lyrics Are Loaded

Track metadata (title, artist, duration, album artwork) is read locally from Windows SMTC. Synchronized lyrics are fetched from the free, community-driven [LRCLIB](https://lrclib.net/) API — no Spotify API key or account login is needed.

## License

Released under the [MIT License](LICENSE).