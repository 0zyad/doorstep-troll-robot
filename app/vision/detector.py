"""
app/vision/detector.py
Person detection module.
Uses YOLOv8 for primary detection with automatic fallback to OpenCV HOG.
In simulation mode returns synthetic detections controlled by a flag.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class DetectionResult:
    """
    Single person detection result.

    bbox        : [x1, y1, x2, y2] pixel coordinates
    confidence  : detection confidence 0-1
    class_name  : detected class label
    has_face_covering : heuristic flag — True if upper body region appears masked
    """
    bbox: List[float]          # [x1, y1, x2, y2]
    confidence: float
    class_name: str = "person"
    has_face_covering: bool = False


def _check_face_covering(frame: np.ndarray, bbox: List[float]) -> bool:
    """
    Heuristic: compare mean brightness of the upper 30% of the person bbox
    (face region) with the lower 30% (body region).
    If the face region is significantly *darker* than the body, it suggests
    a mask, hood, or face covering.
    """
    x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
    h = y2 - y1
    if h < 40:          # bbox too small to analyse reliably
        return False

    face_y1 = y1
    face_y2 = y1 + int(h * 0.30)
    body_y1 = y2 - int(h * 0.30)
    body_y2 = y2

    face_crop = frame[face_y1:face_y2, x1:x2]
    body_crop = frame[body_y1:body_y2, x1:x2]

    if face_crop.size == 0 or body_crop.size == 0:
        return False

    face_brightness = float(np.mean(face_crop))
    body_brightness = float(np.mean(body_crop))

    # If face is >35% darker than the body, flag as covering
    if body_brightness > 20 and (face_brightness / body_brightness) < 0.65:
        return True
    return False


class PersonDetector:
    """
    Detects people in camera frames.

    Priority:
      1. YOLOv8 (ultralytics) — if model file found
      2. OpenCV HOG pedestrian detector — automatic fallback
      3. Simulation mode — returns synthetic detections when sim_person_present=True
    """

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.45,
        simulation_mode: bool = False,
    ):
        self.confidence_threshold = confidence_threshold
        self.simulation_mode = simulation_mode
        self.sim_person_present: bool = False   # toggled by simulation triggers

        self._yolo = None
        self._hog = None

        if simulation_mode:
            logger.info("PersonDetector: simulation mode active — no model loaded")
            return

        # Try to load YOLOv8
        self._load_yolo(model_path)

        # If YOLO unavailable, set up HOG fallback
        if self._yolo is None:
            self._setup_hog()

    # ── Model loading ──────────────────────────────────────────────────────────

    def _load_yolo(self, model_path: str) -> None:
        """Attempt to load a YOLO model; silently skip on failure."""
        try:
            from ultralytics import YOLO
            path = Path(model_path)
            # ultralytics auto-downloads if name-only (e.g. "yolov8n.pt")
            self._yolo = YOLO(str(path))
            logger.info("PersonDetector: YOLOv8 loaded from %s", model_path)
        except Exception as exc:
            logger.warning("YOLOv8 load failed (%s) — falling back to HOG", exc)
            self._yolo = None

    def _setup_hog(self) -> None:
        """Set up OpenCV HOG pedestrian detector as fallback."""
        try:
            import cv2
            hog = cv2.HOGDescriptor()
            hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            self._hog = hog
            logger.info("PersonDetector: OpenCV HOG detector ready (fallback)")
        except Exception as exc:
            logger.error("HOG detector setup failed: %s", exc)
            self._hog = None

    # ── Detection ─────────────────────────────────────────────────────────────

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """
        Run detection on a frame.
        Returns a list of DetectionResult objects (may be empty).
        """
        if self.simulation_mode:
            return self._simulate_detections(frame)

        if self._yolo is not None:
            return self._detect_yolo(frame)

        if self._hog is not None:
            return self._detect_hog(frame)

        logger.debug("No detector available — returning empty results")
        return []

    def _simulate_detections(self, frame: np.ndarray) -> List[DetectionResult]:
        """Return a synthetic person detection when sim_person_present is True."""
        if not self.sim_person_present:
            return []
        h, w = frame.shape[:2]
        # Synthetic person: centre of frame, occupies ~20% width and 60% height
        x1 = int(w * 0.40)
        y1 = int(h * 0.10)
        x2 = int(w * 0.60)
        y2 = int(h * 0.85)
        return [DetectionResult(
            bbox=[x1, y1, x2, y2],
            confidence=0.92,
            class_name="person",
            has_face_covering=False,
        )]

    def _detect_yolo(self, frame: np.ndarray) -> List[DetectionResult]:
        """Run YOLOv8 inference and extract person detections."""
        results = self._yolo(frame, verbose=False)
        detections: List[DetectionResult] = []

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0])
                label = result.names.get(cls_id, "")
                conf = float(box.conf[0])
                if label != "person" or conf < self.confidence_threshold:
                    continue
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                covering = _check_face_covering(frame, [x1, y1, x2, y2])
                detections.append(DetectionResult(
                    bbox=[x1, y1, x2, y2],
                    confidence=conf,
                    class_name="person",
                    has_face_covering=covering,
                ))

        return detections

    def _detect_hog(self, frame: np.ndarray) -> List[DetectionResult]:
        """Run OpenCV HOG pedestrian detector."""
        try:
            import cv2
        except ImportError:
            return []

        # Resize for faster processing
        scale_w, scale_h = 640, 360
        small = cv2.resize(frame, (scale_w, scale_h))
        rects, weights = self._hog.detectMultiScale(
            small,
            winStride=(8, 8),
            padding=(8, 8),
            scale=1.05,
        )

        h_ratio = frame.shape[0] / scale_h
        w_ratio = frame.shape[1] / scale_w

        detections: List[DetectionResult] = []
        for (x, y, w, h), conf in zip(rects, weights):
            # Scale back to original frame coordinates
            x1 = int(x * w_ratio)
            y1 = int(y * h_ratio)
            x2 = int((x + w) * w_ratio)
            y2 = int((y + h) * h_ratio)
            if float(conf) < self.confidence_threshold:
                continue
            covering = _check_face_covering(frame, [x1, y1, x2, y2])
            detections.append(DetectionResult(
                bbox=[x1, y1, x2, y2],
                confidence=min(float(conf), 1.0),
                class_name="person",
                has_face_covering=covering,
            ))

        return detections

    # ── Drawing ───────────────────────────────────────────────────────────────

    def draw_detections(self, frame: np.ndarray, detections: List[DetectionResult]) -> np.ndarray:
        """Annotate a frame with bounding boxes and labels. Returns the frame."""
        try:
            import cv2
        except ImportError:
            return frame

        for det in detections:
            x1, y1, x2, y2 = int(det.bbox[0]), int(det.bbox[1]), int(det.bbox[2]), int(det.bbox[3])
            color = (0, 0, 255) if det.has_face_covering else (0, 255, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"{det.class_name} {det.confidence:.2f}"
            if det.has_face_covering:
                label += " [MASK]"
            cv2.putText(
                frame, label, (x1, y1 - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2,
            )

        return frame
