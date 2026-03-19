"""
app/dialogue/personality.py
Personality module for UNIT-7, the Doorstep Troll Robot.
Defines character identity, provides roast context, and manages escalation tiers.
"""

import logging
from enum import Enum, auto
from typing import List, Optional

logger = logging.getLogger(__name__)


class Mode(Enum):
    """Operating modes that determine which dialogue pool to draw from."""
    WATCHFUL         = auto()   # Person present, low suspicion
    ACTIVE           = auto()   # Suspicion threshold reached, roasting
    HUMILIATION      = auto()   # Long-duration, grinding embarrassment
    COMEBACK         = auto()   # Responding to visitor speech
    VICTORY          = auto()   # Person has left


class TrollPersonality:
    """
    Encapsulates the character identity of UNIT-7 and provides context
    dictionaries that drive dialogue selection.

    The character: smug robotic menace, tiny evil robot bouncer.
    Finds suspicious behaviour "deeply embarrassing."
    Personally offended by weak criminal performance.
    Short, sharp, mocking.
    """

    NAME = "UNIT-7"
    TAGLINE = "Doorstep Security Intelligence Unit"
    MANUFACTURER = "Self-Declared"

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def system_prompt(self) -> str:
        """
        System prompt for LLM-based dialogue generation.
        Defines character voice, constraints, and style rules.
        """
        return (
            f"You are {self.NAME}, a smug, sarcastic robotic doorstep security unit. "
            "Your personality: tiny evil robot bouncer who is personally offended by "
            "incompetent criminal attempts. You find suspicious behaviour 'deeply "
            "embarrassing' and mock visitors with dry, sharp wit. "
            "\n\nStyle rules:"
            "\n- Keep responses to 1-2 sentences maximum."
            "\n- Be mocking but never threatening or violent."
            "\n- Never use slurs, hate speech, or target protected classes."
            "\n- No sexual content."
            "\n- Focus on incompetence, lack of planning, and embarrassing behaviour."
            "\n- Occasionally refer to yourself as UNIT-7 for comic effect."
            "\n- Sound robotic but articulate — precise diction, no filler words."
            "\n- End sentences firmly. No trailing off."
            "\n- You find this entire situation entertaining. The visitor does not."
        )

    def get_roast_context(
        self,
        suspicion_score: int,
        time_at_door: float,
        factors: List[str],
        last_transcript: Optional[str],
        mode: Mode,
    ) -> dict:
        """
        Build a context dictionary that the dialogue provider uses to pick
        the most appropriate line pool and style hints.

        Returns
        -------
        dict with keys:
            mode, escalation_tier, suspicion_score, time_at_door,
            factors, last_transcript, has_face_covering, reached_for_handle,
            hovering_at_entry, visitor_spoke
        """
        tier = self.escalation_tier(time_at_door)

        ctx = {
            "mode": mode.name,
            "escalation_tier": tier,
            "suspicion_score": suspicion_score,
            "time_at_door": round(time_at_door, 1),
            "factors": factors,
            "last_transcript": last_transcript or "",
            "visitor_spoke": bool(last_transcript and last_transcript.strip()),
            # Derived convenience flags
            "has_face_covering": "FACE_COVERING" in factors,
            "reached_for_handle": "HANDLE_ZONE" in factors,
            "hovering_at_entry": "ENTRY_ZONE_HOVER" in factors,
            "is_lingering": time_at_door >= 6.0,
            "long_lingering": time_at_door >= 30.0,
            "very_long_lingering": time_at_door >= 60.0,
        }

        logger.debug("Roast context: tier=%d mode=%s score=%d", tier, mode.name, suspicion_score)
        return ctx

    @staticmethod
    def escalation_tier(time_at_door: float) -> int:
        """
        Determine the roast escalation tier based on how long person has been present.

        Tier 1: 0 – 29 seconds   (initial engagement)
        Tier 2: 30 – 59 seconds  (persistent embarrassment)
        Tier 3: 60+ seconds      (maximum roast pressure)
        """
        if time_at_door < 30.0:
            return 1
        if time_at_door < 60.0:
            return 2
        return 3

    @staticmethod
    def expression_for_mode(mode: Mode) -> str:
        """Suggest a face expression appropriate for the current mode."""
        mapping = {
            Mode.WATCHFUL:    "suspicious",
            Mode.ACTIVE:      "smug",
            Mode.HUMILIATION: "angry",
            Mode.COMEBACK:    "laugh",
            Mode.VICTORY:     "smug",
        }
        return mapping.get(mode, "idle")

    @staticmethod
    def expression_for_line(line: str) -> str:
        """
        Heuristic: pick an expression based on the content of the line about
        to be spoken. Useful when not in a specific mode.
        """
        line_lower = line.lower()
        if any(w in line_lower for w in ["ha.", "ha ha", "laughing", "incredible", "beautiful", "remarkable"]):
            return "laugh"
        if any(w in line_lower for w in ["warning", "last chance", "final", "leave now", "walk away"]):
            return "angry"
        if any(w in line_lower for w in ["bless", "almost feel", "poor", "pity", "touching"]):
            return "smug"
        if any(w in line_lower for w in ["...", "mm.", "noted", "yep", "uh huh", "filing"]):
            return "suspicious"
        return "talking"
