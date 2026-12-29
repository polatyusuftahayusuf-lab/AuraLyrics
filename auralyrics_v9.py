"""
AuraLyrics v9.0 Ultimate — Native Click-Through GPU Lyrics & Ambient Edge Studio
=================================================================================
Grand finale edition closing the gap with Verci & Lumn:
  • Real Win32 Click-Through Overlay (WS_EX_LAYERED | WS_EX_TRANSPARENT) with
    global hotkey Ctrl+Shift+O (works even when unfocused / in games!).
  • Multi-Monitor Picker via Win32 EnumDisplayMonitors.
  • Auto-Hide When Paused (fades cleanly when Spotify/media pauses).
  • Dual Lyrics Pipeline: LRCLIB (exact + duration-scored + Enhanced LRC)
    with automatic NetEase Cloud Music fallback for wider TR/EN coverage.
  • Zero-deadlock non-blocking WebView2 bridge, 18Hz push + 60/144fps JS interp,
    silent WASAPI beat monitor (blocksize=2048, warnings suppressed).
  • Full persistence & auto-migration from v8 / v7 settings.

Run:
    python auralyrics_v9.py
"""

from __future__ import annotations

import asyncio
import base64
import ctypes
from ctypes import wintypes
import io
import json
import re
import threading
import time
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import os
import sys
import requests
import webview

try:
    import certifi
    _CA_BUNDLE = certifi.where()
    if getattr(sys, "frozen", False):
        os.environ.setdefault("SSL_CERT_FILE", _CA_BUNDLE)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", _CA_BUNDLE)
except Exception:
    _CA_BUNDLE = True

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

AUDIO_SYNC_AVAILABLE = False
try:
    import numpy as np
    import soundcard as sc
    warnings.filterwarnings("ignore", message=".*data discontinuity.*")
    try:
        from soundcard.mediafoundation import SoundcardRuntimeWarning
        warnings.filterwarnings("ignore", category=SoundcardRuntimeWarning)
    except Exception:
        pass
    AUDIO_SYNC_AVAILABLE = True
except Exception:
    AUDIO_SYNC_AVAILABLE = False

APP_DIR = Path(__file__).resolve().parent
SETTINGS_PATH = APP_DIR / "auralyrics_v9_settings.json"
LEGACY_SETTINGS_PATHS = (
    APP_DIR / "auralyrics_v8_settings.json",
    APP_DIR / "auralyrics_v7_settings.json",
)
WINDOW_TITLE = "AuraLyrics v9.0 Ultimate"

IS_WIN = hasattr(ctypes, "windll") and hasattr(ctypes.windll, "user32")

# Win32 Constants
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_O = 0x4F


def set_keep_awake(enabled: bool):
    if not IS_WIN:
        return
    try:
        flags = ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED if enabled else ES_CONTINUOUS
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def get_window_hwnd(title: str = WINDOW_TITLE) -> int:
    if not IS_WIN:
        return 0
    try:
        return int(ctypes.windll.user32.FindWindowW(None, title))
    except Exception:
        return 0


def set_click_through(enabled: bool, title: str = WINDOW_TITLE) -> bool:
    if not IS_WIN:
        return False
    hwnd = get_window_hwnd(title)
    if not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            ex |= (WS_EX_LAYERED | WS_EX_TRANSPARENT)
        else:
            ex &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        return True
    except Exception:
        return False


def list_monitors() -> List[Dict]:
    if not IS_WIN:
        return [{"id": 0, "label": "Primary Monitor", "x": 0, "y": 0, "w": 1320, "h": 780}]
    monitors: List[Dict] = []

    class RECT(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    MonitorEnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)

    def _cb(_hmon, _hdc, rect_ptr, _lparam):
        r = rect_ptr.contents
        idx = len(monitors)
        w, h = int(r.right - r.left), int(r.bottom - r.top)
        monitors.append({"id": idx, "label": f"Monitor {idx + 1} ({w}x{h})", "x": int(r.left), "y": int(r.top), "w": w, "h": h})
        return True

    try:
        ctypes.windll.user32.EnumDisplayMonitors(0, 0, MonitorEnumProc(_cb), 0)
    except Exception:
        pass
    if not monitors:
        monitors.append({"id": 0, "label": "Primary Monitor", "x": 0, "y": 0, "w": 1320, "h": 780})
    return monitors


