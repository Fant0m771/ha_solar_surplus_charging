# Solar Surplus Charging

Solar‑surplus EV charging for Home Assistant: it keeps your home (PV) battery near idle by continuously adjusting an EV charger's current, so the car soaks up spare solar instead of exporting it or cycling the battery. Both the inverter and the charger are **pluggable adapters** — each is a built‑in preset auto‑detected from its device, or **Other (from entities)** where you map the sensors by hand. The inverter preset is currently **Deye (ha‑solarman)** — it auto‑resolves battery‑power, SOC, PV, grid and the battery‑power sign (on a three‑phase inverter you pick the phase the charger is wired to); the charger preset is currently **Eveus**. Ships a configurable dashboard card with an energy‑flow diagram. Inspired by the Deye Smart EV Charger's "Solar Energy Only" mode.

[![Open your Home Assistant instance and open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Fant0m771&repository=ha_solar_surplus_charging&category=integration)

[![Support via monobank](https://img.shields.io/badge/%D0%9F%D1%96%D0%B4%D1%82%D1%80%D0%B8%D0%BC%D0%B0%D1%82%D0%B8-monobank-black?logo=buymeacoffee&logoColor=white)](https://send.monobank.ua/jar/9U2n9h97ti)

[**English**](#english) | [Українською](#українською)

<img src="docs/images/card.png" alt="Solar Surplus Charging dashboard card — car and station views" width="520">

---

## English

### How it works

Every 30 s the controller reads your battery power (normalized so discharging is
positive), SOC and PV, then nudges the charger's charging current up or down to
keep the battery inside a dead‑band around 0 W.

Two modes (a selector entity):

- **Solar only** — like the solar‑only charging mode of the **Deye EV charger**
  (e.g. the SUN-EVSE22K01-EU-AC): diverts only genuine surplus and **never drains the
  home battery** for the car. Starts once SOC ≥ *Start SOC* (default 95 %), pauses
  below it (with hysteresis), and resumes automatically when SOC recovers.
- **Balance** — keeps the battery near idle but **allows discharging down to
  *Minimum SOC*** (the floor). On reaching the floor it pauses charging and
  switches itself off (manual re‑enable), and sends a notification.

Use the master switch to turn the whole feature off.

If you try to enable it in **Balance** while the battery is already below
*Minimum SOC*, it self‑disables again right away — unless an enabled schedule is
currently outside its window, in which case it stays on but hands‑off
(`scheduled_off`). The card shows an amber hint under the master switch naming
the battery % and the floor (only when enabling would actually self‑disable) so
it isn't a mystery.

It also protects the inverter: if the charger's phase power exceeds *Phase limit*
it reduces current (works with or without the grid). It only acts while there is
sun (PV above *Solar threshold*) and the car is actually charging, so it never
fights deliberate night/grid charging.

> It regulates the current **while the car is charging** — it does not start a
> charging session or change the charger's schedule.

> **Requirements:** the charger must expose a `number` entity to set the amps (the
> integration can't modulate otherwise). A pause/stop switch is optional — without
> it, SOC‑floor pausing is unavailable.

### Entities (per instance)

| Entity | Purpose |
|---|---|
| `switch.…_surplus_diversion` | Master on/off |
| `switch.…_schedule` | Restrict the diversion to a time window (off = 24/7) |
| `time.…_schedule_start` / `…_schedule_stop` | Window from / to (may cross midnight) |
| `select.…_mode` | `solar_only` / `balance` |
| `sensor.…_status` | `active` / `balanced` / `waiting_sun` / `no_car` / `paused_soc` / `phase_limited` / `scheduled_off` / `disabled` |
| `number.…_deadband` | Idle dead‑band around 0 W |
| `number.…_min_soc` | Floor for **Balance** |
| `number.…_soc_start` | Start gate for **Solar only** |
| `number.…_max_current` | Max charging current (A) |
| `number.…_pv_threshold` | Minimum PV to act (W). The SOC gate still applies independently — below the start/floor SOC the car won't charge even above this threshold |
| `number.…_phase_limit` | Charger phase power limit (W) |
| `number.…_step_max` | Max current step per cycle (A) |

**Schedule (optional).** The master switch has a collapsible **Schedule** block
(a toggle + *from*/*to* times). It only has an effect while **Surplus diversion
(the master switch) is on**. Off by default (runs 24/7). When on, outside the
window the controller is fully hands‑off — it releases any pause so the car can
charge on its own schedule (e.g. the night tariff) and leaves the charging current
alone; status shows `scheduled_off`. The window may cross midnight (e.g.
22:00–06:00).

### Installation

**HACS / Marketplace**

1. Add this repository as a custom repository (category *Integration*) or find it
   in the Marketplace, then install.
2. Restart Home Assistant.
3. **Settings → Devices & Services → Add Integration → Solar Surplus Charging**.
   First choose the **inverter type** and **charger type** — a preset, or
   **Other (from entities)** to map by hand — then map each on its own step. For
   a preset, pick the device and the integration auto‑resolves its entities (on a
   three‑phase inverter, also pick the phase to protect); for **Other**, enter the
   entities — the inverter's battery‑power (+ sign), SOC, PV, optional grid and
   phase sensors, and the charger's charging‑current `number`, a charging‑state
   entity (and the value that means "charging"), with an optional pause switch and
   readout sensors.

### The card

Add the **Solar Surplus Charging** card and select the integration device. It shows
the status, a master toggle, the mode, source tiles (charging current, battery
power with direction, SOC, PV) and sliders for the settings. Card options:
`device`, `title`, `language` (auto/en/uk), `show_tiles`, `show_settings`.

The top view has switchable styles (`visual_style`): **Station** (an inverter LCD
with four gauges), **Energy flow** (a flow diagram), and — when you map your car's
SOC sensor via `car_soc_entity` — a third **Car** view with a large charge ring, the
car's status (charging / parked / driving) and a tile per mapped metric
(`car_power_entity`, `car_current_entity`, `car_range_entity`, `car_odometer_entity`,
`car_temp_entity`; plus `car_charging_entity` / `car_parked_entity` binary sensors).
The Car view appears only once `car_soc_entity` is set, so it stays out of the way
until you connect a car integration.

### Configuration tips

- **Battery power sign**: Deye reports discharging as positive — pick the option
  that matches your inverter.
- Set a **Phase power sensor** so the controller can protect the inverter phase
  when the grid is down. The Deye preset fills it on a single‑phase inverter when
  the load‑power entity is enabled, and asks you to pick the phase on three‑phase.
  Phase protection is optional, so if the status sensor's `phase_power_entity`
  ends up empty, set it yourself (enable or choose the sensor via **Configure**).
- **Inverter fault sensor** (optional): map a fault/error sensor and the Station
  view shows a green **ON** in the centre hub when it reads OK, a red **ERR** on a
  fault, and nothing when it is unmapped or unavailable. The Deye preset fills it
  from the inverter's *device fault* sensor; any state like `0`, `No fault`,
  `Normal`, `OK` or a binary `off` counts as OK.

### Development

See [CLAUDE.md](CLAUDE.md). Checks:

```sh
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-ha-minimum.txt
.venv/bin/ruff format --check . && .venv/bin/ruff check . && .venv/bin/mypy
.venv/bin/python -m pytest -q --cov
node --check custom_components/solar_surplus_charging/frontend/solar-surplus-charging-card.js
```

If this integration is useful to you, you can buy me a coffee through [monobank](https://send.monobank.ua/jar/9U2n9h97ti) ☕

---

## Українською

### Як працює

Кожні 30 с контролер читає потужність батареї (нормалізує так, що розряд — це
«плюс»), SOC і PV, і підкручує струм зарядки вгору/вниз, тримаючи батарею в
мертвій зоні навколо 0 Вт.

Два режими (сутність‑перемикач):

- **Лише сонце** — як режим «лише сонце» у **зарядному пристрої для авто Deye**
  (напр. SUN-EVSE22K01-EU-AC): зливає лише справжній надлишок і **ніколи не
  розряджає** домашню батарею в авто. Стартує при SOC ≥ *SOC старту* (деф. 95 %),
  ставить паузу нижче (з гістерезисом) і відновлюється сам, коли SOC зросте.
- **Баланс** — тримає батарею біля нуля, але **дозволяє розряд до *Мінімального
  SOC*** (нижня межа). На межі ставить паузу і сам вимикається (вручну ввімкнути),
  зі сповіщенням.

Щоб вимкнути всю функцію — головний перемикач.

Якщо ввімкнути в режимі **«Баланс»**, коли батарея вже нижче за *Мінімальний
SOC*, функція одразу вимикається знову — якщо тільки активний розклад зараз не
поза вікном, тоді вона лишається увімкненою, але нічого не робить
(`scheduled_off`). На картці під головним перемикачем зʼявляється бурштинова
плашка з % батареї й межею (лише коли ввімкнення справді призвело б до
самовимкнення) — щоб було зрозуміло, чому.

**Розклад (опційно).** Під головним перемикачем є випадний блок **«Розклад»**
(перемикач + час «з»/«до»). Діє лише коли **увімкнено «Злив надлишку» (головний
перемикач)**. За замовчуванням вимкнено (працює цілодобово). Коли увімкнено,
**поза вікном** контролер нічого не чіпає — відпускає паузу, щоб авто заряджалося
за власним розкладом (напр. нічний тариф), і не керує струмом; статус стає «Поза
розкладом». Вікно може перетинати північ (напр. 22:00–06:00).

Також захищає інвертор: якщо потужність фази зарядки перевищує *Ліміт фази* —
знижує струм (працює і з мережею, і без неї). Діє лише коли є сонце (PV понад
*Поріг сонця*) і авто справді заряджається, тож не заважає нічній/мережевій
зарядці. Увага: **SOC-гейт працює окремо** від «Поріг сонця» — поки батарея нижче
за *SOC старту* / нижню межу, авто не заряджатиметься, навіть коли сонця більше за
поріг.

> Він регулює струм **поки авто заряджається** — сам зарядку не запускає і розклад
> зарядки не змінює.

> **Вимоги:** зарядка має мати сутність `number` для задання струму (без неї
> модулювати неможливо). Вимикач паузи/стоп — необов’язковий (без нього недоступна
> пауза за нижнім SOC).

### Встановлення

**HACS / Marketplace**

1. Додайте репозиторій як кастомний (категорія *Integration*) або знайдіть у
   Marketplace та встановіть.
2. Перезапустіть Home Assistant.
3. **Налаштування → Пристрої та служби → Додати інтеграцію → Solar Surplus
   Charging**. Спершу оберіть **тип інвертора** і **тип зарядки** — пресет або
   **Інший (з сенсорів)** для ручного задання — далі вкажіть кожен на своєму
   кроці. Для пресета оберіть пристрій, і інтеграція сама знайде його сутності (на
   трифазному інверторі ще оберіть фазу для захисту); для **Іншого** — вкажіть
   сутності вручну: для інвертора — потужність батареї (+ знак), SOC, PV, опційно
   grid і сенсор фази; для зарядки — `number` струму, сутність стану заряджання (і
   значення «заряджає»), за бажанням вимикач паузи й сенсори показників.

### Картка

Додайте картку **Solar Surplus Charging** і оберіть пристрій інтеграції: статус,
головний перемикач, режим, плитки джерел (струм, потужність батареї з напрямком,
SOC, PV) і повзунки налаштувань. Опції: `device`, `title`, `language`,
`show_tiles`, `show_settings`.

Верхній блок має перемикані стилі (`visual_style`): **Station** (LCD інвертора з
чотирма гейджами), **Energy flow** (схема потоків) і — якщо задати сенсор заряду
авто через `car_soc_entity` — третій стиль **Авто**: велике кільце заряду, стан авто
(заряджання / припарковано / у русі) і по плитці на кожен замаплений показник
(`car_power_entity`, `car_current_entity`, `car_range_entity`, `car_odometer_entity`,
`car_temp_entity`; плюс бінарні `car_charging_entity` / `car_parked_entity`). Стиль
«Авто» зʼявляється лише коли задано `car_soc_entity`, тож не заважає, доки ви не
підключите інтеграцію з авто.

### Поради

- **Знак потужності батареї**: Deye показує розряд як «плюс» — оберіть варіант під
  свій інвертор.
- Задайте **сенсор потужності фази**, щоб контролер беріг фазу інвертора без
  мережі. Пресет Deye заповнює його на однофазному інверторі, якщо сенсор
  load‑power увімкнений, а на трифазному просить обрати фазу. Захист фази —
  опційний, тож якщо `phase_power_entity` у статус‑сенсорі лишився порожнім,
  задайте його самі (увімкніть або оберіть сенсор через **Налаштувати**).
- **Сенсор несправності інвертора** (опційно): задайте fault/error‑сенсор — і у
  вигляді «Станція» центральний кружок показує зелений **ON**, коли все ОК,
  червоний **ERR** при несправності, і нічого, коли сенсор не задано чи
  недоступний. Пресет Deye бере його з *device fault* інвертора; станом «ОК»
  вважаються `0`, `No fault`, `Normal`, `OK` або бінарний `off`.

Якщо інтеграція корисна — можеш пригостити мене кавою через [monobank](https://send.monobank.ua/jar/9U2n9h97ti) ☕
