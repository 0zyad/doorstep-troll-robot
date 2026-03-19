"""
app/suspicion.py
Suspicion scoring engine.
Accumulates evidence from each detection frame and zones to produce a
numerical suspicion score with factor labels.
"""

import logging
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List

logger = logging.getLogger(__name__)


class SuspicionFactor(Enum):
    """Individual factors that contribute to the suspicion score."""
    PERSON_PRESENT      = auto()   # +1  — someone is here
    LINGERING_6S        = auto()   # +2  — been here 6+ seconds
    LINGERING_10S       = auto()   # +2  — been here 10+ seconds
    LINGERING_20S       = auto()   # +3  — been here 20+ seconds
    FACE_COVERING       = auto()   # +2  — face mask / covering detected
    HANDLE_ZONE         = auto()   # +2  — reaching toward door handle area
    REPEATED_HESITATION = auto()   # +1  — multiple back-and-forth movements
    ENTRY_ZONE_HOVER    = auto()   # +1  — standing right at door threshold


# How many points each factor contributes
FACTOR_WEIGHTS: dict = {
    SuspicionFactor.PERSON_PRESENT:      1,
    SuspicionFactor.LINGERING_6S:        2,
    SuspicionFactor.LINGERING_10S:       2,
    SuspicionFactor.LINGERING_20S:       3,
    SuspicionFactor.FACE_COVERING:       2,
    SuspicionFactor.HANDLE_ZONE:         2,
    SuspicionFactor.REPEATED_HESITATION: 1,
    SuspicionFactor.ENTRY_ZONE_HOVER:    1,
}


@dataclass
class SuspicionScore:
    """
    Snapshot of the current suspicion assessment.

    score          : total integer score (sum of active factor weights)
    factors        : list of active SuspicionFactor enums
    time_at_door   : seconds the current person has been visible
    person_present : is a person currently in frame?
    """
    score: int = 0
    factors: List[SuspicionFactor] = field(default_factory=list)
    time_at_door: float = 0.0
    person_present: bool = False

    def factor_names(self) -> List[str]:
        """Return factor enum names as plain strings (useful for JSON)."""
        return [f.name for f in self.factors]


class SuspicionEngine:
    """
    Maintains running suspicion state and recomputes the score on each update.

    The engine is stateless between resets — call reset() when a new person
    arrives (or after a cooldown period).
    """

    def __init__(self):
        self._first_seen: float = 0.0
        self._position_history: List[float] = []   # X-centre history for hesitation detection
        self._hesitation_count: int = 0
        self._has_been_flagged_mask: bool = False
        self._has_been_in_handle: bool = False
        self._has_been_in_entry: bool = False
        self.reset()

    def reset(self) -> None:
        """Clear all accumulated suspicion state. Call when person leaves."""
        self._first_seen = 0.0
        self._position_history = []
        self._hesitation_count = 0
        self._has_been_flagged_mask = False
        self._has_been_in_handle = False
        self._has_been_in_entry = False
        logger.debug("SuspicionEngine reset")

    def update(
        self,
        detection_result,          # DetectionResult or None
        time_at_door: float,
        zones_active: List[str],   # list of zone name strings
    ) -> SuspicionScore:
        """
        Compute and return a new SuspicionScore given the latest frame data.

        Parameters
        ----------
        detection_result : DetectionResult | None
            Latest detection from PersonDetector, or None if no person.
        time_at_door : float
            Seconds the current person has been visible.
        zones_active : list of str
            Zone names the person currently overlaps (from ZoneMonitor).
        """
        if detection_result is None:
            return SuspicionScore(score=0, factors=[], time_at_door=0.0, person_present=False)

        active_factors: List[SuspicionFactor] = []

        # ── Core presence ──────────────────────────────────────────────────────
        active_factors.append(SuspicionFactor.PERSON_PRESENT)

        # ── Lingering thresholds ───────────────────────────────────────────────
        if time_at_door >= 6.0:
            active_factors.append(SuspicionFactor.LINGERING_6S)
        if time_at_door >= 10.0:
            active_factors.append(SuspicionFactor.LINGERING_10S)
        if time_at_door >= 20.0:
            active_factors.append(SuspicionFactor.LINGERING_20S)

        # ── Face covering ──────────────────────────────────────────────────────
        if detection_result.has_face_covering:
            self._has_been_flagged_mask = True
        if self._has_been_flagged_mask:
            active_factors.append(SuspicionFactor.FACE_COVERING)

        # ── Handle zone ────────────────────────────────────────────────────────
        if "HANDLE_ZONE" in zones_active:
            self._has_been_in_handle = True
        if self._has_been_in_handle:
            active_factors.append(SuspicionFactor.HANDLE_ZONE)

        # ── Entry zone hover ───────────────────────────────────────────────────
        if "ENTRY_ZONE" in zones_active:
            self._has_been_in_entry = True
        if self._has_been_in_entry:
            active_factors.append(SuspicionFactor.ENTRY_ZONE_HOVER)

        # ── Hesitation detection ───────────────────────────────────────────────
        bbox = detection_result.bbox
        cx = (bbox[0] + bbox[2]) / 2.0   # X centre of bounding box

        self._position_history.append(cx)
        # Keep only last 20 frames of history
        if len(self._position_history) > 20:
            self._position_history.pop(0)

        # Count direction reversals (back-and-forth)
        if len(self._position_history) >= 4:
            reversals = 0
            for i in range(2, len(self._position_history)):
                prev_dir = self._position_history[i - 1] - self._position_history[i - 2]
                curr_dir = self._position_history[i] - self._position_history[i - 1]
                if abs(prev_dir) > 5 and abs(curr_dir) > 5:
                    if (prev_dir > 0) != (curr_dir > 0):
                        reversals += 1
            if reversals >= 2:
                self._hesitation_count += 1

        if self._hesitation_count >= 3:
            active_factors.append(SuspicionFactor.REPEATED_HESITATION)

        # ── Compute total score ────────────────────────────────────────────────
        total = sum(FACTOR_WEIGHTS[f] for f in active_factors)

        result = SuspicionScore(
            score=total,
            factors=active_factors,
            time_at_door=time_at_door,
            person_present=True,
        )

        logger.debug("Suspicion score=%d factors=%s", total, [f.name for f in active_factors])
        return result

    def get_roast_context(self) -> dict:
        """
        Return a dict of contextual hints for the dialogue manager,
        describing what suspicious behaviours are currently active.
        """
        return {
            "has_face_covering": self._has_been_flagged_mask,
            "reached_for_handle": self._has_been_in_handle,
            "hovering_at_entry": self._has_been_in_entry,
            "hesitation_count": self._hesitation_count,
        }
