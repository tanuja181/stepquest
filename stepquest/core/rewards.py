"""
Rewards / Gamification Engine

Conversion rate: every STEPS_PER_POINT steps earns 1 Quest Point (QP).
Points are persisted to a local JSON store — swap the _load/_save methods
for Firebase Firestore calls to move state to the cloud.

Intentionally Kivy-free so this module is fully unit-testable without a
running display.
"""

import json
import os

STEPS_PER_POINT = 100  # 100 steps = 1 QP
_STORE_PATH = os.path.join(os.path.expanduser("~"), ".stepquest_rewards.json")


class RewardsEngine:
    """
    Tracks earned and redeemed Quest Points.

    Usage::

        engine = RewardsEngine()
        engine.sync_from_steps(8_500)     # recalculates → 85 QP earned
        engine.redeem(50)                  # deducts 50 QP → True
        print(engine.available_points)     # 35
    """

    def __init__(self):
        self._data = self._load()

    # ── Properties ─────────────────────────────────────────────────────────────

    @property
    def earned_points(self) -> int:
        return self._data["earned"]

    @property
    def redeemed_points(self) -> int:
        return self._data["redeemed"]

    @property
    def available_points(self) -> int:
        return self._data["earned"] - self._data["redeemed"]

    # ── Public API ─────────────────────────────────────────────────────────────

    def sync_from_steps(self, total_steps: int):
        """
        Recomputes earned QP from a new step total and saves if changed.
        Call this inside StepTracker's on_steps binding.
        """
        new_earned = total_steps // STEPS_PER_POINT
        if new_earned != self._data["earned"]:
            self._data["earned"] = new_earned
            self._save()

    def redeem(self, cost: int) -> bool:
        """
        Deducts `cost` QP from available balance.
        Returns True on success, False if insufficient balance.
        """
        if self.available_points < cost:
            return False
        self._data["redeemed"] += cost
        self._save()
        return True

    def get_catalog(self) -> list:
        """
        Returns the static rewards catalog.

        Production upgrade path: replace with a Firebase Firestore fetch
        (e.g., db.collection("rewards").get()) and cache the result locally.
        """
        return [
            {
                "id": "r_coffee",
                "name": "Free Coffee",
                "description": "Redeemable at 500+ partner cafes",
                "cost": 500,
                "emoji": "☕",
            },
            {
                "id": "r_gym",
                "name": "10% Off Gym",
                "description": "Valid at any GoldGym location",
                "cost": 1_000,
                "emoji": "🏋️",
            },
            {
                "id": "r_spotify",
                "name": "Spotify — 1 Month",
                "description": "Delivered to your email",
                "cost": 2_500,
                "emoji": "🎵",
            },
            {
                "id": "r_amazon",
                "name": "Amazon Gift Card $5",
                "description": "Sent as a digital code",
                "cost": 5_000,
                "emoji": "🎁",
            },
        ]

    # ── Persistence ────────────────────────────────────────────────────────────

    def _load(self) -> dict:
        if os.path.exists(_STORE_PATH):
            try:
                with open(_STORE_PATH) as f:
                    return json.load(f)
            except (json.JSONDecodeError, KeyError):
                pass
        return {"earned": 0, "redeemed": 0}

    def _save(self):
        with open(_STORE_PATH, "w") as f:
            json.dump(self._data, f)
