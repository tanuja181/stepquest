"""
Step Tracking Engine

Platform dispatch:
  Android  → platform.android_pedometer.AndroidStepCounter
               Uses TYPE_STEP_COUNTER hardware sensor via Pyjnius.
               Requires: ACTIVITY_RECOGNITION permission (Android 10+).

  iOS      → platform.ios_pedometer.IOSStepCounter
               Uses CMPedometer from CoreMotion via PyObjC.
               Requires: NSMotionUsageDescription in Info.plist.

  Desktop  → _SimulatedStepCounter (inline, no native deps)
               Emits ~100 steps/min so UI development is unblocked.

The `steps` Kivy NumericProperty on StepTracker means any KV widget
can do `text: str(app.tracker.steps)` and auto-update on every change.
"""

import sys
import threading
import time

from kivy.event import EventDispatcher
from kivy.properties import NumericProperty


def _detect_platform() -> str:
    """Returns 'android', 'ios', or 'desktop'."""
    if "ANDROID_ARGUMENT" in __import__("os").environ:
        return "android"
    if sys.platform == "darwin":
        # Rough check: real iOS device lacks /proc; simulator has it but also
        # sets SIMULATOR_DEVICE_NAME. For a real binary, check kivy's platform.
        try:
            from kivy.utils import platform  # type: ignore
            if platform == "ios":
                return "ios"
        except ImportError:
            pass
    return "desktop"


PLATFORM = _detect_platform()


class StepTracker(EventDispatcher):
    """
    Observable, platform-transparent step counter.

    Binding example (in a screen's on_enter)::

        app.tracker.bind(steps=self._on_steps_update)

    The binding fires on the Kivy main thread — safe for direct UI mutations.
    """

    steps = NumericProperty(0)
    daily_goal = NumericProperty(10_000)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._running = False
        self._thread: "threading.Thread | None" = None
        self._impl = self._make_impl()

    # ── Public API ─────────────────────────────────────────────────────────────

    def start(self):
        """Begin counting. Safe to call multiple times."""
        if self._running:
            return
        self._running = True
        self._impl.request_permissions()
        self._thread = threading.Thread(
            target=self._impl.run_loop,
            args=(self._dispatch_count,),
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        """Release sensor resources and exit the polling thread."""
        self._running = False
        self._impl.stop()

    @property
    def progress_fraction(self) -> float:
        """0.0–1.0 progress toward daily_goal, capped at 1.0."""
        return min(self.steps / max(self.daily_goal, 1), 1.0)

    # ── Private ────────────────────────────────────────────────────────────────

    def _dispatch_count(self, count: int):
        """Platform implementations call this; we jump back to the main thread."""
        from kivy.clock import Clock
        Clock.schedule_once(lambda dt: setattr(self, "steps", count), 0)

    def _make_impl(self):
        if PLATFORM == "android":
            from platform.android_pedometer import AndroidStepCounter
            return AndroidStepCounter()
        if PLATFORM == "ios":
            from platform.ios_pedometer import IOSStepCounter
            return IOSStepCounter()
        return _SimulatedStepCounter()


class _SimulatedStepCounter:
    """
    Desktop fallback — emits a synthetic step stream for UI development.
    Tries Plyer's accelerometer first; falls back to a time-based ticker.
    """

    def __init__(self):
        self._active = True

    def request_permissions(self):
        pass

    def run_loop(self, callback):
        count = 0
        try:
            from plyer import accelerometer  # type: ignore
            accelerometer.enable()
            prev_z = 0.0
            while self._active:
                time.sleep(0.1)
                val = accelerometer.acceleration
                if val and val[2] is not None:
                    z = val[2]
                    # Zero-crossing step detection on Z axis
                    if prev_z < 9.0 and z >= 9.0:
                        count += 1
                        callback(count)
                    prev_z = z
            accelerometer.disable()
        except Exception:
            # Pure ticker fallback — 100 steps / 60 sec cadence
            while self._active:
                time.sleep(0.6)
                count += 1
                callback(count)

    def stop(self):
        self._active = False
