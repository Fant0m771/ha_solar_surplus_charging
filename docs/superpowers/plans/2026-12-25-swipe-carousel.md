# Swipe Carousel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the card's three views into a horizontal swipe carousel (inverter → car → flow) joined by one charging cable that visually spans from the inverter to the car across the slide boundary.

**Architecture:** A `.deck` (overflow hidden, stable height) wraps a flex `.track` of three 100%-wide slides, translated by `translateX()` per active index plus a live pointer-drag delta. A separate absolutely-positioned overlay `<svg>` draws a single cable in viewport-pixel coordinates between a port anchor on the inverter slide and one on the car slide; the deck's `overflow:hidden` clips it, so it reads as leaving/entering each slide and fully spanning mid-swipe. The three existing SVG renderers keep their own `viewBox`es untouched.

**Tech Stack:** Plain-JS IIFE Lovelace card (`solar-surplus-charging-card.js`), no build step, no JS test runner. Python test (`tests/test_card.py`) asserts on the served JS as text; `node --check` for syntax.

**Spec:** `docs/superpowers/specs/2026-12-25-swipe-carousel-design.md`

## Global Constraints

- No build step: one plain-JS IIFE; must run on HA 2025.1+ and current HA.
- Do **not** bump `CARD_VERSION`/`manifest.json` in this plan — no release; `deploy_local.sh` stamps `devN` for local testing only. (Keep `const CARD_VERSION = "0.6.0";` matching `manifest.json` so `test_card.py::test_card_version_matches_manifest` stays green.)
- Keep stable: entity keys, status-sensor attribute names, config keys, the card tag `solar-surplus-charging-card`, the resource URL, and the `visual_style` / `solar_surplus_charging_style` persistence contract.
- Any new user-visible string goes in the card's `TEXT` table for both `en` and `uk` (e.g. dots/slide aria labels).
- Card changes are only visible after a card-resource version bump + HA restart (deploy loop in repo `CLAUDE.md`); `home-assistant` MCP is down — verify over SSH + poll `manifest.json`. **Ask before restarting HA.**
- `git push --force*` and `git reset --hard*` are denied in auto mode — never route around them (use merge, not rebase, if integrating `develop`).

## Review Focus

- **Vertical page scroll during a drag that starts on the deck** — a mostly-vertical drag must let the page scroll, only a mostly-horizontal drag moves the carousel (Task 2 test).
- **`show_visual: false`** — no deck, no dots, no cable overlay rendered at all (Task 1 test).
- **No car sensors configured** — the car slide still renders (graphic + hidden numeric values) so the cable always has a destination; always three slides (Task 1 + Task 4 tests).
- **`prefers-reduced-motion: reduce`** — no slide-snap transition and no cable marching animation (Task 1 CSS + Task 5 test).
- **Fullscreen** — the deck and the cable overlay lay out against the flow slide's fullscreen-only wider `viewBox`; carousel stays live (manual verification, Task 6).
- **Container resize / width change** — the pixel-space cable overlay redraws so it stays attached to both ports (Task 5 test + manual).
- **Saved single-view (`visual_style: car` or localStorage)** — resolves to the matching slide index on load (Task 1 test).

---

### Task 1: Carousel deck, slide order, dots, button, keyboard (no gestures, no cable)

Wrap the three existing view renderers in a swipe deck with index state, a dots indicator, the kept toolbar button, keyboard arrows, a stable height, and reduced-motion handling. The car slide becomes always-present. No pointer dragging and no cable yet — the three views still render exactly as today, just inside a track that slides between them.

**Files:**
- Modify: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`
- Test: `tests/test_card.py`

**Interfaces:**
- Consumes: existing `this._visual()`, `this._flow()`, `this._car()`, `this._curStyle()`, `this._styleOrder()`, the `${viz}` insertion point (~line 1656), the `[data-style]` toolbar button (~1691).
- Produces:
  - `_styleOrder() -> string[]` now **always** returns `["station", "car", "flow"]` (drop the `_carEnabled()` gate).
  - DOM contract later tasks rely on: `<div class="deck">` → `<div class="track">` → three `<div class="slide" data-slide="station|car|flow">` each wrapping the view's existing `<div class="viz …">`; a `<div class="dots">` with `<button class="dot" data-dot="0|1|2">`.
  - `_goToStyle(style: string)` — sets `this._style`, persists to `localStorage`, re-renders (animated via CSS transition on `.track`).
  - `_trackTransform() -> string` — returns `translateX(calc(-<index> * 100%))` for the active index (Task 2 extends it with the drag delta).

- [ ] **Step 1: Write the failing test** — in `tests/test_card.py`, add `test_card_has_carousel_deck()` asserting the served JS text contains `class="deck"`, `class="track"`, `data-slide="station"`, `data-slide="car"`, `data-slide="flow"`, `class="dots"`, and that `_styleOrder` returns all three unconditionally (assert the JS contains `["station", "car", "flow"]` and does **not** gate the order on `_carEnabled`).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_card.py::test_card_has_carousel_deck -v`
Expected: FAIL (strings absent).

