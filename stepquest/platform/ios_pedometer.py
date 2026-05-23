"""
iOS Hardware Step Counter — CoreMotion / PyObjC Implementation

Hardware used: CMPedometer (driven by the M-series motion coprocessor)
  - Available on iPhone 5s and later, all modern iPads with M-chip
  - Low power; hardware-counted even when the app is backgrounded
  - CMPedometer.isStepCountingAvailable() guards against unsupported devices

Required Info.plist keys
────────────────────────
Add these entries via Xcode (select Info.plist → + row) or by editing
the raw XML. The kivy-ios toolchain merges a custom Info.plist if you
place one at the project root.

  <key>NSMotionUsageDescription</key>
  <string>StepQuest uses motion data to count your steps and earn rewards.</string>

Required Xcode build settings
─────────────────────────────
1. In the Xcode project navigator, select your target → "Build Phases".
2. Under "Link Binary With Libraries", click + and add:
       CoreMotion.framework
3. Ensure "CoreMotion" is NOT listed under "Excluded Source File Names".

PyObjC availability note:
  `import CoreMotion` only works inside a Kivy-iOS binary built with
  kivy-ios's toolchain. On the desktop the import fails and we raise
  ImportError which StepTracker catches to activate the simulated counter.
"""

import threading


class IOSStepCounter:
    """
    Wraps CMPedometer to provide live step updates via a Python callback.
    Updates start from "now" each session — resets at app launch, not midnight.
    For cumulative daily totals, persist the start-of-day reading separately.
    """

    def __init__(self):
        self._stop_event = threading.Event()
        self._pedometer = None

    def request_permissions(self):
        """
        CoreMotion presents its own permission dialog on first CMPedometer use.
        The NSMotionUsageDescription string from Info.plist is shown in that
        dialog. No explicit Python call is required here.
        """
        pass

    def run_loop(self, callback):
        """
        Starts CMPedometer updates from the current time.
        `callback(int)` is invoked on CMPedometer's internal queue; StepTracker
        will safely marshal it back to the Kivy main thread.

        Raises ImportError if CoreMotion is unavailable (non-iOS build), which
        StepTracker interprets as a signal to use the simulated fallback.
        """
        try:
            import CoreMotion    # type: ignore  — only in kivy-ios builds
            import Foundation    # type: ignore

            if not CoreMotion.CMPedometer.isStepCountingAvailable():
                # Device doesn't have a motion coprocessor — fall back silently
                return

            pedometer = CoreMotion.CMPedometer.alloc().init()
            self._pedometer = pedometer

            start_date = Foundation.NSDate.date()  # "now"

            def _handler(data, error):
                """CMPedometer calls this whenever step count updates."""
                if data is not None and error is None:
                    steps = int(data.numberOfSteps())
                    callback(steps)

            pedometer.startPedometerUpdatesFromDate_withHandler_(
                start_date, _handler
            )

            # Hold the thread open — CMPedometer fires events asynchronously
            self._stop_event.wait()
            pedometer.stopPedometerUpdates()

        except ImportError:
            # Not running in a kivy-ios binary — caller falls back to simulator
            raise

        except Exception as exc:
            print(f"[IOSStepCounter] CoreMotion error: {exc}")

    def stop(self):
        self._stop_event.set()
        if self._pedometer:
            try:
                self._pedometer.stopPedometerUpdates()
            except Exception:
                pass
