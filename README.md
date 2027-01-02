# AuraLyrics Studio

Live lyrics, animated typography and album-reactive lighting for Windows.

[Download Windows x64](https://github.com/polatyusuftahayusuf-lab/AuraLyrics/releases/download/v11.0.0/AuraLyrics-Rev6-Windows-x64.zip) · [Release notes](https://github.com/polatyusuftahayusuf-lab/AuraLyrics/releases/tag/v11.0.0) · [Türkçe](README.tr.md) · [Install with an AI agent](INSTALL-WITH-AI.md)

![AuraLyrics Visual style with scene-colored Noto emoji](docs/preview.webp)

## What you can do

- **23 lyric styles.** Use Night for a dark stage with inline symbols, Zoom for word-by-word typography, or Visual for a stack of upcoming and previous words.
- **Emoji that follow the scene.** Choose scene-tinted Noto, Google's original colors, or monochrome. The portable release bundles 194 Noto drawings and 121 animations. Turkish and English word matching runs locally.
- **Make room for the music.** Expand the stage, display album artwork, or switch to desktop lighting. Pin your favorite styles and fine-tune lyric timing.
- **Use your Windows media player.** AuraLyrics reads track information through Windows media controls. Lyrics are looked up online. Word timing is estimated when only line timing is available.

## Quick start

1. Download the Windows x64 ZIP and extract the whole folder. Windows 10 or 11 and Microsoft Edge WebView2 Runtime are required.
2. Run **AuraLyrics-v11.exe**. Keep **AuraMedia.exe** beside it so track detection and lyric lookup can work. The portable package requires no Python, Rust, or AI model.
3. Play music in a compatible player such as Spotify and select a style. Select the expand button at the bottom right to hide the gallery.

Launch with `--preview` for a silent demo. The tray menu can reopen or quit the app. Settings are saved beside the executables, so choose a folder you can write to.

## Build and test

On Windows, install Python 3.12, stable Rust for MSVC, the Visual Studio C++ Build Tools with a Windows SDK, and WebView2. From the repository root:

```powershell
python -m venv .venv
.\build_exe.bat
.\dist\AuraLyrics-v11.exe --preview
```

Run `python -m unittest discover -s tests` and `node tests/emoji-language.js` for the local checks. Serve the repository locally and open `tests/render.html` for the browser checks.

## Credits

AuraLyrics is [MIT licensed](LICENSE). See the bundled notices for [Noto Emoji by Google](studio/NOTO-CREDITS.txt) and [Phosphor Icons](studio/PHOSPHOR-LICENSE.txt). [Changelog](CHANGELOG.md)
