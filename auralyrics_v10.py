"""
AuraLyrics v11.0 — Visual Studio Edition
=========================================
Major visual & architectural upgrade built on the proven v9.0 engine:
  • FFT 3-Band Frequency Analysis (Bass / Mid / Treble) on the single existing
    WASAPI loopback stream (zero duplicate capture, graceful fallback).
  • Dynamic Mood & Chorus Detection (local TR/EN heuristic, zero paid APIs)
    driving smooth cinematic atmosphere transitions.
  • Modular Overlay Persistence (drag positions, independent scales, per-element
    visibility, safe compatibility with Win32 Click-Through Ctrl+Shift+O).
  • Live Screenshot Studio (native Windows Save-As PNG dialog via pywebview
    receiving a high-res 1920x1080 poster rendered by the GPU engine).
  • Preserves ALL v9.0 features: Win32 Click-Through (Ctrl+Shift+O), Multi-Monitor
    picker, Auto-Hide on Pause, Keep Screen Awake, Always-on-Top, LRCLIB + NetEase
    fallback, Enhanced LRC, FxSound -0.10s offset, frozen-EXE safe logging, and
    dual-stack HTTPS (requests + urllib Windows SSL fallback).

Run:
    python auralyrics_v10.py
"""

from __future__ import annotations

import asyncio
import base64
import ctypes
from ctypes import wintypes
import io
import json
import os
import re
import sys
import threading
import time
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
if "--service" not in sys.argv:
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

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
SETTINGS_PATH = APP_DIR / "auralyrics_v11_settings.json"
LEGACY_SETTINGS_PATHS = (
    APP_DIR / "auralyrics_v10_settings.json",
    APP_DIR / "auralyrics_v9_settings.json",
    APP_DIR / "auralyrics_v8_settings.json",
    APP_DIR / "auralyrics_v7_settings.json",
)
WINDOW_TITLE = "AuraLyrics v11.0 Studio"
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
        if "--service" in sys.argv:
            return int(sys.argv[sys.argv.index("--service")+1])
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
    search_dirs = [APP_DIR]
    if hasattr(sys, "_MEIPASS"):
        search_dirs.insert(0, Path(sys._MEIPASS))  # type: ignore[attr-defined]
    for d in search_dirs:
        for name in ("auralyrics_v10_engine.html", "auralyrics_v10_engine.htm", "auralyrics_v9_engine.html"):
            p = d / name
            if p.exists():
                return p
        for pattern in ("auralyrics_v10*.html", "auralyrics_v9*.html"):
            matches = sorted(d.glob(pattern))
            if matches:
                return matches[0]
    raise FileNotFoundError("auralyrics_v10_engine.html not found next to auralyrics_v10.py")


def log(msg: str):
    line = f"[AuraLyrics v11] {msg}"
    try:
        if sys.stdout is not None and "--service" not in sys.argv:
            sys.stdout.write(line + "\n")
            sys.stdout.flush()
    except Exception:
        pass
    try:
        if getattr(sys, "frozen", False):
            with open(APP_DIR / "auralyrics_debug.log", "a", encoding="utf-8", errors="replace") as f:
                f.write(line + "\n")
    except Exception:
        pass


DEFAULT_LAYOUT = {
    "clock": {"x": 0, "y": 0, "scale": 1.0, "visible": True},
    "coverChip": {"x": 0, "y": 0, "scale": 1.0, "visible": False},
    "trackTitle": {"x": 0, "y": 0, "scale": 1.0, "visible": False},
    "trackArtist": {"x": 0, "y": 0, "scale": 1.0, "visible": False},
    "lyrics": {"x": 0, "y": 0, "scale": 1.0, "visible": True},
    "effects": {"x": 0, "y": 0, "scale": 1.0, "visible": True},
}


