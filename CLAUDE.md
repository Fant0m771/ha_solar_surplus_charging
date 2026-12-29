# CLAUDE.md

Home Assistant custom integration **Solar Surplus Charging**
(`custom_components/solar_surplus_charging`), installed through HACS / Marketplace.
It drives an EV charger to consume solar surplus, keeping the home battery near
idle. Both sides are universal: the user picks their inverter sensors, and the
charger is a **pluggable adapter** — a known preset (currently `eveus`,
auto‑resolved from its device) or `custom` (map the generic charger entities from
any HA sensors). All logic is in a Python controller (`coordinator.py`) — no
blueprint.

## Always use the home-assistant skill

Before writing or changing anything here (integration code, tests, the card,
README), load the `home-assistant` skill and check the current docs. Home
Assistant changes every month; remembered syntax is the most common source of
bugs.

## Layout

- `coordinator.py`: the controller. `decide(...)` is a **pure function** (no HA)
  holding the whole control law — unit‑tested in `tests/test_controller.py`.
  `SurplusController` reads states on a 30 s interval (plus state‑change
  events), calls `decide`, and performs the side effects (set the charger current,
  pause via the stop switch, self‑disable, notify). Not a `DataUpdateCoordinator`
  (no network fetch).
- `const.py`: `DOMAIN`, config keys (inverter + generic `charger_*`), `Mode`/
  `Status` enums, number defaults, `SCAN_INTERVAL`, `SOC_HYSTERESIS`.
- `chargers.py`: the charger adapter registry. Each `ChargerType` preset knows the
  entity‑id suffixes of a charger so `resolve_from_device()` can auto‑map its
  control/readout entities from one device pick. Add a charger = add a preset here.
- `inverters.py`: the same pattern for inverters. Each `InverterType` preset
  (currently `solarman` = Deye) auto‑maps battery‑power/SOC/PV/grid + the battery
  sign from one device pick; single‑phase also auto‑maps phase power (`_load_power`),
  three‑phase leaves it to the user (`is_three_phase()`). Add an inverter = add a
  preset here.
- Platforms expose the tunables as the integration's own entities:
  `switch.py` (enable, auto_start, schedule), `select.py` (mode), `number.py`
  (deadband, min_soc, auto_start_soc, soc_start, max_current, pv_threshold,
  phase_limit, step_max), `time.py` (schedule_start, schedule_stop — the
  allowed-hours window), `sensor.py` (status + the configured source entity_ids as
  attributes, which the card reads). All use `RestoreEntity`/`RestoreNumber` and
  write back into the controller. The optional time window is a pure-function gate
  (`within_window`) computed by the controller and passed into `decide()` as
  `scheduled_off`; outside the window it's hands-off (release pause, status
  `scheduled_off`).
- `entity.py`: shared base — `has_entity_name`, `unique_id = f"{entry_id}_{key}"`,
  one device per instance, `sw_version` from the loaded integration version.
- `config_flow.py`: three steps — `user` (name + inverter type + charger type),
  then `inverter` and `charger`. Each: a preset picks its device and auto‑resolves
  entities, or `custom` maps them by hand (inverter sensors / generic `charger_*`
  + charging‑state value). The options flow mirrors all three steps.
- `card.py` + `frontend/solar-surplus-charging-card.js`: the bundled Lovelace card.
  `card.py` serves it and registers a storage‑mode dashboard resource with a
  versioned+hashed URL (YAML‑mode fallback: `add_extra_js_url`, incl. `es5=True`).

## Rules

- **Control‑law changes go in `decide()`** and must be covered in
  `tests/test_controller.py`. Keep it a pure function (primitives in, `Decision`
  out) so it stays testable without HA.
- **`solar_only` never discharges the battery** (upper SOC gate + hysteresis,
  pause‑not‑disable, auto‑resume). **`balance` may discharge to `min_soc`** then
  pauses and self‑disables. Don't blur the two.
- The controller **only regulates while the car is charging** — it never starts a
  session or touches the charger's schedule. "Charging" is matched against the
  configured `charging_value` (a preset sets it; `custom` lets the user set it,
  e.g. `on` for a binary_sensor).
- Keep entity keys, unique IDs, status enum values and the status sensor's
  attribute names stable after release — the card depends on them.
- **Universal inverter**: always normalize battery power via
  `battery_power_sign`; treat `grid` and `phase_power` as optional.
- Guard every state read against `unknown`/`unavailable` (`_num` returns `None`).
- Minimum HA is 2025.1 (`hacs.json`). Code must run on it and on the current
  release. Put every user‑visible string in `strings.json`,
  `translations/en.json` and `translations/uk.json`. The card carries its own
  `TEXT` table.

## Checks

```sh
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-ha-minimum.txt
.venv/bin/ruff format --check . && .venv/bin/ruff check . && .venv/bin/mypy
.venv/bin/python -m pytest -q --cov
node --check custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js
# The bundled card is Prettier-formatted (2-space; .prettierrc). Run after editing it:
npx prettier@3.4.2 --write custom_components/solar_surplus_charging/frontend/*.js
```

CI (`.github/workflows/validate.yml`) also runs the current HA on Python 3.14,
hassfest, the HACS action and `prettier --check` on the card; a change is done
only when CI is green.

## Branches and local testing

- `main` holds releases only; HACS users get tagged releases from it.
- `develop` is where work lands first; CI runs on every push.
- `scripts/deploy_local.sh` rsyncs the working tree to a HA box over SSH, stamps
  the manifest `X.Y.Z.devN`, runs `ha core check` + `ha core restart`
  (`--no-restart` for card‑only edits). **Ask before restarting** a live HA.

## Releases

1. Bump `version` in `manifest.json` **and** `CARD_VERSION` in the card (same
   value; the version also busts the card's browser cache).
2. Merge `develop` → `main` (fast‑forward), push, wait for green CI.
3. Signed annotated tag with the EN/UK notes (keep the `###` headings):
   `git tag -s -a vX.Y.Z --cleanup=verbatim -F notes.md`, then push the tag.
4. `release.yml` re‑validates, checks the tag is annotated, on `main`, and matches
   `manifest.json` and `CARD_VERSION`, then publishes the release. HACS/Marketplace
   only offer releases and render the README from the release tag.

Commits are signed via the 1Password SSH agent; if signing fails, unlock
1Password rather than disabling signing.

## Brand icon

The integration ships its own icons in `custom_components/solar_surplus_charging/brand/`
(`icon.png` 256², `icon@2x.png` 512²); HA 2026.3+ serves them locally at
`/api/brands/integration/solar_surplus_charging/icon.png` (local files beat the
CDN), and HACS installs them with the integration — no brands PR. `home-assistant/brands`
no longer accepts custom‑integration icons, so `ignore: brands` stays in
`validate.yml`. The repo‑root `brand/` keeps only the editable `icon.svg` source;
see `brand/README.md`. On HA < 2026.3 no icon shows (graceful).

## Communication

The user usually writes in Ukrainian; answer in the language they use.
