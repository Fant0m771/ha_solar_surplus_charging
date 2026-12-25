# Design: swipe carousel for the card's three views + cross-slide charging cable

Date: 2026-12-25
Repo: `ha_solar_surplus_charging` (card: `custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js`)
Status: awaiting approval

## Intent / why

Today the card shows one of three views at a time and switches with a toolbar
button that cycles station → flow → car, persisted in `localStorage`. There is
no gesture navigation.

The user wants the three views turned into a **horizontal swipe slider** and the
views themselves reorganised into a story, joined by a charging cable that
visually spans from the inverter to the car:

1. **Slide 1 — inverter screen.** The LCD inverter graphic (with the
   PV / grid / battery / home rings) enlarged to full width. The car is removed
   from this slide. The charging cable stays and runs off the right edge toward
   slide 2.
2. **Slide 2 — car** with charging status (SOC gauge, power / session read-outs).
   The car becomes a permanent element; if the car sensors are not configured,
   the values are hidden but the car and the cable port remain.
3. **Slide 3 — energy flow with the house** (the existing `_flow` view,
   unchanged internally).

The cable is **continuous across the slide boundary** (the user's explicit
choice): standing on slide 1 you see it leave the inverter and head off-screen
to the right; on slide 2 you see it arrive into the car from the left; mid-swipe
the whole cable connects the two.

## Goals

- Horizontal carousel over the three slides: touch swipe on mobile, mouse drag on
  desktop, a clickable **dots indicator**, and the **existing toolbar button**
  kept (it advances the carousel, animated).
- Slide order **inverter → car → flow**.
- A charging **cable overlay** that connects a port on the inverter (slide 1) to
  a port on the car (slide 2), clipped by the viewport so it reads as leaving /
  entering each slide and fully spans during the swipe. The charging animation
  (the existing marching flow + colour) runs along it when charging.
- The **car slide is always present**. With no car sensors, hide the numeric
  values (SOC %, power, session, time) but keep the car graphic and the cable
  port.
- Persist the active slide and keep back-compat with the existing
  `visual_style` config option and the `solar_surplus_charging_style`
  localStorage key.
- Accessibility: keyboard arrows move between slides, `prefers-reduced-motion`
  disables the slide/cable animation, the deck exposes the active slide to
  assistive tech.

## Non-goals

- No change to the control law, entities, status-sensor attribute names, config
  keys, card tag, or the version/cache-busting behaviour.
- The flow slide's internals (sun/home/grid/battery/car graph) are not
  redesigned — it is simply placed as slide 3.
- No vertical swiping; no change to the settings / graph / tiles / editor
  sections below the visual.

## Anti-goals (what would make this a failure even if it "works")

- Breaking existing dashboards: a user who had `visual_style: car` or a saved
  localStorage choice must land on the matching slide.
- Regressing fullscreen, the session graph, the source tiles, the settings
  sliders, or the card editor.
- A cable that jitters, detaches from the inverter/car, or is drawn over the
  flow slide.
- Swipe that fights native vertical page scroll (the gesture must only capture
  mostly-horizontal drags).

## Constraints

- No build step: one plain-JS IIFE, must run on HA 2025.1+ and current HA.
- Changes to the card are only visible after a card-resource version bump and an
  HA restart (deploy loop in `CLAUDE.md`; `home-assistant` MCP is down this
  session, so verify over SSH + `manifest.json` poll).
- Each slide renderer today returns its own `<svg>` with a **different
  `viewBox`** (station `0 0 372 174`, flow its own, car an HTML hero) — so a
  single cable cannot live in one shared SVG coordinate space without rewriting
  all three. The overlay approach below sidesteps that.

## Approaches considered

**A. Flex track + clipped cable overlay (chosen).**
A `.deck` (overflow hidden) wraps a flex `.track` of three 100%-wide slides;
`transform: translateX()` by active index, offset by the live drag delta, with a
CSS transition for the snap. A separate absolutely-positioned **overlay `<svg>`**
sits over the deck in viewport-pixel coordinates. Invisible port-anchor elements
are placed at the cable's two ends — one on the inverter in slide 1, one on the
car in slide 2. On each animation frame (during drag) and after settling, the
two anchors' positions are read relative to the deck (`getBoundingClientRect`)
and a smooth cubic path is drawn between them; `overflow:hidden` on the deck
clips whatever is off-screen. Charging adds the marching-dash animation + colour.
*Pros:* works with the three existing viewBoxes untouched; the cable is one
persistent element, so continuity across the boundary is automatic; cheap to
compute. *Cons:* the cable is pixel-space, so it must be redrawn on resize and
during drag (rAF-throttled).

**B. One unified SVG for all slides (rejected).**
Merge the three views into a single wide SVG with a shared viewBox; the cable is
then just a normal `<path>`. *Rejected:* a near-total rewrite of all three
renderers, fragile layout maths, and it couples views that are otherwise
independent — disproportionate to the gain.