def load_settings() -> dict:
    base = {
        "lang": "tr",
        "mode": "focus",
        "style": "night",
        "pinnedStyles": ["kinetic", "depthstack", "record", "rose", "imessage"],
        "smartIcons": True,
        "heroEmoji": True,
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
        # v10 new settings
        "semanticEnabled": True,
        "semanticIntensity": 100,
        "envRain": False,
        "envSmoke": False,
        "envFog": False,
        "envStars": True,
        "envBeams": False,
        "envDensity": 70,
        "envSpeed": 100,
        "sceneTransitions": True,
        "chorusSwitch": True,
        "freqEnabled": True,
        "freqSensitivity": 100,
        "freqIntensity": 100,
        "motionArtEnabled": True,
        "motionScene": "auto",
        "motionIntensity": 100,
        "motionDim": 45,
        "motionGrain": 55,
        "motionRoomLight": True,
        # Lumn 1.3 full-screen cover drawing style (Original/Microdots/Codestyle/Headliner/Stitch)
        "coverStyle": "original",
        # Verci Aesthetics: album-derived or manual lyric / highlight / secondary roles
        "autoSyncColors": True,
        "colorRoles": {
            "lyric": [255, 255, 255],
            "highlight": [255, 214, 150],
            "secondary": [182, 182, 196],
        },
        "editLayout": False,
        "layout": json.loads(json.dumps(DEFAULT_LAYOUT)),
    }
    src = SETTINGS_PATH if SETTINGS_PATH.exists() else next((p for p in LEGACY_SETTINGS_PATHS if p.exists()), None)
    if src:
        try:
            data = json.loads(src.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                saved_layout = data.pop("layout", None)
                base.update(data)
                if isinstance(saved_layout, dict):
                    for k, v in saved_layout.items():
                        if k in base["layout"] and isinstance(v, dict):
                            base["layout"][k].update(v)
        except Exception:
            pass
    base["clickThrough"] = False
    base["editLayout"] = False
    if not isinstance(base.get("trackOffsets"), dict):
        base["trackOffsets"] = {}
    if not isinstance(base.get("pinnedStyles"), list):
        base["pinnedStyles"] = ["kinetic", "depthstack", "record", "rose", "imessage"]
    if base.get("coverStyle") not in ("original", "microdots", "codestyle", "headliner", "stitch"):
        base["coverStyle"] = "original"
    roles = base.get("colorRoles")
    defaults_roles = {"lyric": [255, 255, 255], "highlight": [255, 214, 150], "secondary": [182, 182, 196]}
    if not isinstance(roles, dict):
        base["colorRoles"] = dict(defaults_roles)
    else:
        for k, dv in defaults_roles.items():
            v = roles.get(k)
            if not (isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v)):
                roles[k] = list(dv)
            else:
                roles[k] = [max(0, min(255, int(c))) for c in v]
    return base


_settings_lock = threading.Lock()


def save_settings(cfg: dict):
    # Multiple pywebview calls may arrive while a slider is moving.
    with _settings_lock:
        try:
            temp = SETTINGS_PATH.with_suffix(".json.tmp")
            temp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(SETTINGS_PATH)
        except OSError as exc:
            log(f"Settings write failed: {exc}")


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


def annotate_chorus_lines(lines: List[Dict]) -> List[Dict]:
    """Mark repeated lyric lines as probable chorus sections (local, zero API cost)."""
    if not lines:
        return lines
    counts: Dict[str, int] = {}
    for ln in lines:
        norm = re.sub(r"[^a-zçğıöşü0-9 ]", "", (ln.get("text") or "").lower()).strip()
        if len(norm) >= 10:
            counts[norm] = counts.get(norm, 0) + 1
    chorus_norms = {k for k, v in counts.items() if v >= 2}
    for ln in lines:
        norm = re.sub(r"[^a-zçğıöşü0-9 ]", "", (ln.get("text") or "").lower()).strip()
        if norm in chorus_norms:
            ln["isChorus"] = True
    return lines


def classify_track_mood(title: str, artist: str, lines: List[Dict]) -> str:
    """Classify track mood into 'melancholic', 'energetic', 'dark', or 'ambient'."""
    blob = f"{title} {artist} " + " ".join((ln.get("text") or "") for ln in lines[:40])
    blob = blob.lower()
    scores = {
        "melancholic": 0,
        "energetic": 0,
        "dark": 0,
        "ambient": 0,
    }
    kw = {
        "melancholic": ("yağmur", "ağla", "gözyaşı", "hüzün", "kırık", "özledim", "yalnız", "veda", "bitti", "rain", "cry", "tear", "broken", "sad", "alone", "miss", "sorry", "goodbye"),
        "energetic": ("ateş", "alev", "parti", "dans", "hız", "roket", "patla", "uç", "zirve", "parla", "fire", "party", "dance", "speed", "lit", "energy", "jump", "shine", "wild", "boom"),
        "dark": ("karanlık", "gölge", "ölüm", "gece", "kan", "kabus", "şeytan", "cehennem", "nefret", "dark", "shadow", "dead", "death", "blood", "devil", "hell", "demon", "nightmare", "ghost"),
        "ambient": ("yıldız", "rüya", "ay", "bulut", "deniz", "sonsuz", "gökyüzü", "huzur", "dream", "moon", "star", "sky", "ocean", "cloud", "slow", "reverb", "forever"),
    }
    for mood, words in kw.items():
        for w in words:
            if w in blob:
                scores[mood] += 1
    best_mood = max(scores, key=lambda m: scores[m])
    return best_mood if scores[best_mood] > 0 else "ambient"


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