def move_to_monitor(monitor_id: int, title: str = WINDOW_TITLE):
    if not IS_WIN:
        return
    mons = list_monitors()
    if monitor_id < 0 or monitor_id >= len(mons):
        return
    m = mons[monitor_id]
    hwnd = get_window_hwnd(title)
    if not hwnd:
        return
    try:
        w = min(1320, max(900, int(m["w"] * 0.85)))
        h = min(780, max(540, int(m["h"] * 0.82)))
        x = m["x"] + (m["w"] - w) // 2
        y = m["y"] + (m["h"] - h) // 2
        ctypes.windll.user32.SetWindowPos(hwnd, 0, x, y, w, h, SWP_NOZORDER | SWP_SHOWWINDOW)
    except Exception:
        pass


def find_engine_html() -> Path:
    import sys
    # Support PyInstaller bundled _MEIPASS directory
    search_dirs = [APP_DIR]
    if hasattr(sys, "_MEIPASS"):
        search_dirs.insert(0, Path(sys._MEIPASS))  # type: ignore[attr-defined]
    for d in search_dirs:
        for name in ("auralyrics_v9_engine.html", "auralyrics_v9_engine.htm", "auralyrics_v8_engine.html"):
            p = d / name
            if p.exists():
                return p
        for pattern in ("auralyrics_v9*.html", "auralyrics_v8*.html"):
            matches = sorted(d.glob(pattern))
            if matches:
                return matches[0]
    raise FileNotFoundError("auralyrics_v9_engine.html not found next to auralyrics_v9.py")


def log(msg: str):
    print(f"[AuraLyrics v9] {msg}", flush=True)


