import os
import sys
import json
import logging
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv


def _is_dir_writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def get_runtime_paths():
    """Return (app_dir, resource_dir) supporting both source and PyInstaller frozen builds."""
    if getattr(sys, "frozen", False):
        resource_dir = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        exe_dir = os.path.dirname(sys.executable)
        if _is_dir_writable(exe_dir):
            app_dir = exe_dir
        else:
            app_dir = os.path.join(os.environ.get("LOCALAPPDATA", exe_dir), "PomodoroPro")
            os.makedirs(app_dir, exist_ok=True)
        return app_dir, resource_dir

    project_dir = os.path.dirname(os.path.abspath(__file__))
    return project_dir, project_dir


# Writable app directory (for DB, settings, session, logs) & bundled resource directory
BASE_DIR, RESOURCE_DIR = get_runtime_paths()

# Load env variables (prefer user-editable .env next to app, fallback to bundled .env)
_env_user = os.path.join(BASE_DIR, '.env')
_env_bundled = os.path.join(RESOURCE_DIR, '.env')
load_dotenv(_env_user if os.path.exists(_env_user) else _env_bundled)

# Data & Resource paths
DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)
ASSETS_DIR = os.path.join(RESOURCE_DIR, 'assets')
ICON_PATH = os.path.join(ASSETS_DIR, 'icons', 'app.ico')
DB_PATH = os.path.join(DATA_DIR, 'pomodoro.db')
QUOTES_PATH = os.path.join(RESOURCE_DIR, 'data', 'quotes.json')
TRANSLATIONS_PATH = os.path.join(RESOURCE_DIR, 'data', 'translations.json')
SETTINGS_PATH = os.path.join(DATA_DIR, 'settings.json')

# Default Theme (from .env, fallback to Dark)
DEFAULT_THEME = os.getenv("THEME", "Dark")

DEFAULT_SETTINGS = {
    "work_time": 25,
    "short_break": 5,
    "long_break": 15,
    "cycles_before_long_break": 4,
    "sound": True,
    "auto_start_break": False,
    "play_lofi": False,
    "minimize_to_tray": True,
    "blocked_sites": "youtube.com, instagram.com, tiktok.com",
    "language": "uz",
    "font_size": 14,
    "custom_music_path": "",
    "custom_alarm_path": "",
    "theme": DEFAULT_THEME,
}

CURRENT_LANGUAGE = "uz"
FONT_SIZE = 14
translations = {}


def load_settings() -> dict:
    """Load user settings merged with defaults."""
    settings = dict(DEFAULT_SETTINGS)
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    settings.update(data)
        except Exception:
            pass
    return settings


def save_settings_data(new_settings: dict) -> None:
    """Persist settings dictionary to disk as UTF-8 JSON."""
    os.makedirs(DATA_DIR, exist_ok=True)
    merged = load_settings()
    merged.update(new_settings)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=4, ensure_ascii=False)


def init_language():
    global CURRENT_LANGUAGE, translations, FONT_SIZE
    settings = load_settings()
    CURRENT_LANGUAGE = settings.get("language", "uz")
    FONT_SIZE = settings.get("font_size", 14)

    if os.path.exists(TRANSLATIONS_PATH):
        try:
            with open(TRANSLATIONS_PATH, "r", encoding="utf-8") as f:
                translations = json.load(f)
        except Exception:
            pass


def get_text(key):
    lang_dict = translations.get(CURRENT_LANGUAGE, translations.get("uz", {}))
    return lang_dict.get(key, key)


init_language()

# Logger setup with size rotation (max 2 MB x 3 backups)
log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
log_level = getattr(logging, log_level_str, logging.INFO)

log_file_path = os.path.join(BASE_DIR, 'pomodoro.log')
logging.basicConfig(
    level=log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        RotatingFileHandler(log_file_path, maxBytes=2 * 1024 * 1024, backupCount=3, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
# Silence noisy third-party debug logs (e.g. matplotlib font scanner)
logging.getLogger("matplotlib").setLevel(logging.WARNING)
logging.getLogger("PIL").setLevel(logging.WARNING)

logger = logging.getLogger("PomodoroPro")

# UI Themes
THEMES = {
    "Dark": {
        "bg": "#1E1E1E",
        "fg": "#FFFFFF",
        "accent": "#BB86FC",
        "surface": "#2D2D2D",
        "error": "#CF6679",
        "success": "#03DAC6"
    },
    "Light": {
        "bg": "#F5F5F5",
        "fg": "#000000",
        "accent": "#6200EE",
        "surface": "#FFFFFF",
        "error": "#B00020",
        "success": "#018786"
    },
    "AMOLED": {
        "bg": "#000000",
        "fg": "#FFFFFF",
        "accent": "#FF0000",
        "surface": "#121212",
        "error": "#FF5252",
        "success": "#FF4081"
    }
}

# Time constants (in minutes)
POMODORO_TIME = 25
SHORT_BREAK = 5
LONG_BREAK = 15