def _http_get_json(url: str, params: dict, headers: dict, timeout: int = 8):
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout, verify=_CA_BUNDLE)
        if r.ok:
            return r.json()
        return None
    except Exception as req_exc:
        log(f"requests error ({url}): {req_exc} -> trying urllib fallback")
    try:
        import ssl
        import urllib.parse
        import urllib.request
        full_url = url + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(full_url, headers=headers)
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as url_exc:
        log(f"urllib fallback error ({url}): {url_exc}")
        return None


def fetch_lyrics_netease(artist: str, title: str, duration: float) -> List[Dict]:
    q = f"{clean_query(artist)} {clean_query(title)}".strip()
    if not q:
        return []
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}
    try:
        ne_data = _http_get_json(
            "https://music.163.com/api/search/get/web",
            params={"s": q, "type": 1, "limit": 6},
            headers=headers,
            timeout=7,
        )
        if not ne_data:
            return []
        songs = (ne_data.get("result") or {}).get("songs") or []
        best_id, best_diff = None, 999.0
        for s in songs:
            dur_s = float(s.get("duration") or 0) / 1000.0
            diff = abs(dur_s - duration) if duration > 10 and dur_s > 10 else 0.0
            if diff < best_diff:
                best_diff = diff
                best_id = s.get("id")
        if not best_id or (duration > 10 and best_diff > 12.0):
            return []
        lr_data = _http_get_json(
            "https://music.163.com/api/song/lyric",
            params={"id": best_id, "lv": 1, "tv": -1},
            headers=headers,
            timeout=7,
        )
        if lr_data:
            lrc_txt = (lr_data.get("lrc") or {}).get("lyric") or ""
            parsed = parse_lrc(lrc_txt)
            if parsed:
                log(f"NetEase fallback match ({len(parsed)} lines, Δdur={best_diff:.1f}s)")
                return parsed
    except Exception as exc:
        log(f"NetEase error: {exc}")
    return []


