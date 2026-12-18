# Eveus Solar Surplus

Solar‑surplus EV charging for Home Assistant: it keeps your home battery near
idle by continuously adjusting an **Eveus** charger's current, so the car soaks
up spare solar instead of exporting it or cycling the battery. The inverter side
is **universal** — you pick your own battery‑power, SOC, PV, grid and phase
sensors; only the charger is Eveus‑specific.

Ships a configurable dashboard card. Inspired by the Deye Smart EV Charger's
"Solar Energy Only" mode.

- [English](#english)
- [Українською](#українською)

---

## English

### How it works

Every 30 s the controller reads your battery power (normalized so discharging is
positive), SOC and PV, then nudges the Eveus charging current up or down to keep
the battery inside a dead‑band around 0 W.

Two modes (a selector entity):

- **Solar only** — like Deye: diverts only genuine surplus and **never drains the
  home battery** for the car. Starts once SOC ≥ *Start SOC* (default 95 %), pauses
  below it (with hysteresis), and resumes automatically when SOC recovers.
- **Balance** — keeps the battery near idle but **allows discharging down to
  *Minimum SOC*** (the floor). On reaching the floor it pauses charging and
  switches itself off (manual re‑enable), and sends a notification.
- **Off** — the controller leaves the charging current alone.

It also protects the inverter: if the charger's phase power exceeds *Phase limit*
it reduces current (works with or without the grid). It only acts while there is
sun (PV above *Solar threshold*) and the car is actually charging, so it never
fights deliberate night/grid charging.

> It regulates the current **while the car is charging** — it does not start a
> charging session or change the Eveus schedule.

### Entities (per instance)

| Entity | Purpose |
|---|---|
| `switch.…_surplus_diversion` | Master on/off |
| `select.…_mode` | `solar_only` / `balance` / `off` |
| `sensor.…_status` | `active` / `balanced` / `waiting_sun` / `no_car` / `paused_soc` / `phase_limited` / `disabled` |
| `number.…_deadband` | Idle dead‑band around 0 W |
| `number.…_min_soc` | Floor for **Balance** |
| `number.…_soc_start` | Start gate for **Solar only** |
| `number.…_max_current` | Max charging current (A) |
| `number.…_pv_threshold` | Minimum PV to act (W) |
| `number.…_phase_limit` | Charger phase power limit (W) |
| `number.…_step_max` | Max current step per cycle (A) |

### Installation

**HACS / Marketplace**

1. Add this repository as a custom repository (category *Integration*) or find it
   in the Marketplace, then install.
2. Restart Home Assistant.
3. **Settings → Devices & Services → Add Integration → Eveus Solar Surplus** and
   pick your sensors and the Eveus entities.

### The card

Add the **Eveus Solar Surplus** card and select the integration device. It shows
the status, a master toggle, the mode, source tiles (charging current, battery
power with direction, SOC, PV) and sliders for the settings. Card options:
`device`, `title`, `language` (auto/en/uk), `show_tiles`, `show_settings`.

### Configuration tips

- **Battery power sign**: Deye reports discharging as positive — pick the option
  that matches your inverter.
- Set a **Phase power sensor** so the controller can protect the inverter phase
  when the grid is down.

### Development

See [CLAUDE.md](CLAUDE.md). Checks:

```sh
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-ha-minimum.txt
.venv/bin/ruff format --check . && .venv/bin/ruff check . && .venv/bin/mypy
.venv/bin/python -m pytest -q --cov
node --check custom_components/eveus_solar_surplus/frontend/eveus-solar-surplus-card.js
```

---

## Українською

### Як працює

Кожні 30 с контролер читає потужність батареї (нормалізує так, що розряд — це
«плюс»), SOC і PV, і підкручує струм зарядки Eveus вгору/вниз, тримаючи батарею в
мертвій зоні навколо 0 Вт.

Два режими (сутність‑перемикач):

- **Лише сонце** — як у Deye: зливає лише справжній надлишок і **ніколи не
  розряджає** домашню батарею в авто. Стартує при SOC ≥ *SOC старту* (деф. 95 %),
  ставить паузу нижче (з гістерезисом) і відновлюється сам, коли SOC зросте.
- **Баланс** — тримає батарею біля нуля, але **дозволяє розряд до *Мінімального
  SOC*** (нижня межа). На межі ставить паузу і сам вимикається (вручну ввімкнути),
  зі сповіщенням.
- **Вимкнено** — контролер не чіпає струм.

Також захищає інвертор: якщо потужність фази зарядки перевищує *Ліміт фази* —
знижує струм (працює і з мережею, і без неї). Діє лише коли є сонце (PV понад
*Поріг сонця*) і авто справді заряджається, тож не заважає нічній/мережевій
зарядці.

> Він регулює струм **поки авто заряджається** — сам зарядку не запускає і розклад
> Eveus не змінює.

### Встановлення

**HACS / Marketplace**

1. Додайте репозиторій як кастомний (категорія *Integration*) або знайдіть у
   Marketplace та встановіть.
2. Перезапустіть Home Assistant.
3. **Налаштування → Пристрої та служби → Додати інтеграцію → Eveus Solar
   Surplus** і вкажіть свої сенсори та сутності Eveus.

### Картка

Додайте картку **Eveus Solar Surplus** і оберіть пристрій інтеграції: статус,
головний перемикач, режим, плитки джерел (струм, потужність батареї з напрямком,
SOC, PV) і повзунки налаштувань. Опції: `device`, `title`, `language`,
`show_tiles`, `show_settings`.

### Поради

- **Знак потужності батареї**: Deye показує розряд як «плюс» — оберіть варіант під
  свій інвертор.
- Задайте **сенсор потужності фази**, щоб контролер беріг фазу інвертора без
  мережі.
