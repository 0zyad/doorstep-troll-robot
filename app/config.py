"""
app/config.py
Configuration module for Doorstep Troll Robot.
Loads all settings from environment variables (.env file) and exposes a Config class.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the project root (one level above app/)
_project_root = Path(__file__).parent.parent
load_dotenv(_project_root / ".env")


class ZoneDef:
    """Represents a detection zone as fractional coordinates of the frame."""

    def __init__(self, name: str, x: float, y: float, w: float, h: float, color: tuple):
        self.name = name
        # All values are fractions of frame dimensions (0.0 to 1.0)
        self.x = x        # left edge fraction
        self.y = y        # top edge fraction
        self.w = w        # width fraction
        self.h = h        # height fraction
        self.color = color  # BGR color tuple for drawing

    def to_pixels(self, frame_width: int, frame_height: int) -> tuple:
        """Convert fractional zone to pixel coordinates (x1, y1, x2, y2)."""
        x1 = int(self.x * frame_width)
        y1 = int(self.y * frame_height)
        x2 = int((self.x + self.w) * frame_width)
        y2 = int((self.y + self.h) * frame_height)
        return x1, y1, x2, y2


def _bool(val: str) -> bool:
    """Parse environment boolean string."""
    return str(val).lower() in ("true", "1", "yes")


def _int(val: str, default: int) -> int:
    """Parse environment integer with fallback."""
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _float(val: str, default: float) -> float:
    """Parse environment float with fallback."""
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


class Config:
    """
    Central configuration object.
    All settings are read from environment variables (loaded from .env).
    """

    # ── Server settings ──────────────────────────────────────────────────────
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = _int(os.getenv("PORT", "8000"), 8000)

    # ── Camera settings ───────────────────────────────────────────────────────
    CAMERA_INDEX: int = _int(os.getenv("CAMERA_INDEX", "0"), 0)
    CAMERA_WIDTH: int = _int(os.getenv("CAMERA_WIDTH", "1280"), 1280)
    CAMERA_HEIGHT: int = _int(os.getenv("CAMERA_HEIGHT", "720"), 720)
    CAMERA_FPS: int = _int(os.getenv("CAMERA_FPS", "15"), 15)

    # ── Detection model ───────────────────────────────────────────────────────
    DETECTION_MODEL: str = os.getenv("DETECTION_MODEL", "yolov8n.pt")
    DETECTION_CONFIDENCE: float = _float(os.getenv("DETECTION_CONFIDENCE", "0.45"), 0.45)

    # ── Suspicion thresholds ──────────────────────────────────────────────────
    SUSPICION_WATCH_THRESHOLD: int = _int(os.getenv("SUSPICION_WATCH_THRESHOLD", "3"), 3)
    SUSPICION_ACTIVE_THRESHOLD: int = _int(os.getenv("SUSPICION_ACTIVE_THRESHOLD", "5"), 5)

    # ── Timing constants (seconds) ────────────────────────────────────────────
    ROAST_INTERVAL_MIN: float = 4.0    # minimum seconds between roast lines
    ROAST_INTERVAL_MAX: float = 8.0    # maximum seconds between roast lines
    LISTENING_WINDOW: float = 5.0      # how long to listen for visitor speech
    PERSON_GONE_TIMEOUT: float = 2.5   # seconds before declaring person gone
    COOLDOWN_DURATION: float = 10.0    # cooldown seconds after person leaves
    OBSERVE_TIMEOUT: float = 3.0       # seconds in OBSERVE before escalating

    # ── Dialogue / TTS settings ───────────────────────────────────────────────
    DIALOGUE_ENGINE: str = os.getenv("DIALOGUE_ENGINE", "template")   # "template" or "llm"
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "claude-3-haiku-20240307")
    TTS_ENGINE: str = os.getenv("TTS_ENGINE", "web")   # "web" | "espeak" | "pyttsx3"

    # ── Simulation mode ───────────────────────────────────────────────────────
    SIMULATION_MODE: bool = _bool(os.getenv("SIMULATION_MODE", "false"))

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # ── Paths ─────────────────────────────────────────────────────────────────
    PROJECT_ROOT: Path = _project_root
    WEB_DIR: Path = _project_root / "web"
    LOGS_DIR: Path = _project_root / "logs"

    # ── Zone definitions (as fractions of frame size) ─────────────────────────
    # DOOR_ZONE  : the entire door area (centre frame)
    # HANDLE_ZONE: where a hand reaching for handle would be (lower-centre)
    # ENTRY_ZONE : immediate front of door (bottom-centre strip)
    ZONES: dict = {
        "DOOR_ZONE": ZoneDef("DOOR_ZONE", 0.25, 0.05, 0.50, 0.90, (0, 255, 0)),
        "HANDLE_ZONE": ZoneDef("HANDLE_ZONE", 0.40, 0.45, 0.20, 0.25, (0, 165, 255)),
        "ENTRY_ZONE": ZoneDef("ENTRY_ZONE", 0.30, 0.70, 0.40, 0.28, (0, 0, 255)),
    }

    @classmethod
    def configure_logging(cls):
        """Apply LOG_LEVEL to the root logger."""
        numeric = getattr(logging, cls.LOG_LEVEL.upper(), logging.INFO)
        logging.basicConfig(
            level=numeric,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )

    @classmethod
    def summary(cls) -> dict:
        """Return a non-sensitive config summary dict."""
        return {
            "host": cls.HOST,
            "port": cls.PORT,
            "camera_index": cls.CAMERA_INDEX,
            "camera_resolution": f"{cls.CAMERA_WIDTH}x{cls.CAMERA_HEIGHT}",
            "camera_fps": cls.CAMERA_FPS,
            "detection_model": cls.DETECTION_MODEL,
            "detection_confidence": cls.DETECTION_CONFIDENCE,
            "suspicion_watch_threshold": cls.SUSPICION_WATCH_THRESHOLD,
            "suspicion_active_threshold": cls.SUSPICION_ACTIVE_THRESHOLD,
            "dialogue_engine": cls.DIALOGUE_ENGINE,
            "tts_engine": cls.TTS_ENGINE,
            "simulation_mode": cls.SIMULATION_MODE,
            "log_level": cls.LOG_LEVEL,
            "roast_interval": f"{cls.ROAST_INTERVAL_MIN}-{cls.ROAST_INTERVAL_MAX}s",
            "cooldown_duration": cls.COOLDOWN_DURATION,
        }


# Module-level singleton
config = Config()
