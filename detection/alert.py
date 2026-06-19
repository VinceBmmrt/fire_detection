"""Alert system: handlers and sliding-window AlertManager."""
import logging
import time
from abc import ABC, abstractmethod
from collections import deque
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class AlertHandler(ABC):
    @abstractmethod
    def trigger(self, label: str, frame: np.ndarray | None) -> None:
        pass


class ConsoleAlertHandler(AlertHandler):
    def __init__(self, save_image: bool, save_dir: str):
        self._save_image = save_image
        self._save_dir = Path(save_dir)

    def trigger(self, label: str, frame: np.ndarray | None) -> None:
        print(f"[ALERT] {label.upper()} DETECTED")
        if self._save_image and frame is not None:
            self._save_dir.mkdir(parents=True, exist_ok=True)
            ts = int(time.time())
            path = self._save_dir / f"{label}_{ts}.jpg"
            cv2.imwrite(str(path), frame)
            logger.info("Saved alert image: %s", path)


class WebhookAlertHandler(AlertHandler):
    def trigger(self, label: str, frame: np.ndarray | None) -> None:
        raise NotImplementedError("WebhookAlertHandler not yet implemented")


class AgentToolHandler(AlertHandler):
    """Future integration point for AI agent tool call — do not change caller code."""

    def trigger(self, label: str, frame: np.ndarray | None) -> None:
        raise NotImplementedError("AgentToolHandler not yet implemented")


def build_handler(cfg: dict) -> AlertHandler:
    kind = cfg.get("handler", "console")
    if kind == "console":
        return ConsoleAlertHandler(cfg.get("save_image", False), cfg.get("save_dir", "alerts/"))
    if kind == "webhook":
        return WebhookAlertHandler()
    if kind == "agent":
        return AgentToolHandler()
    raise ValueError(f"Unknown handler: {kind}")


class AlertManager:
    """Generic sliding-window alert manager — label-agnostic."""

    def __init__(self, handler: AlertHandler, min_trigger_frames: int, cooldown_seconds: float):
        self._handler = handler
        self._min_trigger_frames = min_trigger_frames
        self._cooldown = cooldown_seconds
        self._window: deque[bool] = deque(maxlen=min_trigger_frames)
        self._last_alert: float = 0.0

    def update(self, label: str, detected: bool, frame: np.ndarray | None = None) -> None:
        self._window.append(detected)
        if (
            len(self._window) == self._min_trigger_frames
            and all(self._window)
            and (time.time() - self._last_alert) >= self._cooldown
        ):
            self._last_alert = time.time()
            self._handler.trigger(label, frame)
