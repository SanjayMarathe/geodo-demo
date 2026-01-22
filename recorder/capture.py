"""Screenshot capture module using mss for fast screen capture."""

import os
import time
import threading
from pathlib import Path
from typing import Callable, Optional
from dataclasses import dataclass

import mss
import mss.tools


@dataclass
class ScreenshotEvent:
    """Represents a captured screenshot."""
    timestamp: int  # milliseconds since session start
    path: str  # relative path to screenshot file
    width: int
    height: int


class ScreenCapture:
    """Handles screenshot capture at configurable FPS."""

    def __init__(self):
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._session_dir: Optional[Path] = None
        self._start_time: float = 0
        self._screenshot_count: int = 0
        self._callback: Optional[Callable[[ScreenshotEvent], None]] = None
        self._fps: float = 1.0

    def start(
        self,
        session_dir: str,
        fps: float = 1.0,
        callback: Optional[Callable[[ScreenshotEvent], None]] = None
    ) -> None:
        """Start capturing screenshots.

        Args:
            session_dir: Directory to save screenshots
            fps: Frames per second (default 1.0)
            callback: Optional callback for each screenshot event
        """
        if self._running:
            raise RuntimeError("Capture already running")

        self._session_dir = Path(session_dir)
        self._screenshots_dir = self._session_dir / "screenshots"
        self._screenshots_dir.mkdir(parents=True, exist_ok=True)

        self._fps = fps
        self._callback = callback
        self._screenshot_count = 0
        self._start_time = time.time()
        self._running = True

        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop capturing screenshots."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _capture_loop(self) -> None:
        """Main capture loop running in background thread."""
        interval = 1.0 / self._fps

        with mss.mss() as sct:
            # Get primary monitor
            monitor = sct.monitors[1]  # monitors[0] is all monitors combined

            while self._running:
                loop_start = time.time()

                try:
                    # Capture screenshot
                    screenshot = sct.grab(monitor)

                    # Calculate timestamp
                    timestamp = int((time.time() - self._start_time) * 1000)

                    # Save to file
                    filename = f"{self._screenshot_count:06d}.png"
                    filepath = self._screenshots_dir / filename
                    mss.tools.to_png(screenshot.rgb, screenshot.size, output=str(filepath))

                    # Create event
                    event = ScreenshotEvent(
                        timestamp=timestamp,
                        path=f"screenshots/{filename}",
                        width=screenshot.width,
                        height=screenshot.height
                    )

                    self._screenshot_count += 1

                    # Notify callback
                    if self._callback:
                        self._callback(event)

                except Exception as e:
                    print(f"Screenshot capture error: {e}")

                # Sleep for remaining interval
                elapsed = time.time() - loop_start
                sleep_time = max(0, interval - elapsed)
                if sleep_time > 0:
                    time.sleep(sleep_time)

    @property
    def is_running(self) -> bool:
        """Check if capture is currently running."""
        return self._running

    @property
    def screenshot_count(self) -> int:
        """Get number of screenshots captured."""
        return self._screenshot_count


# Module-level singleton for easy access
_capture = ScreenCapture()


def start_capture(
    session_dir: str,
    fps: float = 1.0,
    callback: Optional[Callable[[ScreenshotEvent], None]] = None
) -> None:
    """Start capturing screenshots."""
    _capture.start(session_dir, fps, callback)


def stop_capture() -> None:
    """Stop capturing screenshots."""
    _capture.stop()


def is_capturing() -> bool:
    """Check if capture is running."""
    return _capture.is_running


def get_screenshot_count() -> int:
    """Get number of screenshots captured."""
    return _capture.screenshot_count