def load_settings() -> dict:
    base = {
        "lang": "tr",
        "mode": "focus",
        "style": "kinetic",
        "pinnedStyles": ["kinetic", "depthstack", "record", "rose", "imessage"],
        "smartIcons": True,
        "showRim": True,
        "rimTwoColor": True,
        "rimAnim": "music",
        "rimThickness": 2.4,
        "autoAlbumColor": False,
        "showParticles": True,
        "keepAwake": False,
        "alwaysOnTop": False,
        "clickThrough": False,
        "autoHidePaused": False,
        "monitorId": 0,
        "accent": [255, 98, 112],
        "accent2": [168, 85, 247],
        "size": 100,
        "glow": 105,
        "blur": 14,
        "font": "'Outfit', 'Plus Jakarta Sans', sans-serif",
        "globalOffset": -0.10,
        "trackOffsets": {},
    }
    src = SETTINGS_PATH if SETTINGS_PATH.exists() else next((p for p in LEGACY_SETTINGS_PATHS if p.exists()), None)
    if src:
        try:
            data = json.loads(src.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                base.update(data)
        except Exception:
            pass
    # Always start with click-through OFF on launch so user never locks themselves out
    base["clickThrough"] = False
    if not isinstance(base.get("trackOffsets"), dict):
        base["trackOffsets"] = {}
    if not isinstance(base.get("pinnedStyles"), list):
        base["pinnedStyles"] = ["kinetic", "depthstack", "record", "rose", "imessage"]
    return base


def save_settings(cfg: dict):
    try:
        SETTINGS_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def clean_query(text: str) -> str:
    t = re.sub(
        r"\s*[\(\[][^)\]]*(feat|ft\.|official|video|audio|lyrics|prod\.|remaster|slowed|reverb|sped up|extended|radio)[^)\]]*[\)\]]",
        "",
        text,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"\s*-\s*(slowed|reverb|sped up|remaster|radio edit|live|acoustic).*$", "", t, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", t).strip()


def parse_lrc(lrc_text: str) -> List[Dict]:
    offset_sec = 0.0
    m_off = re.search(r"\[offset:\s*([+-]?\d+)\]", lrc_text, re.IGNORECASE)
    if m_off:
        offset_sec = int(m_off.group(1)) / 1000.0

    time_re = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    word_re = re.compile(r"<(\d+):(\d+(?:\.\d+)?)>([^<]+)")
    lines: List[Dict] = []

    for raw in lrc_text.splitlines():
        stamps = list(time_re.finditer(raw))
        if not stamps:
            continue
        body = time_re.sub("", raw).strip()
        if not body:
            continue

        wmatches = list(word_re.finditer(body))
        words_out: List[str] = []
        wtimes_out: List[float] = []
        if wmatches:
            for wm in wmatches:
                wt = int(wm.group(1)) * 60.0 + float(wm.group(2)) + offset_sec
                wtxt = wm.group(3).strip()
                if wtxt:
                    words_out.append(wtxt)
                    wtimes_out.append(max(0.0, round(wt, 3)))
            clean_text = " ".join(words_out)
        else:
            clean_text = body

        if not clean_text:
            continue
        for st in stamps:
            t = int(st.group(1)) * 60.0 + float(st.group(2)) + offset_sec
            entry: Dict = {"t": max(0.0, round(t, 3)), "text": clean_text}
            if wtimes_out:
                entry["words"] = words_out
                entry["wtimes"] = wtimes_out
            lines.append(entry)

    lines.sort(key=lambda x: x["t"])
    return lines


def score_candidate(item: dict, artist: str, title: str, duration: float) -> float:
    if not item.get("syncedLyrics"):
        return -9999.0
    score = 0.0
    id_dur = float(item.get("duration") or 0.0)
    if duration > 10 and id_dur > 10:
        diff = abs(id_dur - duration)
        if diff <= 1.5:
            score += 60.0
        elif diff <= 3.5:
            score += 40.0
        elif diff <= 7.0:
            score += 15.0
        else:
            score -= min(80.0, diff * 1.8)
    item_t = (item.get("trackName") or "").lower()
    item_a = (item.get("artistName") or "").lower()
    if title.lower() in item_t or item_t in title.lower():
        score += 22.0
    if artist.lower() in item_a or item_a in artist.lower():
        score += 20.0
    want_slow = "slowed" in title.lower()
    is_slow = "slowed" in item_t
    if want_slow != is_slow:
        score -= 25.0
    return score


def fetch_lyrics_netease(artist: str, title: str, duration: float) -> List[Dict]:
    """Backup synced lyrics source via public NetEase Cloud Music search."""
    q = f"{clean_query(artist)} {clean_query(title)}".strip()
    if not q:
        return []
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}
    try:
        r = requests.get(
            "https://music.163.com/api/search/get/web",
            params={"s": q, "type": 1, "limit": 6},
            headers=headers,
            timeout=6,
            verify=_CA_BUNDLE,
        )
        if not r.ok:
            return []
        songs = (r.json().get("result") or {}).get("songs") or []
        best_id, best_diff = None, 999.0
        for s in songs:
            dur_s = float(s.get("duration") or 0) / 1000.0
            diff = abs(dur_s - duration) if duration > 10 and dur_s > 10 else 0.0
            if diff < best_diff:
                best_diff = diff
                best_id = s.get("id")
        if not best_id or (duration > 10 and best_diff > 12.0):
            return []
        lr = requests.get(
            "https://music.163.com/api/song/lyric",
            params={"id": best_id, "lv": 1, "tv": -1},
            headers=headers,
            timeout=6,
            verify=_CA_BUNDLE,
        )
        if lr.ok:
            lrc_txt = (lr.json().get("lrc") or {}).get("lyric") or ""
            parsed = parse_lrc(lrc_txt)
            if parsed:
                log(f"NetEase fallback match ({len(parsed)} lines, Δdur={best_diff:.1f}s)")
                return parsed
    except Exception as exc:
        log(f"NetEase error: {exc}")
    return []


def fetch_lyrics(artist: str, title: str, duration: float) -> List[Dict]:
    headers = {"User-Agent": "AuraLyrics-v9/9.0 (https://github.com/polatyusuftahayusuf-lab/AuraLyrics)"}
    c_artist = clean_query(artist)
    c_title = clean_query(title)

    # 1. LRCLIB exact match
    for a, t in [(artist, title), (c_artist, c_title)]:
        try:
            params = {"artist_name": a, "track_name": t}
            if duration > 10:
                params["duration"] = int(round(duration))
            r = requests.get("https://lrclib.net/api/get", params=params, headers=headers, timeout=7, verify=_CA_BUNDLE)
            if r.ok:
                data = r.json()
                if data.get("syncedLyrics"):
                    id_dur = float(data.get("duration") or 0.0)
                    if duration <= 10 or id_dur <= 10 or abs(id_dur - duration) <= 5.0:
                        log(f"Exact LRCLIB match (Δdur={abs(id_dur - duration):.1f}s)")
                        return parse_lrc(data["syncedLyrics"])
        except Exception as exc:
            log(f"LRCLIB get error: {exc}")

    # 2. LRCLIB scored search
    best_item, best_score = None, -9999.0
    for q in [f"{artist} {title}".strip(), f"{c_artist} {c_title}".strip()]:
        try:
            r = requests.get("https://lrclib.net/api/search", params={"q": q}, headers=headers, timeout=7, verify=_CA_BUNDLE)
            if not r.ok:
                continue
            for item in r.json()[:15]:
                sc_val = score_candidate(item, c_artist or artist, title, duration)
                if sc_val > best_score:
                    best_score, best_item = sc_val, item
        except Exception as exc:
            log(f"LRCLIB search error: {exc}")

    if best_item and best_item.get("syncedLyrics"):
        d_diff = abs(float(best_item.get("duration") or 0) - duration) if duration > 10 else 0.0
        log(f"Best LRCLIB match: {best_item.get('artistName')} - {best_item.get('trackName')} (score={best_score:.1f}, Δdur={d_diff:.1f}s)")
        return parse_lrc(best_item["syncedLyrics"])

    # 3. Backup NetEase Cloud Music synced lyrics
    return fetch_lyrics_netease(artist, title, duration)


def extract_accents(image_bytes: bytes) -> Tuple[Optional[List[int]], Optional[List[int]]]:
    if not HAS_PIL or not image_bytes:
        return None, None
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((48, 48))
        pixels = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
        scored = []
        for r, g, b in pixels:
            mx, mn = max(r, g, b), min(r, g, b)
            sat, bri = (mx - mn) / 255.0, mx / 255.0
            if bri < 0.24 or bri > 0.96 or sat < 0.12:
                continue
            scored.append((sat * 1.65 + bri * 0.45, int(r), int(g), int(b)))
        if not scored:
            return None, None
        scored.sort(key=lambda x: x[0], reverse=True)
        c1 = [scored[0][1], scored[0][2], scored[0][3]]
        c2 = None
        for _, r, g, b in scored[1:]:
            if abs(r - c1[0]) + abs(g - c1[1]) + abs(b - c1[2]) >= 135:
                c2 = [r, g, b]
                break
        if c2 is None:
            c2 = [min(255, int(c1[2] * 0.8 + 45)), min(255, int(c1[0] * 0.45 + 30)), min(255, int(c1[1] * 0.8 + 65))]
        return c1, c2
    except Exception:
        return None, None


class AudioBeatMonitor(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.running = True
        self.active = False
        self.level = 0.0

    def run(self):
        if not AUDIO_SYNC_AVAILABLE:
            return
        try:
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            log(f"Beat sync active (loopback): {speaker.name}")
            self.active = True
            avg = 0.02
            with mic.recorder(samplerate=44100, channels=1, blocksize=2048) as rec:
                while self.running:
                    data = rec.record(numframes=2048)
                    rms = float(np.sqrt(np.mean(np.square(data)))) if data.size else 0.0
                    avg = avg * 0.92 + rms * 0.08
                    ratio = max(0.0, (rms - avg * 0.85) / max(0.008, avg * 1.25))
                    self.level = min(1.0, max(self.level * 0.72, ratio))
        except Exception as exc:
            self.active = False
            log(f"Beat sync disabled: {exc}")

    def stop(self):
        self.running = False


class JsApi:
    def __init__(self, bridge: "StateBridge"):
        self._bridge = bridge

    def get_monitors(self) -> List[Dict]:
        return list_monitors()

    def save_settings(self, partial: dict):
        if not isinstance(partial, dict):
            return
        prev_on_top = bool(self._bridge.settings.get("alwaysOnTop", False))
        prev_ct = bool(self._bridge.settings.get("clickThrough", False))
        prev_mon = int(self._bridge.settings.get("monitorId", 0))
        self._bridge.settings.update(partial)
        if "globalOffset" in partial:
            self._bridge.global_offset = float(partial["globalOffset"])
        if "keepAwake" in partial:
            set_keep_awake(bool(partial["keepAwake"]))
        if "alwaysOnTop" in partial and self._bridge.window:
            new_on_top = bool(partial["alwaysOnTop"])
            if new_on_top != prev_on_top:
                threading.Thread(target=self._set_on_top_safe, args=(new_on_top,), daemon=True).start()
        if "clickThrough" in partial:
            new_ct = bool(partial["clickThrough"])
            if new_ct != prev_ct:
                threading.Thread(target=set_click_through, args=(new_ct,), daemon=True).start()
        if "monitorId" in partial:
            new_mon = int(partial["monitorId"])
            if new_mon != prev_mon:
                threading.Thread(target=move_to_monitor, args=(new_mon,), daemon=True).start()
        save_settings(self._bridge.settings)

    def _set_on_top_safe(self, flag: bool):
        try:
            if self._bridge.window:
                self._bridge.window.on_top = flag
        except Exception:
            pass

    def set_track_offset(self, offset: float):
        if self._bridge.last_key:
            off = round(float(offset), 2)
            self._bridge.track_offsets[self._bridge.last_key] = off
            self._bridge.settings["trackOffsets"] = self._bridge.track_offsets
            save_settings(self._bridge.settings)

    def set_global_offset(self, offset: float):
        off = round(float(offset), 2)
        self._bridge.global_offset = off
        self._bridge.settings["globalOffset"] = off
        save_settings(self._bridge.settings)

    def toggle_fullscreen(self):
        if self._bridge.window:
            self._bridge.window.toggle_fullscreen()

    def media_command(self, cmd: str, value: float = 0.0):
        self._bridge.queue_media_command(cmd, value)


class StateBridge:
    def __init__(self, beat: AudioBeatMonitor, settings: dict):
        self.beat = beat
        self.settings = settings
        self.global_offset = float(settings.get("globalOffset", -0.10))
        self.track_offsets: Dict[str, float] = dict(settings.get("trackOffsets", {}))
        self.running = True
        self.window: Optional[webview.Window] = None
        self.last_key = ""
        self.clock_pos = 0.0
        self.clock_mono = time.monotonic()
        self.is_playing = False
        self.duration = 0.0
        self.title = ""
        self.artist = ""
        self.lyrics: List[Dict] = []
        self.accent: Optional[List[int]] = None
        self.accent2: Optional[List[int]] = None
        self.cover_b64 = ""
        self._sent_lyrics_key = ""
        self._lyrics_ready_key = ""
        self._sent_cover_key = ""
        self._sent_accent_key = ""
        self._last_sent_offset = None
        self._cmd_queue: List[Tuple[str, float]] = []
        self._cmd_lock = threading.Lock()

    def queue_media_command(self, cmd: str, value: float = 0.0):
        with self._cmd_lock:
            self._cmd_queue.append((cmd, value))

    def _estimated_pos(self) -> float:
        base = self.clock_pos + (time.monotonic() - self.clock_mono) if self.is_playing else self.clock_pos
        t_off = float(self.track_offsets.get(self.last_key, 0.0)) if self.last_key else 0.0
        return max(0.0, base + self.global_offset + t_off)

    def start_threads(self):
        if self.settings.get("keepAwake"):
            set_keep_awake(True)

        def _boot():
            time.sleep(0.28)
            if self.window:
                try:
                    mons = list_monitors()
                    payload = dict(self.settings)
                    payload["monitors"] = mons
                    self.window.evaluate_js(
                        f"window.auraAPI && window.auraAPI.loadSettings({json.dumps(payload, ensure_ascii=False)});"
                    )
                except Exception:
                    pass

        threading.Thread(target=_boot, daemon=True).start()
        threading.Thread(target=self._hotkey_loop, daemon=True).start()
        threading.Thread(target=self._smtc_loop, daemon=True).start()
        threading.Thread(target=self._push_loop, daemon=True).start()

    def _hotkey_loop(self):
        """Global hotkey Ctrl+Shift+O toggles Win32 click-through even when unfocused."""
        if not IS_WIN:
            return
        user32 = ctypes.windll.user32
        was_down = False
        while self.running:
            ctrl = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
            shift = (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0
            o_key = (user32.GetAsyncKeyState(VK_O) & 0x8000) != 0
            combo = ctrl and shift and o_key
            if combo and not was_down:
                new_ct = not bool(self.settings.get("clickThrough", False))
                self.settings["clickThrough"] = new_ct
                set_click_through(new_ct)
                log(f"Click-Through: {'ON' if new_ct else 'OFF'} (Ctrl+Shift+O)")
                if self.window:
                    try:
                        self.window.evaluate_js(f"window.auraAPI && window.auraAPI.setClickThroughState({str(new_ct).lower()});")
                    except Exception:
                        pass
            was_down = combo
            time.sleep(0.08)

    def _smtc_loop(self):
        asyncio.run(self._smtc_async())

    async def _smtc_async(self):
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager,
                GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
            )
            from winrt.windows.storage.streams import DataReader
        except Exception as exc:
            log(f"WinRT SMTC unavailable (Demo mode): {exc}")
            return

        mgr = await Manager.request_async()
        log("SMTC connected. Listening for Spotify / media players...")

        while self.running:
            try:
                session = mgr.get_current_session()
                if session:
                    cmds: List[Tuple[str, float]] = []
                    with self._cmd_lock:
                        if self._cmd_queue:
                            cmds = list(self._cmd_queue)
                            self._cmd_queue.clear()
                    for cmd, val in cmds:
                        try:
                            if cmd == "play_pause":
                                await session.try_toggle_play_pause_async()
                            elif cmd == "next":
                                await session.try_skip_next_async()
                            elif cmd == "prev":
                                await session.try_skip_previous_async()
                            elif cmd == "seek_delta":
                                tl_now = session.get_timeline_properties()
                                target_sec = max(0.0, tl_now.position.total_seconds() + val)
                                await session.try_change_playback_position_async(int(target_sec * 10_000_000))
                        except Exception as exc:
                            log(f"Media control '{cmd}' failed: {exc}")

                    props = await session.try_get_media_properties_async()
                    pb = session.get_playback_info()
                    tl = session.get_timeline_properties()

                    title = (props.title or "").strip()
                    artist = (props.artist or "").strip()
                    playing = (pb.playback_status == Status.PLAYING)
                    raw_pos = tl.position.total_seconds()
                    dur = tl.end_time.total_seconds()

                    try:
                        lu = tl.last_updated_time
                        if lu and playing:
                            age = time.time() - lu.timestamp()
                            if 0 <= age < 8.0:
                                raw_pos += age
                    except Exception:
                        pass

                    key = f"{artist}||{title}"
                    if key != self.last_key and title:
                        self.last_key = key
                        self.title = title
                        self.artist = artist
                        self.duration = dur
                        self.clock_pos = raw_pos
                        self.clock_mono = time.monotonic()
                        self.is_playing = playing
                        self.lyrics = []
                        self._sent_lyrics_key = ""
                        self._lyrics_ready_key = ""
                        self._last_sent_offset = None
                        log(f"Track: {artist} — {title} ({dur:.1f}s)")

                        cover_bytes = b""
                        try:
                            if props.thumbnail:
                                stream = await props.thumbnail.open_read_async()
                                reader = DataReader(stream)
                                size = stream.size
                                await reader.load_async(size)
                                buf = bytearray(size)
                                reader.read_bytes(buf)
                                cover_bytes = bytes(buf)
                        except Exception:
                            pass

                        if cover_bytes:
                            self.accent, self.accent2 = extract_accents(cover_bytes)
                            self.cover_b64 = "data:image/jpeg;base64," + base64.b64encode(cover_bytes).decode("ascii")
                        else:
                            self.cover_b64 = ""

                        threading.Thread(target=self._load_lyrics, args=(key, artist, title, dur), daemon=True).start()
                    else:
                        now_mono = time.monotonic()
                        raw_est = self.clock_pos + (now_mono - self.clock_mono) if self.is_playing else self.clock_pos
                        drift = raw_pos - raw_est
                        if playing != self.is_playing or abs(drift) > 1.25:
                            self.clock_pos = raw_pos
                            self.clock_mono = now_mono
                            self.is_playing = playing
                        elif abs(drift) > 0.25:
                            self.clock_pos = raw_est + drift * 0.28
                            self.clock_mono = now_mono
                        self.duration = dur
            except Exception:
                pass
            await asyncio.sleep(0.24)

    def _load_lyrics(self, key: str, artist: str, title: str, dur: float):
        lines = fetch_lyrics(artist, title, dur)
        if key == self.last_key:
            self.lyrics = lines
            self._lyrics_ready_key = key
            log(f"Lyrics loaded: {len(lines)} lines")

    def _push_loop(self):
        while self.running:
            time.sleep(1.0 / 18.0)
            if not self.window or not self.title:
                continue
            try:
                if self._sent_lyrics_key == "":
                    self._sent_lyrics_key = "__cleared__"
                    self.window.evaluate_js("window.auraAPI && window.auraAPI.setLyrics([]);")
                elif self._lyrics_ready_key == self.last_key and self._sent_lyrics_key != self.last_key:
                    self._sent_lyrics_key = self.last_key
                    self.window.evaluate_js(
                        f"window.auraAPI && window.auraAPI.setLyrics({json.dumps(self.lyrics, ensure_ascii=False)});"
                    )

                t_off = float(self.track_offsets.get(self.last_key, 0.0)) if self.last_key else 0.0
                payload: Dict = {
                    "title": self.title,
                    "artist": self.artist,
                    "pos": round(self._estimated_pos(), 3),
                    "duration": round(self.duration, 2),
                    "isPlaying": self.is_playing,
                    "beat": round(self.beat.level if self.beat.active else 0.0, 3),
                    "lyricsCount": len(self.lyrics),
                }
                if t_off != self._last_sent_offset:
                    self._last_sent_offset = t_off
                    payload["trackOffset"] = t_off
                if self.accent and self.last_key != self._sent_accent_key:
                    self._sent_accent_key = self.last_key
                    payload["accent"] = self.accent
                    if self.accent2:
                        payload["accent2"] = self.accent2
                if self.last_key != self._sent_cover_key and self.cover_b64:
                    self._sent_cover_key = self.last_key
                    payload["cover"] = self.cover_b64

                self.window.evaluate_js(
                    f"window.auraAPI && window.auraAPI.updateState({json.dumps(payload, ensure_ascii=False)});"
                )
            except Exception:
                pass


def main():
    engine_path = find_engine_html()
    log(f"Using engine: {engine_path.name}")
    settings = load_settings()

    beat = AudioBeatMonitor()
    beat.start()

    bridge = StateBridge(beat, settings)
    api = JsApi(bridge)
    win = webview.create_window(
        WINDOW_TITLE,
        url=engine_path.as_uri(),
        width=1320,
        height=780,
        background_color="#040406",
        frameless=False,
        resizable=True,
        on_top=bool(settings.get("alwaysOnTop", False)),
        js_api=api,
    )
    bridge.window = win
    win.events.loaded += bridge.start_threads

    try:
        webview.start(debug=False)
    finally:
        set_click_through(False)
        set_keep_awake(False)
        bridge.running = False
        beat.stop()


if __name__ == "__main__":
    main()