**C. Per-slide cable stubs, no overlay (rejected by the user).**
Each slide draws its own cable stub at its edge. Simplest, but the cable does not
truly span during the swipe. The user chose the continuous cable, so this is out.

The user handed me the build approach after choosing the continuous-cable and
nav behaviours, so I am going with **A**.

## Decisions made (builder may rely on these)

All five were confirmed with the user (three by them, two my calls) after a
builder review of the first draft.

- **Deck height is stable, not per-slide (my call, changed from the first
  draft).** The deck keeps one height across all three slides (sized to the
  tallest / a set height; shorter slides centre vertically) rather than animating
  to the active slide. This keeps the pixel-space cable overlay from jittering as
  the height changes and avoids the card jumping height on every swipe. The first
  draft said "height follows the active slide"; this supersedes it.
- **Charger read-outs move to the car slide (user).** The `.readout` row
  (charger power / current / session / time, lines ~809-833 of `_visual`) leaves
  the inverter slide and renders under the car on slide 2, together with the
  car's own status — matching "car with charging status". Slide 1 is then only
  the inverter screen. (These are *charger* entities, distinct from the car's
  `car_*` tile entities, which stay as they are.)
- **The car slide is always present (user), for every install.** Change
  `_styleOrder` so the order is always `["station", "car", "flow"]`, dropping the
  `_carEnabled()` gate. Installs with no car sensors still get the car slide with
  the default car graphic and the numeric values hidden — so the cable always has
  a destination. (Back-compat: a saved `visual_style`/localStorage of any of the
  three still resolves.)
- **Fullscreen keeps the carousel (user).** In fullscreen the swipe deck, dots,
  and the spanning cable all keep working; fullscreen is not pinned to a single
  view. The flow slide keeps its existing fullscreen-only wider viewBox
  (`_flow`, ~1166-1172) as slide 3; the deck/overlay machinery must therefore
  also lay out correctly against the fullscreen geometry.
- **The cable's charging animation is driven by the charger (my call).** The one
  continuous cable marches / turns green from the **charger** charging signal
  (charger state vs `charging_value`, plus `demo_charging`) — the same flag the
  station cable uses today. The car slide's offline/stale gate only suppresses the
  car's own numeric values, never the cable.
- **State:** keep `this._style` as the source of truth and keep the
  `solar_surplus_charging_style` localStorage key and `visual_style` config,
  mapping style ⇄ index over the order `["station", "car", "flow"]`. The toolbar
  button, dots, drag-commit, and keyboard all set `this._style` and animate.
- **Gestures:** pointer events (`pointerdown/move/up`), capture only when the
  drag is more horizontal than vertical (else let the page scroll); commit to the
  next/prev slide past a distance/velocity threshold, else snap back.
- **Station slide re-layout:** remove the `car-pick` group and the `car_image`
  `<img>` from `_visual`; reflow the inverter rect + rings to use the full
  `viewBox` width; the `cable` path now ends at the inverter port anchor at the
  right edge. The old `.viz .car-pick` tap-to-change-car-graphic interaction
  moves to the car slide (or is dropped if it no longer fits).
- **Car slide:** reuse `_car`; extend its offline/placeholder logic so
  "no car sensors configured" hides the numeric values (and now the migrated
  charger read-outs) while keeping the hero + cable port.
- **Cable ports:** small invisible marker elements with stable selectors
  (e.g. `[data-port="inv"]`, `[data-port="car"]`) at the exact cable endpoints
  inside slides 1 and 2.

## Left to the builder

- Exact drag thresholds, transition timing/easing, and dot styling.
- The precise cubic control points for the cable curve and its port coordinates.
- Whether the station ring layout is re-centred or rescaled to fill the freed
  width.
- rAF throttling details and the resize observer wiring for the overlay redraw.

## Testing / verification

- `node --check` the card; `ruff format --check . && ruff check . && mypy`;
  `pytest -q` incl. `tests/test_card.py` (card tag / resource URL / version must
  still pass; add assertions if the markup it checks changes).
- Local deploy over SSH (`deploy_local.sh --no-restart` + restart, **with the
  user's go-ahead**), poll `manifest.json`, confirm the new `?v=` resource.
- Manual on the live card: swipe on phone, drag on desktop, dots click, toolbar
  button, keyboard arrows; fullscreen; the cable spans mid-swipe and animates
  when charging; the no-car-sensors case hides values but keeps the car + cable;
  `prefers-reduced-motion` disables motion; vertical page scroll still works.
- CI green on `develop`.

## Rollout

Feature branch off `develop`; no release until the user asks. Normal deploy loop;
nothing outside it is needed (card ships inside the integration).