def fetch_lyrics(artist: str, title: str, duration: float) -> List[Dict]:
    headers = {"User-Agent": "AuraLyrics-v11/11.0 (https://github.com/polatyusuftahayusuf-lab/AuraLyrics)"}
    c_artist = clean_query(artist)
    c_title = clean_query(title)

    for a, t in [(artist, title), (c_artist, c_title)]:
        try:
            params = {"artist_name": a, "track_name": t}
            if duration > 10:
                params["duration"] = int(round(duration))
            data = _http_get_json("https://lrclib.net/api/get", params=params, headers=headers, timeout=8)
            if isinstance(data, dict) and data.get("syncedLyrics"):
                id_dur = float(data.get("duration") or 0.0)
                if duration <= 10 or id_dur <= 10 or abs(id_dur - duration) <= 5.0:
                    log(f"Exact LRCLIB match (Δdur={abs(id_dur - duration):.1f}s)")
                    return annotate_chorus_lines(parse_lrc(data["syncedLyrics"]))
        except Exception as exc:
            log(f"LRCLIB get error: {exc}")

    best_item, best_score = None, -9999.0
    for q in [f"{artist} {title}".strip(), f"{c_artist} {c_title}".strip()]:
        try:
            items = _http_get_json("https://lrclib.net/api/search", params={"q": q}, headers=headers, timeout=8)
            if not isinstance(items, list):
                continue
            for item in items[:15]:
                sc_val = score_candidate(item, c_artist or artist, title, duration)
                if sc_val > best_score:
                    best_score, best_item = sc_val, item
        except Exception as exc:
            log(f"LRCLIB search error: {exc}")

    if best_item and best_item.get("syncedLyrics"):
        d_diff = abs(float(best_item.get("duration") or 0) - duration) if duration > 10 else 0.0
        log(f"Best LRCLIB match: {best_item.get('artistName')} - {best_item.get('trackName')} (score={best_score:.1f}, Δdur={d_diff:.1f}s)")
        return annotate_chorus_lines(parse_lrc(best_item["syncedLyrics"]))

    return annotate_chorus_lines(fetch_lyrics_netease(artist, title, duration))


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
    """Single-capture WASAPI loopback FFT analyzer returning Bass / Mid / Treble + overall beat."""

    def __init__(self, sensitivity: float = 1.0):
        super().__init__(daemon=True)
        self.running = True
        self.active = False
        self.level = 0.0
        self.bass = 0.0
        self.mid = 0.0
        self.treble = 0.0
        self.sensitivity = sensitivity
        self.enabled = True

    def compute_bands_from_samples(self, samples, samplerate: int = 44100) -> Tuple[float, float, float]:
        """Pure FFT band helper (also directly unit-testable)."""
        arr = np.asarray(samples, dtype=np.float32).flatten()
        if arr.size < 64:
            return 0.0, 0.0, 0.0
        windowed = arr * np.hanning(arr.size).astype(np.float32)
        spec = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(arr.size, d=1.0 / samplerate)
        b_mask = (freqs >= 20) & (freqs < 160)
        m_mask = (freqs >= 160) & (freqs < 2200)
        t_mask = (freqs >= 2200) & (freqs <= 12000)
        b_e = float(np.mean(spec[b_mask])) if np.any(b_mask) else 0.0
        m_e = float(np.mean(spec[m_mask])) if np.any(m_mask) else 0.0
        t_e = float(np.mean(spec[t_mask])) if np.any(t_mask) else 0.0
        return b_e, m_e, t_e

    def run(self):
        if not AUDIO_SYNC_AVAILABLE:
            return
        try:
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            log(f"FFT Beat/Freq sync active (loopback): {speaker.name}")
            self.active = True
            avg_rms, avg_b, avg_m, avg_t = 0.02, 0.5, 0.25, 0.08
            sr = 44100
            with mic.recorder(samplerate=sr, channels=1, blocksize=2048) as rec:
                while self.running:
                    data = rec.record(numframes=2048)
                    if not self.enabled:
                        self.level = self.bass = self.mid = self.treble = 0.0
                        continue
                    rms = float(np.sqrt(np.mean(np.square(data)))) if data.size else 0.0
                    b_e, m_e, t_e = self.compute_bands_from_samples(data, sr)
                    avg_rms = avg_rms * 0.92 + rms * 0.08
                    avg_b = avg_b * 0.93 + b_e * 0.07
                    avg_m = avg_m * 0.92 + m_e * 0.08
                    avg_t = avg_t * 0.90 + t_e * 0.10
                    sens = max(0.3, min(2.2, self.sensitivity))

                    ratio = max(0.0, (rms - avg_rms * 0.85) / max(0.008, avg_rms * 1.25)) * sens
                    rb = max(0.0, (b_e - avg_b * 0.72) / max(0.15, avg_b * 1.15)) * sens
                    rm = max(0.0, (m_e - avg_m * 0.78) / max(0.08, avg_m * 1.15)) * sens
                    rt = max(0.0, (t_e - avg_t * 0.80) / max(0.03, avg_t * 1.20)) * sens

                    self.level = min(1.0, max(self.level * 0.72, ratio))
                    self.bass = min(1.0, max(self.bass * 0.78, rb))
                    self.mid = min(1.0, max(self.mid * 0.74, rm))
                    self.treble = min(1.0, max(self.treble * 0.68, rt))
        except Exception as exc:
            self.active = False
            log(f"Beat/Freq sync disabled: {exc}")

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
        if "freqSensitivity" in partial:
            self._bridge.beat.sensitivity = float(partial["freqSensitivity"]) / 100.0
        if "freqEnabled" in partial:
            self._bridge.beat.enabled = bool(partial["freqEnabled"])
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
                if isinstance(self._bridge.window, ServicePipe):
                    self._bridge.window.send("onTop", flag)
                else:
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

    def save_poster(self, data_url: str, suggested_name: str = "AuraLyrics_Poster.png") -> dict:
        """Save high-res PNG poster using native Windows Save-As dialog."""
        try:
            safe_name = re.sub(r'[\\/:*?"<>|]+', "_", suggested_name or "AuraLyrics_Poster.png").strip() or "AuraLyrics_Poster.png"
            if not safe_name.lower().endswith(".png"):
                safe_name += ".png"
            raw_b64 = data_url.split(",", 1)[1] if "," in data_url else data_url
            img_bytes = base64.b64decode(raw_b64)

            target_path: Optional[Path] = None
            if self._bridge.window:
                try:
                    default_dir = str(Path.home() / "Pictures") if (Path.home() / "Pictures").exists() else str(APP_DIR)
                    res = self._bridge.window.create_file_dialog(
                        webview.SAVE_DIALOG,
                        directory=default_dir,
                        save_filename=safe_name,
                        file_types=("PNG Image (*.png)",),
                    )
                    if res:
                        chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
                        if chosen:
                            target_path = Path(chosen)
                    else:
                        return {"ok": False, "cancelled": True}
                except Exception as exc:
                    log(f"Save dialog fallback: {exc}")

            if target_path is None:
                out_dir = Path.home() / "Pictures" / "AuraLyrics"
                out_dir.mkdir(parents=True, exist_ok=True)
                target_path = out_dir / safe_name

            target_path.write_bytes(img_bytes)
            log(f"Poster saved: {target_path}")
            return {"ok": True, "path": str(target_path)}
        except Exception as exc:
            log(f"Poster save error: {exc}")
            return {"ok": False, "error": str(exc)}


