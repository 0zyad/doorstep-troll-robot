"""
app/vision/zones.py
Zone detection module.
Defines spatial zones within the camera frame and checks whether detected
persons are inside them.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Zone:
    """
    A named rectangular region defined as fractions of frame dimensions.

    Attributes:
        name   : human-readable zone label
        x, y   : top-left corner (0.0 – 1.0 fractions)
        w, h   : width and height (fractions)
        color  : BGR tuple used when drawing the zone overlay
    """
    name: str
    x: float       # fractional left edge
    y: float       # fractional top edge
    w: float       # fractional width
    h: float       # fractional height
    color: Tuple[int, int, int]  # BGR

    def to_pixels(self, frame_width: int, frame_height: int) -> Tuple[int, int, int, int]:
        """Return (x1, y1, x2, y2) pixel coordinates for this zone."""
        x1 = int(self.x * frame_width)
        y1 = int(self.y * frame_height)
        x2 = int((self.x + self.w) * frame_width)
        y2 = int((self.y + self.h) * frame_height)
        return x1, y1, x2, y2


class ZoneMonitor:
    """
    Manages the set of detection zones and provides overlap-checking utilities.

    Predefined zones (centred on a typical doorway composition):
        DOOR_ZONE    — the full door area (centre of frame, most of height)
        HANDLE_ZONE  — lower-centre, where a hand reaching for a handle appears
        ENTRY_ZONE   — bottom-centre strip, immediate door front
    """

    PREDEFINED_ZONES: Dict[str, Zone] = {
        "DOOR_ZONE": Zone(
            name="DOOR_ZONE",
            x=0.25, y=0.05, w=0.50, h=0.90,
            color=(0, 255, 0),        # green
        ),
        "HANDLE_ZONE": Zone(
            name="HANDLE_ZONE",
            x=0.40, y=0.45, w=0.20, h=0.25,
            color=(0, 165, 255),      # orange
        ),
        "ENTRY_ZONE": Zone(
            name="ENTRY_ZONE",
            x=0.30, y=0.70, w=0.40, h=0.28,
            color=(0, 0, 255),        # red
        ),
    }

    def __init__(self, frame_width: int, frame_height: int):
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.zones: Dict[str, Zone] = dict(self.PREDEFINED_ZONES)
        logger.debug(
            "ZoneMonitor init: frame=%dx%d, zones=%s",
            frame_width, frame_height, list(self.zones.keys()),
        )

    def update_frame_size(self, frame_width: int, frame_height: int) -> None:
        """Call if camera resolution changes at runtime."""
        self.frame_width = frame_width
        self.frame_height = frame_height

    # ── Core overlap logic ────────────────────────────────────────────────────

    def get_overlap_ratio(self, bbox: List[float], zone: Zone) -> float:
        """
        Compute what fraction of the *zone area* is covered by the person bbox.

        bbox format: [x1, y1, x2, y2]  (pixel coordinates or normalised 0-1)
        If values > 1 they are assumed pixel coordinates; otherwise normalised.

        Returns a float in [0.0, 1.0].
        """
        # Normalise bbox to pixel coordinates
        if all(v <= 1.0 for v in bbox):
            # Input is already normalised fractions
            bx1 = bbox[0] * self.frame_width
            by1 = bbox[1] * self.frame_height
            bx2 = bbox[2] * self.frame_width
            by2 = bbox[3] * self.frame_height
        else:
            bx1, by1, bx2, by2 = bbox[0], bbox[1], bbox[2], bbox[3]

        zx1, zy1, zx2, zy2 = zone.to_pixels(self.frame_width, self.frame_height)

        # Intersection rectangle
        ix1 = max(bx1, zx1)
        iy1 = max(by1, zy1)
        ix2 = min(bx2, zx2)
        iy2 = min(by2, zy2)

        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0

        intersection_area = (ix2 - ix1) * (iy2 - iy1)
        zone_area = (zx2 - zx1) * (zy2 - zy1)

        if zone_area <= 0:
            return 0.0

        return float(intersection_area / zone_area)

    def check_person_in_zone(
        self,
        bbox: List[float],
        zone_name: str,
        min_overlap: float = 0.05,
    ) -> bool:
        """
        Return True if the person bbox overlaps the named zone by at least
        min_overlap fraction of the zone area.

        bbox: [x1, y1, x2, y2]
        """
        zone = self.zones.get(zone_name)
        if zone is None:
            logger.warning("Unknown zone: %s", zone_name)
            return False
        return self.get_overlap_ratio(bbox, zone) >= min_overlap

    def get_active_zones(self, bbox: List[float]) -> List[str]:
        """Return names of all zones that the bbox overlaps."""
        return [
            name
            for name in self.zones
            if self.check_person_in_zone(bbox, name)
        ]

    # ── Debug drawing ─────────────────────────────────────────────────────────

    def draw_zones(self, frame: np.ndarray) -> np.ndarray:
        """
        Overlay zone rectangles on the frame for debugging.
        Returns the annotated frame (modifies in place).
        """
        try:
            import cv2
        except ImportError:
            logger.warning("OpenCV not available — cannot draw zones")
            return frame

        for zone in self.zones.values():
            x1, y1, x2, y2 = zone.to_pixels(self.frame_width, self.frame_height)
            # Semi-transparent fill
            overlay = frame.copy()
            cv2.rectangle(overlay, (x1, y1), (x2, y2), zone.color, -1)
            cv2.addWeighted(overlay, 0.15, frame, 0.85, 0, frame)
            # Solid border
            cv2.rectangle(frame, (x1, y1), (x2, y2), zone.color, 2)
            # Label
            cv2.putText(
                frame, zone.name, (x1 + 4, y1 + 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, zone.color, 1,
            )

        return frame
