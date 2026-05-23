"""
CircularProgress — Custom Kivy canvas widget

Draws a two-layer ring:
  1. Light grey full-circle background track
  2. Teal progress arc that fills clockwise from 12 o'clock as `angle` grows

The arc is redrawn any time pos, size, or angle changes, so Kivy animations
targeting the `angle` property produce smooth visual transitions.

Usage in KV::

    CircularProgress:
        id: progress_arc
        size_hint: 1, 1

Then from Python::

    from kivy.animation import Animation
    Animation(angle=270, duration=0.5, t="out_quad").start(self.ids.progress_arc)
"""

from kivy.uix.widget import Widget
from kivy.properties import NumericProperty
from kivy.graphics import Color, Line


class CircularProgress(Widget):
    """
    `angle` property: 0 (empty) → 360 (full circle).
    Maps directly to step progress: angle = tracker.progress_fraction * 360.
    """

    angle = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, angle=self._redraw)

    def _redraw(self, *_args):
        self.canvas.clear()

        cx, cy = self.center
        # Leave a 24 dp margin so the thick stroke doesn't clip at the edges
        radius = min(self.width, self.height) / 2 - 24
        if radius <= 0:
            return

        with self.canvas:
            # ── Background track (full circle) ─────────────────────────────
            Color(0.88, 0.88, 0.88, 1)
            Line(
                circle=(cx, cy, radius, 0, 360),
                width=14,
            )

            # ── Progress arc ───────────────────────────────────────────────
            # Kivy angle convention: 0° = 3 o'clock, positive = CCW.
            # To fill clockwise from 12 o'clock (90°):
            #   start = 90 - sweep_angle
            #   end   = 90
            # At sweep=0 the arc is empty; at sweep=360 it's a full circle.
            if self.angle > 0.5:
                Color(0.0, 0.588, 0.533, 1)  # Teal 600
                Line(
                    circle=(cx, cy, radius, 90 - self.angle, 90),
                    width=14,
                    cap="round",
                )
