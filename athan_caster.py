import os
import re
import sys
import copy
import html
import json
import time
import socket
import logging
import argparse
import platform
import threading
import subprocess
import webbrowser
import collections
import urllib.parse
import concurrent.futures
import datetime
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from logging.handlers import RotatingFileHandler
from typing import Any, BinaryIO
from zoneinfo import ZoneInfo

import requests
import schedule
import upnpclient
from samsungtvws import SamsungTVWS
from adhanpy.PrayerTimes import PrayerTimes
from adhanpy.calculation import CalculationMethod, CalculationParameters
from adhanpy.calculation.Madhab import Madhab

# Optional System Tray Support
try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False

# ================= PATHS & CONSTANTS =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
DASHBOARD_FILE = os.path.join(BASE_DIR, "dashboard.html")
TOKEN_FILE = os.path.join(BASE_DIR, "tv_token.txt")
LOG_FILE = os.path.join(BASE_DIR, "athan_caster.log")

PRAYER_NAMES = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
MEDIA_EXTENSIONS = (".mp3", ".mp4", ".m4a", ".wav", ".aac")
MAX_UPLOAD_BYTES = 150 * 1024 * 1024  # 150 MB upload cap
APP_VERSION = "1.1.0"
GITHUB_REPO_URL = "https://github.com/iD7m1/samsung-tv-athan-caster"

ADHANPY_METHODS = [
    {"id": "UMM_AL_QURA", "label": "Umm al-Qura University, Makkah"},
    {"id": "MUSLIM_WORLD_LEAGUE", "label": "Muslim World League"},
    {"id": "EGYPTIAN", "label": "Egyptian General Authority of Survey"},
    {"id": "KARACHI", "label": "University of Islamic Sciences, Karachi"},
    {"id": "DUBAI", "label": "Dubai (UAE)"},
    {"id": "KUWAIT", "label": "Kuwait"},
    {"id": "QATAR", "label": "Qatar"},
    {"id": "NORTH_AMERICA", "label": "ISNA (North America)"},
    {"id": "MOON_SIGHTING_COMMITTEE", "label": "Moonsighting Committee Worldwide"},
    {"id": "SINGAPORE", "label": "Majlis Ugama Islam Singapura"},
    {"id": "UOIF", "label": "UOIF (France)"},
]
ADHANPY_METHOD_IDS = {m["id"] for m in ADHANPY_METHODS}

ALADHAN_METHODS = [
    {"id": 4, "label": "Umm al-Qura University, Makkah"},
    {"id": 3, "label": "Muslim World League"},
    {"id": 5, "label": "Egyptian General Authority of Survey"},
    {"id": 2, "label": "ISNA (North America)"},
    {"id": 1, "label": "University of Islamic Sciences, Karachi"},
    {"id": 8, "label": "Gulf Region"},
    {"id": 9, "label": "Kuwait"},
    {"id": 10, "label": "Qatar"},
    {"id": 16, "label": "Dubai (unofficial)"},
    {"id": 13, "label": "Diyanet Isleri Baskanligi, Turkey"},
    {"id": 15, "label": "Moonsighting Committee Worldwide"},
    {"id": 11, "label": "Majlis Ugama Islam Singapura"},
    {"id": 12, "label": "UOIF (France)"},
    {"id": 21, "label": "Morocco"},
    {"id": 19, "label": "Algeria"},
    {"id": 18, "label": "Tunisia"},
    {"id": 23, "label": "Ministry of Awqaf, Jordan"},
    {"id": 7, "label": "Institute of Geophysics, Tehran"},
    {"id": 0, "label": "Shia Ithna-Ashari, Qum"},
]
ALADHAN_METHOD_IDS = {m["id"] for m in ALADHAN_METHODS}

DEFAULT_CONFIG: dict[str, Any] = {
    "tv_ip": "192.168.1.100",
    "tv_mac": "",
    "tvs": [],
    "media_filename": "athan.mp3",
    "fajr_media_filename": "",
    "http_port": 8089,
    "wake_on_lan": True,
    "turn_off_if_woken": True,
    "wake_timeout_sec": 25,
    "athan_default_volume": 6,
    "athan_volumes": {
        "Fajr": 6,
        "Dhuhr": 10,
        "Asr": 10,
        "Maghrib": 10,
        "Isha": 10,
    },
    "restore_volume": True,
    "restore_mute": True,
    "auto_resume_playback": False,
    "max_athan_duration_sec": 240,
    "fallback_hdmi_key": "",
    "latitude": 21.4225,
    "longitude": 39.8262,
    "timezone": "Asia/Riyadh",
    "prayer_source": "adhanpy",           # "adhanpy" | "aladhan" | "aladhan_city" | "manual"
    "calculation_method": "UMM_AL_QURA",
    "madhab": "SHAFI",
    "aladhan_method": 4,
    "aladhan_city": "Makkah",
    "aladhan_country": "Saudi Arabia",
    "manual_times": {
        "Fajr": "04:45",
        "Dhuhr": "11:45",
        "Asr": "15:00",
        "Maghrib": "17:30",
        "Isha": "19:00",
    },
    "prayer_offsets_min": {
        "Fajr": 0,
        "Dhuhr": 0,
        "Asr": 0,
        "Maghrib": 0,
        "Isha": 0,
    },
    "prayer_enabled": {
        "Fajr": True,
        "Dhuhr": True,
        "Asr": True,
        "Maghrib": True,
        "Isha": True,
    },
    "prayer_wake_on_lan": {
        "Fajr": True,
        "Dhuhr": True,
        "Asr": True,
        "Maghrib": True,
        "Isha": True,
    },
    "notifications": {
        "enabled": True,
        "channels": {
            "windows": True,
            "browser": True,
            "sound": True,
            "webhook": False,
        },
        "webhook_url": "",
        "webhook_format": "ntfy",  # "ntfy" | "discord" | "json"
        "pre_prayer_minutes": 10,
        "events": {
            "pre_prayer_reminder": True,
            "athan_started": True,
            "athan_finished": False,
            "athan_skipped_dnd": True,
            "tv_woke_up": False,
            "errors": True,
        },
        "prayers": {
            "Fajr": True,
            "Dhuhr": True,
            "Asr": True,
            "Maghrib": True,
            "Isha": True,
        },
    },
}

_playback_lock = threading.Lock()
_playback_state_lock = threading.Lock()
_stop_playback_event = threading.Event()
_playback_state: dict[str, Any] = {"active": False, "prayer": None, "media": None, "tvs": [], "started_at": None}
_upnp_cache_lock = threading.Lock()
_cached_upnp_devices: dict[str, Any] = {}
_today_schedule_cache: dict[str, datetime.datetime] = {}
_hijri_date_cache: dict[str, str] = {}
_active_source_label = "Offline (adhanpy)"
_tray_icon_instance = None
_http_server = None
_startup_args: list[str] = []


def get_playback_state() -> dict[str, Any]:
    with _playback_state_lock:
        return copy.deepcopy(_playback_state)


def set_playback_state(
    active: bool,
    prayer: str | None = None,
    media: str | None = None,
    tvs: list[str] | None = None,
) -> None:
    with _playback_state_lock:
        _playback_state["active"] = active
        _playback_state["prayer"] = prayer if active else None
        _playback_state["media"] = media if active else None
        _playback_state["tvs"] = list(tvs) if (active and tvs) else []
        _playback_state["started_at"] = int(time.time() * 1000) if active else None


def stop_active_athan() -> bool:
    """Signals the active playback monitor to stop casting and restore the TV immediately."""
    with _playback_state_lock:
        if not _playback_state["active"]:
            return False
    _stop_playback_event.set()
    return True


def setup_logger() -> logging.Logger:
    """Configures rotating file logging and console logging."""
    log = logging.getLogger("AthanCaster")
    log.setLevel(logging.INFO)
    log.handlers.clear()

    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    log.addHandler(console)

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    log.addHandler(file_handler)

    return log


logger = setup_logger()