class StateBridge:
    def __init__(self, beat: AudioBeatMonitor, settings: dict):
        self.beat = beat
        self.beat.sensitivity = float(settings.get("freqSensitivity", 100)) / 100.0
        self.beat.enabled = bool(settings.get("freqEnabled", True))
        self.settings = settings
        self.global_offset = float(settings.get("globalOffset", -0.10))
        self.track_offsets: Dict[str, float] = dict(settings.get("trackOffsets", {}))
        self.running = True
        self.window = None
        self.last_key = ""
        self.clock_pos = 0.0
        self.clock_mono = time.monotonic()
        self.is_playing = False
        self.duration = 0.0
        self.title = ""
        self.artist = ""
        self.mood = "ambient"
        self.lyrics: List[Dict] = []
        self.accent: Optional[List[int]] = None
        self.accent2: Optional[List[int]] = None
        self.cover_b64 = ""
        self._sent_lyrics_key = ""
        self._lyrics_ready_key = ""
        self._sent_cover_key = ""
        self.player = ""
        self._disconnect_pending = False
        self._loading_track = False
        self._sent_mood_key = ""
        self._last_sent_offset = None
        self._cmd_queue: List[Tuple[str, float]] = []
        self._cmd_lock = threading.Lock()

    def queue_media_command(self, cmd: str, value: float = 0.0):
        with self._cmd_lock:
            if self.last_key:
                self._cmd_queue.append((cmd, value))

    def _disconnect(self):
        if not self.last_key:
            return
        with self._cmd_lock:
            self.last_key = self.title = self.artist = self.player = ""
            self._cmd_queue.clear()
        self.is_playing = False
        self.duration = self.clock_pos = 0.0
        self.lyrics = []
        self.cover_b64 = ""
        self.accent = self.accent2 = None
        self._disconnect_pending = True

    def _estimated_pos(self) -> float:
        base = self.clock_pos + (time.monotonic() - self.clock_mono) if self.is_playing else self.clock_pos
        # The transport always displays media time. Apply offsets only to lyrics.
        return max(0.0, min(base, self.duration) if self.duration > 0 else base)

    def _send(self, event, payload):
        if isinstance(self.window, ServicePipe):
            self.window.send(event, payload)
        else:
            self.window.evaluate_js(f"window.auraAPI && window.auraAPI.{event}({json.dumps(payload)});")

    def start_threads(self, preview_only: bool = False):
        if self.settings.get("keepAwake"):
            set_keep_awake(True)

        def _boot():
            time.sleep(0.28)
            if self.window:
                try:
                    payload = dict(self.settings)
                    payload["monitors"] = list_monitors()
                    self._send("loadSettings", payload)
                except Exception:
                    pass

        threading.Thread(target=_boot, daemon=True).start()
        threading.Thread(target=self._hotkey_loop, daemon=True).start()
        if preview_only:
            return
        threading.Thread(target=self._smtc_loop, daemon=True).start()
        threading.Thread(target=self._push_loop, daemon=True).start()

    def _hotkey_loop(self):
        if not IS_WIN:
            return
        user32 = ctypes.windll.user32
        was_down = False
        registered = False
        msg = wintypes.MSG()
        while self.running:
            # Only reserve the shortcut while the user cannot click the window.
            overlay = getattr(self, "desktop_active", False)
            needs_key = overlay or bool(self.settings.get("clickThrough"))
            if needs_key and not registered:
                # MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT
                registered = bool(user32.RegisterHotKey(None, 11, 0x4006, VK_O))
            elif registered and not needs_key:
                user32.UnregisterHotKey(None, 11)
                registered = False
            pressed = registered and user32.PeekMessageW(ctypes.byref(msg), None, 0x312, 0x312, 1)
            ctrl = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
            shift = (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0
            o_key = (user32.GetAsyncKeyState(VK_O) & 0x8000) != 0
            combo = ctrl and shift and o_key
            if pressed or (not registered and combo and not was_down):
                if overlay:
                    self.desktop_active = False
                    self._send("setClickThroughState", False)
                    was_down = combo
                    continue
                new_ct = not bool(self.settings.get("clickThrough", False))
                self.settings["clickThrough"] = new_ct
                set_click_through(new_ct)
                log(f"Click-Through: {'ON' if new_ct else 'OFF'} (Ctrl+Shift+O)")
                if self.window:
                    try:
                        self._send("setClickThroughState", new_ct)
                    except Exception:
                        pass
            was_down = combo
            time.sleep(0.025 if needs_key else 0.06)
        if registered:
            user32.UnregisterHotKey(None, 11)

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

        try:
            mgr = await Manager.request_async()
        except Exception as exc:
            log(f"SMTC connection failed: {exc}")
            return
        log("SMTC connected. Listening for Spotify / media players...")

        while self.running:
            try:
                session = mgr.get_current_session()
                if not session:
                    self._disconnect()
                else:
                    source = (session.source_app_user_model_id or "").lower()
                    self.player = ("Spotify" if "spotify" in source else
                                   "Apple Music" if "applemusic" in source else "Windows")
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
                            elif cmd in ("seek_delta", "seek"):
                                tl_now = session.get_timeline_properties()
                                target_sec = max(0.0, val if cmd == "seek" else self._estimated_pos() + val)
                                end = tl_now.end_time.total_seconds()
                                if end > 0:
                                    target_sec = min(target_sec, end)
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
                    if not title:
                        self._disconnect()
                    elif key != self.last_key:
                        self._loading_track = True
                        self._disconnect_pending = False
                        self._sent_cover_key = ""
                        self.cover_b64 = ""
                        self.accent = self.accent2 = None
                        self.last_key = key
                        self.title = title
                        self.artist = artist
                        self.duration = dur
                        self.clock_pos = raw_pos
                        self.clock_mono = time.monotonic()
                        self.is_playing = playing
                        self.lyrics = []
                        self.mood = classify_track_mood(title, artist, [])
                        self._sent_lyrics_key = ""
                        self._lyrics_ready_key = ""
                        self._sent_mood_key = ""
                        self._last_sent_offset = None
                        log(f"Track: {artist} — {title} ({dur:.1f}s, mood={self.mood})")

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

                        self._loading_track = False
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
            except Exception as exc:
                if self._loading_track:
                    self._disconnect()
                    self._loading_track = False
                if not getattr(self, "_session_error", False):
                    log(f"Media session unavailable: {exc}")
                self._session_error = True
            else:
                self._session_error = False
            await asyncio.sleep(0.24)

    def _load_lyrics(self, key: str, artist: str, title: str, dur: float):
        try:
            lines = fetch_lyrics(artist, title, dur)
        except Exception as exc:
            log(f"Lyrics thread error: {exc}")
            lines = []
        if key == self.last_key:
            self.lyrics = lines
            self.mood = classify_track_mood(title, artist, lines)
            self._lyrics_ready_key = key
            self._sent_mood_key = ""
            log(f"Lyrics loaded: {len(lines)} lines (mood={self.mood})")

    def _push_loop(self):
        while self.running:
            time.sleep(1.0 / 18.0)
            if not self.window or self._loading_track:
                continue
            try:
                if self._disconnect_pending:
                    self._send("updateState", {"disconnected": True})
                    self._disconnect_pending = False
                if not self.title:
                    continue
                sent_key = self.last_key
                lyrics_key = sent_key if self._lyrics_ready_key == sent_key else "__cleared__"
                t_off = float(self.track_offsets.get(self.last_key, 0.0)) if self.last_key else 0.0
                active_beat = self.beat.active and self.beat.enabled
                payload: Dict = {
                    "title": self.title,
                    "artist": self.artist,
                    "pos": round(self._estimated_pos(), 3),
                    "duration": round(self.duration, 2),
                    "isPlaying": self.is_playing,
                    "beat": round(self.beat.level if active_beat else 0.0, 3),
                    "bass": round(self.beat.bass if active_beat else 0.0, 3),
                    "mid": round(self.beat.mid if active_beat else 0.0, 3),
                    "treble": round(self.beat.treble if active_beat else 0.0, 3),
                    "lyricsCount": len(self.lyrics),
                    "lyricStatus": "ready" if lyrics_key == sent_key else "loading",
                    "player": self.player,
                    "audioActive": active_beat,
                }
                if self._sent_lyrics_key != lyrics_key:
                    payload["lines"] = self.lyrics if lyrics_key == sent_key else []
                if self.last_key != self._sent_mood_key:
                    self._sent_mood_key = self.last_key
                    payload["mood"] = self.mood
                if t_off != self._last_sent_offset:
                    self._last_sent_offset = t_off
                    payload["trackOffset"] = t_off
                if self.last_key != self._sent_cover_key:
                    payload["cover"] = self.cover_b64
                    payload["accent"] = self.accent
                    payload["accent2"] = self.accent2

                if self._loading_track or sent_key != self.last_key:
                    continue
                self._send("updateState", payload)
                if sent_key != self.last_key:
                    continue
                self._sent_lyrics_key = lyrics_key
                if "cover" in payload:
                    self._sent_cover_key = sent_key
            except Exception as exc:
                if self.running and not getattr(self, "_push_error", False):
                    log(f"WebView update failed: {exc}")
                self._push_error = True
            else:
                self._push_error = False


class ServicePipe:
    """Newline-delimited JSON over anonymous pipes owned by the Tauri window."""
    def __init__(self):
        self.lock = threading.Lock()

    def send(self, event, payload):
        encoded = json.dumps([event, payload], allow_nan=False, separators=(",", ":"))
        with self.lock:
            sys.stdout.write(encoded + "\n")
            sys.stdout.flush()


def serve():
    settings = load_settings()
    preview = "--preview" in sys.argv
    beat = AudioBeatMonitor(float(settings.get("freqSensitivity", 100)) / 100.0)
    beat.enabled = bool(settings.get("freqEnabled", True))
    bridge = StateBridge(beat, settings)
    bridge.window = ServicePipe()
    api = JsApi(bridge)
    actions = {"media_command": api.media_command, "save_settings": api.save_settings,
               "desktop_active": lambda flag: setattr(bridge, "desktop_active", bool(flag)),
               "set_global_offset": api.set_global_offset, "set_track_offset": api.set_track_offset}
    if not preview:
        beat.start()
    bridge.start_threads(preview)
    try:
        for line in sys.stdin.buffer:
            try:
                method, args = json.loads(line)
                actions[method](*args)
            except Exception as exc:
                log(f"Service command failed: {exc}")
    finally:
        bridge.running = False
        beat.stop()
        set_keep_awake(False)


def main():
    if "--service" in sys.argv:
        serve()
        return
    engine_path = find_engine_html()
    log(f"Using engine: {engine_path.name}")
    settings = load_settings()
    preview_only = "--preview" in sys.argv

    beat = AudioBeatMonitor(float(settings.get("freqSensitivity", 100)) / 100.0)
    beat.enabled = bool(settings.get("freqEnabled", True))
    if not preview_only:
        beat.start()

    bridge = StateBridge(beat, settings)
    api = JsApi(bridge)
    win = webview.create_window(
        WINDOW_TITLE,
        url=engine_path.as_uri(),
        width=1320,
        height=780,
        min_size=(360, 540),
        transparent=True,
        background_color="#040406",
        frameless=False,
        resizable=True,
        on_top=bool(settings.get("alwaysOnTop", False)),
        js_api=api,
    )
    bridge.window = win
    win.events.loaded += lambda: bridge.start_threads(preview_only)

    try:
        webview.start(debug=False)
    finally:
        set_click_through(False)
        set_keep_awake(False)
        bridge.running = False
        beat.stop()


if __name__ == "__main__":
    main()