- [ ] **Step 3: Implement the deck**
  - Change `_styleOrder()` to `return ["station", "car", "flow"];`.
  - Replace the single `${viz}` with a deck: render all three views (`_visual`, `_car`, `_flow`) into three `.slide` wrappers inside `.track` inside `.deck`; set the track transform from `_trackTransform()`. Respect `show_visual === false` → render no deck at all (empty string, as today).
  - Add a `.dots` row (one `.dot` per slide, `aria-current`/active class on the current index, `aria-label` from a new `TEXT` entry in en+uk).
  - Wire: each `.dot` click → `_goToStyle(order[i])`; the kept `[data-style]` button → advance to the next style via `_goToStyle` (replacing the inline cycle at ~1691-1702); `keydown` ArrowLeft/ArrowRight on the deck (deck gets `tabindex="0"`, `role="group"`, `aria-roledescription="carousel"`) → prev/next `_goToStyle`.
  - CSS: `.deck { overflow: hidden; position: relative; }`, `.track { display: flex; transition: transform .35s ease; }`, `.slide { flex: 0 0 100%; }`, stable deck height (slides vertically centred; pick a height that fits the tallest of the three — document the chosen value inline), `.dots`/`.dot` styling, and `@media (prefers-reduced-motion: reduce) { .track { transition: none; } }`.
  - Keep fullscreen working: the deck lives where `${viz}` was, so `:host(:fullscreen)` rules continue to apply; confirm no rule hid the old single `.viz` in a way that now hides the deck.

- [ ] **Step 4: Run tests** — `.venv/bin/python -m pytest tests/test_card.py -v` (all green) and `node --check custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`.

- [ ] **Step 5: Commit**

```bash
git add custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js tests/test_card.py
git commit -m "feat(card): carousel deck with dots, button and keyboard nav"
```

---

### Task 2: Pointer-drag gestures (swipe/drag, horizontal capture, threshold, snap)

Add finger-swipe and mouse-drag over the deck: capture only mostly-horizontal drags (so vertical page scroll is untouched), follow the finger live, and on release commit to the next/prev slide past a threshold or snap back.

**Files:**
- Modify: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`
- Test: `tests/test_card.py`

**Interfaces:**
- Consumes: Task 1's `.deck`/`.track`, `_goToStyle`, `_trackTransform`.
- Produces:
  - `this._dragDX: number` — live horizontal drag delta (px); `_trackTransform()` now appends `translateX(<dragDX>px)` while dragging.
  - A redraw hook `this._onDrag(cb)` or a direct call site invoked each drag frame — Task 5 uses it to redraw the cable. (Name it `_cableRedraw` and call it if present; it is a no-op until Task 5 defines it.)

- [ ] **Step 1: Write the failing test** — add `test_card_has_pointer_drag()` asserting the JS contains `pointerdown`, `pointermove`, `pointerup`, and a horizontal-vs-vertical guard (assert the presence of both `Math.abs` comparisons of dx/dy and a `touch-action` style on the deck, e.g. `touch-action: pan-y`).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_card.py::test_card_has_pointer_drag -v`
Expected: FAIL.

- [ ] **Step 3: Implement gestures**
  - On the `.deck`, add `touch-action: pan-y` (CSS) so the browser keeps vertical scroll and hands us horizontal.
  - `pointerdown`: record start x/y, mark undecided. `pointermove`: on the first move decide axis (`Math.abs(dx) > Math.abs(dy)` → horizontal, capture pointer and `preventDefault`; else release/ignore so the page scrolls). While horizontal, set `this._dragDX` (clamped at the ends with resistance), update the track transform directly (no re-render per frame), and call `this._cableRedraw?.()`. `pointerup`/`pointercancel`: if `|dragDX|` past a threshold (≈ 20% of deck width or a velocity cut) → `_goToStyle` to the neighbour; else snap back; clear `this._dragDX`; re-enable the `.track` transition for the snap.

- [ ] **Step 4: Run tests** — `pytest tests/test_card.py -v` green; `node --check …`.

- [ ] **Step 5: Commit**

```bash
git add custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js tests/test_card.py
git commit -m "feat(card): pointer-drag swipe for the carousel"
```

---

### Task 3: Inverter slide — remove car, full-width LCD, right-edge cable port

Strip the car out of the station view so slide 1 is only the inverter screen filling the width, and anchor the cable's inverter end at a stable port at the right edge.

