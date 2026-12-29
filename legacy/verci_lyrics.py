"""
AuraLyrics — Açık Kaynak Windows Masaüstü Şarkı Sözü & Ambiyans Işığı (v5.3 Pro)
================================================================================
GitHub yayınına hazır, profesyonel, açık kaynaklı Windows 10/11 uygulaması.

Öne Çıkan Özellikler:
  • 16 Animasyonlu Şarkı Sözü Stili (Wall, Butter, Native Design, Codestyle,
    Fisheye, Constellation, Silk, Slot Machine, Record, Web, Ship, Visual,
    Fisheye Visual, Codestyle Visual, Branches, Magnetic Rose).
  • Serbest Konumlandırma: Şarkı sözlerini X/Y sürgüleriyle, hızlı hizalama
    butonlarıyla (Üst / Orta / Alt / Sol Alt / Sağ Alt) veya "Sürükle-Bırak Modu"
    ile ekranın istediğin noktasına taşıyabilirsin.
  • Özel Renk Seçici (QColorDialog): Kenar ışığı için istediğin 2 rengi (gradient),
    kalınlığı (20–160 px) ve parlaklığı serbestçe ayarla. Albüm Rengi, Özel Renk,
    Sabit Neon ve Gökkuşağı modları.
  • Gerçek Zamanlı Ritim Senkronu: `soundcard` + `numpy` varsa Windows WASAPI
    loopback ile sistem sesine göre dans eder (mikrofon kullanmaz).
  • Akıllı SMTC Saat Motoru + Şarkıya Özel Senkron Hafızası + [offset:ms] desteği.
  • Sekmeli Modern Kontrol Paneli (Sözler / Ambiyans / Senkron & Sistem).
  • Kalıcı ayar kaydı (`auralyrics_settings.json`).

Lisans: MIT License
"""

from __future__ import annotations

import asyncio
import ctypes
from datetime import datetime, timezone
import io
import json
import math
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from PyQt6.QtCore import (
    QObject,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QFrame,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

# İsteğe bağlı albüm kapağı renk analizi için Pillow
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# İsteğe bağlı gerçek sistem sesi ritim analizi (WASAPI loopback)
AUDIO_SYNC_AVAILABLE = False
try:
    import numpy as np
    import soundcard as sc
    AUDIO_SYNC_AVAILABLE = True
except Exception:
    AUDIO_SYNC_AVAILABLE = False

# Windows SMTC desteği (winrt modern paketleri veya eski winsdk)
SMTC_BACKEND = None
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winrt.windows.storage.streams import DataReader
    SMTC_BACKEND = "winrt"
except ImportError:
    try:
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
        from winsdk.windows.storage.streams import DataReader
        SMTC_BACKEND = "winsdk"
    except ImportError:
        SMTC_BACKEND = None

APP_NAME = "AuraLyrics"
APP_VERSION = "5.3 Pro"
SETTINGS_PATH = Path(__file__).resolve().parent / "auralyrics_settings.json"


def log(msg: str):
    print(f"[{APP_NAME}] {msg}", flush=True)


def set_keep_screen_awake(active: bool):
    if sys.platform != "win32":
        return
    try:
        ES_CONTINUOUS = 0x80000000
        ES_DISPLAY_REQUIRED = 0x00000002
        flags = (ES_CONTINUOUS | ES_DISPLAY_REQUIRED) if active else ES_CONTINUOUS
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def default_settings() -> dict:
    return {
        "style": "Wall",
        "font_name": "Segoe UI",
        "font_scale": 1.0,
        "text_opacity": 1.0,
        "pos_x": 0.50,  # 0.15 .. 0.85 arası normalize ekran X konumu
        "pos_y": 0.50,  # 0.15 .. 0.85 arası normalize ekran Y konumu
        "glow_thickness": 60,
        "glow_opacity": 0.85,
        "glow_border": True,
        "language": "tr",
        "color_mode": "Albüm Rengi",
        "custom_c1": [56, 189, 248],
        "custom_c2": [168, 85, 247],
        "lyric_color_mode": "auto",
        "lyric_color": [255, 255, 255],
        "ui_accent": [37, 99, 235],
        "show_lyrics": True,
        "show_ambient_light": True,
        "show_now_playing": True,
        "keep_awake": False,
        "sync_offset": 0.0,
        "track_offsets": {},
        "screen_index": 0,
    }


def load_settings() -> dict:
    cfg = default_settings()
    try:
        if SETTINGS_PATH.exists():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            cfg.update(data)
            if not isinstance(cfg.get("track_offsets"), dict):
                cfg["track_offsets"] = {}
    except Exception:
        pass
    return cfg


def save_settings(cfg: dict):
    try:
        SETTINGS_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Veri Yapıları
# ---------------------------------------------------------------------------

@dataclass
class LyricWord:
    time: float
    text: str


@dataclass
class LyricLine:
    time: float
    text: str
    words: List[LyricWord]


@dataclass
class TrackInfo:
    title: str = ""
    artist: str = ""
    duration: float = 0.0
    is_playing: bool = False
    accent_color: Optional[Tuple[int, int, int]] = None
    secondary_color: Optional[Tuple[int, int, int]] = None
    cover_bytes: Optional[bytes] = None
    lyrics_status: str = "Müzik bekleniyor..."
    anchor_position: float = 0.0
    anchor_monotonic: float = 0.0
    force_resync: bool = False
    is_new_track: bool = False

    @property
    def track_key(self) -> str:
        return f"{self.artist.strip().lower()}::{self.title.strip().lower()}"


# ---------------------------------------------------------------------------
# LRC Ayrıştırıcı ([offset:ms] destekli) & LRCLIB İstemcisi
# ---------------------------------------------------------------------------

LINE_TIME_RE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
WORD_TIME_RE = re.compile(r"<(\d+):(\d+(?:\.\d+)?)>\s*([^<]+)")
OFFSET_RE = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.IGNORECASE)


def parse_lrc(lrc_text: str) -> List[LyricLine]:
    lrc_offset_sec = 0.0
    off_match = OFFSET_RE.search(lrc_text)
    if off_match:
        try:
            lrc_offset_sec = -int(off_match.group(1)) / 1000.0
        except Exception:
            pass

    lines: List[LyricLine] = []
    for raw in lrc_text.splitlines():
        matches = list(LINE_TIME_RE.finditer(raw))
        if not matches:
            continue
        content = LINE_TIME_RE.sub("", raw).strip()
        if not content:
            continue

        word_matches = list(WORD_TIME_RE.finditer(content))
        words: List[LyricWord] = []
        if word_matches:
            for wm in word_matches:
                wt = max(0.0, int(wm.group(1)) * 60 + float(wm.group(2)) + lrc_offset_sec)
                wtxt = wm.group(3).strip()
                if wtxt:
                    words.append(LyricWord(time=wt, text=wtxt))
            plain_text = " ".join(w.text for w in words)
        else:
            plain_text = content

        for m in matches:
            ts = max(0.0, int(m.group(1)) * 60 + float(m.group(2)) + lrc_offset_sec)
            lines.append(LyricLine(time=ts, text=plain_text, words=words))

    lines.sort(key=lambda l: l.time)
    return lines


def fetch_lyrics_lrclib(artist: str, title: str, duration: float) -> List[LyricLine]:
    headers = {"User-Agent": "AuraLyrics/5.0 (https://github.com/open-source/auralyrics)"}

    try:
        params = {"artist_name": artist, "track_name": title}
        if duration > 0:
            params["duration"] = int(round(duration))
        resp = requests.get("https://lrclib.net/api/get", params=params, headers=headers, timeout=6)
        if resp.status_code == 200:
            synced = resp.json().get("syncedLyrics")
            if synced:
                parsed = parse_lrc(synced)
                if parsed:
                    return parsed
    except Exception as e:
        log(f"LRCLIB tam eşleşme hatası: {e}")

    clean_title = re.sub(r"\s*[\(\[].*?[\)\]]", "", title).strip() or title
    try:
        resp = requests.get(
            "https://lrclib.net/api/search",
            params={"q": f"{artist} {clean_title}"},
            headers=headers,
            timeout=6,
        )
        if resp.status_code == 200:
            best_item = None
            best_diff = 9999.0
            for item in resp.json():
                if not item.get("syncedLyrics"):
                    continue
                if duration > 0 and item.get("duration"):
                    diff = abs(float(item["duration"]) - duration)
                    if diff < best_diff:
                        best_diff = diff
                        best_item = item
                elif best_item is None:
                    best_item = item
            if best_item:
                parsed = parse_lrc(best_item["syncedLyrics"])
                if parsed:
                    return parsed
    except Exception as e:
        log(f"LRCLIB arama hatası: {e}")

    return []


def build_demo_lyrics() -> List[LyricLine]:
    raw = [
        (0.0, "Gecenin sessizliği ekranıma vururken"),
        (3.2, "İstediğin konuma sürükle ve bırak"),
        (6.4, "Kenar ışığını dilediğin renkte seç"),
        (9.5, "On altı profesyonel stil seninle"),
        (12.8, "Açık kaynak gücüyle sınırları zorla"),
        (16.0, "AuraLyrics v5.3 Pro hazır."),
    ]
    return [LyricLine(time=t, text=txt, words=[]) for t, txt in raw]


# ---------------------------------------------------------------------------
# Albüm Kapağından Çift Baskın Renk Çıkarıcı
# ---------------------------------------------------------------------------

