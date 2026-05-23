"""
Android Foreground Step Counter Service

WHY THIS EXISTS
───────────────
Android kills background processes aggressively. A Foreground Service with a
persistent notification keeps the step counter alive when:
  • The user presses the Home button
  • The screen turns off
  • The user switches to another app

This file is packaged as a separate Android Service by Buildozer.

buildozer.spec entry required
─────────────────────────────
  # Format: <service_name>:<file_path>:<service_type>
  android.services = StepCounterService:services/step_service.py:foreground

  # Required permission for foreground services on Android 9+
  # Add to android.permissions:
  android.permissions = ..., FOREGROUND_SERVICE, FOREGROUND_SERVICE_HEALTH

HOW IT COMMUNICATES WITH THE MAIN APP
───────────────────────────────────────
OSC messages over localhost port 3002.
  Service  → main app: /steps <int>

The main app receives these in a background thread and dispatches to
StepTracker via Clock.schedule_once (see tracker.py start() for wiring).

Install python-osc via pip (included in requirements.txt).

STARTING THE SERVICE FROM THE MAIN APP
────────────────────────────────────────
    from android import mActivity                           # type: ignore
    from jnius import autoclass                             # type: ignore
    SERVICE_NAME = "org.example.stepquest.ServiceStepCounterService"
    service = autoclass(SERVICE_NAME)
    service.start(mActivity, "")

NOTIFICATION ICON
──────────────────
Place a 96x96 PNG as assets/notification_icon.png and reference it in
your MainActivity / PythonActivity Java shim. Without a custom icon the
default Kivy icon is used.
"""

import threading

try:
    from pythonosc import udp_client  # type: ignore
    _osc = udp_client.SimpleUDPClient("127.0.0.1", 3002)
except ImportError:
    _osc = None


def _broadcast(steps: int):
    if _osc:
        _osc.send_message("/steps", steps)


def run():
    """
    Entry point invoked by the Android Service runtime.
    Registers a TYPE_STEP_COUNTER SensorEventListener and loops until the
    service is stopped via stopService().
    """
    try:
        from jnius import autoclass, PythonJavaClass, java_method  # type: ignore

        PythonService = autoclass("org.kivy.android.PythonService")
        Context = autoclass("android.content.Context")
        SensorManager_cls = autoclass("android.hardware.SensorManager")
        Sensor = autoclass("android.hardware.Sensor")

        service = PythonService.mService
        sensor_mgr = service.getSystemService(Context.SENSOR_SERVICE)
        step_sensor = sensor_mgr.getDefaultSensor(Sensor.TYPE_STEP_COUNTER)

        if step_sensor is None:
            return  # Device has no hardware pedometer

        baseline = [0]
        done = threading.Event()

        class _Listener(PythonJavaClass):
            __javainterfaces__ = ["android/hardware/SensorEventListener"]

            @java_method("(Landroid/hardware/SensorEvent;)V")
            def onSensorChanged(self, event):
                raw = int(event.values[0])
                if baseline[0] == 0:
                    baseline[0] = raw
                _broadcast(raw - baseline[0])

            @java_method("(Landroid/hardware/Sensor;I)V")
            def onAccuracyChanged(self, sensor, accuracy):
                pass

        listener = _Listener()
        sensor_mgr.registerListener(
            listener,
            step_sensor,
            SensorManager_cls.SENSOR_DELAY_NORMAL,
        )
        done.wait()  # Block until service is stopped
        sensor_mgr.unregisterListener(listener)

    except Exception as exc:
        print(f"[StepService] Fatal: {exc}")


if __name__ == "__main__":
    run()
