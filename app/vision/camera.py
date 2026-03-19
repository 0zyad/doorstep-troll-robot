"""
app/vision/camera.py
Camera capture module.
Provides CameraCapture (real hardware) and SimulatedCamera (for testing).
Both expose an identical async interface.
"""

import asyncio
import logging
import time
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)


class CameraCapture:
    """
    Wraps OpenCV VideoCapture in an async-friendly interface.
    Reads frames in a background thread to avoid blocking the event loop.
    """

    def __init__(self):
        self._cap = None
        self._latest_frame: Optional[np.ndarray] = None
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None

    async def start(
        self,
        camera_index: int = 0,
        width: int = 1280,
        height: int = 720,
        fps: int = 15,
    ) -> bool:
        """
        Open the camera and start the background capture loop.
        Returns True on success, False if the camera cannot be opened.
        """
        try:
            import cv2
        except ImportError:
            logger.error("OpenCV not installed — cannot open camera")
            return False

        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            logger.error("Camera index %d could not be opened", camera_index)
            return False

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        self._cap = cap
        self._running = True

        # Start background frame reader
        self._task = asyncio.create_task(self._capture_loop(fps))
        logger.info(
            "Camera %d started: %dx%d @ %dfps",
            camera_index, width, height, fps,
        )
        return True

    async def _capture_loop(self, fps: int) -> None:
        """Background loop that continuously reads frames from OpenCV."""
        interval = 1.0 / max(fps, 1)
        loop = asyncio.get_event_loop()

        while self._running:
            try:
                # Read in executor to avoid blocking event loop
                ret, frame = await loop.run_in_executor(None, self._cap.read)
                if ret and frame is not None:
                    self._latest_frame = frame
                else:
                    logger.warning("Camera read returned no frame")
                    await asyncio.sleep(interval * 2)
                    continue
            except Exception as exc:
                logger.error("Camera capture error: %s", exc)
                await asyncio.sleep(interval)
                continue

            await asyncio.sleep(interval)

    def get_frame(self) -> Optional[np.ndarray]:
        """Return the most recently captured frame, or None if unavailable."""
        return self._latest_frame

    def stop(self) -> None:
        """Stop the capture loop and release the camera."""
        self._running = False
        if self._task:
            self._task.cancel()
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        logger.info("Camera released")


class SimulatedCamera:
    """
    Fake camera for development/testing without physical hardware.
    Returns a static frame with a green person-shaped rectangle.
    Optionally animates the rectangle slightly to simulate movement.
    """

    def __init__(self, width: int = 1280, height: int = 720):
        self.width = width
        self.height = height
        self._frame = self._build_base_frame()
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._frame_count: int = 0

    def _build_base_frame(self) -> np.ndarray:
        """
        Construct a synthetic doorstep scene frame:
        - Dark grey background
        - Lighter grey 'door' rectangle
        - Green person-shaped rectangle (body) + small flesh-tone oval (head)
        """
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Background — dark grey
        frame[:] = (40, 40, 40)

        # Door area — lighter grey
        dx1 = int(self.width * 0.30)
        dx2 = int(self.width * 0.70)
        dy1 = int(self.height * 0.05)
        dy2 = int(self.height * 0.95)
        frame[dy1:dy2, dx1:dx2] = (80, 80, 80)

        # Person body (green)
        px1 = int(self.width * 0.44)
        px2 = int(self.width * 0.56)
        py1 = int(self.height * 0.30)
        py2 = int(self.height * 0.85)
        frame[py1:py2, px1:px2] = (0, 200, 60)

        # Person head (slightly brighter)
        hx1 = int(self.width * 0.46)
        hx2 = int(self.width * 0.54)
        hy1 = int(self.height * 0.15)
        hy2 = int(self.height * 0.30)
        frame[hy1:hy2, hx1:hx2] = (60, 160, 200)

        # Label
        try:
            import cv2
            cv2.putText(
                frame, "SIMULATED CAMERA", (20, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2,
            )
        except ImportError:
            pass

        return frame

    async def start(
        self,
        camera_index: int = 0,
        width: int = 1280,
        height: int = 720,
        fps: int = 15,
    ) -> bool:
        """Initialise the simulated camera (always succeeds)."""
        self.width = width
        self.height = height
        self._frame = self._build_base_frame()
        self._running = True
        self._task = asyncio.create_task(self._animate_loop(fps))
        logger.info("SimulatedCamera started: %dx%d @ %dfps", width, height, fps)
        return True

    async def _animate_loop(self, fps: int) -> None:
        """Subtle per-frame animation: shift person rectangle by a few pixels."""
        interval = 1.0 / max(fps, 1)
        import math
        while self._running:
            self._frame_count += 1
            # Rebuild base and add slight wobble
            frame = self._build_base_frame()
            offset = int(math.sin(self._frame_count * 0.05) * 4)
            # Shift person column slightly
            person_col = int(self.width * 0.44) + offset
            py1 = int(self.height * 0.30)
            py2 = int(self.height * 0.85)
            pw = int(self.width * 0.12)
            if 0 <= person_col and person_col + pw < self.width:
                frame[py1:py2, person_col:person_col + pw] = (0, 200, 60)
            self._frame = frame
            await asyncio.sleep(interval)

    def get_frame(self) -> Optional[np.ndarray]:
        """Return the current synthetic frame."""
        return self._frame.copy()

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
        logger.info("SimulatedCamera stopped")


def create_camera(simulation_mode: bool = False) -> "CameraCapture | SimulatedCamera":
    """Factory: returns the appropriate camera implementation."""
    if simulation_mode:
        logger.info("Using SimulatedCamera (simulation mode)")
        return SimulatedCamera()
    return CameraCapture()