# ================= CONFIGURATION MANAGER =================
def _deep_merge(defaults: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Recursively merges overrides onto a copy of defaults."""
    result = copy.deepcopy(defaults)
    if not isinstance(overrides, dict):
        return result
    for key, val in overrides.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        elif key in result:
            result[key] = copy.deepcopy(val)
    return result


def _as_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return bool(val)


def _normalize_mac(mac: str) -> str:
    mac = (mac or "").strip()
    if not mac:
        return ""
    clean = mac.replace(":", "").replace("-", "").replace(".", "").lower()
    if not re.fullmatch(r"[0-9a-f]{12}", clean):
        raise ValueError(f"Invalid MAC address '{mac}'. Expected 12 hex characters (e.g. AA:BB:CC:DD:EE:FF).")
    return ":".join(clean[i:i + 2] for i in range(0, 12, 2))


def _validate_int_range(val: Any, name: str, lo: int, hi: int) -> int:
    try:
        num = int(val)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an integer.")
    if num < lo or num > hi:
        raise ValueError(f"{name} must be between {lo} and {hi}.")
    return num


def _validate_float_range(val: Any, name: str, lo: float, hi: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number.")
    if num < lo or num > hi:
        raise ValueError(f"{name} must be between {lo} and {hi}.")
    return num


class ConfigManager:
    """Thread-safe configuration store backed by config.json."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.RLock()
        self._config: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self.load()

    def load(self) -> dict[str, Any]:
        with self._lock:
            if os.path.exists(self.path):
                try:
                    with open(self.path, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    self._config = _deep_merge(DEFAULT_CONFIG, raw)
                except Exception as e:
                    logger.warning(f"[-] Failed to load {self.path} ({e}); using defaults.")
                    self._config = copy.deepcopy(DEFAULT_CONFIG)
            else:
                self._config = copy.deepcopy(DEFAULT_CONFIG)
                self._save_locked()
            self._ensure_tvs_locked()
            return copy.deepcopy(self._config)

    def _ensure_tvs_locked(self) -> None:
        """Guarantees self._config['tvs'] always has at least one TV, migrating single-TV configs seamlessly."""
        raw_tvs = self._config.get("tvs")
        if not isinstance(raw_tvs, list) or not raw_tvs:
            self._config["tvs"] = [{
                "id": "tv-1",
                "name": "Primary TV",
                "ip": str(self._config.get("tv_ip") or "192.168.1.100").strip(),
                "mac": str(self._config.get("tv_mac") or "").strip(),
                "enabled": True,
                "wake_on_lan": _as_bool(self._config.get("wake_on_lan", True)),
                "turn_off_if_woken": _as_bool(self._config.get("turn_off_if_woken", True)),
                "volume_offset": 0,
                "fallback_hdmi_key": str(self._config.get("fallback_hdmi_key") or "").strip(),
            }]
        else:
            primary = raw_tvs[0]
            if isinstance(primary, dict):
                self._config["tv_ip"] = str(primary.get("ip") or self._config.get("tv_ip") or "192.168.1.100").strip()
                self._config["tv_mac"] = str(primary.get("mac") or "").strip()
                self._config["wake_on_lan"] = _as_bool(primary.get("wake_on_lan", self._config.get("wake_on_lan", True)))
                self._config["turn_off_if_woken"] = _as_bool(primary.get("turn_off_if_woken", self._config.get("turn_off_if_woken", True)))
                self._config["fallback_hdmi_key"] = str(primary.get("fallback_hdmi_key") or "").strip()

    def _save_locked(self) -> None:
        tmp_path = f"{self.path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.path)

    def get_all(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._config)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return copy.deepcopy(self._config.get(key, default))

    def get_timezone(self) -> ZoneInfo:
        tz_name = self.get("timezone", "Asia/Riyadh")
        try:
            return ZoneInfo(tz_name)
        except Exception:
            return ZoneInfo("Asia/Riyadh")

    @staticmethod
    def validate_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
        """Validates and normalizes a full config dictionary."""
        cfg = _deep_merge(DEFAULT_CONFIG, candidate)

        # TV & Multi-TV list
        raw_tvs = cfg.get("tvs")
        normalized_tvs: list[dict[str, Any]] = []
        if isinstance(raw_tvs, list) and len(raw_tvs) > 0:
            used_ids: set[str] = set()
            for idx, item in enumerate(raw_tvs, start=1):
                if not isinstance(item, dict):
                    raise ValueError(f"TV #{idx} must be an object.")
                raw_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(item.get("id") or f"tv-{idx}").strip()) or f"tv-{idx}"
                while raw_id in used_ids:
                    raw_id = f"tv-{len(used_ids) + 1}"
                used_ids.add(raw_id)

                t_ip = str(item.get("ip") or "").strip()
                if not t_ip or not re.fullmatch(r"[A-Za-z0-9.\-:]+", t_ip):
                    raise ValueError(f"Invalid IP or hostname for TV #{idx}.")
                t_mac = _normalize_mac(str(item.get("mac") or ""))
                t_name = str(item.get("name") or "").strip() or ("Primary TV" if idx == 1 else f"TV #{idx}")
                t_vol_offset = _validate_int_range(item.get("volume_offset", 0), f"{t_name} volume offset", -30, 30)
                normalized_tvs.append({
                    "id": raw_id,
                    "name": t_name[:40],
                    "ip": t_ip,
                    "mac": t_mac,
                    "enabled": _as_bool(item.get("enabled", True)),
                    "wake_on_lan": _as_bool(item.get("wake_on_lan", True)),
                    "turn_off_if_woken": _as_bool(item.get("turn_off_if_woken", True)),
                    "volume_offset": t_vol_offset,
                    "fallback_hdmi_key": str(item.get("fallback_hdmi_key") or "").strip(),
                })
            cfg["tvs"] = normalized_tvs
            # Keep legacy top-level fields synced with primary TV
            primary = normalized_tvs[0]
            cfg["tv_ip"] = primary["ip"]
            cfg["tv_mac"] = primary["mac"]
            cfg["wake_on_lan"] = primary["wake_on_lan"]
            cfg["turn_off_if_woken"] = primary["turn_off_if_woken"]
            cfg["fallback_hdmi_key"] = primary["fallback_hdmi_key"]
        else:
            tv_ip = str(cfg.get("tv_ip", "")).strip()
            if not tv_ip or not re.fullmatch(r"[A-Za-z0-9.\-:]+", tv_ip):
                raise ValueError("Invalid TV IP or hostname.")
            cfg["tv_ip"] = tv_ip
            cfg["tv_mac"] = _normalize_mac(str(cfg.get("tv_mac", "")))
            cfg["wake_on_lan"] = _as_bool(cfg.get("wake_on_lan"))
            cfg["turn_off_if_woken"] = _as_bool(cfg.get("turn_off_if_woken"))
            cfg["fallback_hdmi_key"] = str(cfg.get("fallback_hdmi_key") or "").strip()
            cfg["tvs"] = [{
                "id": "tv-1",
                "name": "Primary TV",
                "ip": cfg["tv_ip"],
                "mac": cfg["tv_mac"],
                "enabled": True,
                "wake_on_lan": cfg["wake_on_lan"],
                "turn_off_if_woken": cfg["turn_off_if_woken"],
                "volume_offset": 0,
                "fallback_hdmi_key": cfg["fallback_hdmi_key"],
            }]

        media_name = os.path.basename(str(cfg.get("media_filename", "")).strip())
        if not media_name:
            raise ValueError("Media filename cannot be empty.")
        cfg["media_filename"] = media_name

        fajr_media = os.path.basename(str(cfg.get("fajr_media_filename") or "").strip())
        cfg["fajr_media_filename"] = fajr_media

        cfg["http_port"] = _validate_int_range(cfg.get("http_port"), "HTTP Port", 1024, 65535)
        cfg["wake_timeout_sec"] = _validate_int_range(cfg.get("wake_timeout_sec"), "Wake timeout", 5, 120)

        # Volumes & Audio
        cfg["athan_default_volume"] = _validate_int_range(
            cfg.get("athan_default_volume"), "Default volume", 0, 100
        )
        vols = {}
        raw_vols = cfg.get("athan_volumes") or {}
        for p in PRAYER_NAMES:
            vols[p] = _validate_int_range(raw_vols.get(p, cfg["athan_default_volume"]), f"{p} volume", 0, 100)
        cfg["athan_volumes"] = vols

        cfg["restore_volume"] = _as_bool(cfg.get("restore_volume"))
        cfg["restore_mute"] = _as_bool(cfg.get("restore_mute"))
        cfg["auto_resume_playback"] = _as_bool(cfg.get("auto_resume_playback"))
        cfg["max_athan_duration_sec"] = _validate_int_range(
            cfg.get("max_athan_duration_sec"), "Max Athan duration", 30, 1800
        )

        # Coordinates & Timezone
        cfg["latitude"] = _validate_float_range(cfg.get("latitude"), "Latitude", -90.0, 90.0)
        cfg["longitude"] = _validate_float_range(cfg.get("longitude"), "Longitude", -180.0, 180.0)

        tz_str = str(cfg.get("timezone", "")).strip()
        try:
            ZoneInfo(tz_str)
        except Exception:
            raise ValueError(f"Unknown IANA timezone '{tz_str}' (e.g. Asia/Riyadh, America/New_York).")
        cfg["timezone"] = tz_str

        # Prayer Timing Source
        source = str(cfg.get("prayer_source", "adhanpy")).strip()
        if source not in ("adhanpy", "aladhan", "aladhan_city", "manual"):
            raise ValueError(f"Invalid prayer_source '{source}'.")
        cfg["prayer_source"] = source

        calc_method = str(cfg.get("calculation_method", "UMM_AL_QURA")).strip()
        if calc_method not in ADHANPY_METHOD_IDS:
            raise ValueError(f"Invalid calculation_method '{calc_method}'.")
        cfg["calculation_method"] = calc_method

        madhab = str(cfg.get("madhab", "SHAFI")).strip().upper()
        if madhab not in ("SHAFI", "HANAFI"):
            raise ValueError("Madhab must be SHAFI or HANAFI.")
        cfg["madhab"] = madhab

        aladhan_method = _validate_int_range(cfg.get("aladhan_method", 4), "AlAdhan method", 0, 99)
        if aladhan_method not in ALADHAN_METHOD_IDS:
            raise ValueError(f"Unsupported AlAdhan method ID: {aladhan_method}")
        cfg["aladhan_method"] = aladhan_method

        cfg["aladhan_city"] = str(cfg.get("aladhan_city", "")).strip() or "Makkah"
        cfg["aladhan_country"] = str(cfg.get("aladhan_country", "")).strip() or "Saudi Arabia"

        manual_times = {}
        raw_manual = cfg.get("manual_times") or {}
        for p in PRAYER_NAMES:
            t_str = str(raw_manual.get(p, DEFAULT_CONFIG["manual_times"][p])).strip()
            m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", t_str)
            if not m:
                raise ValueError(f"Manual time for {p} must be HH:MM (24-hour), got '{t_str}'.")
            manual_times[p] = f"{int(m.group(1)):02d}:{m.group(2)}"
        cfg["manual_times"] = manual_times

        offsets = {}
        raw_offsets = cfg.get("prayer_offsets_min") or {}
        for p in PRAYER_NAMES:
            offsets[p] = _validate_int_range(raw_offsets.get(p, 0), f"{p} offset", -60, 60)
        cfg["prayer_offsets_min"] = offsets

        raw_enabled = cfg.get("prayer_enabled") or {}
        cfg["prayer_enabled"] = {p: _as_bool(raw_enabled.get(p, True)) for p in PRAYER_NAMES}

        raw_wol = cfg.get("prayer_wake_on_lan") or {}
        cfg["prayer_wake_on_lan"] = {p: _as_bool(raw_wol.get(p, True)) for p in PRAYER_NAMES}

        # Notifications
        ncfg = cfg.get("notifications") or {}
        ncfg["enabled"] = _as_bool(ncfg.get("enabled", True))
        channels = ncfg.get("channels") or {}
        ncfg["channels"] = {
            "windows": _as_bool(channels.get("windows", True)),
            "browser": _as_bool(channels.get("browser", True)),
            "sound": _as_bool(channels.get("sound", True)),
            "webhook": _as_bool(channels.get("webhook", False)),
        }
        ncfg["webhook_url"] = str(ncfg.get("webhook_url") or "").strip()
        wfmt = str(ncfg.get("webhook_format", "ntfy")).strip().lower()
        if wfmt not in ("ntfy", "discord", "json"):
            raise ValueError("Webhook format must be ntfy, discord, or json.")
        ncfg["webhook_format"] = wfmt
        ncfg["pre_prayer_minutes"] = _validate_int_range(
            ncfg.get("pre_prayer_minutes", 10), "Pre-prayer reminder minutes", 0, 60
        )

        ev = ncfg.get("events") or {}
        ncfg["events"] = {
            k: _as_bool(ev.get(k, DEFAULT_CONFIG["notifications"]["events"][k]))
            for k in DEFAULT_CONFIG["notifications"]["events"]
        }
        pr = ncfg.get("prayers") or {}
        ncfg["prayers"] = {p: _as_bool(pr.get(p, True)) for p in PRAYER_NAMES}
        cfg["notifications"] = ncfg

        return cfg

    def validate_and_update(self, payload: dict[str, Any]) -> tuple[dict[str, Any], list[str], bool]:
        with self._lock:
            old_cfg = copy.deepcopy(self._config)
            merged = _deep_merge(old_cfg, payload)
            # If a legacy client updated top-level tv_ip/tv_mac without sending tvs, sync primary TV
            if "tvs" not in payload and any(k in payload for k in ("tv_ip", "tv_mac", "wake_on_lan", "turn_off_if_woken", "fallback_hdmi_key")):
                tvs = merged.get("tvs") or []
                if tvs and isinstance(tvs[0], dict):
                    if "tv_ip" in payload:
                        tvs[0]["ip"] = payload["tv_ip"]
                    if "tv_mac" in payload:
                        tvs[0]["mac"] = payload["tv_mac"]
                    if "wake_on_lan" in payload:
                        tvs[0]["wake_on_lan"] = payload["wake_on_lan"]
                    if "turn_off_if_woken" in payload:
                        tvs[0]["turn_off_if_woken"] = payload["turn_off_if_woken"]
                    if "fallback_hdmi_key" in payload:
                        tvs[0]["fallback_hdmi_key"] = payload["fallback_hdmi_key"]
            validated = self.validate_candidate(merged)

            changed = [k for k in validated if validated[k] != old_cfg.get(k)]
            restart_required = validated["http_port"] != old_cfg.get("http_port")

            self._config = validated
            self._save_locked()
            return copy.deepcopy(self._config), changed, restart_required


config_manager = ConfigManager(CONFIG_FILE)


# ================= MEDIA & DLNA METADATA =================
def list_media_files() -> list[str]:
    """Lists supported audio/video files in the script directory."""
    files = []
    try:
        for entry in os.listdir(BASE_DIR):
            full = os.path.join(BASE_DIR, entry)
            if os.path.isfile(full) and entry.lower().endswith(MEDIA_EXTENSIONS):
                files.append(entry)
    except OSError:
        pass
    return sorted(files, key=str.lower)


def _resolve_single_media(filename: str) -> tuple[str, str]:
    primary_path = os.path.join(BASE_DIR, filename)
    if os.path.exists(primary_path):
        return filename, primary_path

    base_name = os.path.splitext(filename)[0]
    for ext in MEDIA_EXTENSIONS:
        candidate = f"{base_name}{ext}"
        candidate_path = os.path.join(BASE_DIR, candidate)
        if os.path.exists(candidate_path):
            return candidate, candidate_path

    return filename, primary_path


def resolve_media_file(prayer_name: str | None = None) -> tuple[str, str]:
    """Finds the configured media file for the given prayer (supports dedicated Fajr Athan)."""
    if prayer_name == "Fajr":
        fajr_media = (config_manager.get("fajr_media_filename", "") or "").strip()
        if fajr_media:
            resolved_name, resolved_path = _resolve_single_media(fajr_media)
            if os.path.exists(resolved_path):
                return resolved_name, resolved_path
            logger.warning(
                f"[-] Configured Fajr media '{fajr_media}' not found; falling back to main Athan file."
            )

    media_filename = config_manager.get("media_filename", "athan.mp3")
    return _resolve_single_media(media_filename)


def get_allowed_media_filenames() -> set[str]:
    """Returns the set of currently configured/resolved media filenames allowed for DLNA streaming."""
    allowed: set[str] = set()
    main_name, _ = resolve_media_file()
    fajr_name, _ = resolve_media_file("Fajr")
    for item in (
        main_name,
        fajr_name,
        config_manager.get("media_filename", ""),
        config_manager.get("fajr_media_filename", ""),
    ):
        cleaned = os.path.basename(str(item or "").strip())
        if cleaned:
            allowed.add(cleaned)
    return allowed


def get_didl_metadata(media_url: str, filename: str) -> str:
    """Generates the DIDL-Lite UPnP XML descriptor for video or audio."""
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".mp3":
        upnp_class = "object.item.audioItem.musicTrack"
        mime_type = "audio/mpeg"
        dlna_pn = "DLNA.ORG_PN=MP3"
    elif ext in (".m4a", ".aac"):
        upnp_class = "object.item.audioItem.musicTrack"
        mime_type = "audio/mp4"
        dlna_pn = "DLNA.ORG_PN=AAC_ISO"
    elif ext == ".wav":
        upnp_class = "object.item.audioItem.musicTrack"
        mime_type = "audio/wav"
        dlna_pn = "DLNA.ORG_PN=WAV"
    else:
        upnp_class = "object.item.videoItem"
        mime_type = "video/mp4"
        dlna_pn = "DLNA.ORG_PN=AVC_MP4_MP_SD_AAC_MULT5"

    return f"""<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/" xmlns:dlna="urn:schemas-dlna-org:metadata-1-0/">
<item id="1" parentID="0" restricted="1">
    <dc:title>Athan</dc:title>
    <upnp:class>{upnp_class}</upnp:class>
    <res protocolInfo="http-get:*:{mime_type}:{dlna_pn};DLNA.ORG_OP=01;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000">{media_url}</res>
</item>
</DIDL-Lite>"""


# ================= NOTIFICATION MANAGER =================
class NotificationManager:
    """Dispatches configurable notifications to Windows Tray, Browser Feed, and Webhooks."""

    def __init__(self, max_items: int = 50):
        self._lock = threading.Lock()
        self._history: collections.deque[dict[str, Any]] = collections.deque(maxlen=max_items)
        self._next_id = 1

    def notify(
        self,
        event_type: str,
        title: str,
        message: str,
        prayer_name: str | None = None,
        level: str = "info",
        force: bool = False,
        sync_webhook: bool = False,
    ) -> dict[str, Any] | None:
        ncfg = config_manager.get("notifications", {})
        if not force:
            if not ncfg.get("enabled", True):
                return None
            if not ncfg.get("events", {}).get(event_type, True):
                return None
            if prayer_name in PRAYER_NAMES and not ncfg.get("prayers", {}).get(prayer_name, True):
                return None

        tz = config_manager.get_timezone()
        now_str = datetime.datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")

        with self._lock:
            entry = {
                "id": self._next_id,
                "timestamp": now_str,
                "event_type": event_type,
                "prayer_name": prayer_name,
                "level": level,
                "title": title,
                "message": message,
            }
            self._next_id += 1
            self._history.append(entry)

        channels = ncfg.get("channels", {})
        win_sent = False

        # 1. Windows System Tray Toast
        if channels.get("windows", True) and _tray_icon_instance is not None:
            try:
                _tray_icon_instance.notify(message[:240], title[:60])
                win_sent = True
            except Exception as e:
                logger.debug(f"Tray notification failed: {e}")

        # 2. Optional Webhook / Phone Push (ntfy, Discord, generic JSON)
        webhook_url = (ncfg.get("webhook_url") or "").strip()
        webhook_status = "disabled"
        if channels.get("webhook", False) and webhook_url:
            wfmt = ncfg.get("webhook_format", "ntfy")
            if sync_webhook:
                ok, detail = self._send_webhook(webhook_url, wfmt, entry)
                webhook_status = "sent" if ok else f"error: {detail}"
            else:
                webhook_status = "queued"
                threading.Thread(
                    target=self._send_webhook,
                    args=(webhook_url, wfmt, entry),
                    daemon=True,
                ).start()
        elif channels.get("webhook", False):
            webhook_status = "missing webhook URL"

        if sync_webhook:
            return {
                **entry,
                "delivery": {
                    "windows": win_sent,
                    "webhook": webhook_status,
                },
            }
        return entry

    @staticmethod
    def _send_webhook(url: str, fmt: str, entry: dict[str, Any]) -> tuple[bool, str]:
        try:
            if fmt == "discord":
                resp = requests.post(
                    url,
                    json={"content": f"**{entry['title']}**\n{entry['message']}"},
                    timeout=5,
                )
            elif fmt == "json":
                resp = requests.post(url, json=entry, timeout=5)
            else:  # ntfy
                safe_title = entry["title"].encode("ascii", "ignore").decode("ascii").strip() or "Athan Caster"
                resp = requests.post(
                    url,
                    data=entry["message"].encode("utf-8"),
                    headers={"Title": safe_title},
                    timeout=5,
                )
            resp.raise_for_status()
            return True, "sent"
        except Exception as e:
            logger.warning(f"[-] Webhook notification failed: {e}")
            return False, str(e)

    def get_since(self, since_id: int = 0) -> list[dict[str, Any]]:
        with self._lock:
            return [item for item in self._history if item["id"] > since_id]

    def get_recent(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
            return items[-limit:] if limit > 0 else items

    def get_latest_id(self) -> int:
        with self._lock:
            return self._next_id - 1

    def clear(self) -> None:
        with self._lock:
            self._history.clear()


notification_manager = NotificationManager()


def send_pre_prayer_reminder(prayer_name: str, time_str: str, minutes: int):
    """Fires a pre-prayer notification reminder."""
    logger.info(f"[*] Pre-prayer reminder: {prayer_name} is in {minutes} min ({time_str}).")
    notification_manager.notify(
        event_type="pre_prayer_reminder",
        title=f"{prayer_name} in {minutes} min",
        message=f"{prayer_name} prayer time is at {time_str}.",
        prayer_name=prayer_name,
        level="info",
    )


# ================= DND (DO NOT DISTURB) MANAGER =================
class DNDManager:
    """Thread-safe Do Not Disturb coordinator."""

    def __init__(self):
        self._lock = threading.Lock()
        self.paused_until: datetime.datetime | None = None
        self.skip_next: bool = False

    def is_active(self, prayer_name: str | None = None, consume: bool = False) -> tuple[bool, str]:
        with self._lock:
            tz = config_manager.get_timezone()
            now = datetime.datetime.now(tz)
            if self.paused_until:
                if now < self.paused_until:
                    remaining_mins = max(1, int((self.paused_until - now).total_seconds() // 60))
                    until_str = self.paused_until.strftime("%H:%M")
                    return True, f"Paused for {remaining_mins} more mins (until {until_str})"
                self.paused_until = None
            if self.skip_next:
                if consume:
                    self.skip_next = False
                    return True, "Skipped next prayer as requested"
                return True, "Will skip the next prayer"
            return False, "Active"

    def pause_hours(self, hours: float) -> str:
        with self._lock:
            tz = config_manager.get_timezone()
            self.paused_until = datetime.datetime.now(tz) + datetime.timedelta(hours=hours)
            self.skip_next = False
            until_str = self.paused_until.strftime("%H:%M")
        update_tray_icon()
        return f"Paused until {until_str}"

    def set_skip_next(self) -> str:
        with self._lock:
            self.skip_next = True
            self.paused_until = None
        update_tray_icon()
        return "Will skip the very next prayer"

    def resume(self) -> str:
        with self._lock:
            self.paused_until = None
            self.skip_next = False
        update_tray_icon()
        return "Resumed — Athan active"

    def get_status_dict(self) -> dict[str, Any]:
        active, desc = self.is_active(consume=False)
        with self._lock:
            return {
                "dnd_active": active,
                "dnd_reason": desc,
                "paused_until": self.paused_until.strftime("%H:%M") if self.paused_until else None,
                "skip_next": self.skip_next,
            }


dnd_manager = DNDManager()


# ================= SYSTEM & NETWORK UTILITIES =================
def prevent_windows_sleep():
    """Prevents Windows from entering sleep mode while keeping display behavior normal."""
    if os.name == "nt":
        try:
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ES_SYSTEM_REQUIRED = 0x00000001
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
            logger.info("[+] Windows sleep prevention enabled (system stay-awake active).")
        except Exception as e:
            logger.warning(f"[-] Could not set Windows execution state: {e}")


def get_local_ip(target_ip: str | None = None) -> str:
    """Detects the PC's local LAN IP address that routes to the target TV."""
    tv_ip = target_ip or config_manager.get("tv_ip", "192.168.1.100")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((tv_ip, 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def get_configured_tvs(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Returns normalized list of configured TVs (always at least 1)."""
    c = cfg if cfg is not None else config_manager.get_all()
    tvs = c.get("tvs")
    if isinstance(tvs, list) and tvs:
        return tvs
    return [{
        "id": "tv-1",
        "name": "Primary TV",
        "ip": c.get("tv_ip", "192.168.1.100"),
        "mac": c.get("tv_mac", ""),
        "enabled": True,
        "wake_on_lan": c.get("wake_on_lan", True),
        "turn_off_if_woken": c.get("turn_off_if_woken", True),
        "volume_offset": 0,
        "fallback_hdmi_key": c.get("fallback_hdmi_key", ""),
    }]


def get_tv_token_file(tv_cfg: dict[str, Any], is_primary: bool = False) -> str:
    """Uses tv_token.txt for the primary TV (zero re-pairing), and per-ID token files for secondary TVs."""
    tv_id = str(tv_cfg.get("id") or "tv-1")
    if is_primary or tv_id == "tv-1":
        return TOKEN_FILE
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", tv_id)
    return os.path.join(BASE_DIR, f"tv_token_{safe_id}.txt")


def send_wake_on_lan(mac_address: str, count: int = 5, tv_ip: str | None = None):
    """Sends Wake-on-LAN magic packets across multiple broadcast targets and local adapters."""
    if not mac_address:
        return
    clean_mac = mac_address.replace(":", "").replace("-", "").strip()
    if len(clean_mac) != 12:
        logger.warning(f"[-] Invalid MAC address for WoL: {mac_address}")
        return

    target_tv_ip = tv_ip or config_manager.get("tv_ip", "192.168.1.100")
    magic = bytes.fromhex("FF" * 6 + clean_mac * 16)
    local_ip = get_local_ip(target_tv_ip)

    ip_parts = local_ip.split(".")
    subnet_broadcast = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.255" if len(ip_parts) == 4 else "255.255.255.255"

    targets = [
        (subnet_broadcast, 9),
        (subnet_broadcast, 7),
        ("255.255.255.255", 9),
        ("255.255.255.255", 7),
        (target_tv_ip, 9),
        (target_tv_ip, 7),
    ]

    for _ in range(count):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                try:
                    s.bind((local_ip, 0))
                except OSError:
                    pass

                for target_ip, target_port in targets:
                    try:
                        s.sendto(magic, (target_ip, target_port))
                    except Exception:
                        pass
        except Exception as e:
            logger.warning(f"[-] Error sending WoL packet: {e}")
        time.sleep(0.12)

    logger.info(f"[+] Sent Wake-on-LAN packets (targets: {subnet_broadcast}, 255.255.255.255, {target_tv_ip}) to {mac_address}.")


def get_tv_power_state(timeout: float = 1.5, tv_ip: str | None = None) -> str:
    """Returns 'on', 'standby', or 'offline' via Samsung REST API."""
    target_ip = tv_ip or config_manager.get("tv_ip", "192.168.1.100")
    try:
        from samsungtvws.rest import SamsungTVRest
        info = SamsungTVRest(target_ip, timeout=timeout).rest_device_info()
        return info.get("device", {}).get("PowerState", "on")
    except Exception:
        return "offline"


def is_tv_online(timeout: float = 0.8, tv_ip: str | None = None) -> bool:
    """Tests if the TV remote service (port 8002 or 8001) is currently accepting connections."""
    target_ip = tv_ip or config_manager.get("tv_ip", "192.168.1.100")
    for port in (8002, 8001):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                s.connect((target_ip, port))
                return True
        except OSError:
            pass
    return False


def get_tv_ws(tv_ip: str | None = None, token_file: str | None = None) -> SamsungTVWS:
    """Returns an authenticated SamsungTVWS instance with a 5s connection timeout."""
    target_ip = tv_ip or config_manager.get("tv_ip", "192.168.1.100")
    return SamsungTVWS(
        host=target_ip,
        port=8002,
        token_file=token_file or TOKEN_FILE,
        name="AthanCasterPC",
        timeout=5,
    )


def get_tv_upnp_services(tv_ip: str | None = None):
    """Discovers and caches Samsung TV UPnP AVTransport and RenderingControl services per IP."""
    target_ip = tv_ip or config_manager.get("tv_ip", "192.168.1.100")
    with _upnp_cache_lock:
        cached = _cached_upnp_devices.get(target_ip)
        if cached:
            try:
                if target_ip in getattr(cached, "location", ""):
                    av = getattr(cached, "AVTransport", None)
                    rc = getattr(cached, "RenderingControl", None)
                    if av:
                        return av, rc
                _cached_upnp_devices.pop(target_ip, None)
            except Exception:
                _cached_upnp_devices.pop(target_ip, None)

    try:
        devices = upnpclient.discover(timeout=5)
        matched_dev = None
        with _upnp_cache_lock:
            for dev in devices:
                if hasattr(dev, "AVTransport"):
                    loc = getattr(dev, "location", "")
                    m = re.search(r"https?://([^:/]+)", loc)
                    if m:
                        _cached_upnp_devices[m.group(1)] = dev
                    if target_ip in loc:
                        _cached_upnp_devices[target_ip] = dev
                        matched_dev = dev
        if matched_dev is not None:
            return matched_dev.AVTransport, getattr(matched_dev, "RenderingControl", None)
    except Exception as e:
        logger.warning(f"[-] UPnP discovery error ({target_ip}): {e}")

    return None, None


# ================= TV DISCOVERY & IP LOOKUP =================
def _parse_arp_lines(lines: list[str]) -> dict[str, str]:
    """Parses IPv4 + MAC entries from Windows/macOS/Linux arp, ip neigh, or /proc/net/arp output."""
    arp_map: dict[str, str] = {}
    for line in lines:
        m = re.search(
            r"(\d{1,3}(?:\.\d{1,3}){3}).*?(?:^|[\s(])([0-9a-fA-F]{1,2}(?:[:-][0-9a-fA-F]{1,2}){5})(?:\s|$)",
            line,
        )
        if not m:
            continue
        ip = m.group(1)
        octets = re.split(r"[:-]", m.group(2))
        if len(octets) != 6:
            continue
        mac = ":".join(f"{int(o, 16):02x}" for o in octets)
        if mac in ("ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00") or mac.startswith("01:00:5e:"):
            continue
        arp_map[ip] = mac
    return arp_map


def get_arp_table(target_ip: str | None = None) -> dict[str, str]:
    """Reads the local OS ARP/neighbor table across Windows, macOS, and Linux."""
    arp_map: dict[str, str] = {}
    run_kwargs: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 4}
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    commands = [["arp", "-a", target_ip]] if target_ip else [["arp", "-a"]]
    if os.name != "nt":
        commands.append(["ip", "neigh", "show", target_ip] if target_ip else ["ip", "neigh", "show"])

    for cmd in commands:
        try:
            proc = subprocess.run(cmd, **run_kwargs)
            parsed = _parse_arp_lines(proc.stdout.splitlines())
            arp_map.update(parsed)
            if target_ip and target_ip in arp_map:
                return arp_map
        except Exception as e:
            logger.debug(f"ARP lookup notice ({cmd[0]}): {e}")

    # Linux fallback: /proc/net/arp
    if os.name != "nt" and os.path.exists("/proc/net/arp"):
        try:
            with open("/proc/net/arp", "r", encoding="utf-8") as f:
                arp_map.update(_parse_arp_lines(f.readlines()))
        except OSError:
            pass

    return arp_map


def probe_samsung_tv(
    ip: str,
    arp_map: dict[str, str] | None = None,
    has_upnp: bool = False,
    timeout: float = 1.2,
) -> dict[str, Any] | None:
    """Queries Samsung REST API (port 8001) on an IP and resolves its MAC address."""
    try:
        resp = requests.get(f"http://{ip}:8001/api/v2/", timeout=timeout)
        if resp.status_code != 200:
            return None
        data = resp.json()
        dev = data.get("device") or {}
        if not dev and data.get("type") != "Samsung SmartTV":
            return None

        if arp_map is None or ip not in arp_map:
            refreshed = get_arp_table(ip)
            arp_mac = refreshed.get(ip, "")
        else:
            arp_mac = arp_map.get(ip, "")

        wifi_mac = (dev.get("wifiMac") or "").replace("-", ":").lower()
        best_mac = arp_mac or wifi_mac
        name = html.unescape(dev.get("name") or data.get("name") or "Samsung Smart TV")
        model = dev.get("modelName") or dev.get("model") or ""

        return {
            "ip": ip,
            "mac": best_mac,
            "arp_mac": arp_mac,
            "wifi_mac": wifi_mac,
            "name": name,
            "model": model,
            "power_state": dev.get("PowerState", "unknown"),
            "network_type": dev.get("networkType", ""),
            "has_upnp": has_upnp,
            "reachable": True,
        }
    except Exception:
        return None


def discover_samsung_tvs() -> list[dict[str, Any]]:
    """Discovers Samsung TVs on the LAN via SSDP/UPnP + ARP table + REST 8001 probing."""
    upnp_ips: set[str] = set()
    upnp_names: dict[str, str] = {}

    try:
        devices = upnpclient.discover(timeout=3)
        for dev in devices:
            parsed = urllib.parse.urlparse(getattr(dev, "location", ""))
            host = parsed.hostname
            if host and hasattr(dev, "AVTransport"):
                upnp_ips.add(host)
                upnp_names[host] = getattr(dev, "friendly_name", "") or host
    except Exception as e:
        logger.debug(f"UPnP scan notice: {e}")

    arp_map = get_arp_table()
    local_ip = get_local_ip()
    parts = local_ip.split(".")
    prefix = f"{parts[0]}.{parts[1]}.{parts[2]}." if len(parts) == 4 and local_ip != "127.0.0.1" else ""

    candidates: set[str] = set(upnp_ips)
    configured_ip = config_manager.get("tv_ip", "")
    if configured_ip:
        candidates.add(configured_ip)
    if prefix:
        for ip in arp_map:
            if ip.startswith(prefix) and not ip.endswith(".255") and not ip.endswith(".1"):
                candidates.add(ip)

    found_by_ip: dict[str, dict[str, Any]] = {}
    if candidates:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(24, len(candidates))) as pool:
            futures = {
                pool.submit(probe_samsung_tv, ip, arp_map, ip in upnp_ips, 1.2): ip
                for ip in candidates
            }
            for fut in concurrent.futures.as_completed(futures):
                ip = futures[fut]
                try:
                    info = fut.result()
                    if info:
                        found_by_ip[ip] = info
                except Exception:
                    pass

    # Include UPnP AVTransport renderers that didn't expose REST 8001
    for ip in upnp_ips:
        if ip not in found_by_ip:
            found_by_ip[ip] = {
                "ip": ip,
                "mac": arp_map.get(ip, ""),
                "arp_mac": arp_map.get(ip, ""),
                "wifi_mac": "",
                "name": upnp_names.get(ip, "UPnP Media Renderer"),
                "model": "DLNA / UPnP",
                "power_state": "on",
                "network_type": "",
                "has_upnp": True,
                "reachable": True,
            }

    results = list(found_by_ip.values())
    results.sort(key=lambda d: (d["ip"] != configured_ip, not d.get("model"), d["ip"]))
    return results


def lookup_tv_by_ip(ip: str) -> dict[str, Any]:
    """Probes a single TV IP for Samsung metadata and resolves its MAC via ARP."""
    ip = ip.strip()
    if not ip:
        raise ValueError("IP address is required.")

    info = probe_samsung_tv(ip, arp_map=None, has_upnp=False, timeout=2.5)
    if info:
        return info

    arp_map = get_arp_table(ip)
    mac = arp_map.get(ip, "")
    return {
        "ip": ip,
        "mac": mac,
        "arp_mac": mac,
        "wifi_mac": "",
        "name": "",
        "model": "",
        "power_state": "offline",
        "network_type": "",
        "has_upnp": False,
        "reachable": False,
        "error": "TV did not respond on port 8001 (it may be in standby/off or unreachable).",
    }


# ================= PRAYER TIMING SOURCES =================
def _parse_hhmm(time_str: str, target_date: datetime.datetime, tz: ZoneInfo) -> datetime.datetime:
    m = re.search(r"(\d{1,2}):(\d{2})", str(time_str))
    if not m:
        raise ValueError(f"Could not parse prayer time '{time_str}'")
    hour, minute = int(m.group(1)), int(m.group(2))
    return datetime.datetime(
        target_date.year, target_date.month, target_date.day, hour, minute, tzinfo=tz
    )


def _calculate_adhanpy(cfg: dict[str, Any], target_date: datetime.datetime) -> dict[str, datetime.datetime]:
    tz = ZoneInfo(cfg["timezone"])
    method_name = cfg.get("calculation_method", "UMM_AL_QURA")
    method_enum = getattr(CalculationMethod, method_name, CalculationMethod.UMM_AL_QURA)
    params = CalculationParameters(method=method_enum)
    params.madhab = Madhab.HANAFI if cfg.get("madhab") == "HANAFI" else Madhab.SHAFI

    pt = PrayerTimes(
        (float(cfg["latitude"]), float(cfg["longitude"])),
        target_date,
        calculation_parameters=params,
        time_zone=tz,
    )
    return {
        "Fajr": pt.fajr,
        "Dhuhr": pt.dhuhr,
        "Asr": pt.asr,
        "Maghrib": pt.maghrib,
        "Isha": pt.isha,
    }


HIJRI_MONTHS_EN = (
    "Muharram", "Safar", "Rabi al-Awwal", "Rabi al-Thani",
    "Jumada al-Awwal", "Jumada al-Thani", "Rajab", "Shaban",
    "Ramadan", "Shawwal", "Dhul Qadah", "Dhul Hijjah",
)
HIJRI_MONTHS_AR = (
    "محرم", "صفر", "ربيع الأول", "ربيع الآخر",
    "جمادى الأولى", "جمادى الآخرة", "رجب", "شعبان",
    "رمضان", "شوال", "ذو القعدة", "ذو الحجة",
)


def compute_hijri_date(d: datetime.date) -> dict[str, str]:
    """Computes approximate Islamic (Hijri) date locally using the Kuwaiti/tabular algorithm."""
    jd = (
        int((1461 * (d.year + 4800 + int((d.month - 14) / 12))) / 4)
        + int((367 * (d.month - 2 - 12 * int((d.month - 14) / 12))) / 12)
        - int((3 * int((d.year + 4900 + int((d.month - 14) / 12)) / 100)) / 4)
        + d.day
        - 32075
    )
    l = jd - 1948440 + 10632
    n = int((l - 1) / 10631)
    l = l - 10631 * n + 354
    j = (int((10985 - l) / 5316)) * (int((50 * l) / 17719)) + (int(l / 5670)) * (int((43 * l) / 15238))
    l = l - (int((30 - j) / 15)) * (int((17719 * j) / 50)) - (int(j / 16)) * (int((15238 * j) / 43)) + 29
    month = int((24 * l) / 709)
    day = l - int((709 * month) / 24)
    year = 30 * n + j - 30
    idx = max(0, min(11, month - 1))
    return {
        "en": f"{day} {HIJRI_MONTHS_EN[idx]} {year} AH",
        "ar": f"{day} {HIJRI_MONTHS_AR[idx]} {year} هـ",
    }


def _fetch_aladhan(cfg: dict[str, Any], target_date: datetime.datetime, by_city: bool = False) -> dict[str, datetime.datetime]:
    global _hijri_date_cache
    tz = ZoneInfo(cfg["timezone"])
    date_str = target_date.strftime("%d-%m-%Y")
    school = 1 if cfg.get("madhab") == "HANAFI" else 0
    method_id = int(cfg.get("aladhan_method", 4))

    if by_city:
        url = f"https://api.aladhan.com/v1/timingsByCity/{date_str}"
        params = {
            "city": cfg.get("aladhan_city", "Makkah"),
            "country": cfg.get("aladhan_country", "Saudi Arabia"),
            "method": method_id,
            "school": school,
        }
    else:
        url = f"https://api.aladhan.com/v1/timings/{date_str}"
        params = {
            "latitude": float(cfg["latitude"]),
            "longitude": float(cfg["longitude"]),
            "method": method_id,
            "school": school,
        }

    resp = requests.get(url, params=params, timeout=6)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") != 200 or "data" not in payload:
        raise RuntimeError(f"Unexpected AlAdhan API response: {payload.get('status')}")

    hijri = payload["data"].get("date", {}).get("hijri")
    if hijri and hijri.get("day") and hijri.get("year"):
        m_en = (hijri.get("month") or {}).get("en", "")
        m_ar = (hijri.get("month") or {}).get("ar", "")
        _hijri_date_cache = {
            "en": f"{hijri['day']} {m_en} {hijri['year']} AH".strip(),
            "ar": f"{hijri['day']} {m_ar} {hijri['year']} هـ".strip(),
        }

    timings = payload["data"]["timings"]
    return {name: _parse_hhmm(timings[name], target_date, tz) for name in PRAYER_NAMES}


def calculate_prayers_for_date(
    cfg: dict[str, Any],
    target_date: datetime.datetime,
    notify_on_fallback: bool = True,
) -> tuple[dict[str, datetime.datetime], str]:
    """Computes prayer times from the configured source with offline fallback."""
    tz = ZoneInfo(cfg["timezone"])
    source = cfg.get("prayer_source", "adhanpy")

    if source == "manual":
        manual = cfg.get("manual_times", {})
        prayers = {name: _parse_hhmm(manual[name], target_date, tz) for name in PRAYER_NAMES}
        return prayers, "Manual Fixed Times"

    if source in ("aladhan", "aladhan_city"):
        by_city = source == "aladhan_city"
        try:
            prayers = _fetch_aladhan(cfg, target_date, by_city=by_city)
            method_label = next(
                (m["label"] for m in ALADHAN_METHODS if m["id"] == cfg.get("aladhan_method")),
                f"Method {cfg.get('aladhan_method')}",
            )
            mode = f"{cfg.get('aladhan_city')}, {cfg.get('aladhan_country')}" if by_city else "Coordinates"
            return prayers, f"AlAdhan Online ({mode} · {method_label})"
        except Exception as e:
            logger.warning(f"[-] Online AlAdhan fetch failed ({e}); falling back to offline adhanpy.")
            if notify_on_fallback:
                notification_manager.notify(
                    event_type="errors",
                    title="Prayer Source Fallback",
                    message=f"AlAdhan API unavailable ({e}). Using offline adhanpy times.",
                    level="warning",
                )
            return _calculate_adhanpy(cfg, target_date), "Offline Fallback (adhanpy)"

    method_label = next(
        (m["label"] for m in ADHANPY_METHODS if m["id"] == cfg.get("calculation_method")),
        cfg.get("calculation_method", "UMM_AL_QURA"),
    )
    return _calculate_adhanpy(cfg, target_date), f"Offline (adhanpy · {method_label})"


# ================= LOGGING & ISSUE DIAGNOSTICS =================
def _redact_sensitive_text(text: str) -> str:
    """Scrubs local IPs, MAC addresses, and webhook URLs from logs before sharing."""
    if not text:
        return ""
    out = text
    cfg = config_manager.get_all()

    # Redact exact configured secrets first
    webhook_url = (cfg.get("notifications") or {}).get("webhook_url", "")
    if webhook_url:
        out = out.replace(webhook_url, "<REDACTED_WEBHOOK>")
        # Also redact the final topic/token segment if webhook is ntfy/discord
        tail = webhook_url.rstrip("/").split("/")[-1]
        if len(tail) >= 6:
            out = out.replace(tail, "<REDACTED_TOPIC>")

    for key in ("tv_ip", "tv_mac"):
        val = str(cfg.get(key) or "").strip()
        if val:
            out = re.sub(re.escape(val), "<REDACTED_MAC>" if "mac" in key else "<REDACTED_IP>", out, flags=re.IGNORECASE)

    for tv in cfg.get("tvs") or []:
        if isinstance(tv, dict):
            for key in ("ip", "mac"):
                val = str(tv.get(key) or "").strip()
                if val:
                    out = re.sub(
                        re.escape(val),
                        "<REDACTED_MAC>" if key == "mac" else "<REDACTED_IP>",
                        out,
                        flags=re.IGNORECASE,
                    )

    # Generic regex redaction for webhook URLs, MACs, and private/LAN/Tailscale IPv4s
    out = re.sub(
        r"https?://[^\s\"'<>]+(?:ntfy\.sh|discord\.com/api/webhooks|hooks\.slack\.com|webhook)[^\s\"'<>]*",
        "<REDACTED_WEBHOOK>",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b", "<REDACTED_MAC>", out)
    out = re.sub(
        r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b",
        "<REDACTED_IP>",
        out,
    )
    return out


def read_log_tail(max_lines: int = 150) -> tuple[list[str], int]:
    """Returns the last N lines of athan_caster.log and total file size in bytes."""
    if not os.path.isfile(LOG_FILE):
        return [], 0
    total_bytes = os.path.getsize(LOG_FILE)
    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
        tail = list(collections.deque((line.rstrip("\r\n") for line in f), maxlen=max_lines))
    return tail, total_bytes


def build_github_issue_diagnostics() -> dict[str, Any]:
    """Builds sanitized system metadata, redacted log excerpt, and a pre-filled GitHub issue URL."""
    cfg = config_manager.get_all()
    active_media, _ = resolve_media_file()
    media_ext = os.path.splitext(active_media)[1].lower() or "unknown"
    notif_cfg = cfg.get("notifications") or {}
    channels = notif_cfg.get("channels") or {}
    tvs = cfg.get("tvs") or []

    sys_info = {
        "app_version": APP_VERSION,
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "prayer_source": cfg.get("prayer_source", "adhanpy"),
        "media_format": media_ext,
        "fajr_media_configured": bool(cfg.get("fajr_media_filename")),
        "configured_tvs": max(1, len(tvs)),
        "wake_on_lan": bool(cfg.get("wake_on_lan", True)),
        "turn_off_if_woken": bool(cfg.get("turn_off_if_woken", True)),
        "webhook_enabled": bool(channels.get("webhook", False)),
        "webhook_format": notif_cfg.get("webhook_format", "ntfy"),
        "tray_available": TRAY_AVAILABLE,
    }

    tail_lines, total_bytes = read_log_tail(35)
    redacted_log = _redact_sensitive_text("\n".join(tail_lines))
    if len(redacted_log) > 2500:
        redacted_log = "... (truncated)\n" + redacted_log[-2500:]

    sys_lines = "\n".join(f"- **{k.replace('_', ' ').title()}:** `{v}`" for k, v in sys_info.items())
    body = (
        "### Describe the bug\n"
        "A clear and concise description of what happened.\n\n"
        "### Steps to reproduce\n"
        "1. \n2. \n\n"
        "### System Information\n"
        f"{sys_lines}\n\n"
        "### Recent Logs (Auto-Redacted)\n"
        "```log\n"
        f"{redacted_log or '(no log entries yet)'}\n"
        "```\n\n"
        "> *Tip: If more history is helpful, click **Download Redacted Log** in the dashboard and drag-and-drop the file here.*\n"
    )

    query = urllib.parse.urlencode({
        "template": "bug_report.md",
        "title": "[Bug] ",
        "body": body,
    })
    issue_url = f"{GITHUB_REPO_URL}/issues/new?{query}"

    return {
        "issue_url": issue_url,
        "system_info": sys_info,
        "log_size_kb": round(total_bytes / 1024.0, 1),
        "body": body,
    }


# ================= HTTP HANDLER (DLNA STREAMING & DASHBOARD) =================
class DLNARangeRequestHandler(SimpleHTTPRequestHandler):
    """Handles DLNA HTTP 206 Byte-Range streaming, the Web Dashboard, and REST API."""
    range: tuple[int, int] | None = None

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)

        # 1. Save Configuration
        if url.path == "/api/config":
            try:
                body = self._read_json_body()
                updated, changed, restart_required = config_manager.validate_and_update(body)
                if "tv_ip" in changed or "tvs" in changed:
                    with _upnp_cache_lock:
                        _cached_upnp_devices.clear()

                reschedule_keys = {
                    "latitude", "longitude", "timezone", "prayer_source",
                    "calculation_method", "madhab", "aladhan_method",
                    "aladhan_city", "aladhan_country", "manual_times",
                    "prayer_offsets_min", "prayer_enabled", "prayer_wake_on_lan",
                    "athan_volumes", "athan_default_volume", "notifications",
                }
                if any(k in reschedule_keys for k in changed):
                    schedule_daily_prayers()

                update_tray_icon()
                msg = "Configuration saved"
                if restart_required:
                    msg += " (HTTP port changed — restart daemon to apply port)"
                self._send_json({
                    "success": True,
                    "message": msg,
                    "restart_required": restart_required,
                    "changed": changed,
                    "config": updated,
                })
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=400)
            return

        # 2. Preview Prayer Times (without saving)
        if url.path == "/api/prayers/preview":
            try:
                body = self._read_json_body()
                merged = _deep_merge(config_manager.get_all(), body)
                candidate = ConfigManager.validate_candidate(merged)
                tz = ZoneInfo(candidate["timezone"])
                now = datetime.datetime.now(tz)
                raw_prayers, source_label = calculate_prayers_for_date(
                    candidate, now, notify_on_fallback=False
                )
                offsets = candidate["prayer_offsets_min"]
                preview_list = []
                for name in PRAYER_NAMES:
                    offset_min = offsets.get(name, 0)
                    adj = raw_prayers[name] + datetime.timedelta(minutes=offset_min)
                    preview_list.append({
                        "name": name,
                        "time": adj.strftime("%H:%M"),
                        "offset": offset_min,
                    })
                self._send_json({
                    "success": True,
                    "source_label": source_label,
                    "date": str(now.date()),
                    "prayers": preview_list,
                })
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=400)
            return

        # 3. Clear Notification Feed
        if url.path == "/api/notifications/clear":
            notification_manager.clear()
            self._send_json({"success": True, "message": "Notifications cleared"})
            return

        # 3b. Stop Active Athan Playback
        if url.path == "/api/playback/stop":
            stopped = stop_active_athan()
            self._send_json({
                "success": True,
                "stopped": stopped,
                "message": "Stopping Athan and restoring TV..." if stopped else "No active Athan playback.",
            })
            return

        # 3c. Media File Upload (raw binary stream, restricted to audio/video extensions)
        if url.path == "/api/media/upload":
            params = urllib.parse.parse_qs(url.query)
            raw_name = params.get("filename", [""])[0].strip()
            try:
                content_len = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                content_len = 0

            def _reject_upload(msg: str, status: int = 400):
                # Drain small unread request bodies so clients on Windows receive the JSON error cleanly
                if 0 < content_len <= 2 * 1024 * 1024:
                    try:
                        self.rfile.read(content_len)
                    except Exception:
                        pass
                self._send_json({"success": False, "error": msg}, status=status)

            if not raw_name or "/" in raw_name or "\\" in raw_name or ".." in raw_name:
                _reject_upload("Invalid filename.", status=400)
                return

            clean_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.basename(raw_name)).strip(". ")
            ext = os.path.splitext(clean_name)[1].lower()
            if not clean_name or ext not in MEDIA_EXTENSIONS:
                _reject_upload(f"Only {', '.join(MEDIA_EXTENSIONS)} files are allowed.", status=400)
                return

            if content_len <= 0:
                _reject_upload("Empty upload body.", status=400)
                return
            if content_len > MAX_UPLOAD_BYTES:
                _reject_upload("File exceeds 150 MB limit.", status=413)
                return

            dest_path = os.path.abspath(os.path.join(BASE_DIR, clean_name))
            if os.path.dirname(dest_path) != os.path.abspath(BASE_DIR):
                _reject_upload("Invalid filename.", status=400)
                return

            tmp_path = dest_path + ".upload.tmp"
            remaining = content_len
            try:
                with open(tmp_path, "wb") as out_f:
                    while remaining > 0:
                        chunk = self.rfile.read(min(64 * 1024, remaining))
                        if not chunk:
                            break
                        out_f.write(chunk)
                        remaining -= len(chunk)
                if remaining != 0:
                    raise IOError("Incomplete upload received.")
                os.replace(tmp_path, dest_path)
                size_kb = os.path.getsize(dest_path) // 1024
                logger.info(f"[+] Uploaded media file: {clean_name} ({size_kb} KB)")
                self._send_json({
                    "success": True,
                    "filename": clean_name,
                    "size_kb": size_kb,
                    "available_media_files": list_media_files(),
                    "message": f"Uploaded {clean_name} ({size_kb} KB)",
                })
            except Exception as e:
                try:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                except OSError:
                    pass
                self._send_json({"success": False, "error": f"Upload failed: {e}"}, status=500)
            return

        # 3d. Delete Unused Media File
        if url.path == "/api/media/delete":
            params = urllib.parse.parse_qs(url.query)
            raw_name = params.get("filename", [""])[0]
            clean_name = os.path.basename(raw_name.strip())
            ext = os.path.splitext(clean_name)[1].lower()
            if not clean_name or ext not in MEDIA_EXTENSIONS:
                self._send_json({"success": False, "error": "Invalid media filename."}, status=400)
                return
            if clean_name in get_allowed_media_filenames():
                self._send_json(
                    {"success": False, "error": "Cannot delete a currently active Athan media file."},
                    status=400,
                )
                return
            target_path = os.path.abspath(os.path.join(BASE_DIR, clean_name))
            if os.path.dirname(target_path) != os.path.abspath(BASE_DIR) or not os.path.isfile(target_path):
                self._send_json({"success": False, "error": "Media file not found."}, status=404)
                return
            try:
                os.remove(target_path)
                logger.info(f"[+] Deleted unused media file: {clean_name}")
                self._send_json({
                    "success": True,
                    "available_media_files": list_media_files(),
                    "message": f"Deleted {clean_name}",
                })
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 4. Service Control (Restart / Shutdown)
        if url.path == "/api/service":
            params = urllib.parse.parse_qs(url.query)
            action = (params.get("action", [""])[0] or "").strip().lower()
            if not action:
                try:
                    body = self._read_json_body()
                    action = str(body.get("action", "")).strip().lower()
                except Exception:
                    action = ""

            if action not in ("restart", "shutdown"):
                self._send_json({"success": False, "error": "Action must be 'restart' or 'shutdown'."}, status=400)
                return

            target_port = config_manager.get("http_port", 8089)
            msg = "Restarting Athan Caster..." if action == "restart" else "Shutting down Athan Caster..."
            self._send_json({
                "success": True,
                "action": action,
                "port": target_port,
                "message": msg,
            })
            threading.Thread(target=perform_service_action, args=(action, 0.4), daemon=True).start()
            return

        # 5. Allow POST for /api/dnd and /api/test as well
        if url.path in ("/api/dnd", "/api/test"):
            self._handle_action_route(url)
            return

        self.send_error(404, "Endpoint Not Found")

    def _handle_action_route(self, url: urllib.parse.ParseResult):
        params = urllib.parse.parse_qs(url.query)
        action = params.get("action", [""])[0]

        if url.path == "/api/dnd":
            msg = "No change"
            if action == "pause":
                hours = float(params.get("hours", [1])[0])
                msg = dnd_manager.pause_hours(hours)
            elif action == "skip_next":
                msg = dnd_manager.set_skip_next()
            elif action == "resume":
                msg = dnd_manager.resume()
            self._send_json({"success": True, "message": msg})
            return

        if url.path == "/api/test":
            msg = "Action unknown"
            extra = {}
            tv_id = (params.get("tv_id", [""])[0] or "").strip() or None
            tvs = get_configured_tvs()
            selected_tv = next((t for t in tvs if t.get("id") == tv_id), None) if tv_id else None

            if action == "cast":
                threading.Thread(target=trigger_athan, args=("Web Test", tv_id), daemon=True).start()
                target_label = selected_tv["name"] if selected_tv else ("all enabled TVs" if len(tvs) > 1 else "TV")
                msg = f"Triggered test cast to {target_label}"
            elif action == "wake":
                if selected_tv:
                    targets = [selected_tv]
                else:
                    targets = [t for t in tvs if t.get("enabled", True)] or tvs[:1]
                sent_macs = []
                for t in targets:
                    if t.get("mac"):
                        threading.Thread(
                            target=send_wake_on_lan,
                            args=(t["mac"], 8, t.get("ip")),
                            daemon=True,
                        ).start()
                        sent_macs.append(f"{t.get('name', 'TV')} ({t['mac']})")
                msg = f"Sent WoL burst to {', '.join(sent_macs)}" if sent_macs else "No MAC address configured"
            elif action == "volume":
                threading.Thread(target=test_volume_upnp, args=(tv_id,), daemon=True).start()
                msg = f"Adjusting volume via UPnP ({selected_tv['name']})" if selected_tv else "Adjusting TV volume via UPnP"
            elif action == "notify":
                entry = notification_manager.notify(
                    event_type="athan_started",
                    title="Test Notification",
                    message="Athan Caster notifications are working properly.",
                    level="info",
                    force=True,
                    sync_webhook=True,
                )
                if entry:
                    delivery = entry.get("delivery", {})
                    extra["delivery"] = delivery
                    wh = delivery.get("webhook", "disabled")
                    if wh == "disabled":
                        msg = "Test alert sent to feed & browser"
                    else:
                        msg = f"Test alert sent (Webhook: {wh})"
                else:
                    msg = "Notification skipped"
            self._send_json({"success": True, "message": msg, **extra})
            return

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)

        # 1. Web Dashboard
        if url.path in ("/", "/dashboard"):
            try:
                with open(DASHBOARD_FILE, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(content)
            except FileNotFoundError:
                self.send_error(500, "dashboard.html not found")
            return

        # 1a. Suppress favicon 404 console errors
        if url.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        # 1b. Service Worker for Web Push / Android Notifications (on HTTPS / localhost)
        if url.path == "/sw.js":
            sw_code = (
                "self.addEventListener('install', () => self.skipWaiting());\n"
                "self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));\n"
                "self.addEventListener('notificationclick', (e) => {\n"
                "  e.notification.close();\n"
                "  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((list) => {\n"
                "    if (list.length) return list[0].focus();\n"
                "    return self.clients.openWindow('/');\n"
                "  }));\n"
                "});\n"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(sw_code)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(sw_code)
            return

        # 2. REST API Status
        if url.path == "/api/status":
            cfg = config_manager.get_all()
            tz = config_manager.get_timezone()
            now = datetime.datetime.now(tz)
            schedule_list = []
            next_found = False

            volumes = cfg.get("athan_volumes", {})
            default_vol = cfg.get("athan_default_volume", 6)
            offsets = cfg.get("prayer_offsets_min", {})
            enabled_map = cfg.get("prayer_enabled", {})
            wol_map = cfg.get("prayer_wake_on_lan", {})
            global_wol = cfg.get("wake_on_lan", True)

            next_prayer_info = None
            first_enabled_today = None

            for name, dt in _today_schedule_cache.items():
                is_enabled = enabled_map.get(name, True)
                passed = dt <= now
                is_next = False
                if is_enabled and first_enabled_today is None:
                    first_enabled_today = (name, dt)
                if is_enabled and not passed and not next_found:
                    is_next = True
                    next_found = True
                    next_prayer_info = {
                        "name": name,
                        "time": dt.strftime("%H:%M"),
                        "epoch_ms": int(dt.timestamp() * 1000),
                        "tomorrow": False,
                    }
                schedule_list.append({
                    "name": name,
                    "time": dt.strftime("%H:%M"),
                    "passed": passed,
                    "is_next": is_next,
                    "enabled": is_enabled,
                    "wake_on_lan": bool(global_wol and wol_map.get(name, True)),
                    "volume": volumes.get(name, default_vol),
                    "offset": offsets.get(name, 0),
                })

            if next_prayer_info is None and first_enabled_today is not None:
                n_name, n_dt = first_enabled_today
                tomorrow_dt = n_dt + datetime.timedelta(days=1)
                next_prayer_info = {
                    "name": n_name,
                    "time": tomorrow_dt.strftime("%H:%M"),
                    "epoch_ms": int(tomorrow_dt.timestamp() * 1000),
                    "tomorrow": True,
                }

            tvs_cfg = get_configured_tvs(cfg)

            def _probe_tv_status(tv_item: dict[str, Any]) -> dict[str, Any]:
                t_ip = tv_item.get("ip", "")
                p_state = get_tv_power_state(timeout=0.45, tv_ip=t_ip)
                online = p_state == "on" or (p_state == "offline" and is_tv_online(0.3, tv_ip=t_ip))
                return {
                    "id": tv_item.get("id", "tv-1"),
                    "name": tv_item.get("name", "Primary TV"),
                    "ip": t_ip,
                    "enabled": bool(tv_item.get("enabled", True)),
                    "power_state": p_state,
                    "online": online,
                }

            if len(tvs_cfg) == 1:
                tv_statuses = [_probe_tv_status(tvs_cfg[0])]
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(tvs_cfg))) as pool:
                    tv_statuses = list(pool.map(_probe_tv_status, tvs_cfg))

            power_state = tv_statuses[0]["power_state"]
            tv_online = tv_statuses[0]["online"]
            active_media, _ = resolve_media_file()
            hijri = _hijri_date_cache or compute_hijri_date(now.date())

            self._send_json({
                "dnd": dnd_manager.get_status_dict(),
                "tv_online": tv_online,
                "tv_power_state": power_state,
                "tvs": tv_statuses,
                "now": now.strftime("%H:%M:%S"),
                "date": str(now.date()),
                "hijri_date": hijri,
                "server_epoch_ms": int(time.time() * 1000),
                "next_prayer": next_prayer_info,
                "playback": get_playback_state(),
                "active_source_label": _active_source_label,
                "active_media": active_media,
                "fajr_media": cfg.get("fajr_media_filename", ""),
                "prayers": schedule_list,
                "latest_notification_id": notification_manager.get_latest_id(),
                "notifications": notification_manager.get_recent(20),
            })
            return

        # 3. REST API Config & Metadata
        if url.path == "/api/config":
            self._send_json({
                "config": config_manager.get_all(),
                "meta": {
                    "available_media_files": list_media_files(),
                    "adhanpy_methods": ADHANPY_METHODS,
                    "aladhan_methods": ALADHAN_METHODS,
                    "madhabs": [
                        {"id": "SHAFI", "label": "Shafi / Maliki / Hanbali (Standard)"},
                        {"id": "HANAFI", "label": "Hanafi (Later Asr)"},
                    ],
                    "prayer_names": list(PRAYER_NAMES),
                    "local_ip": get_local_ip(),
                    "tray_available": TRAY_AVAILABLE,
                },
            })
            return

        # 4. TV Discovery & Lookup
        if url.path == "/api/tv/discover":
            try:
                devices = discover_samsung_tvs()
                self._send_json({"success": True, "devices": devices})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        if url.path == "/api/tv/lookup":
            params = urllib.parse.parse_qs(url.query)
            ip = params.get("ip", [""])[0]
            try:
                device = lookup_tv_by_ip(ip)
                self._send_json({"success": True, "device": device})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=400)
            return

        # 5. Notifications Feed
        if url.path == "/api/notifications":
            params = urllib.parse.parse_qs(url.query)
            try:
                since = int(params.get("since", ["0"])[0])
            except ValueError:
                since = 0
            items = notification_manager.get_since(since) if since > 0 else notification_manager.get_recent(25)
            self._send_json({
                "notifications": items,
                "latest_id": notification_manager.get_latest_id(),
            })
            return

        # 5b. In-App Log Viewer
        if url.path == "/api/logs":
            params = urllib.parse.parse_qs(url.query)
            try:
                max_lines = int(params.get("lines", ["150"])[0])
            except ValueError:
                max_lines = 150
            max_lines = max(10, min(500, max_lines))
            lines, total_bytes = read_log_tail(max_lines)
            self._send_json({
                "success": True,
                "lines": lines,
                "count": len(lines),
                "total_size_kb": round(total_bytes / 1024.0, 1),
                "log_file": os.path.basename(LOG_FILE),
            })
            return

        # 5c. Download Full (or Redacted) Log File
        if url.path == "/api/logs/download":
            params = urllib.parse.parse_qs(url.query)
            redacted = params.get("redacted", ["0"])[0].lower() in ("1", "true", "yes")
            if os.path.isfile(LOG_FILE):
                with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
                    content_text = f.read()
            else:
                content_text = "(Log file has not been created yet.)\n"
            if redacted:
                content_text = _redact_sensitive_text(content_text)
            payload = content_text.encode("utf-8")
            dl_name = "athan_caster_redacted.log" if redacted else "athan_caster.log"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{dl_name}"')
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(payload)
            return

        # 5d. GitHub Issue Diagnostics Builder
        if url.path == "/api/diagnostics/issue":
            diag = build_github_issue_diagnostics()
            self._send_json({"success": True, **diag})
            return

        # 6. DND & Test Actions
        if url.path in ("/api/dnd", "/api/test"):
            self._handle_action_route(url)
            return

        # 7. Media Streaming (DLNA Byte-Range) — strictly allow only configured active media files
        requested_filename = os.path.basename(urllib.parse.unquote(url.path).strip("/"))
        if requested_filename not in get_allowed_media_filenames():
            self.send_error(404, "File Not Found")
            return

        return super().do_GET()

    def send_head(self):
        url = urllib.parse.urlparse(self.path)
        requested_filename = os.path.basename(urllib.parse.unquote(url.path).strip("/"))
        if requested_filename not in get_allowed_media_filenames():
            self.send_error(404, "File Not Found")
            return None

        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            self.send_error(404, "File Not Found")
            return None

        file_size = os.path.getsize(path)
        range_header = self.headers.get("Range")
        self.range = None

        if range_header:
            match = re.search(r"bytes=(\d+)-(\d*)", range_header)
            if match:
                start = int(match.group(1))
                end = int(match.group(2)) if match.group(2) else file_size - 1
                if start >= file_size or start > end:
                    self.send_response(416, "Requested Range Not Satisfiable")
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return None
                end = min(end, file_size - 1)
                self.range = (start, end)

        f = open(path, "rb")
        ext = os.path.splitext(path)[1].lower()
        if ext == ".mp3":
            ctype = "audio/mpeg"
        elif ext in (".m4a", ".aac"):
            ctype = "audio/mp4"
        elif ext == ".wav":
            ctype = "audio/wav"
        else:
            ctype = self.guess_type(path) or "video/mp4"

        if self.range is not None:
            start, end = self.range
            length = end - start + 1
            self.send_response(206, "Partial Content")
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
        else:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(file_size))

        self.send_header("transferMode.dlna.org", "Streaming")
        self.send_header(
            "contentFeatures.dlna.org",
            "DLNA.ORG_OP=01;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000",
        )
        self.send_header("Connection", "close")
        self.end_headers()
        return f

    def copyfile(self, source: BinaryIO, outputfile):
        """Streams only the requested byte range and suppresses normal DLNA disconnects."""
        try:
            byte_range = self.range
            if byte_range is not None:
                start, end = byte_range
                source.seek(start)
                remaining = end - start + 1
                bufsize = 64 * 1024
                while remaining > 0:
                    chunk = source.read(min(bufsize, remaining))
                    if not chunk:
                        break
                    outputfile.write(chunk)
                    remaining -= len(chunk)
            else:
                super().copyfile(source, outputfile)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass

    def log_message(self, format, *args):
        logger.debug(f"[HTTP] {self.address_string()} -> {format % args}")


def perform_service_action(action: str, delay_sec: float = 0.4) -> None:
    """Cleanly stops tray/HTTP server and either exits or spawns a fresh daemon instance."""
    global _tray_icon_instance, _http_server
    logger.info(f"[*] Service action requested: {action}")
    if delay_sec > 0:
        time.sleep(delay_sec)

    if _tray_icon_instance is not None:
        try:
            _tray_icon_instance.stop()
        except Exception:
            pass

    if _http_server is not None:
        try:
            _http_server.shutdown()
        except Exception:
            pass
        try:
            _http_server.server_close()
        except Exception:
            pass

    if action == "restart":
        cmd = [sys.executable, os.path.abspath(__file__), *_startup_args]
        try:
            if os.name == "nt":
                flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                if sys.executable.lower().endswith("pythonw.exe"):
                    flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
                subprocess.Popen(cmd, cwd=BASE_DIR, creationflags=flags, close_fds=True)
            else:
                subprocess.Popen(cmd, cwd=BASE_DIR, start_new_session=True, close_fds=True)
            logger.info("[+] Spawned restarted Athan Caster process.")
        except Exception as e:
            logger.error(f"[-] Failed to spawn restarted process: {e}")

    os._exit(0)


def start_media_server(directory: str, port: int):
    """Runs the multi-threaded background HTTP server hosting media & Web Dashboard."""
    global _http_server
    ThreadingHTTPServer.allow_reuse_address = True
    handler = partial(DLNARangeRequestHandler, directory=directory)
    server = None
    last_err = None
    for _ in range(10):
        try:
            server = ThreadingHTTPServer(("0.0.0.0", port), handler)
            break
        except OSError as e:
            last_err = e
            time.sleep(0.5)
    if server is None:
        raise last_err

    _http_server = server
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    local_ip = get_local_ip()
    active_media_name, _ = resolve_media_file()
    logger.info(f"[+] Control Dashboard: http://{local_ip}:{port}/")
    logger.info(f"[+] Media Stream URL: http://{local_ip}:{port}/{urllib.parse.quote(active_media_name)}")
    return server


# ================= PLAYBACK & RESTORATION =================
def turn_off_tv(
    max_attempts: int = 3,
    tv_ip: str | None = None,
    token_file: str | None = None,
    tv_label: str = "TV",
) -> bool:
    """Turns a TV off to standby and verifies that PowerState is no longer 'on'."""
    for attempt in range(1, max_attempts + 1):
        power_state = get_tv_power_state(tv_ip=tv_ip)
        if power_state != "on":
            logger.info(f"[+] [{tv_label}] Confirmed TV is in standby/offline (PowerState: {power_state}).")
            return True

        logger.info(f"[*] [{tv_label}] Turning TV off back to standby (attempt {attempt}/{max_attempts})...")
        try:
            tv = get_tv_ws(tv_ip=tv_ip, token_file=token_file)
            tv.send_key("KEY_POWER")
            try:
                tv.close()
            except Exception:
                pass
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] WebSocket KEY_POWER attempt {attempt} failed: {e}")

        time.sleep(3.5)

    final_state = get_tv_power_state(tv_ip=tv_ip)
    if final_state != "on":
        logger.info(f"[+] [{tv_label}] Confirmed TV is in standby/offline (PowerState: {final_state}).")
        return True

    logger.warning(f"[-] [{tv_label}] TV still reports PowerState='{final_state}' after {max_attempts} power-off attempts.")
    return False


def wait_for_completion_and_restore(
    av_transport,
    rendering_control=None,
    original_volume=None,
    original_mute=None,
    target_volume=None,
    was_tv_sleeping=False,
    prayer_name="Prayer",
    tv_cfg: dict[str, Any] | None = None,
    is_primary: bool = True,
):
    """Polls UPnP transport state for a single TV; applies volume on PLAYING, then restores state."""
    cfg = config_manager.get_all()
    tv_item = tv_cfg or get_configured_tvs(cfg)[0]
    tv_ip = tv_item["ip"]
    tv_label = tv_item.get("name") or "TV"
    token_file = get_tv_token_file(tv_item, is_primary=is_primary)

    max_duration = cfg.get("max_athan_duration_sec", 240)
    restore_volume = cfg.get("restore_volume", True)
    restore_mute = cfg.get("restore_mute", True)
    turn_off_if_woken = bool(tv_item.get("turn_off_if_woken", cfg.get("turn_off_if_woken", True)))
    fallback_hdmi_key = tv_item.get("fallback_hdmi_key") or ""
    auto_resume = cfg.get("auto_resume_playback", False)

    volume_changed = False
    mute_changed = False

    logger.info(f"[*] [{tv_label}] Monitoring Athan playback status...")
    start_time = time.time()
    playback_started = False

    while (time.time() - start_time) < max_duration:
        if _stop_playback_event.is_set():
            logger.info(f"[*] [{tv_label}] Stop requested by user during {prayer_name} Athan.")
            break
        try:
            info = av_transport.GetTransportInfo(InstanceID=0)
            state = info.get("CurrentTransportState", "")

            if state == "PLAYING" and not playback_started:
                playback_started = True
                if rendering_control:
                    if target_volume is not None:
                        try:
                            rendering_control.SetVolume(
                                InstanceID=0, Channel="Master", DesiredVolume=target_volume
                            )
                            volume_changed = True
                            logger.info(
                                f"[+] [{tv_label}] Playback started; set volume to {target_volume} (profile: {prayer_name})."
                            )
                        except Exception as e:
                            logger.warning(f"[-] [{tv_label}] RenderingControl volume adjustment failed: {e}")

                    if original_mute == 1:
                        try:
                            logger.info(f"[+] [{tv_label}] TV was muted; unmuting for Athan...")
                            rendering_control.SetMute(InstanceID=0, Channel="Master", DesiredMute=0)
                            mute_changed = True
                        except Exception as e:
                            logger.warning(f"[-] [{tv_label}] RenderingControl unmute failed: {e}")

            elif playback_started and state in ("STOPPED", "NO_MEDIA_PRESENT"):
                logger.info(f"[+] [{tv_label}] Athan finished (UPnP State: {state}).")
                break
        except Exception as e:
            logger.warning(f"[!] [{tv_label}] Error polling UPnP state: {e}")
            with _upnp_cache_lock:
                _cached_upnp_devices.pop(tv_ip, None)
            break

        if _stop_playback_event.wait(0.3 if not playback_started else 1.0):
            logger.info(f"[*] [{tv_label}] Stop requested by user during {prayer_name} Athan.")
            break
    else:
        logger.info(f"[!] [{tv_label}] Reached safety timeout. Proceeding to restore TV state.")

    try:
        av_transport.Stop(InstanceID=0)
    except Exception:
        pass

    # 1. Restore Volume
    if volume_changed and rendering_control and original_volume is not None and restore_volume:
        try:
            logger.info(f"[*] [{tv_label}] Restoring TV volume to {original_volume}...")
            rendering_control.SetVolume(InstanceID=0, Channel="Master", DesiredVolume=original_volume)
            logger.info(f"[+] [{tv_label}] TV volume restored to {original_volume}.")
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] Failed to restore volume: {e}")

    # 2. Restore Mute State
    if mute_changed and rendering_control and original_mute == 1 and restore_mute:
        try:
            logger.info(f"[*] [{tv_label}] Restoring prior TV mute state (Muted)...")
            rendering_control.SetMute(InstanceID=0, Channel="Master", DesiredMute=1)
            logger.info(f"[+] [{tv_label}] Prior mute state restored.")
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] Failed to restore mute state: {e}")

    # 3. Handle TV Standby or App Restoration
    if was_tv_sleeping and turn_off_if_woken:
        logger.info(f"[*] [{tv_label}] TV was in standby before Athan; putting TV back to standby...")
        time.sleep(1.0)
        off_ok = turn_off_tv(max_attempts=3, tv_ip=tv_ip, token_file=token_file, tv_label=tv_label)
        if off_ok:
            notification_manager.notify(
                event_type="tv_woke_up",
                title=f"{tv_label} Returned to Standby",
                message=f"{tv_label} returned to standby after {prayer_name} Athan.",
                prayer_name=prayer_name,
            )
        else:
            notification_manager.notify(
                event_type="errors",
                title=f"{tv_label} Standby Warning",
                message=f"Could not confirm {tv_label} returned to standby after {prayer_name}.",
                prayer_name=prayer_name,
                level="warning",
            )
    else:
        try:
            tv = get_tv_ws(tv_ip=tv_ip, token_file=token_file)

            if fallback_hdmi_key:
                logger.info(f"[*] [{tv_label}] Switching explicitly to {fallback_hdmi_key}...")
                tv.send_key(fallback_hdmi_key)
            else:
                logger.info(f"[*] [{tv_label}] Sending KEY_RETURN to close DLNA player and restore previous screen...")
                tv.send_key("KEY_RETURN")

            time.sleep(2.5)

            if auto_resume:
                logger.info(f"[+] [{tv_label}] Sending KEY_PLAY to resume media playback.")
                tv.send_key("KEY_PLAY")

            try:
                tv.close()
            except Exception:
                pass

        except Exception as e:
            logger.warning(f"[-] [{tv_label}] Failed to restore previous TV state via WebSocket: {e}")


def _cast_single_tv_worker(
    tv_item: dict[str, Any],
    is_primary: bool,
    prayer_name: str,
    active_media_name: str,
    base_volume: int,
    prayer_wol_allowed: bool,
    cfg: dict[str, Any],
) -> bool:
    """Runs the full wake -> cast -> monitor -> restore lifecycle for one TV. Returns True if cast succeeded."""
    tv_ip = tv_item["ip"]
    tv_mac = tv_item.get("mac", "")
    tv_label = tv_item.get("name") or "TV"
    token_file = get_tv_token_file(tv_item, is_primary=is_primary)
    wake_on_lan = bool(tv_item.get("wake_on_lan", True) and prayer_wol_allowed)
    turn_off_if_woken = bool(tv_item.get("turn_off_if_woken", True))
    wake_timeout = cfg["wake_timeout_sec"]
    http_port = cfg["http_port"]
    vol_offset = int(tv_item.get("volume_offset", 0) or 0)
    target_volume = max(0, min(100, base_volume + vol_offset))

    was_tv_sleeping = False

    # 1. Detect true TV power state
    initial_power_state = get_tv_power_state(tv_ip=tv_ip)
    if initial_power_state == "on":
        was_tv_sleeping = False
    elif initial_power_state == "standby":
        was_tv_sleeping = True
    else:
        was_tv_sleeping = not is_tv_online(0.6, tv_ip=tv_ip)

    if was_tv_sleeping:
        if wake_on_lan and tv_mac:
            logger.info(f"[*] [{tv_label}] TV is in standby (PowerState: {initial_power_state}). Initiating Wake-on-LAN...")
            with _upnp_cache_lock:
                _cached_upnp_devices.pop(tv_ip, None)

            start_wake = time.time()
            woken = False

            while (time.time() - start_wake) < wake_timeout and not _stop_playback_event.is_set():
                send_wake_on_lan(tv_mac, count=3, tv_ip=tv_ip)

                for _ in range(3):
                    if _stop_playback_event.wait(1.0):
                        break
                    curr_state = get_tv_power_state(tv_ip=tv_ip)
                    if curr_state == "on":
                        woken = True
                        break
                    if initial_power_state == "offline" and curr_state != "standby" and is_tv_online(0.5, tv_ip=tv_ip):
                        woken = True
                        break
                if woken:
                    boot_duration = round(time.time() - start_wake, 1)
                    logger.info(f"[+] [{tv_label}] TV is awake and online after {boot_duration}s.")
                    notification_manager.notify(
                        event_type="tv_woke_up",
                        title=f"{tv_label} Woken for Athan",
                        message=f"Woke {tv_label} from standby in {boot_duration}s for {prayer_name}.",
                        prayer_name=prayer_name,
                    )
                    break

            if _stop_playback_event.is_set():
                if woken and turn_off_if_woken:
                    turn_off_tv(max_attempts=3, tv_ip=tv_ip, token_file=token_file, tv_label=tv_label)
                return False

            if not woken:
                msg = (
                    f"{tv_label} ({tv_ip}) did not respond to Wake-on-LAN within {wake_timeout}s. "
                    "Verify 'Power On with Mobile' is ON in TV Network Expert Settings."
                )
                logger.warning(f"[-] {msg}")
                notification_manager.notify(
                    event_type="errors",
                    title=f"{tv_label} Wake-on-LAN Failed",
                    message=msg,
                    prayer_name=prayer_name,
                    level="error",
                )
                return False

            time.sleep(2)
        else:
            logger.warning(f"[-] [{tv_label}] TV is in standby and Wake-on-LAN is disabled.")
            return False

    # 2. Pause current activity via WebSocket (if TV was already running)
    if not was_tv_sleeping:
        try:
            tv = get_tv_ws(tv_ip=tv_ip, token_file=token_file)
            tv.send_key("KEY_PAUSE")
            logger.info(f"[+] [{tv_label}] Sent KEY_PAUSE via WebSocket.")
            try:
                tv.close()
            except Exception:
                pass
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] WebSocket pause notice: {e}")

    # 3. Discover UPnP Services
    max_upnp_attempts = 4 if was_tv_sleeping else 1
    av_transport = None
    rendering_control = None

    for attempt in range(max_upnp_attempts):
        av_transport, rendering_control = get_tv_upnp_services(tv_ip=tv_ip)
        if av_transport:
            break
        if attempt < max_upnp_attempts - 1:
            logger.info(f"[*] [{tv_label}] Waiting for UPnP services (attempt {attempt + 1}/{max_upnp_attempts})...")
            time.sleep(2.5)

    if not av_transport:
        msg = f"Could not find UPnP AVTransport on {tv_label} ({tv_ip}). Verify TV is ON and accessible."
        logger.error(f"[-] {msg}")
        notification_manager.notify(
            event_type="errors",
            title=f"{tv_label} Cast Failed",
            message=msg,
            prayer_name=prayer_name,
            level="error",
        )
        if was_tv_sleeping and turn_off_if_woken:
            turn_off_tv(max_attempts=3, tv_ip=tv_ip, token_file=token_file, tv_label=tv_label)
        return False

    # 4. Read current Volume & Mute state (wait until PLAYING to adjust)
    original_volume = None
    original_mute = None

    if rendering_control:
        try:
            vol_info = rendering_control.GetVolume(InstanceID=0, Channel="Master")
            original_volume = int(vol_info.get("CurrentVolume", 0))
            logger.info(
                f"[+] [{tv_label}] Current volume: {original_volume} (will change to {target_volume} once casting starts)"
            )
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] RenderingControl volume read failed: {e}")

        try:
            mute_info = rendering_control.GetMute(InstanceID=0, Channel="Master")
            original_mute = int(mute_info.get("CurrentMute", 0))
        except Exception as e:
            logger.warning(f"[-] [{tv_label}] RenderingControl mute check failed: {e}")

    # 5. Build stream URL and metadata
    pc_ip = get_local_ip(tv_ip)
    encoded_filename = urllib.parse.quote(active_media_name)
    media_url = f"http://{pc_ip}:{http_port}/{encoded_filename}"
    metadata = get_didl_metadata(media_url, active_media_name)

    # 6. Cast via UPnP AVTransport
    try:
        try:
            av_transport.Stop(InstanceID=0)
        except Exception:
            pass

        logger.info(f"[*] [{tv_label}] Casting {media_url} ({active_media_name})...")
        try:
            av_transport.SetAVTransportURI(
                InstanceID=0,
                CurrentURI=media_url,
                CurrentURIMetaData=metadata,
            )
        except Exception:
            av_transport.SetAVTransportURI(
                InstanceID=0,
                CurrentURI=media_url,
                CurrentURIMetaData="",
            )

        av_transport.Play(InstanceID=0, Speed="1")
        logger.info(f"[+] [{tv_label}] Athan media ({active_media_name}) is playing.")

        notification_manager.notify(
            event_type="athan_started",
            title=f"{prayer_name} Athan Playing",
            message=f"Casting {active_media_name} to {tv_label} (Vol: {target_volume}).",
            prayer_name=prayer_name,
        )

        # 7. Monitor and restore
        wait_for_completion_and_restore(
            av_transport=av_transport,
            rendering_control=rendering_control,
            original_volume=original_volume,
            original_mute=original_mute,
            target_volume=target_volume,
            was_tv_sleeping=was_tv_sleeping,
            prayer_name=prayer_name,
            tv_cfg=tv_item,
            is_primary=is_primary,
        )
        return True

    except Exception as e:
        logger.error(f"[-] [{tv_label}] Failed to cast media via DLNA: {e}")
        notification_manager.notify(
            event_type="errors",
            title=f"{tv_label} DLNA Cast Error",
            message=f"Failed to cast {prayer_name} Athan to {tv_label}: {e}",
            prayer_name=prayer_name,
            level="error",
        )
        if was_tv_sleeping and turn_off_if_woken:
            turn_off_tv(max_attempts=3, tv_ip=tv_ip, token_file=token_file, tv_label=tv_label)
        return False


def trigger_athan(prayer_name: str = "Prayer", target_tv_id: str | None = None):
    """Wakes configured TV(s), casts Athan media in parallel, adjusts volume on start, and restores state."""
    cfg = config_manager.get_all()
    tz = config_manager.get_timezone()
    logger.info(f"\n[{datetime.datetime.now(tz).strftime('%H:%M:%S')}] Triggering {prayer_name} Athan!")

    # Per-prayer enable check (skip for manual/test triggers)
    if prayer_name in PRAYER_NAMES and not cfg.get("prayer_enabled", {}).get(prayer_name, True):
        logger.info(f"[*] {prayer_name} Athan is disabled in configuration. Skipping.")
        return

    # Check Do Not Disturb (DND) and consume skip_next only here
    is_dnd, reason = dnd_manager.is_active(prayer_name, consume=True)
    if is_dnd:
        logger.info(f"[*] Skipping {prayer_name} Athan because DND is active: {reason}")
        notification_manager.notify(
            event_type="athan_skipped_dnd",
            title=f"{prayer_name} Athan Skipped",
            message=f"Skipped {prayer_name} ({reason}).",
            prayer_name=prayer_name,
        )
        update_tray_icon()
        return

    all_tvs = get_configured_tvs(cfg)
    primary_id = all_tvs[0].get("id", "tv-1")
    if target_tv_id:
        target_tvs = [t for t in all_tvs if t.get("id") == target_tv_id]
        if not target_tvs:
            logger.warning(f"[-] Requested TV ID '{target_tv_id}' not found.")
            return
    else:
        target_tvs = [t for t in all_tvs if t.get("enabled", True)]
        if not target_tvs:
            logger.warning("[-] No enabled TVs configured. Skipping Athan.")
            return

    if not _playback_lock.acquire(blocking=False):
        logger.warning(f"[!] Athan playback is already in progress. Skipping trigger for {prayer_name}.")
        return

    active_media_name, _ = resolve_media_file(prayer_name)
    base_volume = cfg["athan_volumes"].get(prayer_name, cfg["athan_default_volume"])
    prayer_wol_allowed = cfg.get("prayer_wake_on_lan", {}).get(prayer_name, True) if prayer_name in PRAYER_NAMES else True

    _stop_playback_event.clear()
    set_playback_state(True, prayer_name, active_media_name, [t.get("name", "TV") for t in target_tvs])

    def _coordinator():
        succeeded_tvs: list[str] = []
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(target_tvs)) as pool:
                future_map = {
                    pool.submit(
                        _cast_single_tv_worker,
                        tv_item,
                        tv_item.get("id") == primary_id,
                        prayer_name,
                        active_media_name,
                        base_volume,
                        prayer_wol_allowed,
                        cfg,
                    ): tv_item
                    for tv_item in target_tvs
                }
                for fut, tv_item in future_map.items():
                    try:
                        if fut.result():
                            succeeded_tvs.append(tv_item.get("name", "TV"))
                    except Exception as e:
                        logger.error(f"[-] [{tv_item.get('name', 'TV')}] Worker error: {e}")

            if succeeded_tvs:
                tv_desc = ", ".join(succeeded_tvs)
                notification_manager.notify(
                    event_type="athan_finished",
                    title=f"{prayer_name} Athan Finished",
                    message=f"{prayer_name} Athan completed and restored on {tv_desc}.",
                    prayer_name=prayer_name,
                )
        finally:
            set_playback_state(False)
            _stop_playback_event.clear()
            _playback_lock.release()

    threading.Thread(target=_coordinator, daemon=True).start()


def test_volume_upnp(tv_id: str | None = None):
    """Helper to test UPnP volume reading and setting on a specific TV or all enabled TVs."""
    cfg = config_manager.get_all()
    all_tvs = get_configured_tvs(cfg)
    targets = [t for t in all_tvs if t.get("id") == tv_id] if tv_id else ([t for t in all_tvs if t.get("enabled", True)] or all_tvs[:1])
    default_vol = cfg.get("athan_default_volume", 6)

    for tv_item in targets:
        tv_ip = tv_item["ip"]
        tv_label = tv_item.get("name", "TV")
        _, rendering_control = get_tv_upnp_services(tv_ip=tv_ip)
        if not rendering_control:
            logger.warning(f"[-] [{tv_label}] RenderingControl service not found ({tv_ip}).")
            continue
        target_vol = max(0, min(100, default_vol + int(tv_item.get("volume_offset", 0) or 0)))
        try:
            vol = rendering_control.GetVolume(InstanceID=0, Channel="Master").get("CurrentVolume", 0)
            logger.info(f"[+] [{tv_label}] Read TV volume: {vol}")
            rendering_control.SetVolume(InstanceID=0, Channel="Master", DesiredVolume=target_vol)
            logger.info(f"[+] [{tv_label}] Tested setting volume to {target_vol}")
        except Exception as e:
            logger.error(f"[-] [{tv_label}] Volume test error: {e}")


# ================= SCHEDULING =================
def schedule_daily_prayers():
    """Calculates today's prayer times from configured source, applies offsets, and schedules them."""
    global _today_schedule_cache, _active_source_label
    cfg = config_manager.get_all()
    tz_str = cfg["timezone"]
    tz = ZoneInfo(tz_str)

    schedule.clear("prayers")
    schedule.clear("reminders")
    schedule.clear("daily_refresh")

    now = datetime.datetime.now(tz)
    raw_prayers, source_label = calculate_prayers_for_date(cfg, now)
    _active_source_label = source_label
    _today_schedule_cache = {}

    offsets = cfg.get("prayer_offsets_min", {})
    enabled_map = cfg.get("prayer_enabled", {})
    wol_map = cfg.get("prayer_wake_on_lan", {})
    volumes = cfg.get("athan_volumes", {})
    default_vol = cfg.get("athan_default_volume", 6)

    ncfg = cfg.get("notifications", {})
    pre_mins = int(ncfg.get("pre_prayer_minutes", 0) or 0)
    reminders_enabled = (
        ncfg.get("enabled", True)
        and ncfg.get("events", {}).get("pre_prayer_reminder", True)
        and pre_mins > 0
    )

    logger.info(f"\n=== Scheduled Prayer Times for {now.date()} [{source_label}] ===")
    for name in PRAYER_NAMES:
        dt = raw_prayers[name]
        offset_min = offsets.get(name, 0)
        adjusted_dt = dt + datetime.timedelta(minutes=offset_min)
        _today_schedule_cache[name] = adjusted_dt

        is_enabled = enabled_map.get(name, True)
        wol_on = cfg.get("wake_on_lan", True) and wol_map.get(name, True)
        time_str = adjusted_dt.strftime("%H:%M")
        status = "Disabled" if not is_enabled else ("Upcoming" if adjusted_dt > now else "Passed (scheduled for tomorrow)")
        vol = volumes.get(name, default_vol)
        offset_note = f" (offset {offset_min:+d}m)" if offset_min != 0 else ""
        wol_note = "" if wol_on else " [No WoL]"
        logger.info(f"  - {name:<8}: {time_str}{offset_note} [Vol: {vol}]{wol_note} ({status})")

        if is_enabled:
            schedule.every().day.at(time_str, tz=tz_str).do(
                trigger_athan, prayer_name=name
            ).tag("prayers")

            if reminders_enabled:
                rem_dt = adjusted_dt - datetime.timedelta(minutes=pre_mins)
                rem_str = rem_dt.strftime("%H:%M")
                schedule.every().day.at(rem_str, tz=tz_str).do(
                    send_pre_prayer_reminder,
                    prayer_name=name,
                    time_str=time_str,
                    minutes=pre_mins,
                ).tag("reminders")

    schedule.every().day.at("00:05", tz=tz_str).do(schedule_daily_prayers).tag("daily_refresh")


# ================= SYSTEM TRAY ICON =================
def create_tray_image(is_active: bool = True):
    """Draws a 64x64 crescent icon for the Windows taskbar system tray."""
    if not TRAY_AVAILABLE:
        return None
    width, height = 64, 64
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fill_color = (16, 185, 129, 255) if is_active else (245, 158, 11, 255)
    draw.ellipse([4, 4, 60, 60], fill=fill_color)
    draw.ellipse([16, 16, 48, 48], fill=(255, 255, 255, 255))
    draw.ellipse([24, 12, 54, 44], fill=fill_color)
    return img


def update_tray_icon():
    """Updates the taskbar icon appearance and tooltip based on DND state."""
    global _tray_icon_instance
    if not TRAY_AVAILABLE or not _tray_icon_instance:
        return
    try:
        is_dnd, reason = dnd_manager.is_active(consume=False)
        _tray_icon_instance.icon = create_tray_image(is_active=not is_dnd)
        _tray_icon_instance.title = f"Athan Caster: {reason}"[:63]
    except Exception:
        pass


def setup_tray_icon():
    """Initializes and runs the Windows system tray icon in a dedicated thread."""
    global _tray_icon_instance
    if not TRAY_AVAILABLE:
        logger.info("[-] System tray libraries (pystray/Pillow) not installed; running without tray.")
        return

    def on_dashboard(icon, item):
        port = config_manager.get("http_port", 8089)
        webbrowser.open(f"http://localhost:{port}/")

    def on_pause_1h(icon, item):
        dnd_manager.pause_hours(1)

    def on_pause_3h(icon, item):
        dnd_manager.pause_hours(3)

    def on_skip_next(icon, item):
        dnd_manager.set_skip_next()

    def on_resume(icon, item):
        dnd_manager.resume()

    def on_test(icon, item):
        threading.Thread(target=trigger_athan, args=("Tray Test",), daemon=True).start()

    def on_restart(icon, item):
        threading.Thread(target=perform_service_action, args=("restart", 0.1), daemon=True).start()

    def on_exit(icon, item):
        threading.Thread(target=perform_service_action, args=("shutdown", 0.1), daemon=True).start()

    menu = pystray.Menu(
        pystray.MenuItem("🕌 Open Control Dashboard", on_dashboard, default=True),
        pystray.MenuItem("▶ Cast Test Athan", on_test),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("⏸ Pause 1 Hour", on_pause_1h),
        pystray.MenuItem("⏸ Pause 3 Hours", on_pause_3h),
        pystray.MenuItem("⏭ Skip Next Prayer", on_skip_next),
        pystray.MenuItem("▶ Resume / Clear DND", on_resume),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("🔄 Restart Athan Caster", on_restart),
        pystray.MenuItem("❌ Exit Athan Caster", on_exit),
    )

    _tray_icon_instance = pystray.Icon("AthanCaster", create_tray_image(True), "Athan Caster", menu)
    tray_thread = threading.Thread(target=_tray_icon_instance.run, daemon=True)
    tray_thread.start()
    logger.info("[+] Windows taskbar system tray icon active.")


# ================= MAIN CLI & DAEMON =================
def main():
    global _startup_args
    _startup_args = [a for a in sys.argv[1:] if a in ("--no-tray",)]
    parser = argparse.ArgumentParser(description="Athan Caster Daemon for Samsung Smart TV")
    parser.add_argument("--test", action="store_true", help="Cast a test Athan to TV and exit")
    parser.add_argument("--times", action="store_true", help="Print today's prayer times and exit")
    parser.add_argument("--wake", action="store_true", help="Send Wake-on-LAN to TV and test response")
    parser.add_argument("--volume", type=int, nargs="?", const=6, help="Test UPnP volume adjustment")
    parser.add_argument("--no-tray", action="store_true", help="Run without system tray icon")
    parser.add_argument("--dnd", choices=["1h", "3h", "next", "off"], help="Set Do Not Disturb state")

    args = parser.parse_args()

    # CLI Command: --times
    if args.times:
        schedule_daily_prayers()
        return

    # CLI Command: --wake
    if args.wake:
        tv_mac = config_manager.get("tv_mac", "")
        print(f"[*] Sending Wake-on-LAN packets to {tv_mac} across physical LAN...")
        send_wake_on_lan(tv_mac, count=8)
        print("[*] Monitoring for TV response (up to 20 seconds)...")
        woken = False
        start = time.time()
        while (time.time() - start) < 20:
            if is_tv_online(0.6):
                woken = True
                print(f"\n[+] SUCCESS: TV woke up after {round(time.time() - start, 1)}s!")
                print(f"[+] TV Power State: {get_tv_power_state()}")
                break
            time.sleep(1)
            print(".", end="", flush=True)

        if not woken:
            print(
                "\n[-] TV did not respond. Please check your TV settings:\n"
                "    Settings -> Connection (or General & Privacy) -> Network -> Expert Settings -> 'Power On with Mobile' = ON."
            )
        return

    # CLI Command: --volume
    if args.volume is not None:
        print(f"[*] Testing TV volume adjustment to {args.volume}...")
        _, rc = get_tv_upnp_services()
        if rc:
            curr = rc.GetVolume(InstanceID=0, Channel="Master").get("CurrentVolume", 0)
            print(f"[+] Current TV volume: {curr}")
            rc.SetVolume(InstanceID=0, Channel="Master", DesiredVolume=args.volume)
            print(f"[+] Adjusted volume to {args.volume}.")
        else:
            print("[-] TV UPnP RenderingControl service not found.")
        return

    # Start Media Server
    active_media_name, media_path = resolve_media_file()
    if not os.path.exists(media_path):
        logger.error(f"[!] ERROR: Media file '{active_media_name}' was NOT found at: {media_path}")
    else:
        logger.info(f"[+] Found media file: {media_path} ({os.path.getsize(media_path) // 1024} KB)")

    http_port = config_manager.get("http_port", 8089)
    start_media_server(BASE_DIR, http_port)

    # CLI Command: --test
    if args.test:
        print("[*] Triggering immediate test cast...")
        trigger_athan("CLI Test")
        time.sleep(8)
        return

    # Enable Windows sleep prevention
    prevent_windows_sleep()

    # Calculate prayer schedule
    schedule_daily_prayers()

    # Start System Tray Icon
    if not args.no_tray and TRAY_AVAILABLE:
        setup_tray_icon()

    logger.info("[*] Daemon is running. Access control panel in your browser or taskbar.")

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("\n[*] Stopping Athan Caster.")


if __name__ == "__main__":
    main()
