"""
app/services/tts.py
Text-to-Speech service.
Supports three engines:
  "web"     — no-op on server side; iPad handles TTS via Web Speech Synthesis
  "espeak"  — subprocess call to espeak with robot voice parameters
  "pyttsx3" — pyttsx3 library with adjusted rate/pitch
"""

import asyncio
import logging
import subprocess
from typing import Optional

logger = logging.getLogger(__name__)


class TTSService:
    """
    Text-to-Speech service with pluggable engine backend.

    In "web" mode (recommended for Jetson+iPad setup): this class is a no-op.
    All speech is handled by the iPad's Web Speech Synthesis API.

    In "espeak" / "pyttsx3" modes: the Jetson itself speaks (useful for
    standalone testing without an iPad connected).
    """

    def __init__(self, engine: str = "web"):
        self.engine = engine.lower()
        self._pyttsx3_engine = None
        self._initialized = False

        if self.engine == "pyttsx3":
            self._init_pyttsx3()
        elif self.engine == "espeak":
            self._check_espeak()
        else:
            # "web" mode — nothing to initialise
            logger.info("TTSService: engine=web (iPad handles speech synthesis)")
            self._initialized = True

    # ── Initialisation ────────────────────────────────────────────────────────

    def _init_pyttsx3(self) -> None:
        """Initialise pyttsx3 engine with robotic voice parameters."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", 130)     # words per minute (slower = more robotic)
            engine.setProperty("volume", 1.0)

            # Try to find a deeper/robotic-sounding voice
            voices = engine.getProperty("voices")
            chosen = None
            for v in voices:
                name_lower = (v.name or "").lower()
                if any(kw in name_lower for kw in ["fred", "daniel", "male", "david"]):
                    chosen = v.id
                    break
            if chosen:
                engine.setProperty("voice", chosen)

            self._pyttsx3_engine = engine
            self._initialized = True
            logger.info("TTSService: pyttsx3 ready")
        except Exception as exc:
            logger.warning("pyttsx3 init failed (%s) — TTS disabled", exc)
            self._initialized = False

    def _check_espeak(self) -> None:
        """Check that espeak binary is available."""
        try:
            subprocess.run(
                ["espeak", "--version"],
                capture_output=True, timeout=5,
            )
            self._initialized = True
            logger.info("TTSService: espeak ready")
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            logger.warning("espeak not found (%s) — TTS will be silent", exc)
            self._initialized = False

    # ── Public interface ──────────────────────────────────────────────────────

    async def speak(self, text: str) -> None:
        """
        Speak the given text.
        In "web" mode: returns immediately (iPad handles it).
        In other modes: dispatches to the appropriate engine.
        """
        if not text or not text.strip():
            return

        if self.engine == "web":
            # iPad handles speech — server side is silent
            return

        if not self._initialized:
            logger.debug("TTS not initialised — skipping: %s", text[:40])
            return

        if self.engine == "espeak":
            await self._speak_espeak(text)
        elif self.engine == "pyttsx3":
            await self._speak_pyttsx3(text)

    async def _speak_espeak(self, text: str) -> None:
        """
        Speak via espeak subprocess.
        Parameters produce a lower-pitched, slightly slower robotic voice.
        """
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    [
                        "espeak",
                        "-v", "en+robot",   # robot voice variant
                        "-s", "130",        # speed (130 wpm)
                        "-p", "30",         # pitch (low = more robotic)
                        "-a", "200",        # amplitude
                        text,
                    ],
                    timeout=30,
                    capture_output=True,
                ),
            )
        except subprocess.TimeoutExpired:
            logger.warning("espeak timed out on: %s", text[:40])
        except Exception as exc:
            logger.error("espeak error: %s", exc)

    async def _speak_pyttsx3(self, text: str) -> None:
        """
        Speak via pyttsx3 (blocking call run in executor).
        """
        if self._pyttsx3_engine is None:
            return
        loop = asyncio.get_event_loop()
        try:
            def _run():
                self._pyttsx3_engine.say(text)
                self._pyttsx3_engine.runAndWait()

            await loop.run_in_executor(None, _run)
        except Exception as exc:
            logger.error("pyttsx3 error: %s", exc)

    @property
    def is_available(self) -> bool:
        return self._initialized


# Module-level singleton — initialised in main.py with config engine setting
tts_service: Optional[TTSService] = None


def create_tts_service(engine: str = "web") -> TTSService:
    """Factory function to create and set the module singleton."""
    global tts_service
    tts_service = TTSService(engine=engine)
    return tts_service
