"""
Android Hardware Step Counter — Pyjnius Implementation

Sensor used: Sensor.TYPE_STEP_COUNTER
  - Dedicated motion coprocessor on all modern Android devices
  - Highly accurate and extremely low battery impact
  - Returns cumulative steps since last device reboot (we baseline at start)
  - Falls back to accelerometer-based counting if the sensor is absent

Required AndroidManifest.xml declarations (add via buildozer.spec):
─────────────────────────────────────────────────────────────────────
  <!-- Permission for step counting on Android 10+ (API 29+) -->
  <uses-permission
      android:name="android.permission.ACTIVITY_RECOGNITION"/>

  <!-- Permission for body sensors (pre-API-29 fallback) -->
  <uses-permission
      android:name="android.permission.BODY_SENSORS"/>

  <!-- Declare step counter as an optional hardware feature so the app is
       still installable on devices that lack it (we fall back gracefully) -->
  <uses-feature
      android:name="android.hardware.sensor.stepcounter"
      android:required="false"/>

In buildozer.spec add to android.permissions:
  ACTIVITY_RECOGNITION, BODY_SENSORS

Background step counting:
  Import and start services/step_service.py as an Android Foreground Service
  so counting continues with the screen off. See step_service.py for details.
"""

import threading


class AndroidStepCounter:
    """
    Registers a TYPE_STEP_COUNTER SensorEventListener via Pyjnius and feeds
    step-delta events back to the StepTracker via the provided callback.
    """

    def __init__(self):
        self._stop_event = threading.Event()

    def request_permissions(self):
        """
        Triggers the runtime ACTIVITY_RECOGNITION permission dialog.
        Must be called on the main thread (Kivy's main loop thread is fine).

        On Android < 10 this is a no-op — the install-time permission suffices.
        """
        try:
            from android.permissions import request_permissions, Permission  # type: ignore
            request_permissions([Permission.ACTIVITY_RECOGNITION])
        except ImportError:
            # android.permissions is only available inside a real APK
            pass

    def run_loop(self, callback):
        """
        Registers the listener and blocks the daemon thread until stop() is
        called. Sensor events arrive asynchronously on Android's sensor thread
        and are forwarded to `callback(int)`.

        If TYPE_STEP_COUNTER is unavailable (hardware absent or permission
        denied) the method silently returns so StepTracker can use the
        simulated fallback.
        """
        try:
            from jnius import autoclass, PythonJavaClass, java_method  # type: ignore

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            SensorManager_cls = autoclass("android.hardware.SensorManager")
            Sensor = autoclass("android.hardware.Sensor")

            activity = PythonActivity.mActivity
            sensor_manager = activity.getSystemService(Context.SENSOR_SERVICE)
            step_sensor = sensor_manager.getDefaultSensor(
                Sensor.TYPE_STEP_COUNTER
            )

            if step_sensor is None:
                # Hardware pedometer absent — caller will use simulated counter
                return

            # Capture a mutable baseline reference so the inner class can write it
            baseline = [0]

            class _StepListener(PythonJavaClass):
                """
                Anonymous Java interface implementation via Pyjnius.
                Each call to onSensorChanged arrives on Android's internal
                sensor dispatch thread — safe to invoke the Python callback there
                because StepTracker always re-schedules via kivy.clock.Clock.
                """
                __javainterfaces__ = [
                    "android/hardware/SensorEventListener"
                ]

                @java_method("(Landroid/hardware/SensorEvent;)V")
                def onSensorChanged(self, event):
                    raw = int(event.values[0])
                    if baseline[0] == 0:
                        # First reading: record the reboot-cumulative baseline
                        baseline[0] = raw
                    callback(raw - baseline[0])

                @java_method("(Landroid/hardware/Sensor;I)V")
                def onAccuracyChanged(self, sensor, accuracy):
                    pass

            listener = _StepListener()
            sensor_manager.registerListener(
                listener,
                step_sensor,
                SensorManager_cls.SENSOR_DELAY_NORMAL,
            )

            # Block until stop() is signalled; sensor events fire asynchronously
            self._stop_event.wait()
            sensor_manager.unregisterListener(listener)

        except Exception as exc:
            # Broad catch so a Jnius/JVM error degrades gracefully
            print(f"[AndroidStepCounter] Error: {exc}")

    def stop(self):
        self._stop_event.set()
