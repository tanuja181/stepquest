"""
Rewards Store screen — skeleton MVP.

Shows the user's QP balance and a scrollable catalog of redeemable rewards.
Cards are built programmatically from RewardsEngine.get_catalog() so adding
new rewards only requires updating that list (or the future Firestore fetch).
"""

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.button import MDRaisedButton
from kivymd.uix.snackbar import Snackbar


class RewardsScreen(Screen):

    def on_enter(self):
        app = App.get_running_app()
        self.ids.balance_label.text = (
            f"⚡ {app.rewards.available_points:,} Quest Points available"
        )
        self._populate_catalog()

    def go_back(self):
        self.manager.current = "dashboard"

    # ── Private ────────────────────────────────────────────────────────────────

    def _populate_catalog(self):
        """Clears and rebuilds the rewards list from the current catalog."""
        app = App.get_running_app()
        catalog = app.rewards.get_catalog()
        container = self.ids.rewards_list
        container.clear_widgets()

        for item in catalog:
            can_afford = app.rewards.available_points >= item["cost"]
            container.add_widget(self._make_card(item, can_afford))

    def _make_card(self, item: dict, can_afford: bool) -> MDCard:
        card = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height="88dp",
            padding=("14dp", "10dp", "14dp", "10dp"),
            spacing="12dp",
            elevation=2,
            radius=[12],
            md_bg_color=[1, 1, 1, 1],
        )

        # Emoji badge
        badge = MDLabel(
            text=item["emoji"],
            font_style="H4",
            size_hint=(None, None),
            size=("52dp", "52dp"),
            halign="center",
            valign="middle",
        )

        # Name + description column
        info = BoxLayout(orientation="vertical", spacing="2dp")
        info.add_widget(MDLabel(
            text=item["name"],
            font_style="Subtitle1",
            bold=True,
            size_hint_y=None,
            height="24dp",
        ))
        info.add_widget(MDLabel(
            text=item["description"],
            font_style="Caption",
            theme_text_color="Secondary",
            size_hint_y=None,
            height="18dp",
        ))
        info.add_widget(MDLabel(
            text=f"{item['cost']:,} QP",
            font_style="Body2",
            theme_text_color="Custom",
            text_color=(1, 0.6, 0.0, 1),
            size_hint_y=None,
            height="18dp",
        ))

        # Redeem button
        btn_color = [0.0, 0.588, 0.533, 1] if can_afford else [0.75, 0.75, 0.75, 1]
        redeem_btn = MDRaisedButton(
            text="Redeem",
            size_hint=(None, None),
            size=("90dp", "36dp"),
            disabled=not can_afford,
            md_bg_color=btn_color,
            pos_hint={"center_y": 0.5},
        )
        # Capture loop variables explicitly to avoid late-binding closure bug
        redeem_btn.bind(
            on_release=lambda _, iid=item["id"], cost=item["cost"]: self._redeem(iid, cost)
        )

        card.add_widget(badge)
        card.add_widget(info)
        card.add_widget(redeem_btn)
        return card

    def _redeem(self, item_id: str, cost: int):
        app = App.get_running_app()
        if app.rewards.redeem(cost):
            self.ids.balance_label.text = (
                f"⚡ {app.rewards.available_points:,} Quest Points available"
            )
            Snackbar(text="Reward claimed! Check your email. 🎉").open()
            self._populate_catalog()  # Refresh button enabled/disabled states
        else:
            Snackbar(text="Not enough Quest Points yet. Keep walking! 🚶").open()