**Files:**
- Modify: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`
- Test: `tests/test_card.py`

**Interfaces:**
- Consumes: `_visual()` (~700-834), its `viewBox="0 0 372 174"`, the `.cable` path (line 797), the `car-pick` group (798) and the `carImg` overlay (805-807), the `.viz .car-pick` click handler (~1760).
- Produces: slide `station` with no car and a port anchor `<i class="port" data-port="inv">` positioned at the inverter cable exit (right edge of the inverter screen). The `.readout` row leaves this slide (it is added to the car slide in Task 4).

- [ ] **Step 1: Write the failing test** — add `test_station_slide_has_inv_port_no_car()` asserting the JS contains `data-port="inv"`, and that `_visual` no longer emits `car-pick` or the station `carImg` block (assert `car-pick` count tied to `_visual` is gone — practically: assert the JS no longer contains `class="car-pick"`).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_card.py::test_station_slide_has_inv_port_no_car -v`
Expected: FAIL (`data-port="inv"` absent, `car-pick` still present).

- [ ] **Step 3: Implement**
  - In `_visual`: remove the `car-pick` `<g>` (798) and the `carImg` HTML overlay (804-807). Reflow the inverter screen rect + the four rings (PV/GR/BT/HM) + the hub to use the full `viewBox` width now that the car area is free (re-centre or rescale — builder's choice; keep the ring layout readable). Make the `.cable` path end at the right edge where the inverter port sits.
  - Remove the now-orphaned `.viz .car-pick` click handler (~1760) and, if nothing else references them, the station-only car-graphic pieces (`_car_svg` and the `this._car` variant state) — leave anything still used by the flow/car slides intact.
  - Remove the `.readout` row from `_visual`'s return (it moves to the car slide in Task 4); keep the `r(...)` read-out helper available for reuse there (extract/share if convenient).
  - Add the inverter port marker: an `<i class="port" data-port="inv">` absolutely positioned (CSS) at the cable exit on the station slide; `.port { position:absolute; width:0; height:0; }` (invisible anchor).

- [ ] **Step 4: Run tests** — `pytest tests/test_card.py -v` green; `node --check …`.

- [ ] **Step 5: Commit**

```bash
git add custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js tests/test_card.py
git commit -m "feat(card): inverter slide full-width, car removed, cable port added"
```

---

### Task 4: Car slide — charger read-outs, hidden values when unconfigured, left-edge cable port

Give the car slide the migrated charger read-outs, make it render for installs with no car sensors (graphic + hidden values), and anchor the cable's car end.

**Files:**
- Modify: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`
- Test: `tests/test_card.py`

**Interfaces:**
- Consumes: `_car()` (~1397-1473) and its existing offline/placeholder logic; the read-out helper from Task 3; the charger read-out entities (`_chargerReadouts(attrs)` → power/current/session + the session-time entity) used today in `_visual` (809-833).
- Produces: slide `car` with (a) the car hero (existing), (b) the charger `.readout` row beneath it, (c) a port anchor `<i class="port" data-port="car">` at the cable entry (left side of the car), and (d) value-hiding when the car SOC/charger sensors are unset.

- [ ] **Step 1: Write the failing test** — add `test_car_slide_has_readouts_and_port()` asserting the JS contains `data-port="car"` within `_car`, and that `_car` emits the charger read-out markup (assert `_car` references `_chargerReadouts` / the read-out `class="readout"` block).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_card.py::test_car_slide_has_readouts_and_port -v`
Expected: FAIL.

- [ ] **Step 3: Implement**
  - In `_car`: append the charger `.readout` row (power / current / session / time) using the shared helper and `_chargerReadouts(attrs)`; show `—` for each when its entity is unset/unavailable (reuse the existing `UNAVAIL`/`—` pattern). The car's own numeric values (SOC %, etc.) already hide when offline/unconfigured — extend that so "no car sensors configured at all" hides the SOC number/bar but keeps the hero.
  - Add the car port marker `<i class="port" data-port="car">` at the left edge of the car hero (CSS absolute).
  - Confirm the car slide renders even with no car config (Task 1 already always includes it in the order; verify `_car` degrades gracefully to hero + dashes).

- [ ] **Step 4: Run tests** — `pytest tests/test_card.py -v` green; `node --check …`.

- [ ] **Step 5: Commit**

```bash
git add custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js tests/test_card.py
git commit -m "feat(card): car slide with charger read-outs, graceful empty state, cable port"
```

---

### Task 5: Cross-slide cable overlay (spanning, clipped, charging animation, redraw)

Draw the single continuous cable between the two ports as a pixel-space overlay over the deck, redrawn on drag and resize, clipped by the deck, animated when the charger is charging.

**Files:**
- Modify: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`
- Test: `tests/test_card.py`

**Interfaces:**
- Consumes: `[data-port="inv"]` (Task 3), `[data-port="car"]` (Task 4), the drag hook `this._cableRedraw` call site (Task 2), the charger charging flag (charger state vs `charging_value`, incl. `demo_charging`) as used in `_visual`/`_flow`.
- Produces: `<svg class="cable-overlay">` absolutely positioned over the deck; `_drawCable()` — reads both ports' positions relative to the deck (`getBoundingClientRect`) and sets a cubic `<path>` `d` between them; a `ResizeObserver` on the deck and the `_cableRedraw` drag calls both invoke it (rAF-throttled). Charging toggles a `.charging` class that drives the marching-dash/colour.

- [ ] **Step 1: Write the failing test** — add `test_card_has_cable_overlay()` asserting the JS contains `cable-overlay`, `_drawCable`, `getBoundingClientRect`, `ResizeObserver`, and a reduced-motion guard for the cable animation (assert `prefers-reduced-motion` appears near a cable-dash keyframe/animation).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_card.py::test_card_has_cable_overlay -v`
Expected: FAIL.

- [ ] **Step 3: Implement**
  - Render `<svg class="cable-overlay" aria-hidden="true">` as a sibling over `.track` inside `.deck` (deck `overflow:hidden` clips it). CSS: absolute, inset 0, `pointer-events:none`, `width/height:100%`; the `<svg>` has no `viewBox` (user units = CSS px) so port pixel coords map 1:1.
  - `_drawCable()`: get `deck.getBoundingClientRect()` and each port's rect; compute port centres relative to the deck; set the `<path d>` to a smooth cubic from inv→car; skip drawing (empty `d`) when neither slide 1 nor 2 is in view (active index is flow and not dragging toward it) to avoid needless work.
  - Call `_drawCable()` after each render (rAF), from `this._cableRedraw` (invoked by Task 2's drag), and from a `ResizeObserver` on the deck. Guard against missing ports.
  - Charging: when the charger charging flag is true, add `.charging` to the overlay; CSS `@keyframes` marching dash + flow colour, with `@media (prefers-reduced-motion: reduce)` disabling the animation.

- [ ] **Step 4: Run tests** — `pytest tests/test_card.py -v` green; `node --check …`.

- [ ] **Step 5: Commit**

```bash
git add custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js tests/test_card.py
git commit -m "feat(card): spanning charging cable overlay between inverter and car slides"
```

---

### Task 6: Full checks + live verification

Run the whole check suite and verify behaviour on the live card.

**Files:** none (verification only).

- [ ] **Step 1: Static checks** — from the repo venv:
  - `.venv/bin/ruff format --check . && .venv/bin/ruff check . && .venv/bin/mypy`
  - `.venv/bin/python -m pytest -q`
  - `node --check custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`

- [ ] **Step 2: Deploy to the live HA** — **ask the user first**, then `GIT_SSH_COMMAND="ssh -o BatchMode=yes" bash scripts/deploy_local.sh --no-restart` + (on their go-ahead) `ssh ha "ha core restart"`; poll `http://100.74.120.18/manifest.json` until 200 and confirm the new `?v=` on the card resource.

- [ ] **Step 3: Manual checks on the card** (report results):
  - Swipe on phone / drag on desktop moves between the three slides; dots reflect and set the slide; toolbar button cycles; ArrowLeft/Right work.
  - Order is inverter → car → flow; slide 1 is only the inverter screen; charger read-outs are under the car.
  - The cable leaves the inverter to the right on slide 1, arrives into the car from the left on slide 2, and visibly spans mid-swipe; it marches/greens when charging and is still when idle.
  - Vertical page scroll still works when the drag starts mostly-vertical over the deck.
  - Fullscreen keeps the carousel and the cable.
  - A config with no car sensors still shows three slides (car hero + dashes) and a cable with a destination.
  - `prefers-reduced-motion` (OS setting) stops the slide transition and the cable march.

- [ ] **Step 4: Push the branch and open a PR** — only when the user asks (use the `pr` skill; target `develop`; no release).

---

## Self-review notes

- **Spec coverage:** carousel+gestures (T1,T2) · order/always-3 (T1) · inverter full-width + port (T3) · read-outs→car + empty state + port (T4) · spanning cable + charging + redraw (T5) · stable height & reduced-motion (T1,T5) · fullscreen & resize & vertical-scroll (Review Focus → T2,T5,T6). All spec sections map to a task.
- **Testing reality:** behaviour (gesture, spanning, animation) cannot be unit-tested without a JS/DOM harness the repo deliberately lacks; each task's automated test pins the structural contract in the served JS text (the repo's existing idiom) + `node --check`, and Task 6 covers behaviour manually on the live card. This is intentional, not a gap to fill with a new test framework.
