"""The bundled card: version gate and dashboard-resource registration."""

import json
import re
from pathlib import Path

import custom_components.solar_surplus_charging.card as card
from custom_components.solar_surplus_charging.const import DATA_CARD_URL

BASE = Path(card.__file__).parent


def test_card_version_matches_manifest():
    manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
    js = (BASE / "frontend" / "solar-surplus-charging-card.js").read_text(
        encoding="utf-8"
    )
    assert f'const CARD_VERSION = "{manifest["version"]}";' in js


def test_card_digest_is_short_hex():
    assert re.fullmatch(r"[0-9a-f]{8}", card.card_digest())


def _card_js() -> str:
    return (BASE / "frontend" / "solar-surplus-charging-card.js").read_text(
        encoding="utf-8"
    )


def test_card_has_carousel_deck():
    js = _card_js()
    # The deck/track structure and the templated slide wrappers.
    assert 'class="deck"' in js
    assert 'class="track"' in js
    assert 'class="slide"' in js
    assert 'data-slide="${s}"' in js
    # A dots indicator.
    assert 'class="dots"' in js
    # The slide order is always all three, not gated on a configured car.
    assert '["station", "car", "flow"]' in js


def test_card_has_pointer_drag():
    js = _card_js()
    # Pointer-based swipe/drag over the deck.
    assert "pointerdown" in js
    assert "pointermove" in js
    assert "pointerup" in js
    # Horizontal-vs-vertical guard so vertical page scroll is not hijacked.
    assert "Math.abs" in js
    assert "touch-action: pan-y" in js


def test_station_slide_has_cable_no_car():
    js = _card_js()
    # The inverter slide draws the cable's exit stub inside its own SVG.
    assert 'class="cable"' in js
    # The car graphic is gone from the inverter (station) slide.
    assert 'class="car-pick"' not in js


def test_car_slide_has_readouts_and_plug():
    js = _card_js()
    # The car slide draws a charging-gun plug to the car's charge port
    # (a CSS mask of an embedded SVG silhouette, recolored by theme/charge).
    assert 'class="car-plug ' in js
    assert "--plug-svg" in js
    assert "data:image/svg+xml;base64," in js
    # The charger read-out row is present (it lives on the inverter slide, kept
    # off the car slide to avoid duplicating the car's own power/current tiles).
    assert 'class="readout"' in js


def test_cable_is_static_not_a_live_overlay():
    js = _card_js()
    # The buggy per-frame overlay (laggy, kept redrawing against the viewport)
    # is gone: no overlay element and no geometry recompute for the cable.
    # (getBoundingClientRect on its own is allowed — the session-current graph's
    # drag-to-scrub maps pointer coordinates with it, and the tooltip clamp
    # re-measures on card resize; neither touches the cable.)
    assert "cable-overlay" not in js
    assert "_drawCable" not in js
    # The car-side plug is a pure CSS mask that recolors/pulses on charge,
    # guarded for reduced motion.
    assert ".car-plug" in js
    assert "prefers-reduced-motion" in js


def test_inverter_slide_mimics_real_lcd():
    js = _card_js()
    # Digital clock header (date + time + weekday) like the real Deye LCD.
    assert "inv-clock" in js
    # Decorative settings gear, top-right.
    assert "inv-gear" in js
    # 0…max scale labels at the ring ends.
    assert "inv-scale" in js
    # The centre hub shows a running ("ON") state by default, not only when a
    # fault sensor is configured.
    assert "inv-run" in js


def test_inverter_lcd_shows_off_grid():
    js = _card_js()
    # Optional "grid present" binary sensor, exposed in the editor.
    assert "grid_connected_entity" in js
    # When off-grid, a red "Off grid" label + an X cut the grid branch.
    assert "inv-offgrid" in js
    assert "inv-x" in js


def test_inverter_lcd_has_day_and_night_themes():
    js = _card_js()
    # Two LCD palettes selected by a class on the screen container.
    assert "lcd-day" in js
    assert "lcd-night" in js
    # Palette driven by CSS custom properties, not hard-coded per element.
    assert "--lcd-accent" in js
    # The editor exposes a theme switch bound to the lcd_theme config key.
    assert "lcd_theme" in js


def test_carousel_animates_in_place_and_is_drag_safe():
    js = _card_js()
    # Navigation updates the mounted deck in place so the CSS track transition runs
    # (a full innerHTML rebuild would hard-cut, never animating the spanning cable).
    assert "_applyActive" in js
    # A background hass update is deferred while a drag is in progress.
    assert "_dragging" in js
    # Inactive slides are removed from the tab order / assistive tech.
    assert "inert" in js
    # The car image can't start a native ghost-drag that fights the swipe.
    assert "user-drag" in js


class _FakeResources:
    def __init__(self):
        self.items: list[dict] = []

    async def async_get_info(self):
        pass

    def async_items(self):
        return list(self.items)

    async def async_create_item(self, data):
        self.items.append({"id": str(len(self.items) + 1), **data})

    async def async_update_item(self, item_id, data):
        for item in self.items:
            if item["id"] == item_id:
                item.update(data)


async def test_ensure_resource_adds_then_updates_in_place(hass, monkeypatch):
    res = _FakeResources()
    monkeypatch.setattr(card, "_resources", lambda _hass: res)

    hass.data[DATA_CARD_URL] = f"{card.CARD_URL}?v=1-aaaaaaaa"
    assert await card.async_ensure_resource(hass) is True
    assert len(res.items) == 1

    # A new version updates the one resource rather than adding a second.
    hass.data[DATA_CARD_URL] = f"{card.CARD_URL}?v=2-bbbbbbbb"
    assert await card.async_ensure_resource(hass) is True
    assert len(res.items) == 1
    assert res.items[0]["url"].endswith("2-bbbbbbbb")


async def test_ensure_resource_false_in_yaml_mode(hass, monkeypatch):
    monkeypatch.setattr(card, "_resources", lambda _hass: None)
    hass.data[DATA_CARD_URL] = f"{card.CARD_URL}?v=1-aaaaaaaa"
    assert await card.async_ensure_resource(hass) is False


def test_block_hint_explains_balance_floor():
    js = _card_js()
    # A warning block names why the master switch won't stay on when Balance
    # mode is below the Min PV SOC floor (self-disable), highlighting the blocker.
    assert "_blockHint" in js
    assert "block-hint" in js
    # Localized text keys with {soc}/{min} placeholders (en + uk).
    assert "block_balance_floor" in js
    assert "{soc}" in js
    assert "{min}" in js


def test_status_chip_has_hover_tooltip():
    js = _card_js()
    # The status chip explains the current status on hover, reusing the .tip look.
    assert "statusHelp" in js
    assert ".chip .tip" in js
    # Each status key has an explanation (en + uk tables -> two occurrences each).
    for key in ("paused_soc", "scheduled_off", "phase_limited", "waiting_sun"):
        assert js.count(f"{key}:") >= 3  # status label + statusHelp, en & uk


def test_plug_has_three_states():
    js = _card_js()
    # Not connected -> nudge toward the car; connected -> static; charging -> green.
    assert "ssPlugNudge" in js  # nudge animation keyframes
    assert "car-plug.loose" in js  # not-plugged state animates
    assert "car-plug.charging" in js  # charging state turns green
    assert "plugCls" in js  # state chosen from charger connected/charging