def _color_dist(c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
    return math.sqrt((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2)


def extract_palette(image_bytes: bytes) -> Tuple[Optional[Tuple[int, int, int]], Optional[Tuple[int, int, int]]]:
    if not HAS_PIL or not image_bytes:
        return None, None
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((48, 48))
        candidates = []
        for r, g, b in (img.get_flattened_data() if hasattr(img, 'get_flattened_data') else img.getdata()):
            mx, mn = max(r, g, b), min(r, g, b)
            sat = (mx - mn) / mx if mx > 0 else 0
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            if lum < 0.20 or lum > 0.92:
                continue
            score = sat * 2.4 + (1.0 - abs(lum - 0.58))
            candidates.append((score, (r, g, b)))

        if not candidates:
            return (56, 189, 248), (168, 85, 247)

        candidates.sort(key=lambda x: x[0], reverse=True)
        primary = candidates[0][1]
        secondary = None
        for _, rgb in candidates[1:]:
            if _color_dist(primary, rgb) >= 75:
                secondary = rgb
                break
        if secondary is None:
            secondary = (
                min(255, int(primary[0] * 0.6 + 90)),
                min(255, int(primary[1] * 0.6 + 40)),
                min(255, int(primary[2] * 0.6 + 110)),
            )
        return primary, secondary
    except Exception:
        return None, None


# ---------------------------------------------------------------------------
# Sistem Sesi Ritim Analizcisi (WASAPI Loopback — Mikrofon Yok)
# ---------------------------------------------------------------------------

class AudioBeatMonitor(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.running = True
        self.level = 0.0
        self.active = False

    def stop(self):
        self.running = False

    def run(self):
        if sys.platform != "win32" or not AUDIO_SYNC_AVAILABLE:
            return
        try:
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            log(f"Ritim senkronu aktif (loopback): {speaker.name}")
            self.active = True
            with mic.recorder(samplerate=44100, blocksize=1024) as recorder:
                peak_ref = 0.15
                while self.running:
                    data = recorder.record(numframes=1024)
                    if data is None or len(data) == 0:
                        continue
                    mono = np.mean(data, axis=1) if data.ndim > 1 else data
                    rms = float(np.sqrt(np.mean(mono ** 2)))
                    peak_ref = max(0.05, max(peak_ref * 0.992, rms))
                    norm = min(1.0, rms / peak_ref)
                    if norm > self.level:
                        self.level = self.level * 0.45 + norm * 0.55
                    else:
                        self.level = self.level * 0.85 + norm * 0.15
        except Exception as e:
            self.active = False
            log(f"Ritim senkronu pasif (yumuşak nefes modu): {e}")


# ---------------------------------------------------------------------------
# Windows SMTC İzleyici
# ---------------------------------------------------------------------------

class BridgeSignals(QObject):
    track_updated = pyqtSignal(object)
    lyrics_loaded = pyqtSignal(str, list)


class MediaWatcher(threading.Thread):
    def __init__(self, signals: BridgeSignals):
        super().__init__(daemon=True)
        self.signals = signals
        self.running = True
        self._last_key = ""
        self._last_playing = None
        self._last_smtc_update = None
        self._last_primary: Optional[Tuple[int, int, int]] = None
        self._last_secondary: Optional[Tuple[int, int, int]] = None
        self._last_cover: Optional[bytes] = None
        self._lyrics_cache = {}
        self._fetching_key = ""

    def stop(self):
        self.running = False

    def run(self):
        if sys.platform != "win32":
            log("Bu sistem Windows değil; sadece Önizleme Modu çalışır.")
            return
        if SMTC_BACKEND is None:
            log("SMTC paketi bulunamadı! pip install winrt-runtime winrt-Windows.Media.Control")
            return
        log(f"SMTC başlatıldı ({SMTC_BACKEND}). Müzik çalar bekleniyor...")
        asyncio.run(self._loop())

    async def _read_thumbnail_bytes(self, props) -> Optional[bytes]:
        try:
            thumb = props.thumbnail
            if thumb is None:
                return None
            stream = await thumb.open_read_async()
            size = stream.size
            if size == 0 or size > 4_000_000:
                return None
            reader = DataReader(stream)
            await reader.load_async(size)
            buf = bytearray(size)
            reader.read_bytes(buf)
            return bytes(buf)
        except Exception:
            return None

    def _trigger_lyrics_fetch(self, key: str, artist: str, title: str, duration: float):
        if key in self._lyrics_cache:
            self.signals.lyrics_loaded.emit(key, self._lyrics_cache[key])
            return
        if self._fetching_key == key:
            return
        self._fetching_key = key

        def worker():
            log(f"LRCLIB'de söz aranıyor: {artist} - {title}")
            lines = fetch_lyrics_lrclib(artist, title, duration)
            self._lyrics_cache[key] = lines
            log(f"Sonuç: {len(lines)} satır bulundu." if lines else "Senkronize söz bulunamadı.")
            self.signals.lyrics_loaded.emit(key, lines)

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _compute_true_position(timeline, is_playing: bool) -> Tuple[float, Optional[datetime]]:
        if not timeline:
            return 0.0, None
        raw_pos = timeline.position.total_seconds() if timeline.position else 0.0
        last_upd = getattr(timeline, "last_updated_time", None)

        if is_playing and last_upd is not None:
            try:
                now_utc = datetime.now(timezone.utc)
                if last_upd.tzinfo is None:
                    last_upd = last_upd.replace(tzinfo=timezone.utc)
                age = (now_utc - last_upd).total_seconds()
                if 0.0 <= age <= 15.0:
                    raw_pos += max(0.0, age - 0.18)
            except Exception:
                pass
        return max(0.0, raw_pos), last_upd

    async def _loop(self):
        try:
            manager = await MediaManager.request_async()
        except Exception as e:
            log(f"SMTC başlatma hatası: {e}")
            return

        logged_error = False
        while self.running:
            try:
                session = manager.get_current_session()
                if session is None:
                    self.signals.track_updated.emit(
                        TrackInfo(is_playing=False, lyrics_status="Spotify veya medya çalar açık değil")
                    )
                    await asyncio.sleep(0.5)
                    continue

                props = await session.try_get_media_properties_async()
                playback = session.get_playback_info()
                timeline = session.get_timeline_properties()

                title = (props.title or "").strip()
                artist = (props.artist or "").strip()
                is_playing = playback.playback_status == PlaybackStatus.PLAYING
                dur = timeline.end_time.total_seconds() if timeline and timeline.end_time else 0.0
                true_pos, last_upd = self._compute_true_position(timeline, is_playing)
                now_mono = time.monotonic()

                key = f"{artist.lower()}::{title.lower()}"
                track_changed = bool(title and key != self._last_key)
                play_state_changed = (self._last_playing is not None and is_playing != self._last_playing)
                smtc_timestamp_changed = (last_upd is not None and last_upd != self._last_smtc_update)

                if track_changed:
                    self._last_key = key
                    log(f"Algılanan: {artist} — {title}")
                    thumb_bytes = await self._read_thumbnail_bytes(props)
                    self._last_cover = thumb_bytes
                    if thumb_bytes:
                        self._last_primary, self._last_secondary = extract_palette(thumb_bytes)
                    else:
                        self._last_primary, self._last_secondary = None, None
                    self._trigger_lyrics_fetch(key, artist, title, dur)

                self._last_playing = is_playing
                if last_upd is not None:
                    self._last_smtc_update = last_upd

                self.signals.track_updated.emit(
                    TrackInfo(
                        title=title,
                        artist=artist,
                        duration=dur,
                        is_playing=is_playing,
                        accent_color=self._last_primary,
                        secondary_color=self._last_secondary,
                        cover_bytes=self._last_cover,
                        anchor_position=true_pos,
                        anchor_monotonic=now_mono,
                        force_resync=(track_changed or play_state_changed or smtc_timestamp_changed),
                        is_new_track=track_changed,
                        lyrics_status="Senkronize" if self._lyrics_cache.get(key) else "Söz aranıyor / yok",
                    )
                )
                logged_error = False
            except Exception as e:
                if not logged_error:
                    log(f"Medya okuma hatası: {e}")
                    logged_error = True
            await asyncio.sleep(0.2)


# ---------------------------------------------------------------------------
# Win32 Click-Through Açma / Kapatma (Sürükle-Bırak Konumlandırma İçin!)
# ---------------------------------------------------------------------------

def set_click_through(hwnd: int, enabled: bool):
    if sys.platform != "win32":
        return
    try:
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            new_style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            new_style = (style | WS_EX_LAYERED) & ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Şeffaf Katman (16 Stil + Serbest X/Y Konum + Sürükle-Bırak + Özel Renkler)
# ---------------------------------------------------------------------------

WORD_ICONS = ["✦", "♪", "◈", "✧", "◉", "⟡", "❋", "♫"]


class OverlayWindow(QWidget):
    position_changed = pyqtSignal(float, float)

    STYLES = [
        "Wall", "Butter", "Native Design", "Codestyle",
        "Fisheye", "Constellation", "Silk", "Slot Machine",
        "Record", "Web", "Ship", "Visual",
        "Fisheye Visual", "Codestyle Visual", "Branches", "Magnetic Rose",
    ]
    FONTS = [
        "Segoe UI",
        "Segoe UI Variable Display",
        "Bahnschrift",
        "Calibri",
        "Candara",
        "Cascadia Code",
        "Consolas",
        "Corbel",
        "Courier New",
        "Franklin Gothic Medium",
        "Gabriola",
        "Georgia",
        "Impact",
        "Ink Free",
        "Lucida Console",
        "Palatino Linotype",
        "Segoe Print",
        "Segoe Script",
        "Tahoma",
        "Trebuchet MS",
        "Verdana",
    ]
    COLOR_MODES = ["Albüm Rengi", "Özel Renk", "Sabit Neon", "Gökkuşağı"]

    def __init__(self, audio_monitor: AudioBeatMonitor, settings: dict):
        super().__init__()
        self.audio_monitor = audio_monitor
        self.setWindowTitle(f"{APP_NAME} Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )

        self.track = TrackInfo()
        self.lyrics: List[LyricLine] = []
        self.apply_dict(settings)

        self.drag_mode = False
        self._dragging = False
        self.demo_mode = False
        self.demo_start = 0.0
        self.demo_lyrics = build_demo_lyrics()

        self._clock_pos = 0.0
        self._clock_mono = time.monotonic()
        self._clock_playing = False
        self._last_awake_state = None

        self._cover_key = ""
        self._cover_pixmap: Optional[QPixmap] = None

        self._scroll_index = 0.0
        self._line_changed_at = time.monotonic()
        self._last_active_idx = -1
        self._line_max_progress = 0.0

        self._cur_c1 = [float(x) for x in self.custom_c1]
        self._cur_c2 = [float(x) for x in self.custom_c2]
        self._cur_lc = [float(x) for x in self.lyric_color]
        self._smooth_progress = 0.0
        self._last_tick_mono = time.monotonic()

        self.apply_screen(self.screen_index)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(12)

    def apply_dict(self, s: dict):
        self.current_style = s.get("style", "Wall")
        self.font_name = s.get("font_name", "Segoe UI")
        self.font_scale = float(s.get("font_scale", 1.0))
        self.text_opacity = float(s.get("text_opacity", 1.0))
        self.pos_x = float(s.get("pos_x", 0.50))
        self.pos_y = float(s.get("pos_y", 0.50))
        self.glow_thickness = int(s.get("glow_thickness", 60))
        self.glow_opacity = float(s.get("glow_opacity", 0.85))
        self.glow_border = bool(s.get("glow_border", True))
        self.language = s.get("language", "tr")
        if self.language not in ("tr", "en"):
            self.language = "tr"
        self.color_mode = s.get("color_mode", "Albüm Rengi")
        def _safe_rgb(val, fallback):
            try:
                if isinstance(val, (list, tuple)) and len(val) >= 3:
                    return [max(0, min(255, int(val[0]))), max(0, min(255, int(val[1]))), max(0, min(255, int(val[2])))]
            except Exception:
                pass
            return list(fallback)

        self.custom_c1 = _safe_rgb(s.get("custom_c1"), [56, 189, 248])
        self.custom_c2 = _safe_rgb(s.get("custom_c2"), [168, 85, 247])
        self.lyric_color_mode = s.get("lyric_color_mode", "auto")
        if self.lyric_color_mode not in ("auto", "custom"):
            self.lyric_color_mode = "auto"
        self.lyric_color = _safe_rgb(s.get("lyric_color"), [255, 255, 255])
        self.ui_accent = _safe_rgb(s.get("ui_accent"), [37, 99, 235])
        self.show_lyrics = bool(s.get("show_lyrics", True))
        self.show_ambient_light = bool(s.get("show_ambient_light", True))
        self.show_now_playing = bool(s.get("show_now_playing", True))
        self.keep_awake = bool(s.get("keep_awake", False))
        self.global_sync_offset = float(s.get("sync_offset", 0.0))
        self.track_offsets: Dict[str, float] = dict(s.get("track_offsets", {}))
        self.screen_index = int(s.get("screen_index", 0))

    def to_dict(self) -> dict:
        return {
            "style": self.current_style,
            "font_name": self.font_name,
            "font_scale": round(self.font_scale, 2),
            "text_opacity": round(self.text_opacity, 2),
            "pos_x": round(self.pos_x, 3),
            "pos_y": round(self.pos_y, 3),
            "glow_thickness": self.glow_thickness,
            "glow_opacity": round(self.glow_opacity, 2),
            "glow_border": self.glow_border,
            "language": self.language,
            "color_mode": self.color_mode,
            "custom_c1": [int(x) for x in self.custom_c1],
            "custom_c2": [int(x) for x in self.custom_c2],
            "lyric_color_mode": self.lyric_color_mode,
            "lyric_color": [int(x) for x in self.lyric_color],
            "ui_accent": [int(x) for x in self.ui_accent],
            "show_lyrics": self.show_lyrics,
            "show_ambient_light": self.show_ambient_light,
            "show_now_playing": self.show_now_playing,
            "keep_awake": self.keep_awake,
            "sync_offset": self.global_sync_offset,
            "track_offsets": self.track_offsets,
            "screen_index": self.screen_index,
        }

    def set_drag_mode(self, enabled: bool):
        self.drag_mode = enabled
        self._dragging = False
        # Sürükleme açıkken tıklamayı geçici olarak yakala
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, not enabled)
        self.show()
        set_click_through(int(self.winId()), not enabled)
        self.setCursor(QCursor(Qt.CursorShape.SizeAllCursor if enabled else Qt.CursorShape.ArrowCursor))
        self.update()

    def mousePressEvent(self, event):
        if self.drag_mode and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._move_to_mouse(event.position())

    def mouseMoveEvent(self, event):
        if self.drag_mode and self._dragging:
            self._move_to_mouse(event.position())

    def mouseReleaseEvent(self, event):
        if self.drag_mode and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def _move_to_mouse(self, pt: QPointF):
        w, h = max(1, self.width()), max(1, self.height())
        self.pos_x = max(0.10, min(0.90, pt.x() / w))
        self.pos_y = max(0.10, min(0.90, pt.y() / h))
        self.position_changed.emit(self.pos_x, self.pos_y)
        self.update()

    def apply_screen(self, index: int):
        screens = QApplication.screens()
        if not screens:
            return
        idx = max(0, min(len(screens) - 1, index))
        self.screen_index = idx
        self.setGeometry(screens[idx].geometry())

    def showEvent(self, event):
        super().showEvent(event)
        set_click_through(int(self.winId()), not self.drag_mode)

    def effective_sync_offset(self) -> float:
        if self.demo_mode or not self.track.title:
            return self.global_sync_offset
        return self.global_sync_offset + float(self.track_offsets.get(self.track.track_key, 0.0))

    def _estimated_pos(self) -> float:
        if not self._clock_playing:
            return self._clock_pos
        return self._clock_pos + (time.monotonic() - self._clock_mono)

    def on_track_updated(self, info: TrackInfo):
        old_key = self.track.track_key
        new_key = info.track_key
        is_new_track = (new_key != old_key)
        est = self._estimated_pos()
        drift = info.anchor_position - est

        if is_new_track or info.is_playing != self._clock_playing:
            self._clock_pos = info.anchor_position
            self._clock_mono = info.anchor_monotonic
            self._clock_playing = info.is_playing
            if is_new_track:
                self._line_max_progress = 0.0
        elif abs(drift) > 1.25:
            self._clock_pos = info.anchor_position
            self._clock_mono = info.anchor_monotonic
            self._line_max_progress = 0.0
        elif info.force_resync and abs(drift) > 0.35:
            self._clock_pos = est + drift * 0.35
            self._clock_mono = info.anchor_monotonic

        if info.cover_bytes and new_key != self._cover_key:
            self._cover_key = new_key
            qimg = QImage.fromData(info.cover_bytes)
            self._cover_pixmap = QPixmap.fromImage(qimg) if not qimg.isNull() else None

        self.track = info

    def on_lyrics_loaded(self, key: str, lines: list):
        if key == self.track.track_key:
            self.lyrics = lines
            self._last_active_idx = -1
            self._line_max_progress = 0.0
            est = self._estimated_pos() + self.effective_sync_offset()
            self._scroll_index = float(self._find_active_index(lines, est)) if lines else 0.0

    def set_demo_mode(self, enabled: bool):
        self.demo_mode = enabled
        if enabled:
            self.demo_start = time.monotonic()
            self._last_active_idx = -1
            self._line_max_progress = 0.0
            self._scroll_index = 0.0

    def get_active_lines_and_time(self) -> Tuple[List[LyricLine], float, bool]:
        if self.demo_mode or self.drag_mode:
            elapsed = (time.monotonic() - (self.demo_start if self.demo_start else time.monotonic())) % 19.5
            if self.drag_mode and not self.demo_mode and not self.lyrics:
                return self.demo_lyrics, elapsed, True
            if self.demo_mode:
                return self.demo_lyrics, elapsed, True
        if not self.track.title or not self.lyrics:
            return [], 0.0, False
        pos = self._estimated_pos() + self.effective_sync_offset()
        return self.lyrics, max(0.0, pos), self._clock_playing

    def _target_colors(self) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        if self.color_mode == "Özel Renk":
            return (int(self.custom_c1[0]), int(self.custom_c1[1]), int(self.custom_c1[2])), (
                int(self.custom_c2[0]), int(self.custom_c2[1]), int(self.custom_c2[2])
            )
        if self.color_mode == "Gökkuşağı":
            t = time.monotonic() * 0.55
            c1 = (int(127 + 120 * math.sin(t)), int(127 + 120 * math.sin(t + 2.1)), int(127 + 120 * math.sin(t + 4.2)))
            c2 = (int(127 + 120 * math.sin(t + 3.1)), int(127 + 120 * math.sin(t + 5.2)), int(127 + 120 * math.sin(t + 1.0)))
            return c1, c2
        if self.color_mode == "Sabit Neon":
            return (56, 189, 248), (192, 132, 252)
        if self.track.accent_color and not self.demo_mode:
            return self.track.accent_color, (self.track.secondary_color or (168, 85, 247))
        if self.demo_mode or self.drag_mode:
            return (int(self.custom_c1[0]), int(self.custom_c1[1]), int(self.custom_c1[2])), (
                int(self.custom_c2[0]), int(self.custom_c2[1]), int(self.custom_c2[2])
            )
        return (56, 189, 248), (168, 85, 247)

    def _find_active_index(self, lines: List[LyricLine], pos: float) -> int:
        active = 0
        for i, line in enumerate(lines):
            if line.time <= pos:
                active = i
            else:
                break
        return active

    def _tick(self):
        now = time.monotonic()
        dt = max(0.001, min(0.1, now - self._last_tick_mono))
        self._last_tick_mono = now

        should_stay_awake = self.keep_awake and (self._clock_playing or self.demo_mode)
        if should_stay_awake != self._last_awake_state:
            self._last_awake_state = should_stay_awake
            set_keep_screen_awake(should_stay_awake)

        # Frame-rate independent smooth color interpolation
        c_alpha = 1.0 - math.exp(-5.5 * dt)
        t1, t2 = self._target_colors()
        tlc = self.lyric_color
        for idx in range(3):
            self._cur_c1[idx] += (t1[idx] - self._cur_c1[idx]) * c_alpha
            self._cur_c2[idx] += (t2[idx] - self._cur_c2[idx]) * c_alpha
            self._cur_lc[idx] += (tlc[idx] - self._cur_lc[idx]) * c_alpha

        lines, pos, _ = self.get_active_lines_and_time()
        if lines:
            idx = self._find_active_index(lines, pos)
            if idx != self._last_active_idx:
                self._last_active_idx = idx
                self._line_changed_at = now
                self._line_max_progress = 0.0
                self._smooth_progress = 0.0
            # Smooth spring-like line scroll
            s_alpha = 1.0 - math.exp(-10.5 * dt)
            self._scroll_index += (idx - self._scroll_index) * s_alpha
            # Smooth monotonic progress interpolation
            next_time = lines[idx + 1].time if idx + 1 < len(lines) else (lines[idx].time + 3.2)
            line_duration = max(0.5, next_time - lines[idx].time)
            raw_progress = max(0.0, min(1.0, (pos - lines[idx].time) / line_duration))
            if raw_progress > self._line_max_progress:
                self._line_max_progress = raw_progress
            p_alpha = 1.0 - math.exp(-14.0 * dt)
            self._smooth_progress += (self._line_max_progress - self._smooth_progress) * p_alpha
        self.update()

    def _anchor_xy(self) -> Tuple[float, float]:
        return self.width() * self.pos_x, self.height() * self.pos_y

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        c1 = QColor(int(self._cur_c1[0]), int(self._cur_c1[1]), int(self._cur_c1[2]))
        c2 = QColor(int(self._cur_c2[0]), int(self._cur_c2[1]), int(self._cur_c2[2]))

        # 1. Ambiyans kenar ışığı
        if self.show_ambient_light and (self.demo_mode or self.drag_mode or self._clock_playing):
            self._draw_ambient_edges(painter, c1, c2)

        # 2. Mini "Şimdi Çalıyor" rozeti
        if self.show_now_playing and (self.demo_mode or (self.track.title and self._clock_playing)):
            self._draw_now_playing_pill(painter, c1, c2)

        # 3. Şarkı sözleri (global text_opacity ile)
        cx, cy = self._anchor_xy()
        if self.show_lyrics:
            lines, pos, _ = self.get_active_lines_and_time()
            if lines:
                idx = self._find_active_index(lines, pos)
                next_time = lines[idx + 1].time if idx + 1 < len(lines) else (lines[idx].time + 3.2)
                line_duration = max(0.5, next_time - lines[idx].time)
                raw_progress = max(0.0, min(1.0, (pos - lines[idx].time) / line_duration))
                if raw_progress > self._line_max_progress:
                    self._line_max_progress = raw_progress
                progress = max(0.0, min(1.0, self._smooth_progress))
                if self.lyric_color_mode == "custom":
                    lc_q = QColor(int(self._cur_lc[0]), int(self._cur_lc[1]), int(self._cur_lc[2]))
                    lc1, lc2 = lc_q, lc_q
                else:
                    lc1, lc2 = c1, c2

                painter.save()
                painter.setOpacity(max(0.15, min(1.0, self.text_opacity)))
                s = self.current_style
                if s == "Wall":
                    self._draw_wall(painter, lines, idx, pos, progress, lc1, cx, cy)
                elif s == "Butter":
                    self._draw_butter(painter, lines, idx, lc1, cx, cy)
                elif s == "Native Design":
                    self._draw_native_bubbles(painter, lines, idx, lc1, cx, cy)
                elif s == "Codestyle":
                    self._draw_codestyle(painter, lines, idx, progress, lc1, False, cx, cy)
                elif s == "Codestyle Visual":
                    self._draw_codestyle(painter, lines, idx, progress, lc1, True, cx, cy)
                elif s == "Fisheye":
                    self._draw_fisheye(painter, lines, idx, progress, lc1, lc2, False, cx, cy)
                elif s == "Fisheye Visual":
                    self._draw_fisheye(painter, lines, idx, progress, lc1, lc2, True, cx, cy)
                elif s == "Constellation":
                    self._draw_constellation(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Silk":
                    self._draw_silk(painter, lines, idx, lc1, cx, cy)
                elif s == "Slot Machine":
                    self._draw_slot_machine(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Record":
                    self._draw_record(painter, lines, idx, lc1, lc2, cx, cy)
                elif s == "Web":
                    self._draw_web(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Ship":
                    self._draw_ship(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Visual":
                    self._draw_visual(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Branches":
                    self._draw_branches(painter, lines, idx, progress, lc1, lc2, cx, cy)
                elif s == "Magnetic Rose":
                    self._draw_magnetic_rose(painter, lines, idx, progress, lc1, lc2, cx, cy)
                painter.restore()

        # 4. Sürükle-Bırak Modu Hedef Çerçevesi
        if self.drag_mode:
            box = QRectF(cx - 210, cy - 65, 420, 130)
            painter.setBrush(QColor(15, 23, 42, 70))
            painter.setPen(QPen(QColor(56, 189, 248, 220), 2.2, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(box, 16, 16)
            painter.setBrush(QColor(56, 189, 248, 240))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(cx, cy), 6, 6)
            f_hint = QFont("Segoe UI", 10, QFont.Weight.Bold)
            painter.setFont(f_hint)
            painter.setPen(QColor(224, 242, 254, 255))
            painter.drawText(box.adjusted(0, 8, 0, -8), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, f"Drag: X {int(self.pos_x*100)}% · Y {int(self.pos_y*100)}%" if self.language == "en" else f"Sürükle: X %{int(self.pos_x*100)} · Y %{int(self.pos_y*100)}  (Bitince kapat)")

    def _draw_now_playing_pill(self, painter: QPainter, c1: QColor, c2: QColor):
        title = ("Preview Mode" if self.language == "en" else "Önizleme Modu") if self.demo_mode else self.track.title
        artist = APP_NAME if self.demo_mode else self.track.artist
        f_title = QFont("Segoe UI", 11, QFont.Weight.Bold)
        f_artist = QFont("Segoe UI", 9)
        fm_t, fm_a = QFontMetrics(f_title), QFontMetrics(f_artist)
        text_w = min(280, max(fm_t.horizontalAdvance(title), fm_a.horizontalAdvance(artist)))

        rect = QRectF(26, 26, 64 + text_w + 18, 54)
        painter.setBrush(QColor(12, 14, 22, 180))
        painter.setPen(QPen(QColor(c1.red(), c1.green(), c1.blue(), 130), 1.3))
        painter.drawRoundedRect(rect, 15, 15)

        cover_rect = QRectF(33, 33, 40, 40)
        if self._cover_pixmap and not self.demo_mode:
            painter.save()
            path = QPainterPath()
            path.addRoundedRect(cover_rect, 9, 9)
            painter.setClipPath(path)
            painter.drawPixmap(cover_rect.toRect(), self._cover_pixmap)
            painter.restore()
        else:
            grad = QLinearGradient(cover_rect.topLeft(), cover_rect.bottomRight())
            grad.setColorAt(0, c1)
            grad.setColorAt(1, c2)
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(cover_rect, 9, 9)

        painter.setFont(f_title)
        painter.setPen(QColor(255, 255, 255, 240))
        painter.drawText(QRectF(82, 33, text_w + 8, 22), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
        painter.setFont(f_artist)
        painter.setPen(QColor(203, 213, 225, 200))
        painter.drawText(QRectF(82, 53, text_w + 8, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, artist)

    def _draw_ambient_edges(self, painter: QPainter, c1: QColor, c2: QColor):
        w, h = self.width(), self.height()
        if self.audio_monitor.active and not self.demo_mode and not self.drag_mode:
            beat = self.audio_monitor.level
        else:
            beat = 0.45 + 0.35 * math.sin(time.monotonic() * 2.2)

        thickness = self.glow_thickness * (0.72 + 0.72 * beat)
        alpha_max = int((90 + 135 * beat) * self.glow_opacity)

        def col(qc: QColor, a: int) -> QColor:
            return QColor(qc.red(), qc.green(), qc.blue(), max(0, min(255, a)))

        g_top = QLinearGradient(0, 0, 0, thickness)
        g_top.setColorAt(0.0, col(c1, alpha_max))
        g_top.setColorAt(0.45, col(c1, int(alpha_max * 0.35)))
        g_top.setColorAt(1.0, col(c1, 0))
        painter.fillRect(QRectF(0, 0, w, thickness), g_top)

        g_bot = QLinearGradient(0, h, 0, h - thickness)
        g_bot.setColorAt(0.0, col(c2, alpha_max))
        g_bot.setColorAt(0.45, col(c2, int(alpha_max * 0.35)))
        g_bot.setColorAt(1.0, col(c2, 0))
        painter.fillRect(QRectF(0, h - thickness, w, thickness), g_bot)

        g_left = QLinearGradient(0, 0, thickness, 0)
        g_left.setColorAt(0.0, col(c1, int(alpha_max * 0.92)))
        g_left.setColorAt(0.45, col(c2, int(alpha_max * 0.32)))
        g_left.setColorAt(1.0, col(c2, 0))
        painter.fillRect(QRectF(0, 0, thickness, h), g_left)

        g_right = QLinearGradient(w, 0, w - thickness, 0)
        g_right.setColorAt(0.0, col(c2, int(alpha_max * 0.92)))
        g_right.setColorAt(0.45, col(c1, int(alpha_max * 0.32)))
        g_right.setColorAt(1.0, col(c1, 0))
        painter.fillRect(QRectF(w - thickness, 0, thickness, h), g_right)

        if self.glow_border:
            edge_alpha = min(255, int(alpha_max * 1.15))
            pen_grad = QLinearGradient(0, 0, w, h)
            pen_grad.setColorAt(0.0, col(c1, edge_alpha))
            pen_grad.setColorAt(1.0, col(c2, edge_alpha))
            painter.setPen(QPen(pen_grad, 3.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(1.5, 1.5, w - 3, h - 3))

    def _draw_shadow_text(self, painter: QPainter, rect: QRectF, flags, text: str, color: QColor, shadow_alpha=180):
        painter.setPen(QColor(0, 0, 0, shadow_alpha))
        painter.drawText(rect.translated(0, 2), flags, text)
        painter.setPen(color)
        painter.drawText(rect, flags, text)

    def _draw_glow_word(self, painter: QPainter, pos: QPointF, text: str, color: QColor, glow_color: QColor, glow_alpha=95):
        painter.setPen(QColor(glow_color.red(), glow_color.green(), glow_color.blue(), glow_alpha))
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            painter.drawText(pos + QPointF(dx * 2, dy * 2), text)
        painter.setPen(QColor(0, 0, 0, 200))
        painter.drawText(pos + QPointF(0, 2), text)
        painter.setPen(color)
        painter.drawText(pos, text)

    # ---- 16 Stil (Hepsi Seçilen cx, cy Konumuna Göre Çizilir!) ----

    def _draw_wall(self, painter, lines, idx, pos, progress, accent, cx, cy):
        box_w = self.width() * 0.80
        line_gap = int(66 * self.font_scale)
        base_size, active_size = int(26 * self.font_scale), int(38 * self.font_scale)
        for offset in range(-3, 4):
            i = idx + offset
            if i < 0 or i >= len(lines):
                continue
            dist = i - self._scroll_index
            y = cy + dist * line_gap
            fade = max(0.0, 1.0 - abs(dist) / 3.4)
            is_active = (i == idx)
            font = QFont(self.font_name, active_size if is_active else base_size)
            font.setBold(is_active)
            painter.setFont(font)
            text = lines[i].text
            rect = QRectF(cx - box_w / 2.0, y - 40, box_w, 80)
            if not is_active:
                self._draw_shadow_text(painter, rect, Qt.AlignmentFlag.AlignCenter, text, QColor(255, 255, 255, int(130 * fade)), int(140 * fade))
            else:
                words = text.split()
                if not words:
                    continue
                fm = QFontMetrics(font)
                x = cx - fm.horizontalAdvance(text) / 2.0
                baseline_y = y + fm.ascent() / 2.0 - 6
                word_objs = lines[i].words
                lit_count = int(progress * len(words)) + 1
                for wi, word in enumerate(words):
                    lit = (pos >= word_objs[wi].time) if (word_objs and wi < len(word_objs)) else (wi < lit_count)
                    if lit and wi == min(len(words) - 1, lit_count - 1):
                        self._draw_glow_word(painter, QPointF(x, baseline_y), word, QColor(255, 255, 255, 255), accent, 115)
                    else:
                        painter.setPen(QColor(0, 0, 0, 190))
                        painter.drawText(QPointF(x, baseline_y + 2), word)
                        painter.setPen(QColor(255, 255, 255, 255) if lit else QColor(255, 255, 255, 110))
                        painter.drawText(QPointF(x, baseline_y), word)
                    x += fm.horizontalAdvance(word + " ")

    def _draw_butter(self, painter, lines, idx, accent, cx, cy):
        ease = 1.0 - (1.0 - min(1.0, (time.monotonic() - self._line_changed_at) / 0.25)) ** 3
        font = QFont(self.font_name, int(32 * self.font_scale), QFont.Weight.DemiBold)
        painter.setFont(font)
        y_shift = (1.0 - ease) * 18
        text = lines[idx].text
        fm = QFontMetrics(font)
        tw = min(self.width() * 0.84, fm.horizontalAdvance(text) + 56)
        pill = QRectF(cx - tw / 2.0, cy - 34 + y_shift, tw, 68)
        painter.setBrush(QColor(12, 12, 16, int(160 * ease)))
        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), int(120 * ease)), 1.6))
        painter.drawRoundedRect(pill, 24, 24)
        self._draw_shadow_text(painter, pill, Qt.AlignmentFlag.AlignCenter, text, QColor(255, 255, 255, int(255 * ease)), int(160 * ease))

    def _draw_native_bubbles(self, painter, lines, idx, accent, cx, cy):
        ease = 1.0 - (1.0 - min(1.0, (time.monotonic() - self._line_changed_at) / 0.22)) ** 3
        font = QFont(self.font_name, int(19 * self.font_scale))
        painter.setFont(font)
        fm = QFontMetrics(font)
        bottom_y = cy + 60
        for b_idx in range(4):
            li = idx - b_idx
            if li < 0:
                break
            text = lines[li].text
            is_active = (b_idx == 0)
            tw = min(self.width() * 0.56, fm.horizontalAdvance(text) + 42)
            bh = 50 * self.font_scale
            y = bottom_y - b_idx * (bh + 12) - (0 if is_active else (1.0 - ease) * 12)
            alpha = 235 if is_active else max(55, int(165 - b_idx * 38))
            x = cx - tw / 2.0 + (60 if li % 2 == 0 else -60)
            rect = QRectF(x, y, tw, bh)
            painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 225) if is_active else QColor(34, 34, 42, alpha))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, bh / 2.1, bh / 2.1)
            painter.setPen(QColor(12, 16, 22, 255) if is_active else QColor(245, 245, 250, alpha))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_codestyle(self, painter, lines, idx, progress, accent, with_icon, cx, cy):
        font = QFont("Cascadia Code", int(23 * self.font_scale))
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)
        full_text = lines[idx].text
        chars = max(1, min(len(full_text), int(len(full_text) * (progress / 0.72))))
        cursor = "▌" if int(time.monotonic() * 2.5) % 2 == 0 else " "
        prefix = f"{WORD_ICONS[idx % len(WORD_ICONS)]} > " if with_icon else "> "
        code_line = f'{prefix}"{full_text[:chars]}{cursor}"'
        fm = QFontMetrics(font)
        tw = min(self.width() * 0.86, fm.horizontalAdvance(f'{prefix}"{full_text}▌"') + 56)
        box = QRectF(cx - tw / 2.0, cy - 34, tw, 68)
        painter.setBrush(QColor(15, 17, 23, 210))
        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 150), 1.5))
        painter.drawRoundedRect(box, 12, 12)
        painter.setPen(QColor(235, 242, 255, 255))
        painter.drawText(box.adjusted(22, 0, -22, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, code_line)

    def _draw_fisheye(self, painter, lines, idx, progress, c1, c2, with_icon, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        cur = min(len(words) - 1, int(progress * len(words)))
        items = [
            (-1, words[cur - 1] if cur - 1 >= 0 else "", 0.62, -104 * self.font_scale, 130),
            (0, words[cur], 1.32, 0, 255),
            (1, words[cur + 1] if cur + 1 < len(words) else "", 0.62, 104 * self.font_scale, 130),
        ]
        for offset, text, mult, dy, alpha in items:
            if not text:
                continue
            label = f"{WORD_ICONS[(cur + offset) % len(WORD_ICONS)]}  {text}" if with_icon else text
            font = QFont(self.font_name, int(54 * mult * self.font_scale), QFont.Weight.Black)
            painter.setFont(font)
            fm = QFontMetrics(font)
            pos = QPointF(cx - fm.horizontalAdvance(label) / 2.0, cy + dy + fm.ascent() * 0.35)
            if offset == 0:
                self._draw_glow_word(painter, pos, label, QColor(255, 255, 255, 255), c1, 135)
            else:
                painter.setPen(QColor(0, 0, 0, int(alpha * 0.7)))
                painter.drawText(pos + QPointF(0, 3), label)
                painter.setPen(QColor(c2.red(), c2.green(), c2.blue(), alpha) if offset > 0 else QColor(255, 255, 255, alpha))
                painter.drawText(pos, label)

    def _draw_constellation(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        n = len(words)
        cur = min(n - 1, int(progress * n))
        span_x = min(self.width() * 0.68, 980)
        start_x = cx - span_x / 2.0
        points = [QPointF(start_x + span_x * (i / max(1, n - 1) if n > 1 else 0.5), cy + math.sin(i * 1.45 + idx * 0.9) * 78 * self.font_scale) for i in range(n)]
        for i in range(n - 1):
            lit = i < cur
            painter.setPen(QPen(QColor(c1.red(), c1.green(), c1.blue(), 205) if lit else QColor(255, 255, 255, 55), 2.0 if lit else 1.1))
            painter.drawLine(points[i], points[i + 1])
        font = QFont(self.font_name, int(22 * self.font_scale), QFont.Weight.Bold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        for i, pt in enumerate(points):
            lit, is_active = i <= cur, i == cur
            if is_active:
                painter.setBrush(QColor(c1.red(), c1.green(), c1.blue(), 95))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(pt, 18, 18)
            painter.setBrush(QColor(255, 255, 255, 255) if is_active else (QColor(c2.red(), c2.green(), c2.blue(), 220) if lit else QColor(255, 255, 255, 110)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(pt, 8 if is_active else (5 if lit else 3.5), 8 if is_active else (5 if lit else 3.5))
            tx = pt.x() - fm.horizontalAdvance(words[i]) / 2.0
            ty = pt.y() - 20 if i % 2 == 0 else pt.y() + 34
            if is_active:
                self._draw_glow_word(painter, QPointF(tx, ty), words[i], QColor(255, 255, 255, 255), c1, 120)
            else:
                painter.setPen(QColor(0, 0, 0, 170))
                painter.drawText(QPointF(tx, ty + 2), words[i])
                painter.setPen(QColor(255, 255, 255, 210 if lit else 95))
                painter.drawText(QPointF(tx, ty), words[i])

    def _draw_silk(self, painter, lines, idx, accent, cx, cy):
        ease = 1.0 - (1.0 - min(1.0, (time.monotonic() - self._line_changed_at) / 0.45)) ** 3
        font = QFont(self.font_name, int((34 + 14 * ease) * self.font_scale), QFont.Weight.DemiBold)
        painter.setFont(font)
        rect = QRectF(cx - self.width() * 0.42, cy - 60, self.width() * 0.84, 120)
        painter.setPen(QColor(accent.red(), accent.green(), accent.blue(), int(70 * ease)))
        painter.drawText(rect.translated(0, -1), Qt.AlignmentFlag.AlignCenter, lines[idx].text)
        self._draw_shadow_text(painter, rect, Qt.AlignmentFlag.AlignCenter, lines[idx].text, QColor(255, 255, 255, int(255 * ease)), int(180 * ease))

    def _draw_slot_machine(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        total_groups = max(1, math.ceil(len(words) / 3))
        cur_group = min(total_groups - 1, int(progress * total_groups))
        phrase = "  ·  ".join(words[cur_group * 3:(cur_group + 1) * 3])
        local_p = max(0.0, min(1.0, (progress - cur_group / total_groups) * total_groups / 0.25))
        ease = 1.0 - (1.0 - local_p) ** 3
        font = QFont(self.font_name, int(42 * self.font_scale), QFont.Weight.Black)
        painter.setFont(font)
        fm = QFontMetrics(font)
        tw = min(self.width() * 0.86, fm.horizontalAdvance(phrase) + 74)
        card = QRectF(cx - tw / 2.0, cy - 52, tw, 104)
        painter.setBrush(QColor(14, 16, 24, 190))
        pg = QLinearGradient(card.topLeft(), card.bottomRight())
        pg.setColorAt(0, c1)
        pg.setColorAt(1, c2)
        painter.setPen(QPen(pg, 2.2))
        painter.drawRoundedRect(card, 22, 22)
        painter.save()
        painter.setClipRect(card.adjusted(4, 4, -4, -4))
        self._draw_shadow_text(painter, card.translated(0, (1.0 - ease) * 42), Qt.AlignmentFlag.AlignCenter, phrase, QColor(255, 255, 255, int(255 * ease)), int(160 * ease))
        painter.restore()

    def _draw_record(self, painter, lines, idx, c1, c2, cx, cy):
        r = 140 * self.font_scale
        painter.save()
        painter.translate(cx, cy - 25)
        painter.rotate((time.monotonic() * 38.0) % 360.0)
        painter.setBrush(QColor(14, 14, 20, 205))
        painter.setPen(QPen(QColor(c1.red(), c1.green(), c1.blue(), 165), 3.0))
        painter.drawEllipse(QPointF(0, 0), r, r)
        for mult in (0.86, 0.72, 0.58):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, 32), 1.3))
            painter.drawEllipse(QPointF(0, 0), r * mult, r * mult)
        inner_r = r * 0.36
        if self._cover_pixmap and not self.demo_mode:
            clip = QPainterPath()
            clip.addEllipse(QPointF(0, 0), inner_r, inner_r)
            painter.setClipPath(clip)
            painter.drawPixmap(QRectF(-inner_r, -inner_r, inner_r * 2, inner_r * 2).toRect(), self._cover_pixmap)
        else:
            grad = QLinearGradient(-inner_r, -inner_r, inner_r, inner_r)
            grad.setColorAt(0, c1)
            grad.setColorAt(1, c2)
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(0, 0), inner_r, inner_r)
        painter.restore()
        font = QFont(self.font_name, int(32 * self.font_scale), QFont.Weight.Bold)
        painter.setFont(font)
        self._draw_shadow_text(painter, QRectF(cx - self.width() * 0.42, cy + r - 4, self.width() * 0.84, 76), Qt.AlignmentFlag.AlignCenter, lines[idx].text, QColor(255, 255, 255, 255), 210)

    def _draw_web(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        n = len(words)
        cur = min(n - 1, int(progress * n))
        rx, ry = min(self.width() * 0.30, 320 * self.font_scale), min(self.height() * 0.22, 175 * self.font_scale)
        pts = [QPointF(cx + math.cos(-math.pi / 2 + 2 * math.pi * i / max(1, n)) * rx, cy + math.sin(-math.pi / 2 + 2 * math.pi * i / max(1, n)) * ry) for i in range(n)]
        for i in range(n):
            lit = i <= cur
            painter.setPen(QPen(QColor(c1.red(), c1.green(), c1.blue(), 170 if lit else 45), 1.6 if lit else 1.0))
            painter.drawLine(QPointF(cx, cy), pts[i])
            painter.setPen(QPen(QColor(c2.red(), c2.green(), c2.blue(), 145 if i < cur else 40), 1.3))
            painter.drawLine(pts[i], pts[(i + 1) % n])
        font = QFont(self.font_name, int(23 * self.font_scale), QFont.Weight.Bold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        for i, pt in enumerate(pts):
            pos = QPointF(pt.x() - fm.horizontalAdvance(words[i]) / 2.0, pt.y() + 8)
            if i == cur:
                self._draw_glow_word(painter, pos, words[i], QColor(255, 255, 255, 255), c1, 130)
            else:
                painter.setPen(QColor(0, 0, 0, 175))
                painter.drawText(pos + QPointF(0, 2), words[i])
                painter.setPen(QColor(255, 255, 255, 210 if i < cur else 95))
                painter.drawText(pos, words[i])

    def _draw_ship(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        drift_x = math.sin(time.monotonic() * 0.7) * 26
        cur = min(len(words) - 1, int(progress * len(words)))
        for offset in range(-2, 3):
            wi = cur + offset
            if wi < 0 or wi >= len(words):
                continue
            depth = abs(offset)
            scale = 1.0 / (1.0 + depth * 0.36)
            y = cy + offset * 72 * scale * self.font_scale
            alpha = int(255 / (1.0 + depth * 0.9))
            font = QFont(self.font_name, int(50 * scale * self.font_scale), QFont.Weight.Black)
            painter.setFont(font)
            fm = QFontMetrics(font)
            pos = QPointF(cx + drift_x - fm.horizontalAdvance(words[wi]) / 2.0 + offset * 22, y)
            if offset == 0:
                self._draw_glow_word(painter, pos, words[wi], QColor(255, 255, 255, 255), c1, 140)
            else:
                painter.setPen(QColor(c2.red(), c2.green(), c2.blue(), alpha) if offset > 0 else QColor(255, 255, 255, alpha))
                painter.drawText(pos, words[wi])

    def _draw_visual(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        cur = min(len(words) - 1, int(progress * len(words)))
        icon = WORD_ICONS[cur % len(WORD_ICONS)]
        painter.setFont(QFont("Segoe UI Symbol", int(46 * self.font_scale)))
        painter.setPen(QColor(c1.red(), c1.green(), c1.blue(), 240))
        painter.drawText(QRectF(cx - 80, cy - 110 * self.font_scale, 160, 70), Qt.AlignmentFlag.AlignCenter, icon)
        font = QFont(self.font_name, int(44 * self.font_scale), QFont.Weight.Black)
        painter.setFont(font)
        fm = QFontMetrics(font)
        self._draw_glow_word(painter, QPointF(cx - fm.horizontalAdvance(words[cur]) / 2.0, cy + 12), words[cur], QColor(255, 255, 255, 255), c2, 130)
        painter.setFont(QFont(self.font_name, int(19 * self.font_scale)))
        self._draw_shadow_text(painter, QRectF(cx - self.width() * 0.4, cy + 34, self.width() * 0.8, 50), Qt.AlignmentFlag.AlignCenter, lines[idx].text, QColor(255, 255, 255, 165), 140)

    def _draw_branches(self, painter, lines, idx, progress, c1, c2, cx, cy):
        words = lines[idx].text.split()
        if not words:
            return
        n = len(words)
        cur = min(n - 1, int(progress * n))
        span = min(self.width() * 0.70, 960)
        x0, x1 = cx - span / 2.0, cx + span / 2.0
        painter.setPen(QPen(QColor(255, 255, 255, 55), 2.5))
        painter.drawLine(QPointF(x0, cy), QPointF(x1, cy))
        painter.setPen(QPen(c1, 3.5))
        painter.drawLine(QPointF(x0, cy), QPointF(x0 + (x1 - x0) * min(1.0, progress), cy))
        font = QFont(self.font_name, int(21 * self.font_scale), QFont.Weight.Bold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        for i, word in enumerate(words):
            fx = x0 + (x1 - x0) * (i / max(1, n - 1) if n > 1 else 0.5)
            up = (i % 2 == 0)
            by = cy + (-62 if up else 62) * self.font_scale
            lit = i <= cur
            painter.setPen(QPen(c2 if lit else QColor(255, 255, 255, 65), 2.0))
            painter.drawLine(QPointF(fx, cy), QPointF(fx, by))
            painter.setBrush(c1 if i == cur else (c2 if lit else QColor(180, 180, 190, 90)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(fx, cy), 7 if i == cur else 4.5, 7 if i == cur else 4.5)
            pos = QPointF(fx - fm.horizontalAdvance(word) / 2.0, by + (-10 if up else 26))
            if i == cur:
                self._draw_glow_word(painter, pos, word, QColor(255, 255, 255, 255), c1, 130)
            else:
                painter.setPen(QColor(255, 255, 255, 200 if lit else 90))
                painter.drawText(pos, word)

    def _draw_magnetic_rose(self, painter, lines, idx, progress, c1, c2, cx, cy):
        t = time.monotonic() * 1.1
        petals, dots = 5, 64
        base_r = 150 * self.font_scale
        for i in range(dots):
            ang = (2 * math.pi * i) / dots
            rose = abs(math.cos(petals * ang * 0.5 + t * 0.3))
            r = base_r * (0.48 + 0.58 * rose)
            px = cx + math.cos(ang + t * 0.15) * r
            py = cy + math.sin(ang + t * 0.15) * r
            mix = i / dots
            col = QColor(
                int(c1.red() * (1 - mix) + c2.red() * mix),
                int(c1.green() * (1 - mix) + c2.green() * mix),
                int(c1.blue() * (1 - mix) + c2.blue() * mix),
                175 if mix <= progress else 85,
            )
            painter.setBrush(col)
            painter.setPen(Qt.PenStyle.NoPen)
            dr = 4.2 if (i % 4 == 0) else 2.8
            painter.drawEllipse(QPointF(px, py), dr, dr)
        font = QFont(self.font_name, int(34 * self.font_scale), QFont.Weight.Bold)
        painter.setFont(font)
        self._draw_shadow_text(painter, QRectF(cx - self.width() * 0.38, cy - 42, self.width() * 0.76, 86), Qt.AlignmentFlag.AlignCenter, lines[idx].text, QColor(255, 255, 255, 255), 220)


# ---------------------------------------------------------------------------
# Kontrol Paneli — Sidebar Tasarım (v5.1)
# ---------------------------------------------------------------------------

STRINGS = {
    "tr": {
        "version": f"Sürüm {APP_VERSION}",
        "nav_lyrics": "Sözler ve Konum",
        "nav_ambient": "Ambiyans ve Renk",
        "nav_system": "Senkron ve Sistem",
        "preview": "Önizleme Modu",
        "minimize": "Alta Küçült",
        "quit": "Çıkış",
        "waiting_title": "Müzik bekleniyor",
        "waiting_meta": "Spotify veya medya çalar açıldığında otomatik bağlanır",
        "preview_active": "Önizleme Modu Aktif",
        "style_hdr": "ANİMASYON STİLİ",
        "appearance_hdr": "GÖRÜNÜM",
        "font": "Yazı Tipi",
        "size": "Boyut",
        "opacity": "Opaklık",
        "lyric_color": "Söz Rengi",
        "lyric_auto": "Otomatik",
        "lyric_custom": "Özel Renk",
        "pick_lyric_color": "Renk Seç",
        "show_lyrics": "Şarkı sözlerini ekranda göster",
        "position_hdr": "KONUM",
        "drag_on": "Konumu Kaydet",
        "drag_off": "Ekranda Sürükle",
        "pos_top": "Üst",
        "pos_center": "Orta",
        "pos_bottom": "Alt",
        "pos_bl": "Sol Alt",
        "pos_br": "Sağ Alt",
        "edge_hdr": "KENAR IŞIĞI",
        "enable_light": "Ekran kenarı ambiyans ışığını etkinleştir",
        "color_mode": "Renk Modu",
        "mode_album": "Albüm Rengi",
        "mode_custom": "Özel Renk",
        "mode_neon": "Sabit Neon",
        "mode_rainbow": "Gökkuşağı",
        "c1": "Birincil (Üst / Sol)",
        "c2": "İkincil (Alt / Sağ)",
        "single_color": "Tek Renk (Tümüne Uygula)",
        "apply_all": "Seçili Rengi Menü + Sözler + Işığa Uygula",
        "menu_hdr": "MENÜ TEMA RENGİ",
        "menu_custom": "Özel Menü Rengi",
        "tune_hdr": "YOĞUNLUK VE ÇERÇEVE",
        "thickness": "Kalınlık",
        "brightness": "Parlaklık",
        "border": "Ekran kenarında ince neon çerçeve çizgisi göster",
        "sync_hdr": "ZAMANLAMA VE SENKRON",
        "track_reset": "Şarkıyı Sıfırla",
        "global": "Genel",
        "reset": "Sıfırla",
        "sys_hdr": "SİSTEM",
        "monitor": "Aktif Monitör",
        "screen_lbl": "Ekran",
        "pill": "Sol üstte mini 'Şimdi Çalıyor' kartını göster",
        "awake": "Müzik çalarken ekranı uyanık tut",
        "reset_all": "Tüm Ayarları Varsayılana Sıfırla",
        "beat_live": "Ritim: Canlı Ses",
        "beat_breath": "Ritim: Nefes",
        "lines_synced": "satır senkronize",
        "paused": "Duraklatıldı",
        "no_lyrics": "Söz aranıyor / yok",
        "this_song": "Bu şarkı",
        "sec": "sn",
        "style_lbl": "Stil",
        "pick_title": "Renk Seç",
        "lang_label": "Dil",
    },
    "en": {
        "version": f"Version {APP_VERSION}",
        "nav_lyrics": "Lyrics & Position",
        "nav_ambient": "Ambient & Colors",
        "nav_system": "Sync & System",
        "preview": "Preview Mode",
        "minimize": "Minimize",
        "quit": "Quit",
        "waiting_title": "Waiting for music",
        "waiting_meta": "Connects automatically when Spotify or a media player starts",
        "preview_active": "Preview Mode Active",
        "style_hdr": "ANIMATION STYLE",
        "appearance_hdr": "APPEARANCE",
        "font": "Font",
        "size": "Size",
        "opacity": "Opacity",
        "lyric_color": "Lyrics Color",
        "lyric_auto": "Auto",
        "lyric_custom": "Custom",
        "pick_lyric_color": "Pick Color",
        "show_lyrics": "Show song lyrics on screen",
        "position_hdr": "POSITION",
        "drag_on": "Save Position",
        "drag_off": "Drag on Screen",
        "pos_top": "Top",
        "pos_center": "Center",
        "pos_bottom": "Bottom",
        "pos_bl": "Bottom Left",
        "pos_br": "Bottom Right",
        "edge_hdr": "EDGE LIGHTING",
        "enable_light": "Enable ambient edge lighting",
        "color_mode": "Color Mode",
        "mode_album": "Album Art",
        "mode_custom": "Custom Color",
        "mode_neon": "Static Neon",
        "mode_rainbow": "Rainbow",
        "c1": "Primary (Top / Left)",
        "c2": "Secondary (Bottom / Right)",
        "single_color": "Single Color (Both Edges)",
        "apply_all": "Apply Primary Color to Menu + Lyrics + Light",
        "menu_hdr": "MENU ACCENT COLOR",
        "menu_custom": "Custom Menu Color",
        "tune_hdr": "INTENSITY & BORDER",
        "thickness": "Thickness",
        "brightness": "Brightness",
        "border": "Show subtle neon border line along screen edges",
        "sync_hdr": "TIMING & SYNC",
        "track_reset": "Reset Track",
        "global": "Global",
        "reset": "Reset",
        "sys_hdr": "SYSTEM",
        "monitor": "Active Monitor",
        "screen_lbl": "Display",
        "pill": "Show mini 'Now Playing' pill in top-left corner",
        "awake": "Keep screen awake while music is playing",
        "reset_all": "Reset All Settings to Default",
        "beat_live": "Beat: Live Audio",
        "beat_breath": "Beat: Breath",
        "lines_synced": "lines synced",
        "paused": "Paused",
        "no_lyrics": "Searching / no lyrics",
        "this_song": "This track",
        "sec": "s",
        "style_lbl": "Style",
        "pick_title": "Select Color",
        "lang_label": "Language",
    },
}

MENU_PRESETS = [
    [37, 99, 235],   # Blue
    [139, 92, 246],  # Violet
    [16, 185, 129],  # Emerald
    [244, 63, 94],   # Rose
    [245, 158, 11],  # Amber
    [6, 182, 212],   # Cyan
]

COLOR_MODE_KEYS = ["Albüm Rengi", "Özel Renk", "Sabit Neon", "Gökkuşağı"]


def _make_swatch_icon(rgb: List[int], size: int = 14) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(int(rgb[0]), int(rgb[1]), int(rgb[2])))
    p.setPen(QPen(QColor(255, 255, 255, 90), 1.0))
    p.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), 4, 4)
    p.end()
    return QIcon(pix)


def _accent_hex(rgb: List[int]) -> str:
    return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"


def _lighter_hex(rgb: List[int], amt: int = 24) -> str:
    r = min(255, int(rgb[0]) + amt)
    g = min(255, int(rgb[1]) + amt)
    b = min(255, int(rgb[2]) + amt)
    return f"#{r:02x}{g:02x}{b:02x}"


def _build_panel_stylesheet(accent_rgb: List[int]) -> str:
    acc = _accent_hex(accent_rgb)
    acc_hi = _lighter_hex(accent_rgb, 26)
    return f"""
        QWidget {{
            background-color: #101218;
            color: #e6e9f0;
            font-family: 'Segoe UI';
            font-size: 12px;
        }}
        QLabel {{
            background-color: transparent;
        }}
        QFrame#sidebar {{
            background-color: #0b0d12;
            border-right: 1px solid #1e2330;
        }}
        QLabel#brand {{
            font-size: 16px;
            font-weight: 700;
            color: #f8fafc;
            background: transparent;
        }}
        QLabel#version {{
            font-size: 11px;
            color: #64748b;
            background: transparent;
        }}
        QLabel#fieldLabel {{
            font-size: 11px;
            color: #8b95a7;
            font-weight: 700;
            letter-spacing: 0.4px;
            background: transparent;
        }}
        QFrame#card {{
            background-color: #151822;
            border: 1px solid #222736;
            border-radius: 10px;
        }}
        QLabel#trackLabel {{
            font-size: 12px;
            color: #e2e8f0;
            font-weight: 600;
            background: transparent;
        }}
        QLabel#trackMeta {{
            font-size: 11px;
            color: #7c879b;
            background: transparent;
        }}
        QPushButton#navBtn {{
            background-color: transparent;
            border: none;
            border-radius: 8px;
            padding: 8px 12px;
            text-align: left;
            color: #8b95a7;
            font-weight: 500;
        }}
        QPushButton#navBtn:hover {{
            background-color: #151924;
            color: #e2e8f0;
        }}
        QPushButton#navBtn:checked {{
            background-color: rgba({int(accent_rgb[0])}, {int(accent_rgb[1])}, {int(accent_rgb[2])}, 46);
            color: #ffffff;
            font-weight: 600;
        }}
        QPushButton {{
            background-color: #1a1f2c;
            border: 1px solid #283044;
            border-radius: 7px;
            padding: 0px 10px;
            min-height: 34px;
            color: #d7deea;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: #232a3c;
            border-color: #36415c;
        }}
        QPushButton:checked {{
            background-color: {acc};
            border-color: {acc_hi};
            color: #ffffff;
            font-weight: 600;
        }}
        QPushButton#dragBtn:checked {{
            background-color: #d97706;
            border-color: #f59e0b;
            color: #ffffff;
        }}
        QPushButton#subtleQuit {{
            background-color: transparent;
            border: 1px solid #2c2228;
            color: #fca5a5;
            min-height: 32px;
        }}
        QPushButton#subtleQuit:hover {{
            background-color: #321820;
            border-color: #5c2633;
        }}
        QComboBox {{
            background-color: #1a1f2c;
            border: 1px solid #283044;
            border-radius: 7px;
            padding: 4px 10px;
            min-height: 28px;
            color: #e2e8f0;
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: #161a24;
            border: 1px solid #2b344a;
            color: #e2e8f0;
            selection-background-color: {acc};
        }}
        QSlider {{
            background: transparent;
        }}
        QSlider::groove:horizontal {{
            height: 4px;
            background: #242b3d;
            border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            background: #f1f5f9;
            width: 14px;
            height: 14px;
            margin: -5px 0;
            border-radius: 7px;
        }}
        QSlider::sub-page:horizontal {{
            background: {acc_hi};
            border-radius: 2px;
        }}
        QCheckBox {{
            spacing: 9px;
            color: #d0d7e4;
            background: transparent;
        }}
        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
            border: 1px solid #354059;
            background: #141824;
        }}
        QCheckBox::indicator:checked {{
            background: {acc};
            border-color: {acc_hi};
        }}
    """


class ControlPanel(QWidget):
    def __init__(self, overlay: OverlayWindow, audio_monitor: AudioBeatMonitor, on_quit):
        super().__init__()
        self.overlay = overlay
        self.audio_monitor = audio_monitor
        self.on_quit = on_quit
        self.setWindowTitle(f"{APP_NAME}  {APP_VERSION}")
        self.setFixedSize(750, 650)
        self._apply_theme()

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Sol Menü (Sidebar) ----
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(196)
        s_lay = QVBoxLayout(sidebar)
        s_lay.setContentsMargins(16, 20, 16, 16)
        s_lay.setSpacing(6)

        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        self.ver_lbl = QLabel()
        self.ver_lbl.setObjectName("version")
        s_lay.addWidget(brand)
        s_lay.addWidget(self.ver_lbl)
        s_lay.addSpacing(14)

        self.nav_btns: List[QPushButton] = []
        for idx in range(3):
            btn = QPushButton()
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setMinimumHeight(36)
            btn.clicked.connect(lambda checked, i=idx: self._switch_page(i))
            s_lay.addWidget(btn)
            self.nav_btns.append(btn)

        s_lay.addStretch()

        # Dil seçici
        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        self.lang_lbl = QLabel()
        self.lang_lbl.setObjectName("version")
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("Türkçe", "tr")
        self.lang_combo.addItem("English", "en")
        self.lang_combo.setCurrentIndex(0 if self.overlay.language == "tr" else 1)
        lang_row.addWidget(self.lang_lbl)
        lang_row.addWidget(self.lang_combo, 1)
        s_lay.addLayout(lang_row)
        s_lay.addSpacing(6)

        self.demo_btn = QPushButton()
        self.demo_btn.setCheckable(True)
        self.demo_btn.setMinimumHeight(34)
        self.demo_btn.toggled.connect(overlay.set_demo_mode)
        s_lay.addWidget(self.demo_btn)

        self.min_btn = QPushButton()
        self.min_btn.setMinimumHeight(32)
        self.min_btn.clicked.connect(self.showMinimized)
        s_lay.addWidget(self.min_btn)

        self.quit_btn = QPushButton()
        self.quit_btn.setObjectName("subtleQuit")
        self.quit_btn.clicked.connect(self.on_quit)
        s_lay.addWidget(self.quit_btn)

        outer.addWidget(sidebar)

        # ---- Sağ Ana İçerik ----
        content = QWidget()
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(22, 18, 22, 18)
        c_lay.setSpacing(14)

        status_card = QFrame()
        status_card.setObjectName("card")
        sc_lay = QHBoxLayout(status_card)
        sc_lay.setContentsMargins(14, 10, 14, 10)
        sc_lay.setSpacing(11)

        self.dot = QLabel()
        self.dot.setFixedSize(9, 9)
        self.dot.setStyleSheet("background-color: #64748b; border-radius: 4px;")
        sc_lay.addWidget(self.dot)

        t_info = QVBoxLayout()
        t_info.setSpacing(1)
        self.status_title = QLabel()
        self.status_title.setObjectName("trackLabel")
        self.status_meta = QLabel()
        self.status_meta.setObjectName("trackMeta")
        t_info.addWidget(self.status_title)
        t_info.addWidget(self.status_meta)
        sc_lay.addLayout(t_info, 1)
        c_lay.addWidget(status_card)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_lyrics_page())
        self.stack.addWidget(self._build_ambient_page())
        self.stack.addWidget(self._build_system_page())
        c_lay.addWidget(self.stack, 1)

        outer.addWidget(content, 1)

        self._apply_language()
        self._update_color_swatches()
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        self.color_combo.currentIndexChanged.connect(self._on_color_mode_changed)
        self.overlay.position_changed.connect(self._on_overlay_dragged)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._refresh_status)
        self.refresh_timer.start(450)

    def _tr(self, key: str) -> str:
        return STRINGS.get(self.overlay.language, STRINGS["tr"]).get(key, key)

    def _apply_theme(self):
        self.setStyleSheet(_build_panel_stylesheet(self.overlay.ui_accent))

    def _switch_page(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.nav_btns):
            b.setChecked(i == index)

    def _make_card(self) -> Tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(9)
        return card, lay

    def _section_label(self) -> QLabel:
        lbl = QLabel()
        lbl.setObjectName("fieldLabel")
        return lbl

    # ---- Sayfa 1: Sözler ve Konum ----
    def _build_lyrics_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(11)

        st_card, st_lay = self._make_card()
        self.lbl_style_hdr = self._section_label()
        st_lay.addWidget(self.lbl_style_hdr)
        grid = QGridLayout()
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(7)
        self.style_btns = {}
        for i, s_name in enumerate(OverlayWindow.STYLES):
            btn = QPushButton(s_name)
            btn.setCheckable(True)
            btn.setChecked(s_name == self.overlay.current_style)
            btn.setMinimumHeight(34)
            btn.clicked.connect(lambda checked, name=s_name: self._set_style(name))
            grid.addWidget(btn, i // 4, i % 4)
            self.style_btns[s_name] = btn
        st_lay.addLayout(grid)
        lay.addWidget(st_card)

        typo_card, typo_lay = self._make_card()
        self.lbl_appearance_hdr = self._section_label()
        typo_lay.addWidget(self.lbl_appearance_hdr)

        row_f = QHBoxLayout()
        row_f.setSpacing(10)
        self.lbl_font = QLabel()
        row_f.addWidget(self.lbl_font)
        self.font_combo = QComboBox()
        self.font_combo.addItems(OverlayWindow.FONTS)
        self.font_combo.setCurrentText(self.overlay.font_name)
        self.font_combo.currentTextChanged.connect(lambda n: self._set_attr("font_name", n))
        row_f.addWidget(self.font_combo, 1)

        self.lbl_size = QLabel()
        row_f.addWidget(self.lbl_size)
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(60, 180)
        self.size_slider.setValue(int(self.overlay.font_scale * 100))
        self.size_lbl = QLabel(f"{int(self.overlay.font_scale * 100)}%")
        self.size_lbl.setFixedWidth(36)
        self.size_slider.valueChanged.connect(self._on_size_changed)
        row_f.addWidget(self.size_slider, 1)
        row_f.addWidget(self.size_lbl)
        typo_lay.addLayout(row_f)

        row_op = QHBoxLayout()
        row_op.setSpacing(10)
        self.lbl_opacity = QLabel()
        row_op.addWidget(self.lbl_opacity)
        self.txt_op_slider = QSlider(Qt.Orientation.Horizontal)
        self.txt_op_slider.setRange(25, 100)
        self.txt_op_slider.setValue(int(self.overlay.text_opacity * 100))
        self.txt_op_lbl = QLabel(f"{int(self.overlay.text_opacity * 100)}%")
        self.txt_op_lbl.setFixedWidth(36)
        self.txt_op_slider.valueChanged.connect(self._on_text_opacity_changed)
        row_op.addWidget(self.txt_op_slider, 1)
        row_op.addWidget(self.txt_op_lbl)
        typo_lay.addLayout(row_op)

        # Bağımsız Şarkı Sözü Rengi
        row_lc = QHBoxLayout()
        row_lc.setSpacing(8)
        self.lbl_lyric_color = QLabel()
        row_lc.addWidget(self.lbl_lyric_color)
        self.lc_auto_btn = QPushButton()
        self.lc_auto_btn.setCheckable(True)
        self.lc_auto_btn.setMinimumHeight(30)
        self.lc_auto_btn.clicked.connect(lambda: self._set_lyric_color_mode("auto"))
        row_lc.addWidget(self.lc_auto_btn)
        self.lc_custom_btn = QPushButton()
        self.lc_custom_btn.setCheckable(True)
        self.lc_custom_btn.setMinimumHeight(30)
        self.lc_custom_btn.clicked.connect(lambda: self._set_lyric_color_mode("custom"))
        row_lc.addWidget(self.lc_custom_btn)
        self.lc_pick_btn = QPushButton()
        self.lc_pick_btn.setMinimumHeight(30)
        self.lc_pick_btn.setIconSize(QSize(14, 14))
        self.lc_pick_btn.clicked.connect(self._pick_lyric_color)
        row_lc.addWidget(self.lc_pick_btn, 1)
        typo_lay.addLayout(row_lc)

        self.chk_lyrics = QCheckBox()
        self.chk_lyrics.setChecked(self.overlay.show_lyrics)
        self.chk_lyrics.toggled.connect(lambda c: self._set_attr("show_lyrics", c))
        typo_lay.addWidget(self.chk_lyrics)
        lay.addWidget(typo_card)

        pos_card, pos_lay = self._make_card()
        pos_hdr = QHBoxLayout()
        self.lbl_pos_hdr = self._section_label()
        pos_hdr.addWidget(self.lbl_pos_hdr)
        pos_hdr.addStretch()
        self.drag_btn = QPushButton()
        self.drag_btn.setObjectName("dragBtn")
        self.drag_btn.setCheckable(True)
        self.drag_btn.setMinimumHeight(30)
        self.drag_btn.toggled.connect(self._toggle_drag_mode)
        pos_hdr.addWidget(self.drag_btn)
        pos_lay.addLayout(pos_hdr)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self.preset_btns = []
        for key, px, py in [
            ("pos_top", 0.50, 0.22),
            ("pos_center", 0.50, 0.50),
            ("pos_bottom", 0.50, 0.78),
            ("pos_bl", 0.26, 0.78),
            ("pos_br", 0.74, 0.78),
        ]:
            b = QPushButton()
            b.setMinimumHeight(30)
            b.clicked.connect(lambda checked, x=px, y=py: self._set_position(x, y))
            preset_row.addWidget(b)
            self.preset_btns.append((key, b))
        pos_lay.addLayout(preset_row)

        xy_row = QHBoxLayout()
        xy_row.setSpacing(10)
        xy_row.addWidget(QLabel("X"))
        self.x_slider = QSlider(Qt.Orientation.Horizontal)
        self.x_slider.setRange(10, 90)
        self.x_slider.setValue(int(self.overlay.pos_x * 100))
        self.x_slider.valueChanged.connect(self._on_xy_slider)
        self.x_lbl = QLabel(f"{int(self.overlay.pos_x * 100)}%")
        self.x_lbl.setFixedWidth(34)
        xy_row.addWidget(self.x_slider, 1)
        xy_row.addWidget(self.x_lbl)

        xy_row.addWidget(QLabel("Y"))
        self.y_slider = QSlider(Qt.Orientation.Horizontal)
        self.y_slider.setRange(10, 90)
        self.y_slider.setValue(int(self.overlay.pos_y * 100))
        self.y_slider.valueChanged.connect(self._on_xy_slider)
        self.y_lbl = QLabel(f"{int(self.overlay.pos_y * 100)}%")
        self.y_lbl.setFixedWidth(34)
        xy_row.addWidget(self.y_slider, 1)
        xy_row.addWidget(self.y_lbl)
        pos_lay.addLayout(xy_row)
        lay.addWidget(pos_card)
        lay.addStretch()
        return page

    # ---- Sayfa 2: Ambiyans ve Renk ----
    def _build_ambient_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(11)

        card, c_lay = self._make_card()
        self.lbl_edge_hdr = self._section_label()
        c_lay.addWidget(self.lbl_edge_hdr)
        self.chk_light = QCheckBox()
        self.chk_light.setChecked(self.overlay.show_ambient_light)
        self.chk_light.toggled.connect(lambda c: self._set_attr("show_ambient_light", c))
        c_lay.addWidget(self.chk_light)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(10)
        self.lbl_color_mode = QLabel()
        mode_row.addWidget(self.lbl_color_mode)
        self.color_combo = QComboBox()
        for k in COLOR_MODE_KEYS:
            self.color_combo.addItem(k, k)
        idx = COLOR_MODE_KEYS.index(self.overlay.color_mode) if self.overlay.color_mode in COLOR_MODE_KEYS else 0
        self.color_combo.setCurrentIndex(idx)
        mode_row.addWidget(self.color_combo, 1)
        c_lay.addLayout(mode_row)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(8)
        self.c1_btn = QPushButton()
        self.c1_btn.setMinimumHeight(36)
        self.c1_btn.setIconSize(QSize(14, 14))
        self.c1_btn.clicked.connect(lambda: self._pick_color(1))
        pick_row.addWidget(self.c1_btn, 1)

        self.c2_btn = QPushButton()
        self.c2_btn.setMinimumHeight(36)
        self.c2_btn.setIconSize(QSize(14, 14))
        self.c2_btn.clicked.connect(lambda: self._pick_color(2))
        pick_row.addWidget(self.c2_btn, 1)
        c_lay.addLayout(pick_row)

        uni_row = QHBoxLayout()
        uni_row.setSpacing(8)
        self.single_c_btn = QPushButton()
        self.single_c_btn.setMinimumHeight(34)
        self.single_c_btn.setIconSize(QSize(14, 14))
        self.single_c_btn.clicked.connect(self._pick_single_color)
        uni_row.addWidget(self.single_c_btn, 1)

        self.apply_all_btn = QPushButton()
        self.apply_all_btn.setMinimumHeight(34)
        self.apply_all_btn.clicked.connect(self._apply_primary_to_all)
        uni_row.addWidget(self.apply_all_btn, 1)
        c_lay.addLayout(uni_row)
        lay.addWidget(card)

        # Menü Tema Rengi kartı
        menu_card, m_lay = self._make_card()
        self.lbl_menu_hdr = self._section_label()
        m_lay.addWidget(self.lbl_menu_hdr)
        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(8)
        for rgb in MENU_PRESETS:
            sb = QPushButton()
            sb.setFixedSize(32, 32)
            sb.setStyleSheet(
                f"background-color: {_accent_hex(rgb)}; border: 1px solid rgba(255,255,255,0.22); border-radius: 8px;"
            )
            sb.clicked.connect(lambda checked, c=rgb: self._set_ui_accent(c))
            swatch_row.addWidget(sb)
        self.menu_custom_btn = QPushButton()
        self.menu_custom_btn.setMinimumHeight(32)
        self.menu_custom_btn.setIconSize(QSize(14, 14))
        self.menu_custom_btn.clicked.connect(self._pick_ui_accent)
        swatch_row.addWidget(self.menu_custom_btn, 1)
        m_lay.addLayout(swatch_row)
        lay.addWidget(menu_card)

        tune_card, t_lay = self._make_card()
        self.lbl_tune_hdr = self._section_label()
        t_lay.addWidget(self.lbl_tune_hdr)

        th_row = QHBoxLayout()
        th_row.setSpacing(10)
        self.lbl_thickness = QLabel()
        th_row.addWidget(self.lbl_thickness)
        self.th_slider = QSlider(Qt.Orientation.Horizontal)
        self.th_slider.setRange(20, 160)
        self.th_slider.setValue(self.overlay.glow_thickness)
        self.th_lbl = QLabel(f"{self.overlay.glow_thickness} px")
        self.th_lbl.setFixedWidth(44)
        self.th_slider.valueChanged.connect(self._on_thickness_changed)
        th_row.addWidget(self.th_slider, 1)
        th_row.addWidget(self.th_lbl)
        t_lay.addLayout(th_row)

        op_row = QHBoxLayout()
        op_row.setSpacing(10)
        self.lbl_brightness = QLabel()
        op_row.addWidget(self.lbl_brightness)
        self.glow_op_slider = QSlider(Qt.Orientation.Horizontal)
        self.glow_op_slider.setRange(20, 100)
        self.glow_op_slider.setValue(int(self.overlay.glow_opacity * 100))
        self.glow_op_lbl = QLabel(f"{int(self.overlay.glow_opacity * 100)}%")
        self.glow_op_lbl.setFixedWidth(44)
        self.glow_op_slider.valueChanged.connect(self._on_glow_opacity_changed)
        op_row.addWidget(self.glow_op_slider, 1)
        op_row.addWidget(self.glow_op_lbl)
        t_lay.addLayout(op_row)

        self.chk_border = QCheckBox()
        self.chk_border.setChecked(self.overlay.glow_border)
        self.chk_border.toggled.connect(lambda c: self._set_attr("glow_border", c))
        t_lay.addWidget(self.chk_border)
        lay.addWidget(tune_card)
        lay.addStretch()
        return page

    # ---- Sayfa 3: Senkron ve Sistem ----
    def _build_system_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        sync_card, s_lay = self._make_card()
        self.lbl_sync_hdr = self._section_label()
        s_lay.addWidget(self.lbl_sync_hdr)
        self.sync_label = QLabel()
        self.sync_label.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        s_lay.addWidget(self.sync_label)

        t_row = QHBoxLayout()
        t_row.setSpacing(6)
        self.track_reset_btn = None
        for label, delta in [("-0.5", -0.5), ("-0.1", -0.1), ("reset_track", 0.0), ("+0.1", 0.1), ("+0.5", 0.5)]:
            b = QPushButton(label)
            b.clicked.connect(lambda checked, d=delta: self._adjust_track_sync(d))
            t_row.addWidget(b)
            if label == "reset_track":
                self.track_reset_btn = b
        s_lay.addLayout(t_row)

        g_row = QHBoxLayout()
        g_row.setSpacing(6)
        self.lbl_global = QLabel()
        g_row.addWidget(self.lbl_global)
        self.global_reset_btn = None
        for label, delta in [("-0.3", -0.3), ("reset_g", 0.0), ("+0.3", 0.3)]:
            b = QPushButton(label)
            b.clicked.connect(lambda checked, d=delta: self._adjust_global_sync(d))
            g_row.addWidget(b)
            if label == "reset_g":
                self.global_reset_btn = b
        s_lay.addLayout(g_row)
        lay.addWidget(sync_card)

        sys_card, y_lay = self._make_card()
        self.lbl_sys_hdr = self._section_label()
        y_lay.addWidget(self.lbl_sys_hdr)
        screens = QApplication.screens()
        self.scr_combo = None
        self.lbl_monitor = None
        if len(screens) > 1:
            scr_row = QHBoxLayout()
            self.lbl_monitor = QLabel()
            scr_row.addWidget(self.lbl_monitor)
            self.scr_combo = QComboBox()
            for i, s in enumerate(screens):
                g = s.geometry()
                self.scr_combo.addItem(f"{i + 1} ({g.width()}x{g.height()})")
            self.scr_combo.setCurrentIndex(min(self.overlay.screen_index, len(screens) - 1))
            self.scr_combo.currentIndexChanged.connect(lambda idx: (self.overlay.apply_screen(idx), self._persist()))
            scr_row.addWidget(self.scr_combo, 1)
            y_lay.addLayout(scr_row)

        self.chk_pill = QCheckBox()
        self.chk_pill.setChecked(self.overlay.show_now_playing)
        self.chk_pill.toggled.connect(lambda c: self._set_attr("show_now_playing", c))
        y_lay.addWidget(self.chk_pill)

        self.chk_awake = QCheckBox()
        self.chk_awake.setChecked(self.overlay.keep_awake)
        self.chk_awake.toggled.connect(lambda c: self._set_attr("keep_awake", c))
        y_lay.addWidget(self.chk_awake)

        self.reset_all_btn = QPushButton()
        self.reset_all_btn.clicked.connect(self._reset_all_settings)
        y_lay.addWidget(self.reset_all_btn)
        lay.addWidget(sys_card)
        lay.addStretch()
        return page

    # ---- Dil Güncellemesi ----
    def _on_lang_changed(self, idx: int):
        code = self.lang_combo.itemData(idx)
        if code in ("tr", "en"):
            self.overlay.language = code
            self._apply_language()
            self._persist()

    def _apply_language(self):
        t = self._tr
        self.ver_lbl.setText(t("version"))
        self.nav_btns[0].setText(t("nav_lyrics"))
        self.nav_btns[1].setText(t("nav_ambient"))
        self.nav_btns[2].setText(t("nav_system"))
        self.lang_lbl.setText(t("lang_label"))
        self.demo_btn.setText(t("preview"))
        self.min_btn.setText(t("minimize"))
        self.quit_btn.setText(t("quit"))

        self.lbl_style_hdr.setText(t("style_hdr"))
        self.lbl_appearance_hdr.setText(t("appearance_hdr"))
        self.lbl_font.setText(t("font"))
        self.lbl_size.setText(t("size"))
        self.lbl_opacity.setText(t("opacity"))
        self.lbl_lyric_color.setText(t("lyric_color"))
        self.lc_auto_btn.setText(t("lyric_auto"))
        self.lc_custom_btn.setText(t("lyric_custom"))
        self.lc_pick_btn.setText(t("pick_lyric_color"))
        self.chk_lyrics.setText(t("show_lyrics"))
        self.lbl_pos_hdr.setText(t("position_hdr"))
        self.drag_btn.setText(t("drag_on") if self.drag_btn.isChecked() else t("drag_off"))
        for key, b in self.preset_btns:
            b.setText(t(key))

        self.lbl_edge_hdr.setText(t("edge_hdr"))
        self.chk_light.setText(t("enable_light"))
        self.lbl_color_mode.setText(t("color_mode"))
        mode_labels = [t("mode_album"), t("mode_custom"), t("mode_neon"), t("mode_rainbow")]
        self.color_combo.blockSignals(True)
        for i, lbl in enumerate(mode_labels):
            self.color_combo.setItemText(i, lbl)
        self.color_combo.blockSignals(False)

        self.c1_btn.setText(t("c1"))
        self.c2_btn.setText(t("c2"))
        self.single_c_btn.setText(t("single_color"))
        self.apply_all_btn.setText(t("apply_all"))
        self.lbl_menu_hdr.setText(t("menu_hdr"))
        self.menu_custom_btn.setText(t("menu_custom"))
        self.lbl_tune_hdr.setText(t("tune_hdr"))
        self.lbl_thickness.setText(t("thickness"))
        self.lbl_brightness.setText(t("brightness"))
        self.chk_border.setText(t("border"))

        self.lbl_sync_hdr.setText(t("sync_hdr"))
        if self.track_reset_btn:
            self.track_reset_btn.setText(t("track_reset"))
        self.lbl_global.setText(t("global"))
        if self.global_reset_btn:
            self.global_reset_btn.setText(t("reset"))
        self.lbl_sys_hdr.setText(t("sys_hdr"))
        if self.lbl_monitor:
            self.lbl_monitor.setText(t("monitor"))
        self.chk_pill.setText(t("pill"))
        self.chk_awake.setText(t("awake"))
        self.reset_all_btn.setText(t("reset_all"))
        self._update_sync_label()
        self._refresh_status()

    # ---- Aksiyonlar ----
    def _persist(self):
        save_settings(self.overlay.to_dict())

    def _set_attr(self, attr: str, val):
        setattr(self.overlay, attr, val)
        self._persist()

    def _on_color_mode_changed(self, idx: int):
        key = self.color_combo.itemData(idx)
        if key:
            self.overlay.color_mode = key
            self._persist()

    def _set_style(self, name: str):
        self.overlay.current_style = name
        for s, b in self.style_btns.items():
            b.setChecked(s == name)
        self._persist()

    def _on_size_changed(self, val: int):
        self.overlay.font_scale = val / 100.0
        self.size_lbl.setText(f"{val}%")
        self._persist()

    def _on_text_opacity_changed(self, val: int):
        self.overlay.text_opacity = val / 100.0
        self.txt_op_lbl.setText(f"{val}%")
        self._persist()

    def _set_lyric_color_mode(self, mode: str):
        self.overlay.lyric_color_mode = mode
        self._update_color_swatches()
        self._persist()

    def _pick_lyric_color(self):
        cur = self.overlay.lyric_color
        chosen = QColorDialog.getColor(QColor(int(cur[0]), int(cur[1]), int(cur[2])), self, self._tr("pick_title"))
        if chosen.isValid():
            self.overlay.lyric_color = [chosen.red(), chosen.green(), chosen.blue()]
            self.overlay.lyric_color_mode = "custom"
            self._update_color_swatches()
            self._persist()

    def _toggle_drag_mode(self, checked: bool):
        self.overlay.set_drag_mode(checked)
        self.drag_btn.setText(self._tr("drag_on") if checked else self._tr("drag_off"))
        if not checked:
            self._persist()

    def _set_position(self, px: float, py: float):
        self.overlay.pos_x = px
        self.overlay.pos_y = py
        self._sync_xy_ui(px, py)
        self._persist()

    def _on_xy_slider(self):
        self.overlay.pos_x = self.x_slider.value() / 100.0
        self.overlay.pos_y = self.y_slider.value() / 100.0
        self.x_lbl.setText(f"{self.x_slider.value()}%")
        self.y_lbl.setText(f"{self.y_slider.value()}%")
        self._persist()

    def _on_overlay_dragged(self, px: float, py: float):
        self._sync_xy_ui(px, py)

    def _sync_xy_ui(self, px: float, py: float):
        self.x_slider.blockSignals(True)
        self.y_slider.blockSignals(True)
        self.x_slider.setValue(int(px * 100))
        self.y_slider.setValue(int(py * 100))
        self.x_slider.blockSignals(False)
        self.y_slider.blockSignals(False)
        self.x_lbl.setText(f"{int(px * 100)}%")
        self.y_lbl.setText(f"{int(py * 100)}%")

    def _pick_color(self, which: int):
        cur_rgb = self.overlay.custom_c1 if which == 1 else self.overlay.custom_c2
        chosen = QColorDialog.getColor(QColor(int(cur_rgb[0]), int(cur_rgb[1]), int(cur_rgb[2])), self, self._tr("pick_title"))
        if chosen.isValid():
            rgb = [chosen.red(), chosen.green(), chosen.blue()]
            if which == 1:
                self.overlay.custom_c1 = rgb
            else:
                self.overlay.custom_c2 = rgb
            self.overlay.color_mode = "Özel Renk"
            self.color_combo.setCurrentIndex(COLOR_MODE_KEYS.index("Özel Renk"))
            self._update_color_swatches()
            self._persist()

    def _pick_single_color(self):
        cur = self.overlay.custom_c1
        chosen = QColorDialog.getColor(QColor(int(cur[0]), int(cur[1]), int(cur[2])), self, self._tr("pick_title"))
        if chosen.isValid():
            rgb = [chosen.red(), chosen.green(), chosen.blue()]
            self.overlay.custom_c1 = list(rgb)
            self.overlay.custom_c2 = list(rgb)
            self.overlay.color_mode = "Özel Renk"
            self.color_combo.setCurrentIndex(COLOR_MODE_KEYS.index("Özel Renk"))
            self._update_color_swatches()
            self._persist()

    def _apply_primary_to_all(self):
        rgb = list(self.overlay.custom_c1)
        self.overlay.custom_c2 = list(rgb)
        self.overlay.color_mode = "Özel Renk"
        self.overlay.lyric_color = list(rgb)
        self.overlay.lyric_color_mode = "custom"
        self.overlay.ui_accent = list(rgb)
        self.color_combo.setCurrentIndex(COLOR_MODE_KEYS.index("Özel Renk"))
        self._apply_theme()
        self._update_color_swatches()
        self._persist()

    def _set_ui_accent(self, rgb: List[int]):
        self.overlay.ui_accent = list(rgb)
        self._apply_theme()
        self._update_color_swatches()
        self._persist()

    def _pick_ui_accent(self):
        cur = self.overlay.ui_accent
        chosen = QColorDialog.getColor(QColor(int(cur[0]), int(cur[1]), int(cur[2])), self, self._tr("pick_title"))
        if chosen.isValid():
            self._set_ui_accent([chosen.red(), chosen.green(), chosen.blue()])

    def _update_color_swatches(self):
        self.c1_btn.setIcon(_make_swatch_icon(self.overlay.custom_c1))
        self.c2_btn.setIcon(_make_swatch_icon(self.overlay.custom_c2))
        self.single_c_btn.setIcon(_make_swatch_icon(self.overlay.custom_c1))
        self.menu_custom_btn.setIcon(_make_swatch_icon(self.overlay.ui_accent))
        self.lc_pick_btn.setIcon(_make_swatch_icon(self.overlay.lyric_color))
        is_custom_lc = (self.overlay.lyric_color_mode == "custom")
        self.lc_auto_btn.setChecked(not is_custom_lc)
        self.lc_custom_btn.setChecked(is_custom_lc)

    def _on_thickness_changed(self, val: int):
        self.overlay.glow_thickness = val
        self.th_lbl.setText(f"{val} px")
        self._persist()

    def _on_glow_opacity_changed(self, val: int):
        self.overlay.glow_opacity = val / 100.0
        self.glow_op_lbl.setText(f"{val}%")
        self._persist()

    def _adjust_track_sync(self, delta: float):
        key = self.overlay.track.track_key
        if not self.overlay.track.title:
            self._adjust_global_sync(delta)
            return
        if delta == 0.0:
            self.overlay.track_offsets.pop(key, None)
        else:
            self.overlay.track_offsets[key] = round(float(self.overlay.track_offsets.get(key, 0.0)) + delta, 2)
        self._update_sync_label()
        self._persist()

    def _adjust_global_sync(self, delta: float):
        self.overlay.global_sync_offset = 0.0 if delta == 0.0 else round(self.overlay.global_sync_offset + delta, 2)
        self._update_sync_label()
        self._persist()

    def _update_sync_label(self):
        t_off = float(self.overlay.track_offsets.get(self.overlay.track.track_key, 0.0)) if self.overlay.track.title else 0.0
        sec = self._tr("sec")
        self.sync_label.setText(f"{self._tr('this_song')}: {t_off:+.1f} {sec}   ·   {self._tr('global')}: {self.overlay.global_sync_offset:+.1f} {sec}")

    def _reset_all_settings(self):
        d = default_settings()
        self.overlay.apply_dict(d)
        self._set_style(d["style"])
        self.font_combo.setCurrentText(d["font_name"])
        self.lang_combo.setCurrentIndex(0 if d["language"] == "tr" else 1)
        self.color_combo.setCurrentIndex(COLOR_MODE_KEYS.index(d["color_mode"]))
        self.size_slider.setValue(int(d["font_scale"] * 100))
        self.txt_op_slider.setValue(int(d["text_opacity"] * 100))
        self._set_position(d["pos_x"], d["pos_y"])
        self.th_slider.setValue(d["glow_thickness"])
        self.glow_op_slider.setValue(int(d["glow_opacity"] * 100))
        self.chk_border.setChecked(d["glow_border"])
        self.chk_lyrics.setChecked(d["show_lyrics"])
        self.chk_light.setChecked(d["show_ambient_light"])
        self.chk_pill.setChecked(d["show_now_playing"])
        self.chk_awake.setChecked(d["keep_awake"])
        self._apply_theme()
        self._apply_language()
        self._update_color_swatches()
        self._persist()

    def _refresh_status(self):
        self._update_sync_label()
        beat_mode = self._tr("beat_live") if self.audio_monitor.active else self._tr("beat_breath")
        if self.overlay.demo_mode:
            self.dot.setStyleSheet("background-color: #22c55e; border-radius: 4px;")
            self.status_title.setText(self._tr("preview_active"))
            self.status_meta.setText(f"{self._tr('style_lbl')}: {self.overlay.current_style}  ·  {beat_mode}")
        elif self.overlay.track.title:
            if self.overlay.track.is_playing and self.overlay.lyrics:
                self.dot.setStyleSheet("background-color: #22c55e; border-radius: 4px;")
                extra = f"{len(self.overlay.lyrics)} {self._tr('lines_synced')}"
            else:
                self.dot.setStyleSheet("background-color: #f59e0b; border-radius: 4px;")
                extra = self._tr("paused") if not self.overlay.track.is_playing else self._tr("no_lyrics")
            self.status_title.setText(f"{self.overlay.track.artist} — {self.overlay.track.title}")
            self.status_meta.setText(f"{extra}  ·  {beat_mode}")
        else:
            self.dot.setStyleSheet("background-color: #64748b; border-radius: 4px;")
            self.status_title.setText(self._tr("waiting_title"))
            self.status_meta.setText(f"{self._tr('waiting_meta')}  ·  {beat_mode}")

    def closeEvent(self, event):
        set_keep_screen_awake(False)
        if self.overlay.drag_mode:
            self.overlay.set_drag_mode(False)
        self._persist()
        self.on_quit()
        event.accept()


# ---------------------------------------------------------------------------
# Uygulama Giriş Noktası
# ---------------------------------------------------------------------------

def main():
    log(f"{APP_NAME} v{APP_VERSION} başlatılıyor...")
    app = QApplication(sys.argv)
    settings = load_settings()

    audio_monitor = AudioBeatMonitor()
    audio_monitor.start()

    overlay = OverlayWindow(audio_monitor, settings)
    overlay.show()

    signals = BridgeSignals()
    signals.track_updated.connect(overlay.on_track_updated)
    signals.lyrics_loaded.connect(overlay.on_lyrics_loaded)

    watcher = MediaWatcher(signals)
    watcher.start()

    def do_quit():
        set_keep_screen_awake(False)
        audio_monitor.stop()
        watcher.stop()
        app.quit()

    panel = ControlPanel(overlay, audio_monitor, do_quit)
    panel.show()
    log("Hazır! Sürükle-bırak konumlandırma, özel renk seçici ve 16 stil aktif.")

    sys.exit(app.exec())


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print("\n[AuraLyrics HATA]\n" + err)
        try:
            crash_path = Path(__file__).with_name("auralyrics_crash.log")
            crash_path.write_text(err, encoding="utf-8")
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                "AuraLyrics başlatılamadı:\n\n" + err[-1000:],
                "AuraLyrics Hata",
                0x10,
            )
        except Exception:
            pass
        if sys.stdin and sys.stdin.isatty():
            try:
                input("\nKapatmak için Enter'a bas...")
            except EOFError:
                pass