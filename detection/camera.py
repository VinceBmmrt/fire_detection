"""Camera backends: OpenCVCamera, RealSenseCamera (lazy import), and create_camera factory."""
import logging
from abc import ABC, abstractmethod

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class BaseCamera(ABC):
    @abstractmethod
    def read(self) -> np.ndarray | None:
        """Return BGR frame or None on failure."""

    @abstractmethod
    def reconnect(self) -> bool:
        """Attempt to reconnect. Return True on success."""

    @abstractmethod
    def release(self) -> None:
        pass


class OpenCVCamera(BaseCamera):
    def __init__(self, source: int | str, width: int, height: int, fps: int):
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self._cap: cv2.VideoCapture | None = None
        self._open()

    def _open(self) -> None:
        self._cap = cv2.VideoCapture(self.source)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self._cap.set(cv2.CAP_PROP_FPS, self.fps)

    def read(self) -> np.ndarray | None:
        if self._cap is None or not self._cap.isOpened():
            return None
        ok, frame = self._cap.read()
        return frame if ok else None

    def reconnect(self) -> bool:
        logger.warning("Reconnecting camera source=%s", self.source)
        if self._cap:
            self._cap.release()
        self._open()
        return self._cap.isOpened()

    def release(self) -> None:
        if self._cap:
            self._cap.release()
            self._cap = None


class RealSenseCamera(BaseCamera):
    """Intel RealSense D435i — pyrealsense2 is lazy so non-Jetson machines are unaffected."""

    def __init__(self, width: int, height: int, fps: int):
        import pyrealsense2 as rs  # noqa: PLC0415

        self._pipeline = rs.pipeline()
        cfg = rs.config()
        cfg.enable_stream(rs.stream.color, width, height, rs.format.bgr8, fps)
        self._pipeline.start(cfg)

    def read(self) -> np.ndarray | None:
        frames = self._pipeline.wait_for_frames(timeout_ms=5000)
        color = frames.get_color_frame()
        return np.asanyarray(color.get_data()) if color else None

    def reconnect(self) -> bool:
        logger.warning("Restarting RealSense pipeline")
        try:
            self._pipeline.stop()
            self._pipeline.start()
            return True
        except Exception:
            return False

    def release(self) -> None:
        self._pipeline.stop()


def create_camera(cfg: dict) -> BaseCamera:
    cam = cfg["camera"]
    w, h, fps = cam["width"], cam["height"], cam["fps"]
    if cam["backend"] == "realsense":
        return RealSenseCamera(w, h, fps)
    return OpenCVCamera(cam["source"], w, h, fps)
