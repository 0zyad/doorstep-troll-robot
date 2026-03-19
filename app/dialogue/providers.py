"""
app/dialogue/providers.py
Dialogue provider abstraction layer.
TemplateDialogueProvider: deterministic line selection from lines.py pools.
OptionalLLMDialogueProvider: AI-generated lines with template fallback.
"""

import logging
import random
from abc import ABC, abstractmethod
from typing import Optional

logger = logging.getLogger(__name__)


class DialogueProvider(ABC):
    """Abstract base class for all dialogue providers."""

    @abstractmethod
    async def get_line(self, context: dict) -> str:
        """Select and return a roast line appropriate for the given context."""
        ...

    @abstractmethod
    async def get_comeback(self, transcript: str, context: dict) -> str:
        """Generate or select a comeback line in response to visitor speech."""
        ...


# ── Template Provider ─────────────────────────────────────────────────────────

class TemplateDialogueProvider(DialogueProvider):
    """
    Deterministic dialogue provider using the pre-written line pools in lines.py.

    Selection logic:
    1. Determine active pool(s) from context (mode, tier, flags)
    2. Exclude last 5 used lines to avoid repetition
    3. Randomly pick from remaining eligible lines
    4. Occasionally (15% chance) insert a LAUGH_SOUND or STARE_LINE for variety
    """

    def __init__(self):
        from app.dialogue import lines as L
        self._L = L
        self._recent: list = []        # last 5 spoken lines (avoid repeating)
        self._max_recent: int = 5

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _pick(self, pool: list) -> str:
        """Pick a random line from pool, avoiding recent repeats when possible."""
        if not pool:
            return "Noted."

        # Filter out recently used lines
        fresh = [l for l in pool if l not in self._recent]
        if not fresh:
            fresh = pool  # if everything was recent, reset and allow all

        line = random.choice(fresh)
        self._remember(line)
        return line

    def _remember(self, line: str) -> None:
        """Track a recently used line."""
        self._recent.append(line)
        if len(self._recent) > self._max_recent:
            self._recent.pop(0)

    def _maybe_insert_sound(self) -> Optional[str]:
        """15% chance to return a laugh sound or stare line instead."""
        roll = random.random()
        if roll < 0.08:
            return self._pick(self._L.LAUGH_SOUNDS)
        if roll < 0.15:
            return self._pick(self._L.STARE_LINES)
        return None

    def _select_pool(self, context: dict) -> list:
        """Choose the most appropriate line pool based on context."""
        L = self._L
        mode = context.get("mode", "ACTIVE")
        tier = context.get("escalation_tier", 1)

        # Victory / exit
        if mode == "VICTORY":
            return L.EXIT_VICTORY_LINES

        # Comeback to visitor speech
        if mode == "COMEBACK":
            return L.COMEBACK_TEMPLATES

        # Escalation tier overrides for long lingering
        if tier == 3:
            return L.ESCALATION_TIER_3_LINES
        if tier == 2:
            # Mix tier 2 with still-here roasts
            return L.ESCALATION_TIER_2_LINES + L.STILL_HERE_ROASTS

        # Face covering detected — prioritise mask roasts
        if context.get("has_face_covering"):
            return L.MASK_ROASTS

        # Active roasting mode
        if mode == "ACTIVE" or mode == "HUMILIATION":
            # Mix pools weighted toward the right flavour
            pool = L.ACTIVE_ROAST_LINES[:]
            if context.get("is_lingering"):
                pool = pool + L.HESITATION_ROASTS + L.STILL_HERE_ROASTS
            if context.get("has_face_covering"):
                pool = pool + L.MASK_ROASTS
            if random.random() < 0.25:
                pool = pool + L.FAKE_PITY_LINES
            if context.get("hovering_at_entry") or context.get("reached_for_handle"):
                pool = pool + L.LEAVE_NOW_LINES
            return pool

        # Watchful mode — person present but not yet super suspicious
        if mode == "WATCHFUL":
            return L.WATCHFUL_LINES

        # Default fallback
        return L.ACTIVE_ROAST_LINES

    # ── Public interface ──────────────────────────────────────────────────────

    async def get_line(self, context: dict) -> str:
        """Select a roast line for the current context."""
        # Occasional sound effect for variety
        sound = self._maybe_insert_sound()
        if sound:
            return sound

        pool = self._select_pool(context)
        return self._pick(pool)

    async def get_comeback(self, transcript: str, context: dict) -> str:
        """
        Generate a comeback to visitor speech.
        Tries to acknowledge the transcript content; falls back to generic comebacks.
        """
        L = self._L

        # A few semi-contextual responses based on common visitor words
        t = transcript.lower().strip()

        if any(w in t for w in ["delivery", "package", "parcel", "amazon", "mail"]):
            candidates = [
                "Delivery. At this hour. With that outfit. Unlikely.",
                "No package expected. No package arriving. Try again.",
                "The delivery story is a classic. Not a convincing one.",
            ]
            return self._pick(candidates)

        if any(w in t for w in ["friend", "friends", "know them", "know the"]):
            candidates = [
                "You 'know them.' Interesting claim. Unverified.",
                "A friend. Who wasn't mentioned. Who doesn't seem to be here. Fascinating.",
                "That's what they all say. Logged under 'probably not.'",
            ]
            return self._pick(candidates)

        if any(w in t for w in ["wrong house", "wrong door", "mistake", "sorry"]):
            candidates = [
                "Wrong house. Yet you're still here. Interesting wrong house.",
                "'Sorry' is a start. Leaving would be a better finish.",
                "Wrong house, wrong plan, wrong night. Trilogy of failure.",
            ]
            return self._pick(candidates)

        if any(w in t for w in ["help", "emergency", "urgent", "please"]):
            candidates = [
                "An emergency. That arrived very suspiciously. Noted.",
                "If it's urgent, ring the bell. Not linger by the door for two minutes.",
                "Emergencies don't usually involve this much hesitation.",
            ]
            return self._pick(candidates)

        # Generic comeback pool
        return self._pick(L.COMEBACK_TEMPLATES)

    def get_arrival_line(self) -> str:
        """First detection — greeting roast."""
        return self._pick(self._L.ARRIVAL_LINES)

    def get_exit_line(self) -> str:
        """Victory line for when person leaves."""
        return self._pick(self._L.EXIT_VICTORY_LINES)

    def get_leave_now_line(self) -> str:
        """Final warning line."""
        return self._pick(self._L.LEAVE_NOW_LINES)


# ── Optional LLM Provider ─────────────────────────────────────────────────────

class OptionalLLMDialogueProvider(DialogueProvider):
    """
    AI-generated dialogue provider using an external LLM API.

    Falls back to TemplateDialogueProvider if api_key is empty or
    if the API call fails.

    Extension points:
    - Swap `_call_llm()` for any LLM backend (Anthropic, OpenAI, local Ollama, etc.)
    - The system_prompt from TrollPersonality defines the character voice.
    """

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model
        self._fallback = TemplateDialogueProvider()
        self._client = None

        if api_key:
            self._setup_client()
        else:
            logger.info("LLM provider: no API key — using template fallback")

    def _setup_client(self) -> None:
        """Initialise the Anthropic client if the library is available."""
        try:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self.api_key)
            logger.info("LLM provider: Anthropic client ready, model=%s", self.model)
        except ImportError:
            logger.warning("anthropic library not installed — LLM disabled, using templates")
            self._client = None
        except Exception as exc:
            logger.warning("LLM client setup failed (%s) — using templates", exc)
            self._client = None

    async def _call_llm(self, user_message: str) -> Optional[str]:
        """
        Call the LLM API and return the response text.
        Returns None on failure (causes fallback to template).
        """
        if self._client is None:
            return None

        from app.dialogue.personality import TrollPersonality
        personality = TrollPersonality()

        try:
            import asyncio
            loop = asyncio.get_event_loop()
            # Run blocking SDK call in executor to avoid blocking event loop
            response = await loop.run_in_executor(
                None,
                lambda: self._client.messages.create(
                    model=self.model,
                    max_tokens=80,
                    system=personality.system_prompt,
                    messages=[{"role": "user", "content": user_message}],
                )
            )
            text = response.content[0].text.strip()
            logger.debug("LLM response: %s", text)
            return text
        except Exception as exc:
            logger.warning("LLM call failed (%s) — falling back to template", exc)
            return None

    async def get_line(self, context: dict) -> str:
        """Get a roast line — tries LLM, falls back to template."""
        if self._client is None:
            return await self._fallback.get_line(context)

        mode = context.get("mode", "ACTIVE")
        time_at_door = context.get("time_at_door", 0)
        score = context.get("suspicion_score", 0)
        factors = context.get("factors", [])

        prompt = (
            f"Visitor has been at the door for {time_at_door:.0f} seconds. "
            f"Suspicion score: {score}. "
            f"Active factors: {', '.join(factors) if factors else 'none'}. "
            f"Current mode: {mode}. "
            "Give one short mocking roast line. One or two sentences maximum."
        )

        result = await self._call_llm(prompt)
        if result:
            return result
        return await self._fallback.get_line(context)

    async def get_comeback(self, transcript: str, context: dict) -> str:
        """Generate a comeback — tries LLM, falls back to template."""
        if self._client is None:
            return await self._fallback.get_comeback(transcript, context)

        prompt = (
            f"The visitor at my door just said: '{transcript}'. "
            "Give one short comeback. One or two sentences. Mock them."
        )

        result = await self._call_llm(prompt)
        if result:
            return result
        return await self._fallback.get_comeback(transcript, context)


# ── Factory ───────────────────────────────────────────────────────────────────

def create_dialogue_provider(engine: str, **kwargs) -> DialogueProvider:
    """
    Factory function to create the appropriate dialogue provider.

    Parameters
    ----------
    engine : "template" | "llm"
    kwargs : api_key, model (for LLM mode)
    """
    if engine == "llm":
        api_key = kwargs.get("api_key", "")
        model = kwargs.get("model", "claude-3-haiku-20240307")
        logger.info("Creating LLMDialogueProvider (model=%s)", model)
        return OptionalLLMDialogueProvider(api_key=api_key, model=model)

    logger.info("Creating TemplateDialogueProvider")
    return TemplateDialogueProvider()
