/* Solar Surplus Charging — dashboard card (no build step).
 *
 * One bundled file, served by card.py as a single static resource. Sections,
 * top to bottom:
 *   - Constants      — version, domain, number keys, mode/weather icons, colours
 *   - Translations   — TEXT (en + uk); the card carries its own strings
 *   - Helpers        — t() pick text, num() safe number, UNAVAIL() state guard
 *   - Styles         — STYLE (the card's CSS)
 *   - Card element   — SolarSurplusChargingCard: setConfig; the three view
 *                      renderers (_visual = station, _flow, _car) + _tile; the
 *                      session graph; weather/forecast; display-style switching;
 *                      _render (picks the view and draws the card chrome)
 *   - Editor element — SolarSurplusChargingCardEditor (GUI config form)
 *   - Registration   — customElements.define + window.customCards
 *
 * Kept as one file on purpose (no bundler); see CLAUDE.md. Entity keys, status
 * enum values and the status sensor's attribute names must stay stable — the
 * card depends on them.
 */
(() => {
  "use strict";

  // ── Constants ───────────────────────────────────────────────────────────────
  const CARD_VERSION = "0.5.0";
  const DOMAIN = "solar_surplus_charging";

  const NUMBER_KEYS = [
    "deadband",
    "max_current",
    "soc_start",
    "min_soc",
    "auto_start_soc",
    "pv_threshold",
    "phase_limit",
    "step_max",
  ];
  const MODES = ["solar_only", "balance"];
  const MODE_ICON = { solar_only: "mdi:weather-sunny", balance: "mdi:scale-balance" };

  const WEATHER_ICON = {
    "clear-night": "mdi:weather-night",
    cloudy: "mdi:weather-cloudy",
    exceptional: "mdi:alert-circle-outline",
    fog: "mdi:weather-fog",
    hail: "mdi:weather-hail",
    lightning: "mdi:weather-lightning",
    "lightning-rainy": "mdi:weather-lightning-rainy",
    partlycloudy: "mdi:weather-partly-cloudy",
    pouring: "mdi:weather-pouring",
    rainy: "mdi:weather-rainy",
    snowy: "mdi:weather-snowy",
    "snowy-rainy": "mdi:weather-snowy-rainy",
    sunny: "mdi:weather-sunny",
    windy: "mdi:weather-windy",
    "windy-variant": "mdi:weather-windy-variant",
  };
  const GRID_COLOR = "#5b84a8";

  // ── Translations (the card carries its own strings: en + uk) ─────────────────
  const TEXT = {
    en: {
      title: "Solar surplus charging",
      enable: "Surplus diversion",
      auto_start: "Auto-start at PV SOC",
      mode: "Mode",
      solar_only: "Solar only",
      balance: "Balance",
      off: "Off",
      charging_current: "Charging current",
      battery: "PV battery",
      soc: "PV battery SOC",
      pv: "Solar",
      grid: "Grid",
      home: "Home",
      car: "Car",
      imp: "Import",
      exp: "Export",
      working: "Working",
      today: "Today",
      charging: "charging",
      discharging: "discharging",
      idle: "idle",
      power: "Power",
      cur: "Current",
      session: "Session",
      time: "Time",
      connected: "Plugged in",
      standby: "Standby",
      unavailable: "Charger unavailable",
      car_charging: "Charging",
      car_parked: "Parked",
      car_driving: "Driving",
      car_unavailable: "Car data unavailable",
      low: "Low",
      fuel: "Fuel",
      invOn: "ON",
      invErr: "ERR",
      invHealthy: "inverter OK",
      invFaulted: "inverter fault",
      range: "Range",
      odometer: "Odometer",
      temp: "Battery temp",
      settings: "Settings",
      style: "View",
      fullscreen: "Fullscreen",
      graph: "Session current",
      g_loading: "Loading…",
      g_empty: "No charging data for this session yet.",
      no_device: "Pick an Solar Surplus Charging device in the card settings.",
      status: {
        active: "Adjusting",
        balanced: "Balanced",
        waiting_sun: "Waiting for sun",
        no_car: "No car charging",
        paused_soc: "Paused (SOC)",
        phase_limited: "Phase limited",
        disabled: "Off",
      },
      names: {
        deadband: "Dead-band",
        max_current: "Max current",
        soc_start: "Start PV SOC",
        min_soc: "Min PV SOC (floor)",
        auto_start_soc: "Auto-start PV SOC",
        pv_threshold: "Solar threshold",
        phase_limit: "Phase limit",
        step_max: "Max step",
      },
      help: {
        enable:
          "Main on/off switch for this feature. When ON, the app automatically adjusts your car's charging current to match spare solar and the home (PV) battery. When OFF, it does nothing and the car charges as usual. Turn it on when you want leftover solar to go into the car.",
        auto_start:
          "Optional. When ON, the app turns the diversion on by itself once the home PV battery reaches the 'Auto-start PV SOC' level — so the car starts soaking up solar automatically. Pairs well with Balance mode: it self-disables at the floor, then auto-starts again when the PV battery recovers. Set the auto-start level above Min PV SOC. This is about the house battery, not the car's.",
        mode:
          "How spare solar is used:\n• Solar only — charge the car only from surplus that would otherwise be exported, and never drain the home battery (it starts only once the battery is nearly full — see Start SOC). Choose this if the home battery matters more.\n• Balance — keep the battery at idle (neither charging nor discharging) and give the surplus to the car, even letting the battery discharge a little down to Min SOC. Choose this to charge the car faster.",
        deadband:
          "How close to zero the app keeps the battery's power flow — it tries to keep the battery neither charging nor discharging. While the battery's power stays within ± this value, the car current is left alone, so small fluctuations don't cause constant changes. Example: 500 W. Larger = calmer, smaller = holds zero more tightly.",
        max_current:
          "Upper limit for the car's charging current the app may set, in amps. Roughly 1 A ≈ 230 W per phase, so 25 A ≈ 5.7 kW. Set it to what your breaker, cable and charger safely allow.",
        soc_start:
          "Used only in Solar only mode. The home-battery charge (%) at which the app starts sending surplus to the car. Idea: fill the house battery first, and only once it is nearly full (e.g. 95%) let the extra go to the car. If the charge later drops below this, car charging pauses so the battery is not drained.",
        min_soc:
          "Used only in Balance mode. How far the home (PV) battery may be discharged (%) to help charge the car. Example: 80% means the car keeps charging even while using a bit of the PV battery, but not below 80%. When it reaches this floor, car charging stops and the feature switches itself off — turn it back on manually, or use Auto-start.",
        auto_start_soc:
          "Used with the 'Auto-start at PV SOC' switch. The home PV-battery charge (%) at which the app auto-turns the diversion on. Keep it above Min PV SOC so it does not fight the floor. This is the house battery, not the car's.",
        pv_threshold:
          "How much solar power (W) is needed before the app does anything. Below this it stays idle and shows 'waiting for sun'. This stops it from interfering with normal night-time / grid charging when there is no sun. Example: 300 W.",
        phase_limit:
          "Protects the inverter from overloading a phase. If the power on the phase your charger is connected to exceeds this (W), the car current is reduced. Especially important during a power outage, when the inverter powers the house on its own. Set it near one phase's power limit of your inverter (e.g. 4800 W).",
        step_max:
          "How sharply the current changes each step (about every 30 seconds), in amps. Lower (1–2 A) = smooth, gradual adjustment; higher (4–5 A) = reacts to changing sun faster but in bigger jumps. Example: 3 A.",
      },
    },
    uk: {
      title: "Зарядка від надлишку сонця",
      enable: "Злив надлишку",
      auto_start: "Авто-старт за SOC PV",
      mode: "Режим",
      solar_only: "Лише сонце",
      balance: "Баланс",
      off: "Вимк.",
      charging_current: "Струм зарядки",
      battery: "PV батарея",
      soc: "Заряд PV батареї",
      pv: "Сонце",
      grid: "Мережа",
      home: "Дім",
      car: "Авто",
      imp: "Імпорт",
      exp: "Експорт",
      working: "Працює",
      today: "Сьогодні",
      charging: "заряд",
      discharging: "розряд",
      idle: "спокій",
      power: "Потужність",
      cur: "Струм",
      session: "За сесію",
      time: "Час",
      connected: "Під'єднано",
      standby: "Очікування",
      unavailable: "Зарядка недоступна",
      car_charging: "Заряджання",
      car_parked: "Припарковано",
      car_driving: "У русі",
      car_unavailable: "Дані авто недоступні",
      low: "Low",
      fuel: "Fuel",
      invOn: "ON",
      invErr: "ERR",
      invHealthy: "інвертор ОК",
      invFaulted: "несправність інвертора",
      range: "Запас ходу",
      odometer: "Пробіг",
      temp: "Темп. батареї",
      settings: "Налаштування",
      style: "Вигляд",
      fullscreen: "На весь екран",
      graph: "Струм за сесію",
      g_loading: "Завантаження…",
      g_empty: "Поки немає даних зарядки для цієї сесії.",
      no_device: "Оберіть пристрій Solar Surplus Charging у налаштуваннях картки.",
      status: {
        active: "Регулює",
        balanced: "Баланс",
        waiting_sun: "Чекає сонця",
        no_car: "Авто не заряджається",
        paused_soc: "Пауза (SOC)",
        phase_limited: "Обмеження фази",
        disabled: "Вимкнено",
      },
      cstate: {
        charging: "Заряджання",
        "charge complete": "Заряд завершено",
        standby: "Очікування",
        connected: "Підключено",
        "car connected": "Авто підключено",
        startup: "Запуск",
        "system test": "Самотест",
        suspended: "Призупинено",
        error: "Помилка",
        "no power": "Немає живлення",
        idle: "Спокій",
      },
      names: {
        deadband: "Мертва зона",
        max_current: "Макс. струм",
        soc_start: "SOC старту PV",
        min_soc: "Мін. SOC PV",
        auto_start_soc: "Авто-старт SOC PV",
        pv_threshold: "Поріг сонця",
        phase_limit: "Ліміт фази",
        step_max: "Макс. крок",
      },
      help: {
        enable:
          "Головний вмикач усієї функції. Коли УВІМКНЕНО — застосунок сам підлаштовує струм зарядки авто під наявне сонце і стан домашньої (PV) батареї. Коли ВИМКНЕНО — нічого не чіпає, авто заряджається як завжди. Увімкни, коли хочеш, щоб зайва сонячна енергія йшла в авто.",
        auto_start:
          "Необов’язково. Коли УВІМКНЕНО — застосунок сам вмикає злив надлишку, щойно домашня PV-батарея досягне рівня «Авто-старт SOC PV», тож авто починає брати сонце автоматично. Добре працює з режимом «Баланс»: він сам вимикається на нижній межі, а потім авто-стартує, коли PV-батарея відновиться. Став рівень авто-старту вище за «Мін. SOC PV». Це про домашню батарею, а не про батарею авто.",
        mode:
          "Як саме використовувати сонце:\n• Лише сонце — заряджати авто тільки надлишком, який інакше пішов би в мережу, і НЕ розряджати домашню батарею (почне лише коли батарея майже повна — див. «SOC старту»). Обери, якщо домашня батарея важливіша.\n• Баланс — тримати батарею «в нулі» (ні заряд, ні розряд) і віддавати надлишок авто, навіть трохи розряджаючи батарею до межі «Мін. SOC». Обери, щоб зарядити авто швидше.",
        deadband:
          "Наскільки близько до нуля тримати потік батареї — застосунок намагається, щоб вона ні заряджалась, ні розряджалась. Поки потужність батареї в межах ± цього значення — струм авто не чіпається, щоб дрібні коливання не смикали його постійно. Приклад: 500 Вт. Більше = спокійніше, менше = точніше тримає нуль.",
        max_current:
          "Верхня межа струму зарядки авто, яку застосунок може виставити (в амперах). Приблизно 1 А ≈ 230 Вт на фазу, тож 25 А ≈ 5,7 кВт. Постав стільки, скільки безпечно дозволяють твій автомат, кабель і зарядка.",
        soc_start:
          "Працює лише в режимі «Лише сонце». Заряд домашньої батареї (%), з якого починати віддавати надлишок в авто. Сенс: спершу зарядити дім, і лише коли батарея майже повна (напр. 95%) — пускати зайве в авто. Якщо заряд потім впаде нижче — зарядка авто стає на паузу, щоб не розряджати батарею.",
        min_soc:
          "Працює лише в режимі «Баланс». До якого заряду домашньої (PV) батареї (%) дозволено її розряджати заради зарядки авто. Приклад: 80% — авто заряджатиметься, трохи «з'їдаючи» PV-батарею, але не нижче 80%. На цій межі зарядка авто зупиняється і функція сама вимикається (увімкнеш вручну або через «Авто-старт»).",
        auto_start_soc:
          "Працює разом із перемикачем «Авто-старт за SOC PV». Заряд домашньої PV-батареї (%), з якого застосунок сам вмикає злив надлишку. Став вище за «Мін. SOC PV», щоб не конфліктувати з нижньою межею. Це домашня батарея, а не батарея авто.",
        pv_threshold:
          "Скільки має давати сонце (Вт), щоб застосунок узагалі щось робив. Нижче цього порогу він не втручається і показує «чекає сонця». Це захист, щоб уночі (коли сонця нема) він не заважав звичайній зарядці з мережі за нічним тарифом. Приклад: 300 Вт.",
        phase_limit:
          "Захист інвертора від перевантаження фази. Якщо потужність на фазі, куди під'єднана зарядка, перевищить це значення (Вт) — струм авто знижується. Особливо важливо під час відключення світла, коли інвертор живить дім сам. Постав приблизно на межу потужності однієї фази твого інвертора (напр. 4800 Вт).",
        step_max:
          "Наскільки різко міняти струм за один крок (приблизно кожні 30 секунд), в амперах. Менше (1–2 А) = плавно й повільно; більше (4–5 А) = швидше реагує на зміну сонця, але ривкуватіше. Приклад: 3 А.",
      },
    },
  };

  // ── Helpers ─────────────────────────────────────────────────────────────────
  const t = (hass, cfg) => {
    const lang = cfg.language && cfg.language !== "auto" ? cfg.language : hass.language;
    return TEXT[(lang || "en").slice(0, 2)] || TEXT.en;
  };

  const num = (state) => {
    if (!state) return null;
    const v = Number(state.state);
    return Number.isFinite(v) ? v : null;
  };

  // True when an entity exists but reports no data (HA `unavailable`/`unknown`),
  // so the card can show its `—` placeholder instead of the raw state string.
  const UNAVAIL = (state) => {
    if (!state) return false;
    const s = String(state.state).toLowerCase();
    return s === "unavailable" || s === "unknown";
  };

  // ── Styles (the card's CSS) ─────────────────────────────────────────────────
  const STYLE = `
    :host { display: block; overflow: visible; overflow-x: clip;
            --sun: #f5b63f; --flow: var(--success-color, #37b57f);
            --fill-a: #d9a441; --fill-b: #5b84a8;
            --track-bg: var(--divider-color, rgba(0, 0, 0, .16)); }
    ha-card { padding: 16px; display: flex; flex-direction: column; gap: 15px;
            overflow: visible; overflow-x: clip; max-width: 100%; }
    .head { display: flex; flex-direction: column; align-items: stretch; gap: 8px; }
    .head-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .title { font-size: 1.22rem; font-weight: 650; letter-spacing: -.01em; }
    .chip { font-size: .78rem; font-weight: 600; padding: 4px 11px 4px 9px; border-radius: 999px;
            display: inline-flex; align-items: center; gap: 7px; white-space: nowrap;
            background: var(--secondary-background-color); color: var(--secondary-text-color); }
    .chip::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
    .chip.good { background: rgba(55, 181, 127, .16); color: #1f9d6b; }
    .chip.warn { background: rgba(245, 182, 63, .20); color: #b07d12; }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
    .modes { display: flex; gap: 4px; background: var(--secondary-background-color); border-radius: 13px; padding: 4px; }
    .modes button { flex: 1; border: none; background: transparent; color: var(--secondary-text-color);
            border-radius: 10px; padding: 9px 4px; cursor: pointer; font-size: .88rem; font-weight: 600;
            display: inline-flex; align-items: center; justify-content: center; gap: 6px;
            transition: background .12s, color .12s, box-shadow .12s; }
    .modes button ha-icon { --mdc-icon-size: 18px; }
    .modes button[data-mode="solar_only"] ha-icon { color: var(--sun); }
    .modes button[data-mode="balance"] ha-icon { color: var(--primary-color); }
    .modes button.sel { background: var(--card-background-color); color: var(--primary-text-color);
            box-shadow: 0 1px 4px rgba(0, 0, 0, .18); }
    .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(84px, 1fr)); gap: 8px; }
    .tile { background: var(--secondary-background-color); border-radius: 14px; padding: 11px 6px;
            display: flex; flex-direction: column; align-items: center; gap: 3px; }
    .tile ha-icon { --mdc-icon-size: 21px; color: var(--secondary-text-color); }
    .tile.sun ha-icon { color: var(--sun); }
    .tile .k { font-size: .7rem; color: var(--secondary-text-color); }
    .tile .v { font-size: 1.05rem; font-weight: 650; }
    .tile .v.neg { color: var(--error-color, #d9534f); }
    .tile .v.pos { color: var(--flow); }
    .toggle { position: relative; width: 50px; height: 29px; border-radius: 999px; border: none;
            background: var(--switch-unchecked-track-color, #b9bcc2); cursor: pointer; flex: none; transition: background .15s; }
    .toggle.on { background: var(--flow); }
    .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 23px; height: 23px;
            border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, .3); transition: transform .15s; }
    .toggle.on::after { transform: translateX(21px); }
    .settings { display: flex; flex-direction: column; gap: 12px; }
    .settings-wrap { border: 1px solid var(--divider-color, rgba(0, 0, 0, .12)); border-radius: 12px; }
    /* Settings sits at the card bottom; open its tooltips upward so they aren't
       clipped. The box no longer sets overflow:hidden (it clipped the tooltip). */
    .settings-wrap .info .tip { top: auto; bottom: 160%; }
    .settings-wrap > summary { list-style: none; cursor: pointer; display: flex; align-items: center; gap: 7px;
            padding: 10px 12px; user-select: none; }
    .settings-wrap > summary::-webkit-details-marker { display: none; }
    .settings-wrap > summary > ha-icon { --mdc-icon-size: 16px; color: var(--secondary-text-color); flex: none; }
    .settings-wrap .set-title { font-size: .84rem; font-weight: 600; color: var(--secondary-text-color);
            white-space: nowrap; flex: none; }
    .settings-wrap .chev { margin-left: auto; --mdc-icon-size: 20px; transition: transform .15s; }
    .settings-wrap[open] > summary .chev { transform: rotate(180deg); }
    .settings-wrap .set-chips { display: flex; flex-wrap: wrap; gap: 5px 7px; flex: 1; }
    .set-chip { font-size: .72rem; font-weight: 400; color: var(--primary-text-color);
            background: var(--secondary-background-color); border-radius: 999px; padding: 2px 8px; white-space: nowrap; }
    .set-chip b { font-weight: 600; color: var(--secondary-text-color); font-size: .68rem; }
    .settings-wrap[open] .set-chips { display: none; }
    .settings-wrap .settings { padding: 4px 12px 12px; }
    .auto-wrap { border: 1px solid var(--divider-color, rgba(0, 0, 0, .16)); border-radius: 10px;
            padding: 10px 11px; display: flex; flex-direction: column; gap: 12px; }
    .slider { display: grid; grid-template-columns: 1fr auto; gap: 4px 8px; align-items: center; }
    .slider .lab { font-size: .85rem; color: var(--primary-text-color); display: inline-flex; align-items: center; }
    .slider .val { font-size: .78rem; font-weight: 650; justify-self: end;
            background: var(--secondary-background-color); padding: 2px 9px; border-radius: 999px; }
    .slider .track { grid-column: 1 / 3; position: relative; padding-top: 4px; }
    .slider .track input[type="range"] { display: block; width: 100%; height: 22px; margin: 0;
            -webkit-appearance: none; appearance: none; background: transparent; cursor: pointer; }
    .slider .track input[type="range"]::-webkit-slider-runnable-track { height: 8px; border-radius: 999px;
            background: linear-gradient(90deg, var(--fill) 0 var(--pct, 0%), var(--track-bg) var(--pct, 0%) 100%); }
    .slider .track input[type="range"]::-moz-range-track { height: 8px; border-radius: 999px; background: var(--track-bg); }
    .slider .track input[type="range"]::-moz-range-progress { height: 8px; border-radius: 999px; background: var(--fill); }
    .slider .track input[type="range"]::-webkit-slider-thumb { -webkit-appearance: none; appearance: none;
            width: 18px; height: 18px; border-radius: 50%; margin-top: -7px; background: #fff;
            border: 2px solid var(--fill); box-shadow: 0 1px 3px rgba(0, 0, 0, .35); }
    .slider .track input[type="range"]::-moz-range-thumb { width: 18px; height: 18px; border-radius: 50%;
            background: #fff; border: 2px solid var(--fill); box-shadow: 0 1px 3px rgba(0, 0, 0, .35); }
    .slider .bubble { position: absolute; bottom: 100%; margin-bottom: 7px; transform: translateX(-50%);
            background: var(--primary-color); color: var(--text-primary-color, #fff);
            font-size: .72rem; font-weight: 700; line-height: 1; white-space: nowrap;
            padding: 3px 7px; border-radius: 8px; pointer-events: none;
            opacity: 0; transition: opacity .1s; box-shadow: 0 2px 6px rgba(0, 0, 0, .3); }
    .slider .bubble::after { content: ""; position: absolute; top: 100%; left: 50%; transform: translateX(-50%);
            border: 4px solid transparent; border-top-color: var(--primary-color); }
    .slider .track.dragging .bubble { opacity: 1; }
    .graph-wrap { border: 1px solid var(--divider-color, rgba(0, 0, 0, .12)); border-radius: 12px; overflow: hidden; }
    .graph-wrap > summary { list-style: none; cursor: pointer; display: flex; align-items: center; gap: 7px;
            padding: 10px 12px; font-size: .88rem; font-weight: 600; color: var(--primary-text-color); user-select: none; }
    .graph-wrap > summary::-webkit-details-marker { display: none; }
    .graph-wrap > summary ha-icon { --mdc-icon-size: 18px; color: var(--primary-color); }
    .graph-wrap > summary .chev { margin-left: auto; --mdc-icon-size: 20px;
            color: var(--secondary-text-color); transition: transform .15s; }
    .graph-wrap[open] > summary .chev { transform: rotate(180deg); }
    .graph-body { padding: 2px 10px 12px; }
    .graph-body svg { width: 100%; height: auto; display: block; }
    .g-area { fill: var(--primary-color); opacity: .14; }
    .g-line { fill: none; stroke: var(--primary-color); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
    .g-base { stroke: var(--divider-color, rgba(0, 0, 0, .15)); stroke-width: 1; }
    .g-lbl { fill: var(--secondary-text-color); font-size: 9px; }
    .g-max { fill: var(--secondary-text-color); font-size: 9px; font-weight: 600; }
    .g-empty { color: var(--secondary-text-color); font-size: .85rem; text-align: center; padding: 18px 0; }
    .section { font-size: .84rem; font-weight: 600; color: var(--secondary-text-color);
            margin-top: 2px; display: inline-flex; align-items: center; gap: 6px; }
    .section ha-icon { --mdc-icon-size: 16px; }
    .empty { color: var(--secondary-text-color); font-size: .9rem; }
    .lbl { display: inline-flex; align-items: center; font-size: .95rem; }
    .info { position: relative; display: inline-flex; align-items: center; justify-content: center;
            width: 11px; height: 11px; margin-left: 5px; border-radius: 50%;
            border: 1px solid var(--secondary-text-color); color: var(--secondary-text-color);
            font-size: .4rem; font-weight: 700; font-style: italic; line-height: 1;
            cursor: help; flex: none; user-select: none; }
    .info .tip { visibility: hidden; position: absolute; z-index: 20; top: 160%; left: 0;
            width: max-content; max-width: min(300px, 82vw); padding: 9px 11px; border-radius: 10px;
            background: #ffffff; color: #1b1b1b;
            border: 1px solid rgba(0, 0, 0, .12); box-shadow: 0 6px 20px rgba(0, 0, 0, .35);
            font-size: .78rem; font-weight: 400; font-style: normal; line-height: 1.35;
            text-align: left; white-space: pre-line; pointer-events: none; }
    .info:hover .tip, .info:focus .tip, .info:focus-within .tip { visibility: visible; }
    @media (prefers-color-scheme: dark) {
      .info .tip { background: #2a2b2e; color: #ededed; border-color: rgba(255, 255, 255, .14);
            box-shadow: 0 6px 20px rgba(0, 0, 0, .6); }
    }
    .viz { display: flex; flex-direction: column; gap: 10px; align-items: center; position: relative; overflow: hidden;
           border-radius: 16px; padding: 12px;
           background: radial-gradient(130px 95px at 20% 32%, rgba(245, 182, 63, .20), transparent 70%), var(--secondary-background-color); }
    .viz.charging { background: radial-gradient(150px 110px at 20% 32%, rgba(245, 182, 63, .40), transparent 72%), var(--secondary-background-color); }
    .viz svg { width: 100%; max-width: 330px; height: auto; display: block; }
    .viz .stage { position: relative; width: 100%; max-width: none; margin: 0; align-self: stretch; }
    .viz .stage svg { max-width: none; }
    .viz .car-img { position: absolute; left: 83%; top: 50%; transform: translate(-50%, -50%);
            aspect-ratio: 1; object-fit: contain; object-position: center; pointer-events: none;
            max-width: 60%; }
    .viz .state { font-size: .86rem; font-weight: 600; color: var(--secondary-text-color); display: inline-flex; align-items: center; gap: 7px; }
    .viz .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--secondary-text-color); }
    .viz.charging .state { color: var(--flow); }
    .viz.charging .dot { background: var(--flow); }
    .viz .state.na { color: var(--disabled-text-color, var(--secondary-text-color)); opacity: .85; }
    .viz .state.na .dot { background: var(--disabled-text-color, var(--secondary-text-color)); }
    /* car style */
    .viz.car .car-hero { display: flex; align-items: center; justify-content: center; width: 100%; padding: 2px 0; }
    .viz.car .car-hero .car-img { position: static; left: auto; top: auto; transform: none;
            aspect-ratio: auto; width: 62%; max-width: 320px; object-fit: contain; pointer-events: auto; }
    .viz.car .car-hero .car-ph { --mdc-icon-size: 110px; color: var(--secondary-text-color); }
    .viz.car .car-soc { width: 100%; max-width: 430px; margin: 2px auto 0; }
    .viz.car .car-soc-num { text-align: center; font-size: 30px; font-weight: 750; line-height: 1; color: var(--primary-text-color); }
    .viz.car .car-soc-num .u { font-size: 15px; font-weight: 600; color: var(--secondary-text-color); margin-left: 2px; }
    .viz.car .car-bar { position: relative; height: 16px; border-radius: 9px; margin-top: 8px; overflow: hidden;
            background: linear-gradient(90deg, #e5534b 0 25%, #f5b63f 25% 60%, var(--flow) 60% 100%); }
    .viz.car .car-bar-empty { position: absolute; top: 0; right: 0; bottom: 0; background: var(--track-bg); transition: left .4s ease; }
    .viz.car .car-bar-ends { display: flex; justify-content: space-between; margin-top: 4px; font-size: .68rem; font-weight: 600; color: var(--secondary-text-color); }
    .viz.car .tiles { width: 100%; }
    .viz .car-pick:hover { opacity: .85; }
    .readout { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px 6px; width: 100%; }
    /* min-width:0 lets each cell bound its content (grid items default to
       min-width:auto, so a wide value like "28.4 kWh" would otherwise overflow
       into the next column); the value then wraps inside its own cell. */
    .readout .r { display: flex; flex-direction: column; align-items: center; gap: 1px; min-width: 0; }
    .readout .ri { --mdc-icon-size: 17px; color: var(--secondary-text-color); }
    .readout .rv { font-weight: 650; font-size: clamp(.72rem, 2.7vw, 1rem); max-width: 100%;
            text-align: center; line-height: 1.15; overflow-wrap: anywhere; }
    .readout .rk { font-size: .66rem; color: var(--secondary-text-color); max-width: 100%; text-align: center; }
    .cable { fill: none; stroke: var(--secondary-text-color); stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
    .carbody { fill: var(--card-background-color); stroke: var(--primary-text-color); stroke-width: 3; stroke-linejoin: round; }
    .glass { fill: var(--primary-color); opacity: .18; }
    .wheel { fill: var(--primary-text-color); }
    .wheel-i { fill: var(--card-background-color); }
    .car-shadow { fill: var(--primary-text-color); opacity: .10; }
    .rim { fill: var(--card-background-color); }
    .hub { fill: var(--primary-text-color); }
    .rim-spoke { stroke: var(--primary-text-color); stroke-width: 1.8; stroke-linecap: round; }
    .car-line { fill: none; stroke: var(--primary-text-color); stroke-width: 3.4; stroke-linejoin: round; stroke-linecap: round; }
    .car-fill { fill: var(--primary-color); }
    .car-cut { fill: var(--card-background-color); }
    .lamp { fill: var(--primary-text-color); opacity: .85; }
    /* inverter "screen": a Deye-style LCD with four full-circle gauges */
    .inv-screen { fill: #ffffff; stroke: #15181d; stroke-width: 3; }
    .inv-ring { fill: none; stroke: #20262f; stroke-width: 5; stroke-linecap: round; }
    .inv-prog { fill: none; stroke: var(--flow); stroke-width: 5; stroke-linecap: round; }
    .inv-cap { fill: var(--flow); }
    .inv-val2 { font-size: 9px; font-weight: 800; fill: var(--flow); }
    .inv-top { font-size: 8px; font-weight: 800; fill: var(--flow); }
    .inv-unit { font-size: 5.5px; font-weight: 700; fill: #7a8089; letter-spacing: .3px; }
    .inv-ico { fill: #20262f; }
    .inv-ico-dk { stroke: #ffffff; stroke-width: 1.1; stroke-linecap: round; fill: #ffffff; }
    .inv-ico-s { fill: none; stroke: #20262f; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
    .inv-ico-fill { fill: var(--flow); }
    .inv-micro { fill: none; stroke: #e0455a; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
    .inv-c-ring { fill: none; stroke: var(--flow); stroke-width: 3; }
    .inv-c-ring.err { stroke: #e5534b; }
    .inv-hub-t { font-size: 7px; font-weight: 800; }
    .inv-hub-t.ok { fill: var(--flow); }
    .inv-hub-t.err { fill: #e5534b; }
    .inv-edge { fill: none; stroke: #aab0b8; stroke-width: 1.5; stroke-dasharray: 1.5 3.5; stroke-linecap: round; }
    .inv-dot { fill: var(--flow); }
    .inv-edge.on { stroke: var(--flow); animation: invdash .8s linear infinite; }
    @keyframes invdash { to { stroke-dashoffset: -10; } }
    .inv-car { fill: none; stroke: var(--flow); stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
    .inv-car-l { fill: var(--flow); font-size: 7px; font-weight: 800; letter-spacing: .5px; }
    .viz.charging .cable { stroke: var(--flow); stroke-dasharray: 6 8; animation: flow .7s linear infinite; }
    @keyframes flow { to { stroke-dashoffset: -14; } }

    /* header tools: style toggle, fullscreen, weather */
    .tools { margin-left: auto; display: inline-flex; align-items: center; gap: 6px; }
    .tool { width: 30px; height: 30px; border-radius: 8px; background: transparent;
            border: 1px solid var(--divider-color, rgba(0, 0, 0, .12)); color: var(--secondary-text-color);
            cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
    .tool:hover { color: var(--primary-text-color); }
    .tool ha-icon { --mdc-icon-size: 19px; }
    .weather { display: inline-flex; align-items: center; gap: 4px; margin-right: 2px;
            color: var(--primary-text-color); font-weight: 600; font-size: .92rem; }
    .weather ha-icon { --mdc-icon-size: 20px; color: var(--sun); }
    .subtitle { color: var(--secondary-text-color); font-weight: 500; font-size: .92rem; margin-left: -2px; }
    .forecast { display: none; align-items: center; gap: 12px; margin-right: 6px; }
    .forecast .fc { display: inline-flex; flex-direction: column; align-items: center; line-height: 1.1;
            color: var(--secondary-text-color); font-size: .72rem; }
    .forecast .fc ha-icon { --mdc-icon-size: 18px; color: var(--sun); }
    .forecast .fc .ft { color: var(--primary-text-color); font-weight: 600; }
    .wx { display: inline-flex; align-items: center; gap: 8px; }
    /* fullscreen: weather + forecast centered at the top, larger */
    :host(:fullscreen) .wx { position: fixed; top: 18px; left: 50%; transform: translateX(-50%);
            gap: 26px; align-items: center; }
    :host(:fullscreen) .forecast { display: inline-flex; gap: 22px; margin: 0; }
    :host(:fullscreen) .forecast .fc { font-size: 1rem; gap: 2px; }
    :host(:fullscreen) .forecast .fc ha-icon { --mdc-icon-size: 34px; }
    :host(:fullscreen) .weather { font-size: 1.6rem; gap: 8px; margin: 0; color: #e7ebf2; }
    :host(:fullscreen) .weather ha-icon { --mdc-icon-size: 36px; }
    :host(:fullscreen) .subtitle { color: #aab3c4; }

    /* energy-flow diagram */
    .flow { position: relative; }
    .flow svg { width: 100%; height: auto; display: block; overflow: visible; }
    .flow .edge { fill: none; stroke-width: 2.4; stroke-linecap: round; }
    .flow .edge.idle { stroke: var(--track-bg); stroke-dasharray: 1 8; opacity: .55; }
    .flow .edge.on { stroke-dasharray: 2 9; animation: fdash .9s linear infinite;
            filter: drop-shadow(0 0 3px rgba(255, 255, 255, .12)); }
    @keyframes fdash { to { stroke-dashoffset: -11; } }
    .flow .sun-ico, .flow .sun-ray line { filter: drop-shadow(0 0 4px rgba(245, 182, 63, .55)); }
    .flow .star { fill: #aeb8cc; opacity: .35; }
    .flow .e-val { font-size: 9px; font-weight: 700; paint-order: stroke;
            stroke: var(--card-background-color, #14171e); stroke-width: 3px; }
    .flow .ico { fill: var(--secondary-text-color); }
    .flow .ico-s { fill: none; stroke: var(--secondary-text-color); stroke-width: 2; stroke-linecap: round; }
    .flow .sun-ico { fill: var(--sun); }
    .flow .sun-ray line { stroke: var(--sun); stroke-width: 2; stroke-linecap: round; }
    .flow .moon-ico { fill: #aeb8cc; }
    .flow .moon-star { fill: #aeb8cc; opacity: .75; }
    .flow .batt-fill { fill: var(--flow); }
    .flow .n-name { fill: var(--secondary-text-color); font-size: 9px; font-weight: 600; letter-spacing: .4px; }
    .flow .n-val { fill: var(--primary-text-color); font-size: 15px; font-weight: 700; }
    .flow .n-val.sun { fill: var(--sun); }
    .flow .n-val.grid { fill: ${GRID_COLOR}; }
    .flow .n-sub { fill: var(--secondary-text-color); font-size: 8.5px; }
    .flow .legend { display: flex; justify-content: center; gap: 18px; margin-top: 2px;
            font-size: .78rem; color: var(--secondary-text-color); }
    .flow .legend span { display: inline-flex; align-items: center; }
    .flow .legend i { width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; display: inline-block; }
    .flow .legend i.sun { background: var(--sun); }
    .flow .legend i.grid { background: ${GRID_COLOR}; }

    /* fullscreen */
    :host(:fullscreen) { background: radial-gradient(1200px 820px at 68% -12%, #313a4d 0%, #181c26 55%, #0d0f15 100%); }
    :host(:fullscreen) ha-card { height: 100vh; box-sizing: border-box; justify-content: center;
            background: transparent; border: none; box-shadow: none; }
    :host(:fullscreen) .row, :host(:fullscreen) .modes, :host(:fullscreen) .tiles,
    :host(:fullscreen) .settings, :host(:fullscreen) .section,
    :host(:fullscreen) .settings-wrap, :host(:fullscreen) .graph-wrap { display: none; }
    :host(:fullscreen) .flow svg { max-height: 80vh; }
    :host(:fullscreen) .flow .star { opacity: .6; }
    :host(:fullscreen) .flow .legend { font-size: 1rem; margin-top: 10px; }
    /* station style in fullscreen: blend into the dark, bigger, readable */
    :host(:fullscreen) .viz { background: transparent; overflow: visible;
            max-width: none; width: 100%; margin: 0; padding: 0; justify-content: center; }
    :host(:fullscreen) .viz .stage { max-width: min(1150px, 86vw); margin: 0 auto; align-self: center; }
    :host(:fullscreen) .viz .stage svg { max-width: none; width: 100%; height: auto; }
    :host(:fullscreen) .viz .car-img { max-width: 60%; max-height: none; }
    :host(:fullscreen) .viz .state { color: #cdd4e0; font-size: 1.2rem; margin-top: 6px; }
    :host(:fullscreen) .readout { max-width: min(900px, 66vw); margin: 20px auto 0; }
    :host(:fullscreen) .readout .rv { color: #eef1f6; font-size: 1.45rem; }
    :host(:fullscreen) .readout .rk, :host(:fullscreen) .readout .ri { color: #aab3c4; }
    :host(:fullscreen) .title { color: #e7ebf2; }
    :host(:fullscreen) .n-val { fill: #eef1f6; }
    :host(:fullscreen) .n-name, :host(:fullscreen) .n-sub { fill: #a9b2c2; }
    :host(:fullscreen) .tool { border-color: rgba(255, 255, 255, .22); color: #c7cedb; }
    :host(:fullscreen) .weather { color: #e7ebf2; }
  `;

  // ══ Card element ══════════════════════════════════════════════════════════════
  class SolarSurplusChargingCard extends HTMLElement {
    setConfig(config) {
      this._config = {
        show_visual: true,
        show_tiles: true,
        show_settings: true,
        show_graph: true,
        visual_style: "station",
        ...config,
      };
      this._render();
    }

    _info(key, txt) {
      const tip = (txt.help && txt.help[key]) || "";
      return `<span class="info" tabindex="0" role="img" aria-label="${tip}">i<span class="tip">${tip}</span></span>`;
    }

    // --- Station view: gauges + charger readouts ---
    _visual(txt, S, attrs) {
      const c = this._config;
      const auto = this._chargerReadouts(attrs);
      const powerE = c.power_entity || auto.power;
      const currentE = c.current_entity || auto.current;
      const sessE = c.session_energy_entity || auto.session;
      const timeE = c.session_time_entity || auto.time;
      const connE = c.connected_entity || auto.connected;
      const stateEnt = attrs.charger_state_entity && S[attrs.charger_state_entity];
      const raw = stateEnt ? String(stateEnt.state) : "";
      const charging = raw.toLowerCase() === String(attrs.charging_value || "charging").toLowerCase();
      const connEnt = connE && S[connE];
      const connected = charging || (connEnt && connEnt.state === "on");
      // When the charger's state entity reports no data, show a distinct muted
      // "unavailable" status instead of an idle/standby label.
      const offline = stateEnt ? UNAVAIL(stateEnt) : false;
      const label = offline
        ? txt.unavailable
        : this._cstate(raw, txt) || (connected ? txt.connected : txt.standby);

      if (this._car === undefined) {
        let v = 0;
        try {
          v = parseInt(localStorage.getItem("solar_surplus_charging_car"), 10);
        } catch (e) {
          v = 0;
        }
        this._car = v === 1 || v === 2 ? v : 0;
      }

      // --- inverter "screen": a dark LCD with four mini gauges ---
      const watts = (eid) => {
        const st = eid && S[eid];
        if (!st) return null;
        const v = num(st);
        if (v === null) return null;
        const u = (st.attributes.unit_of_measurement || "").toLowerCase();
        return u.includes("kw") ? v * 1000 : v;
      };
      let pvW = watts(attrs.pv_power_entity);
      let bW = watts(attrs.battery_power_entity);
      if (bW !== null && attrs.battery_power_sign === "charge_positive") bW = -bW;
      let soc = attrs.battery_soc_entity ? num(S[attrs.battery_soc_entity]) : null;
      const gW = c.grid_power_entity ? watts(c.grid_power_entity) : null;
      const loadW = c.load_power_entity ? watts(c.load_power_entity) : null;
      const microW = c.microinverter_entity ? watts(c.microinverter_entity) : null;
      // Gauge full-scale (W): the configured max_power (kW) if set, else adapt to the
      // largest current flow. Fixed max_power keeps each arc proportional to a real
      // ceiling (e.g. the inverter's 15 kW) instead of to whatever is biggest now.
      const maxW = (Number(c.max_power) || 0) * 1000;
      const scale =
        maxW > 0 ? maxW : Math.max(Math.abs(pvW || 0), Math.abs(gW || 0), Math.abs(loadW || 0), 1000);
      const battSoc = soc === null ? 0 : Math.max(0, Math.min(1, soc / 100));
      const maxKw = Math.max(1, Math.ceil(scale / 1000));
      const gv = (w) => (w === null ? "—" : (w / 1000).toFixed(2)); // kW, 2 decimals

      // one full-circle gauge (Deye "Classic"): thick dark ring with a bottom gap,
      // green progress arc + green end caps, icon, green value, 0…max scale below.
      const R = 27;
      const GAP = 28; // degrees of open gap at the bottom
      const pol = (cx, cy, r, deg) => [
        cx + r * Math.cos((deg * Math.PI) / 180),
        cy + r * Math.sin((deg * Math.PI) / 180),
      ];
      const ring = (cx, cy, frac, val, unit, scaleTxt, icon, top) => {
        const f = Math.max(0, Math.min(1, frac || 0));
        const a0 = 90 + GAP,
          sweep = 360 - 2 * GAP;
        const [sx, sy] = pol(cx, cy, R, a0);
        const [tx, ty] = pol(cx, cy, R, a0 + sweep);
        const [ex, ey] = pol(cx, cy, R, a0 + sweep * f);
        const cap = (x, y) =>
          `<rect class="inv-cap" x="${(x - 1.9).toFixed(1)}" y="${(y - 1.9).toFixed(1)}" width="3.8" height="3.8" rx=".8"/>`;
        return `<g>
          <path class="inv-ring" d="M${sx.toFixed(1)} ${sy.toFixed(1)} A ${R} ${R} 0 1 1 ${tx.toFixed(1)} ${ty.toFixed(1)}"/>
          ${f > 0.004 ? `<path class="inv-prog" d="M${sx.toFixed(1)} ${sy.toFixed(1)} A ${R} ${R} 0 ${sweep * f > 180 ? 1 : 0} 1 ${ex.toFixed(1)} ${ey.toFixed(1)}"/>` : ""}
          ${cap(sx, sy)}${cap(tx, ty)}
          ${top ? `<text class="inv-top" x="${cx}" y="${cy - 17}" text-anchor="middle">${top}</text>` : ""}
          <g transform="translate(${cx},${cy + (top ? -3 : -11)})">${icon}</g>
          <text class="inv-val2" x="${cx}" y="${cy + (top ? 16 : 12)}" text-anchor="middle">${val}</text>
          ${unit ? `<text class="inv-unit" x="${cx}" y="${cy + (top ? 23 : 20)}" text-anchor="middle">${unit}</text>` : ""}
        </g>`;
      };
      // white glyphs centered at (0,0)
      const icoPanel = `<g class="inv-ico-s"><circle cx="-7" cy="-8" r="2.3"/>
          <line x1="-7" y1="-13" x2="-7" y2="-11.5"/><line x1="-11" y1="-8" x2="-9.6" y2="-8"/><line x1="-4.4" y1="-8" x2="-3" y2="-8"/><line x1="-9.8" y1="-10.8" x2="-8.8" y2="-9.8"/></g>
        <path class="inv-ico" d="M-11 -4 L10 -4 L12 6 L-13 6 Z" opacity=".95"/>
        <g class="inv-ico-dk"><line x1="-8" y1="-4" x2="-9.5" y2="6"/><line x1="-1.5" y1="-4" x2="-2.3" y2="6"/><line x1="5" y1="-4" x2="4.4" y2="6"/><line x1="-12" y1="1" x2="11" y2="1"/></g>`;
      const icoPylon = `<g class="inv-ico-s"><line x1="-8" y1="9" x2="-3.5" y2="-8"/><line x1="8" y1="9" x2="3.5" y2="-8"/><line x1="-6" y1="-2" x2="6" y2="-2"/><line x1="-4.5" y1="3" x2="4.5" y2="3"/><line x1="-5" y1="-8" x2="5" y2="-8"/><line x1="-5" y1="-8" x2="3.5" y2="-2"/><line x1="5" y1="-8" x2="-3.5" y2="-2"/></g>`;
      const icoBatt = `<g class="inv-ico-s"><rect x="-6.5" y="-6.5" width="13" height="14" rx="1.6"/><line x1="-2.2" y1="-9" x2="2.2" y2="-9"/></g>
        <rect class="inv-ico-fill" x="-4.6" y="${(5.7 - 11.4 * battSoc).toFixed(1)}" width="9.2" height="${(11.4 * battSoc).toFixed(1)}" rx="1"/>
        <path class="inv-ico-dk" d="M1 -4.5 L-2.8 1 L0 1 L-1 5.5 L3.2 -1 L0.6 -1 Z"/>`;
      const icoHome = `<g class="inv-ico"><path d="M-10 2 L0 -9 L10 2 Z"/><rect x="-7" y="2" width="14" height="9" rx="1"/></g>`;

      // gauge + centre geometry
      const PV = { x: 48, y: 50 },
        GR = { x: 184, y: 50 },
        BT = { x: 48, y: 130 },
        HM = { x: 184, y: 130 },
        C = { x: 116, y: 90 };
      // dotted flow edges gauge↔centre, routed orthogonally (90° elbow) like Deye
      const edge = (g, on, into) => {
        const left = g.x < C.x;
        const topG = g.y < C.y;
        const gx = left ? g.x + R + 2 : g.x - R - 2;
        const bendX = left ? C.x - 24 : C.x + 24;
        const entryY = C.y + (topG ? -6 : 6); // separate top/bottom so lines don't merge
        const cEnd = left ? C.x - 16 : C.x + 16;
        let pts = [
          [gx, g.y],
          [bendX, g.y],
          [bendX, entryY],
          [cEnd, entryY],
        ];
        if (!into) pts = pts.slice().reverse();
        const d = pts.map((p, i) => `${i ? "L" : "M"} ${p[0]} ${p[1]}`).join(" ");
        const dot = on
          ? `<rect class="inv-dot" x="${(bendX - 1.6).toFixed(1)}" y="${(g.y - 1.6).toFixed(1)}" width="3.2" height="3.2" rx=".6"/>`
          : "";
        return `<path class="inv-edge ${on ? "on" : ""}" d="${d}" ${on ? 'marker-end="url(#ssFlow)"' : ""}/>${dot}`;
      };
      let edges = edge(PV, pvW !== null && pvW > 20, true);
      edges += edge(HM, loadW !== null && loadW > 20, false);
      edges +=
        gW !== null && gW > 20
          ? edge(GR, true, true)
          : gW !== null && gW < -20
            ? edge(GR, true, false)
            : edge(GR, false, true);
      edges +=
        bW !== null && bW > 20
          ? edge(BT, true, true)
          : bW !== null && bW < -20
            ? edge(BT, true, false)
            : edge(BT, false, true);

      // solid green "CAR" branch from the centre to the home gauge while charging —
      // no arrowhead, and it enters the home gauge lower than the dotted load line.
      // "CAR" sits at the left; the charging power (kW into the car) to its right.
      const chgW = watts(powerE);
      const carMid = (C.x + (HM.x - R - 1)) / 2; // centre of the horizontal CAR segment
      const carLine = charging
        ? `<path class="inv-car" d="M${C.x} ${C.y + 14} V ${HM.y + 10} H ${HM.x - R - 1}"/>
           <text class="inv-car-l" x="${carMid - 8}" y="${HM.y + 4}" text-anchor="middle">CAR</text>
           ${chgW === null ? "" : `<text class="inv-car-l" x="${carMid}" y="${HM.y + 24}" text-anchor="middle">${(chgW / 1000).toFixed(2)} kW</text>`}`
        : "";
      // microinverter (e.g. Deye GEN port) at the top-centre: value + glyph + arrow down
      const microBlock =
        microW !== null
          ? `<text class="inv-val2" x="${C.x}" y="18" text-anchor="middle">${Math.round(microW)}W</text>
             <g transform="translate(${C.x},33)">
               <g class="inv-micro">
                 <rect x="-10" y="-8" width="20" height="16" rx="1.5"/>
                 <line x1="-10" y1="0" x2="10" y2="0"/>
                 <line x1="-6" y1="-5" x2="6" y2="-5"/>
                 <line x1="-6" y1="-2.5" x2="6" y2="-2.5" stroke-dasharray="1.6 1.6"/>
                 <path d="M-6 4 q 3 -5 6 0 t 6 0"/>
               </g>
               <g class="inv-ico-s">
                 <line x1="-10" y1="-4" x2="-16" y2="-4"/><line x1="-10" y1="4" x2="-16" y2="4"/>
               </g>
             </g>
             <line class="inv-edge ${microW > 20 ? "on" : ""}" x1="${C.x}" y1="43" x2="${C.x}" y2="${C.y - 14}" ${microW > 20 ? 'marker-end="url(#ssFlow)"' : ""}/>`
          : "";

      // Inverter health in the centre hub, from the optional fault sensor:
      // green ON when it reads OK, red ERR on a fault. When the sensor is not
      // mapped (or unavailable) the hub stays as it was — no label.
      const faultEnt =
        attrs.inverter_fault_entity && S[attrs.inverter_fault_entity];
      let hubCls = "";
      let hubLabel = "";
      let hubAria = "";
      if (faultEnt && !UNAVAIL(faultEnt)) {
        const fv = String(faultEnt.state).trim().toLowerCase();
        const ok = ["0", "", "no fault", "no faults", "none", "normal", "ok", "off", "no"].includes(fv);
        hubCls = ok ? "ok" : "err";
        hubLabel = `<text class="inv-hub-t ${hubCls}" x="${C.x}" y="${C.y}" text-anchor="middle" dominant-baseline="central">${ok ? txt.invOn : txt.invErr}</text>`;
        // SVG children are presentational under role="img", so surface the
        // inverter health in the accessible label too.
        hubAria = ok ? txt.invHealthy : txt.invFaulted;
      }
      const svgLabel = hubAria ? `${label} · ${hubAria}` : label;

      const svg = `<svg viewBox="0 0 372 174" role="img" aria-label="${svgLabel}">
        <defs><marker id="ssFlow" markerWidth="5" markerHeight="5" refX="2.4" refY="2.5" orient="auto">
          <path d="M0 0 L5 2.5 L0 5 Z" fill="var(--flow)"/></marker></defs>
        <rect class="inv-screen" x="4" y="8" width="224" height="158" rx="16"/>
        ${edges}
        ${ring(PV.x, PV.y, pvW === null ? 0 : pvW / scale, gv(pvW), "KW", maxKw.toFixed(1), icoPanel)}
        ${ring(GR.x, GR.y, gW === null ? 0 : Math.abs(gW) / scale, gv(gW === null ? null : Math.abs(gW)), "KW", maxKw.toFixed(1), icoPylon)}
        ${ring(BT.x, BT.y, bW === null ? 0 : Math.abs(bW) / scale, gv(bW === null ? null : Math.abs(bW)), "KW", maxKw.toFixed(1), icoBatt, soc === null ? "" : `${Math.round(soc)}%`)}
        ${ring(HM.x, HM.y, loadW === null ? 0 : Math.abs(loadW) / scale, gv(loadW === null ? null : Math.abs(loadW)), "KW", maxKw.toFixed(1), icoHome)}
        ${microBlock}
        ${carLine}
        <circle class="inv-c-ring ${hubCls === "err" ? "err" : ""}" cx="${C.x}" cy="${C.y}" r="12"/>
        ${hubLabel}
        <path class="cable" d="M211 130 H 228 V 104 H 252"${charging ? ' marker-end="url(#ssFlow)"' : ""}/>
        <g class="car-pick" transform="translate(140,46) scale(0.63)">${this._config.car_image ? "" : this._car_svg(this._car)}</g>
      </svg>`;
      // A custom car picture renders as a real HTML <img> overlaid on the car
      // area (reliable for any format, incl. webp), not an SVG <image>.
      // car_scale is a percentage; 100 ≈ the default car size. Sizing is by width
      // (the image is square via aspect-ratio) so the setting always has an effect.
      const carScale = Number(this._config.car_scale) || 100;
      const carImg = this._config.car_image
        ? `<img class="car-img" style="width:${(carScale * 0.3).toFixed(1)}%" src="${this._config.car_image}${this._config.car_image.includes("?") ? "&" : "?"}v=1" alt="">`
        : "";

      const r = (eid, lab, digits, icon) => {
        const st = eid && S[eid];
        if (!st) return "";
        const v = num(st);
        const u = st.attributes.unit_of_measurement || "";
        // Bind value and unit with a non-breaking space so the unit never
        // orphans to a second line; the grid cell may still wrap long raw
        // values (e.g. a session time) at their own spaces instead of clipping.
        // No data (unavailable/unknown) collapses to the `—` placeholder.
        const rv = UNAVAIL(st)
          ? "—"
          : `${v === null ? st.state : Number(v.toFixed(digits))} ${u}`.trim();
        return `<div class="r"><ha-icon class="ri" icon="${icon}"></ha-icon><div class="rv">${rv}</div><div class="rk">${lab}</div></div>`;
      };
      let readout = r(powerE, txt.power, 2, "mdi:flash");
      readout += r(currentE, txt.cur, 1, "mdi:sine-wave");
      readout += r(sessE, txt.session, 1, "mdi:counter");
      if (timeE && S[timeE])
        readout += `<div class="r"><ha-icon class="ri" icon="mdi:timer-outline"></ha-icon><div class="rv">${UNAVAIL(S[timeE]) ? "—" : S[timeE].state}</div><div class="rk">${txt.time}</div></div>`;

      return `<div class="viz ${charging ? "charging" : ""}">
        <div class="stage">${svg}${carImg}</div>
        <span class="state ${offline ? "na" : ""}"><span class="dot"></span>${label}</span>
        ${readout ? `<div class="readout">${readout}</div>` : ""}
      </div>`;
    }

    _car_svg(v) {
      // Click the graphic to cycle these. All draw in the same ~x[150..322],
      // y[40..112] box (pre-scaled by the <g> transform) so the cable still meets
      // the car. Monochrome, themed via the .car-* classes.
      const alloy = (cx, cy, r = 15) => {
        let spokes = "";
        for (let i = 0; i < 5; i++) {
          const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
          const x2 = (cx + Math.cos(a) * (r - 5)).toFixed(1);
          const y2 = (cy + Math.sin(a) * (r - 5)).toFixed(1);
          spokes += `<line class="rim-spoke" x1="${cx}" y1="${cy}" x2="${x2}" y2="${y2}"/>`;
        }
        return `<circle class="wheel" cx="${cx}" cy="${cy}" r="${r}"/>
          <circle class="rim" cx="${cx}" cy="${cy}" r="${(r - 4.5).toFixed(1)}"/>
          ${spokes}<circle class="hub" cx="${cx}" cy="${cy}" r="2.6"/>`;
      };

      if (v === 1)
        // B — schematic top view (plan), nose to the right
        return `
        <ellipse class="car-shadow" cx="240" cy="78" rx="88" ry="30"/>
        <rect class="wheel" x="186" y="46" width="17" height="9" rx="3.5"/>
        <rect class="wheel" x="270" y="46" width="17" height="9" rx="3.5"/>
        <rect class="wheel" x="186" y="99" width="17" height="9" rx="3.5"/>
        <rect class="wheel" x="270" y="99" width="17" height="9" rx="3.5"/>
        <path class="carbody" d="M178 52 L286 52 Q310 54 320 77 Q310 100 286 102 L178 102 Q162 99 162 77 Q162 55 178 52 Z"/>
        <path class="glass" d="M262 60 L288 67 Q293 77 288 87 L262 94 Z"/>
        <path class="glass" d="M210 60 L190 67 Q185 77 190 87 L210 94 Z"/>
        <rect class="glass" x="214" y="59" width="46" height="5" rx="2.5"/>
        <rect class="glass" x="214" y="90" width="46" height="5" rx="2.5"/>`;
      if (v === 2)
        // C — front view
        return `
        <ellipse class="car-shadow" cx="240" cy="108" rx="66" ry="5"/>
        <rect class="wheel" x="182" y="96" width="17" height="13" rx="3.5"/>
        <rect class="wheel" x="281" y="96" width="17" height="13" rx="3.5"/>
        <path class="carbody" d="M186 104 L186 70 Q186 54 206 50 L212 44 Q216 40 224 40 L256 40 Q264 40 268 44 L274 50 Q294 54 294 70 L294 104 Z"/>
        <path class="glass" d="M214 50 Q218 46 226 46 L254 46 Q262 46 266 50 L270 64 L210 64 Z"/>
        <rect class="lamp" x="192" y="72" width="22" height="8" rx="3"/>
        <rect class="lamp" x="266" y="72" width="22" height="8" rx="3"/>
        <rect class="lamp" x="214" y="94" width="52" height="7" rx="3"/>`;
      if (v === 3)
        // D — minimal single-stroke line art
        return `
        <path class="car-line" d="M156 96 L156 80 Q156 72 166 70 L186 66 Q196 48 218 47 L266 47 Q286 48 296 66 L314 70 Q322 73 322 84 L322 96"/>
        <path class="car-line" d="M200 66 Q208 52 222 51 L262 51 Q278 52 286 65"/>
        <circle class="car-line" cx="192" cy="96" r="14"/>
        <circle class="car-line" cx="276" cy="96" r="14"/>`;
      if (v === 4)
        // E — flat fill in the accent colour, window cut-outs
        return `
        <ellipse class="car-shadow" cx="236" cy="110" rx="80" ry="5"/>
        <path class="car-fill" d="M150 96 L150 78 Q150 70 160 67 L182 63 Q191 45 214 44 L268 44 Q287 45 297 63 L313 68 Q323 71 323 82 L323 96 Z"/>
        <path class="car-cut" d="M197 62 Q203 50 216 49 L235 49 L235 62 Z"/>
        <path class="car-cut" d="M241 49 L266 49 Q283 50 291 61 L241 61 Z"/>
        <circle class="wheel" cx="192" cy="96" r="15"/><circle class="car-cut" cx="192" cy="96" r="6"/>
        <circle class="wheel" cx="276" cy="96" r="15"/><circle class="car-cut" cx="276" cy="96" r="6"/>`;
      // A (default) — refined side profile (modern crossover) with alloy wheels
      return `
        <ellipse class="car-shadow" cx="236" cy="110" rx="80" ry="5"/>
        ${alloy(192, 96, 15)}${alloy(276, 96, 15)}
        <path class="carbody" d="M150 96 L150 78 Q150 70 160 67 L182 63 Q191 45 214 44 L268 44 Q287 45 297 63 L313 68 Q323 71 323 82 L323 96 Z"/>
        <path class="glass" d="M197 62 Q203 50 216 49 L235 49 L235 62 Z"/>
        <path class="glass" d="M241 49 L266 49 Q283 50 291 61 L241 61 Z"/>`;
    }

    // Charger readout entities for the card. Prefer the ones the integration
    // resolved/was given (exposed as status attributes); fall back to sniffing
    // the charger device by common entity-id suffixes when they are absent.
    _chargerReadouts(attrs) {
      const out = {
        power: attrs.charger_power_entity || undefined,
        current: attrs.charger_current_readout_entity || undefined,
        session: attrs.charger_session_energy_entity || undefined,
        time: attrs.charger_session_time_entity || undefined,
        connected: attrs.charger_connected_entity || undefined,
      };
      if (out.power && out.current && out.session && out.time && out.connected)
        return out;
      const reg = (this._hass && this._hass.entities) || {};
      const anchor = attrs.charger_current_entity;
      const dev = anchor && reg[anchor] && reg[anchor].device_id;
      if (!dev) return out;
      for (const eid of Object.keys(reg)) {
        if (reg[eid].device_id !== dev) continue;
        const d = eid.split(".")[0];
        if (d === "sensor" && !out.session && eid.endsWith("_session_energy")) out.session = eid;
        else if (d === "sensor" && !out.time && eid.endsWith("_session_time")) out.time = eid;
        else if (d === "sensor" && !out.power && eid.endsWith("_power")) out.power = eid;
        else if (
          d === "sensor" &&
          !out.current &&
          eid.endsWith("_current") &&
          !eid.endsWith("_current_set") &&
          !eid.includes("leakage")
        )
          out.current = eid;
        else if (d === "binary_sensor" && !out.connected && eid.endsWith("_car_connected"))
          out.connected = eid;
      }
      return out;
    }

    // ---- session current graph (collapsible) ----
    _graphDetails(txt) {
      return `<details class="graph-wrap">
        <summary><ha-icon icon="mdi:chart-line"></ha-icon>${txt.graph}<ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></summary>
        <div class="graph-body"><div class="g-empty">${txt.g_loading}</div></div>
      </details>`;
    }

    _sessionStart(attrs) {
      const auto = this._chargerReadouts(attrs);
      const timeE = this._config.session_time_entity || auto.time;
      const st = timeE && this._hass.states[timeE];
      let secs = 0;
      if (st) {
        const ds = st.attributes && Number(st.attributes.duration_seconds);
        if (Number.isFinite(ds) && ds > 0) secs = ds;
        else {
          const m = String(st.state).match(/(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*(?:(\d+)\s*s)?/);
          if (m) secs = Number(m[1] || 0) * 3600 + Number(m[2] || 0) * 60 + Number(m[3] || 0);
        }
      }
      if (!secs) secs = 3 * 3600; // no active session → show a recent window
      secs = Math.min(secs + 120, 24 * 3600); // small lead-in, cap at 24 h
      return new Date(Date.now() - secs * 1000);
    }

    _ensureGraph(entId, attrs, txt) {
      this._graphTxt = txt;
      const now = Date.now();
      if (this._graphEnt === entId && this._graphPts && now - this._graphAt < 20000) {
        this._drawGraph();
        return;
      }
      this._graphAt = now;
      this._graphEnt = entId;
      const start = this._sessionStart(attrs);
      const path = `history/period/${start.toISOString()}?filter_entity_id=${entId}&minimal_response&significant_changes_only=0`;
      this._hass
        .callApi("GET", path)
        .then((res) => {
          const series = (res && res[0]) || [];
          const pts = [];
          for (const s of series) {
            const v = Number(s.state);
            const ts = s.last_changed || s.lu || s.last_updated;
            if (Number.isFinite(v) && ts) pts.push({ t: new Date(ts).getTime(), v });
          }
          this._graphPts = pts;
          this._drawGraph();
        })
        .catch(() => {
          this._graphPts = [];
          this._drawGraph();
        });
    }

    _drawGraph() {
      const host = this.shadowRoot && this.shadowRoot.querySelector(".graph-body");
      if (!host) return;
      const txt = this._graphTxt || {};
      const pts = this._graphPts;
      if (!pts) {
        host.innerHTML = `<div class="g-empty">${txt.g_loading || ""}</div>`;
        return;
      }
      if (!pts.length) {
        host.innerHTML = `<div class="g-empty">${txt.g_empty || ""}</div>`;
        return;
      }
      host.innerHTML = this._graphSvg(pts);
    }

    _graphSvg(pts) {
      const W = 320,
        H = 104,
        pl = 22,
        pr = 8,
        pt = 10,
        pb = 18;
      const innerW = W - pl - pr,
        innerH = H - pt - pb;
      const t0 = pts[0].t;
      const tEnd = Math.max(pts[pts.length - 1].t, Date.now(), t0 + 1);
      let vmax = 1;
      for (const p of pts) if (p.v > vmax) vmax = p.v;
      vmax = Math.max(1, Math.ceil(vmax));
      const X = (t) => pl + ((t - t0) / (tEnd - t0)) * innerW;
      const Y = (v) => pt + (1 - v / vmax) * innerH;
      let d = `M ${X(pts[0].t).toFixed(1)} ${Y(pts[0].v).toFixed(1)}`;
      for (let i = 1; i < pts.length; i++) {
        d += ` L ${X(pts[i].t).toFixed(1)} ${Y(pts[i - 1].v).toFixed(1)} L ${X(pts[i].t).toFixed(1)} ${Y(pts[i].v).toFixed(1)}`;
      }
      d += ` L ${X(tEnd).toFixed(1)} ${Y(pts[pts.length - 1].v).toFixed(1)}`; // hold last value to the edge
      const base = Y(0).toFixed(1);
      const area = `${d} L ${X(tEnd).toFixed(1)} ${base} L ${X(t0).toFixed(1)} ${base} Z`;
      const fmt = (t) =>
        new Date(t).toLocaleTimeString(this._hass.language || [], {
          hour: "2-digit",
          minute: "2-digit",
        });
      return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${this._graphTxt.graph}">
        <line class="g-base" x1="${pl}" y1="${base}" x2="${W - pr}" y2="${base}"/>
        <text class="g-max" x="2" y="${(pt + 4).toFixed(1)}">${vmax}A</text>
        <text class="g-lbl" x="2" y="${(Number(base) + 3).toFixed(1)}">0</text>
        <path class="g-area" d="${area}"/>
        <path class="g-line" d="${d}"/>
        <text class="g-lbl" x="${pl}" y="${H - 5}">${fmt(t0)}</text>
        <text class="g-lbl" x="${W - pr}" y="${H - 5}" text-anchor="end">${fmt(tEnd)}</text>
      </svg>`;
    }

    // ---- visual style (station / flow / car) ----
    // The "car" style is only offered when the user has mapped the car's SOC
    // entity, i.e. explicitly connected a car integration to the card.
    _carEnabled() {
      return !!(this._config && this._config.car_soc_entity);
    }
    _styleOrder() {
      return this._carEnabled() ? ["station", "flow", "car"] : ["station", "flow"];
    }
    _curStyle() {
      if (this._style === undefined) {
        let s;
        try {
          s = localStorage.getItem("solar_surplus_charging_style");
        } catch (e) {
          /* ignore */
        }
        this._style = s || this._config.visual_style || "station";
      }
      const order = this._styleOrder();
      return order.includes(this._style) ? this._style : "station";
    }

    _fsOn() {
      return !!(document.fullscreenElement || document.webkitFullscreenElement);
    }

    _toggleFs() {
      if (this._fsOn()) {
        const exit = document.exitFullscreen || document.webkitExitFullscreen;
        if (exit) exit.call(document);
      } else {
        const req = this.requestFullscreen || this.webkitRequestFullscreen;
        if (req) {
          const r = req.call(this);
          if (r && r.catch) r.catch(() => {});
        }
      }
    }

    _isNight(S) {
      const sun = S["sun.sun"];
      if (sun) return sun.state === "below_horizon";
      const we = this._config.weather_entity && S[this._config.weather_entity];
      if (we) return String(we.state).includes("night");
      return true; // no reference → treat zero production as night
    }

    _weather(S) {
      const we = this._config.weather_entity;
      const st = we && S[we];
      if (!st) return "";
      const icon = WEATHER_ICON[st.state] || "mdi:weather-cloudy";
      const temp = st.attributes.temperature;
      const unit = st.attributes.temperature_unit || "°";
      const t = temp === undefined || temp === null ? "" : `${Math.round(temp)}${unit}`;
      return `<span class="weather"><ha-icon icon="${icon}"></ha-icon>${t}</span>`;
    }

    _ensureForecast(we) {
      if (!we) return;
      const now = Date.now();
      if (this._fcEnt === we && this._fc && now - this._fcAt < 900000) {
        this._drawForecast();
        return;
      }
      this._fcAt = now;
      this._fcEnt = we;
      this._hass
        .callService("weather", "get_forecasts", { type: "hourly" }, { entity_id: we }, false, true)
        .then((r) => {
          const f = r && r.response && r.response[we] && r.response[we].forecast;
          this._fc = Array.isArray(f) ? f : [];
          this._drawForecast();
        })
        .catch(() => {
          this._fc = [];
          this._drawForecast();
        });
    }

    _drawForecast() {
      const host = this.shadowRoot && this.shadowRoot.querySelector(".forecast");
      if (!host) return;
      const f = (this._fc || []).slice(0, 3);
      if (!f.length) {
        host.innerHTML = "";
        return;
      }
      host.innerHTML = f
        .map((h) => {
          const hh = new Date(h.datetime).toLocaleTimeString(this._hass.language || [], {
            hour: "2-digit",
          });
          const ic = WEATHER_ICON[h.condition] || "mdi:weather-cloudy";
          const tp = h.temperature === undefined || h.temperature === null ? "" : `${Math.round(h.temperature)}°`;
          return `<span class="fc"><span>${hh}</span><ha-icon icon="${ic}"></ha-icon><span class="ft">${tp}</span></span>`;
        })
        .join("");
    }

    // one animated connector between two points; drawn source→target so the
    // dash animation runs in the real direction of power flow.
    _edge(a, b, active, color, bend = 0, valueText = "") {
      const mx = (a[0] + b[0]) / 2,
        my = (a[1] + b[1]) / 2;
      const dx = b[0] - a[0],
        dy = b[1] - a[1];
      const len = Math.hypot(dx, dy) || 1;
      const cx = mx + (-dy / len) * bend,
        cy = my + (dx / len) * bend;
      const d = `M ${a[0].toFixed(1)} ${a[1].toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${b[0].toFixed(1)} ${b[1].toFixed(1)}`;
      const path = `<path class="edge ${active ? "on" : "idle"}" style="${active ? `stroke:${color}` : ""}" d="${d}"/>`;
      if (!active || !valueText) return path;
      // label at the curve midpoint (quadratic, t=0.5)
      const lx = 0.25 * a[0] + 0.5 * cx + 0.25 * b[0];
      const ly = 0.25 * a[1] + 0.5 * cy + 0.25 * b[1];
      return `${path}<text class="e-val" x="${lx.toFixed(1)}" y="${(ly - 4).toFixed(1)}" text-anchor="middle" style="fill:${color}">${valueText}</text>`;
    }

    // translate a raw charger state (e.g. "Charge Complete") when a mapping exists
    _cstate(raw, txt) {
      if (!raw) return "";
      const m = txt.cstate && txt.cstate[String(raw).toLowerCase()];
      return m || raw;
    }

    // --- Energy-flow view ---
    _flow(txt, S, attrs) {
      const c = this._config;
      const auto = this._chargerReadouts(attrs);
      const pvE = attrs.pv_power_entity;
      const bpE = attrs.battery_power_entity;
      const socE = attrs.battery_soc_entity;
      const gridPE = c.grid_power_entity;
      const loadE = c.load_power_entity;
      const powerE = c.power_entity || auto.power;
      const stateEnt = attrs.charger_state_entity && S[attrs.charger_state_entity];
      const sign = attrs.battery_power_sign;

      const watts = (eid) => {
        const st = eid && S[eid];
        if (!st) return null;
        const v = num(st);
        if (v === null) return null;
        const u = (st.attributes.unit_of_measurement || "").toLowerCase();
        return u.includes("kw") ? v * 1000 : v;
      };
      const vu = (eid) => {
        const st = eid && S[eid];
        if (!st) return "";
        const v = num(st);
        const u = st.attributes.unit_of_measurement || "";
        if (UNAVAIL(st)) return "—";
        if (v === null) return st.state;
        const r = Math.abs(v) >= 100 ? Math.round(v) : Math.round(v * 100) / 100;
        return `${r} ${u}`.trim();
      };
      const fmtW = (w) =>
        Math.abs(w) >= 1000 ? `${(w / 1000).toFixed(2)} kW` : `${Math.round(w)} W`;

      const pvW = watts(pvE) || 0;
      let bW = watts(bpE);
      if (bW !== null && sign === "charge_positive") bW = -bW; // normalize: discharge +
      const soc = socE ? num(S[socE]) : null;
      const gW = gridPE ? watts(gridPE) : null;
      const carW = watts(powerE) || 0;
      const raw = stateEnt ? String(stateEnt.state) : "";
      const charging = raw.toLowerCase() === String(attrs.charging_value || "charging").toLowerCase();

      // --- geometry (wider spread in fullscreen) ---
      const fs = this._fsOn();
      const VB = fs ? { w: 780, h: 330 } : { w: 480, h: 346 };
      const H = fs ? { x: 390, y: 150 } : { x: 240, y: 152 };
      const SUN = fs ? { x: 130, y: 112 } : { x: 95, y: 110 };
      const BAT = fs ? { x: 130, y: 238 } : { x: 95, y: 240 };
      const GRID = fs ? { x: 650, y: 112 } : { x: 390, y: 110 };
      const CAR = fs ? { x: 390, y: 252 } : { x: 240, y: 272 };
      const R = { home: 36, sun: 24, bat: 24, grid: 24, car: 30 };

      // connection point: move `off` px from node `a` toward node `b`
      const pt = (a, b, off) => {
        const dx = b.x - a.x,
          dy = b.y - a.y,
          L = Math.hypot(dx, dy) || 1;
        return [a.x + (dx / L) * off, a.y + (dy / L) * off];
      };
      const showVals = this._config.show_flow_values !== false;
      const edgeVal = (w) => (showVals ? fmtW(Math.abs(w)) : "");

      let edges = "";
      // sun → home
      edges += this._edge(
        pt(SUN, H, R.sun), pt(H, SUN, R.home), pvW > 20, "var(--sun)", 18, edgeVal(pvW)
      );
      // battery ↔ home
      if (bW !== null && bW > 50)
        edges += this._edge(pt(BAT, H, R.bat), pt(H, BAT, R.home), true, "var(--flow)", -14, edgeVal(bW));
      else if (bW !== null && bW < -50)
        edges += this._edge(pt(H, BAT, R.home), pt(BAT, H, R.bat), true, "var(--flow)", 14, edgeVal(bW));
      else edges += this._edge(pt(BAT, H, R.bat), pt(H, BAT, R.home), false, "var(--flow)", -14);
      // grid ↔ home
      if (gW !== null && gW > 20)
        edges += this._edge(pt(GRID, H, R.grid), pt(H, GRID, R.home), true, GRID_COLOR, -18, edgeVal(gW));
      else if (gW !== null && gW < -20)
        edges += this._edge(pt(H, GRID, R.home), pt(GRID, H, R.grid), true, GRID_COLOR, 18, edgeVal(gW));
      else edges += this._edge(pt(GRID, H, R.grid), pt(H, GRID, R.home), false, GRID_COLOR, -18);
      // home → car
      edges += this._edge(pt(H, CAR, R.home), pt(CAR, H, R.car), carW > 20, "var(--flow)", 0, edgeVal(carW));

      // --- glyphs ---
      const sunGlyph = (x, y) => {
        let rays = "";
        for (let i = 0; i < 8; i++) {
          const a = (i * Math.PI) / 4;
          rays += `<line x1="${(x + Math.cos(a) * 15).toFixed(1)}" y1="${(y + Math.sin(a) * 15).toFixed(1)}" x2="${(x + Math.cos(a) * 20).toFixed(1)}" y2="${(y + Math.sin(a) * 20).toFixed(1)}"/>`;
        }
        return `<circle class="sun-ico" cx="${x}" cy="${y}" r="11"/><g class="sun-ray">${rays}</g>`;
      };
      const moonGlyph = (x, y) =>
        `<path class="moon-ico" fill-rule="evenodd" d="M${x - 12} ${y} a 12 12 0 1 0 24 0 a 12 12 0 1 0 -24 0 Z M${x - 3} ${y} a 9.5 9.5 0 1 0 19 0 a 9.5 9.5 0 1 0 -19 0 Z"/>
         <circle class="moon-star" cx="${x + 16}" cy="${y - 11}" r="1.4"/>
         <circle class="moon-star" cx="${x + 20}" cy="${y - 3}" r="1"/>`;
      const M = `style="fill:url(#esMetal)"`;
      const houseGlyph = (x, y) =>
        `<g filter="url(#esShadow)">
           <path ${M} d="M${x - 27} ${y + 2} L${x} ${y - 26} L${x + 27} ${y + 2} Z"/>
           <rect ${M} x="${x - 21}" y="${y + 2}" width="42" height="30" rx="2"/>
         </g>
         <rect class="batt-fill" x="${x - 6}" y="${y + 10}" width="12" height="16" rx="2" opacity=".9"/>`;
      const pylonGlyph = (x, y) =>
        `<g filter="url(#esShadow)" style="stroke:url(#esMetal); stroke-width:2; fill:none; stroke-linecap:round">
           <line x1="${x - 13}" y1="${y + 24}" x2="${x - 5}" y2="${y - 22}"/>
           <line x1="${x + 13}" y1="${y + 24}" x2="${x + 5}" y2="${y - 22}"/>
           <line x1="${x - 16}" y1="${y - 14}" x2="${x + 16}" y2="${y - 14}"/>
           <line x1="${x - 11}" y1="${y - 2}" x2="${x + 11}" y2="${y - 2}"/>
           <line x1="${x - 8}" y1="${y + 10}" x2="${x + 8}" y2="${y + 10}"/>
           <line x1="${x - 9}" y1="${y - 14}" x2="${x + 7}" y2="${y - 2}"/>
           <line x1="${x + 9}" y1="${y - 14}" x2="${x - 7}" y2="${y - 2}"/>
         </g>`;
      const battGlyph = (x, y) => {
        const h = soc !== null ? Math.max(0, Math.min(36, (soc / 100) * 36)) : 0;
        return `<g filter="url(#esShadow)">
          <rect class="ico-s" x="${x - 13}" y="${y - 20}" width="26" height="40" rx="3"/>
          <rect ${M} x="${x - 5}" y="${y - 24}" width="10" height="4" rx="1"/>
          <rect class="batt-fill" x="${x - 10}" y="${(y + 17 - h).toFixed(1)}" width="20" height="${h.toFixed(1)}" rx="2"/>
        </g>`;
      };
      const carGlyph = (x, y) =>
        `<g filter="url(#esShadow)">
           <path ${M} d="M${x - 29} ${y + 7} L${x - 29} ${y - 1} Q${x - 29} ${y - 4} ${x - 23} ${y - 5} L${x - 15} ${y - 5} Q${x - 9} ${y - 14} ${x + 3} ${y - 14} L${x + 13} ${y - 14} Q${x + 22} ${y - 13} ${x + 26} ${y - 3} L${x + 29} ${y - 2} Q${x + 31} ${y - 1} ${x + 31} ${y + 3} L${x + 31} ${y + 7} Z"/>
           <circle ${M} cx="${x - 16}" cy="${y + 7}" r="5"/><circle ${M} cx="${x + 18}" cy="${y + 7}" r="5"/>
         </g>`;

      const lbl = (x, y, name, val, sub, cls = "") =>
        `<text class="n-name" x="${x}" y="${y}" text-anchor="middle">${name}</text>
         <text class="n-val ${cls}" x="${x}" y="${y + 18}" text-anchor="middle">${val}</text>
         ${sub ? `<text class="n-sub" x="${x}" y="${y + 31}" text-anchor="middle">${sub}</text>` : ""}`;

      const statusKey = this._lastStatusKey || "";
      const statusLabel = txt.status[statusKey] || "";
      const battSub =
        bW === null
          ? ""
          : bW > 50
            ? `${txt.discharging} ${fmtW(bW)}`
            : bW < -50
              ? `${txt.charging} ${fmtW(-bW)}`
              : txt.idle;
      // today's grid import/export totals, shown under the Grid node
      const impT = c.grid_import_today_entity && S[c.grid_import_today_entity];
      const expT = c.grid_export_today_entity && S[c.grid_export_today_entity];
      let gridToday = "";
      if (impT || expT) {
        const u =
          (impT && impT.attributes.unit_of_measurement) ||
          (expT && expT.attributes.unit_of_measurement) ||
          "kWh";
        const parts = [];
        const i = impT ? num(impT) : null;
        const ex = expT ? num(expT) : null;
        if (i !== null) parts.push(`↓${Math.round(i * 10) / 10}`);
        if (ex !== null) parts.push(`↑${Math.round(ex * 10) / 10}`);
        if (parts.length) gridToday = `${parts.join("  ")} ${u}`;
      }
      const gridSub =
        gridToday ||
        (gW === null ? "" : gW > 20 ? txt.imp : gW < -20 ? txt.exp : txt.idle);
      const sunTodayE = c.sun_today_entity;
      const sunSub = sunTodayE && S[sunTodayE] ? `${txt.today} ${vu(sunTodayE)}` : "";
      const sessE = c.session_energy_entity || auto.session;
      const carState =
        stateEnt && UNAVAIL(stateEnt)
          ? txt.unavailable
          : this._cstate(raw, txt) || (charging ? txt.charging : txt.standby);
      const carSub = sessE && S[sessE] ? `${carState} · ${vu(sessE)}` : carState;

      const night = !!pvE && pvW < 5 && this._isNight(S);
      const STAR_FRAC = [
        [0.3, 0.17], [0.52, 0.12], [0.68, 0.2], [0.84, 0.13], [0.94, 0.29],
        [0.1, 0.45], [0.95, 0.55], [0.27, 0.92], [0.74, 0.95], [0.42, 0.33], [0.08, 0.74],
      ];
      const stars = night
        ? STAR_FRAC.map(
            ([fx, fy], i) =>
              `<circle class="star" cx="${(fx * VB.w).toFixed(0)}" cy="${(fy * VB.h).toFixed(0)}" r="${i % 3 === 0 ? 1.6 : 1}"/>`
          ).join("")
        : "";

      const defs = `<defs>
        <linearGradient id="esMetal" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#9aa3b4"/><stop offset="1" stop-color="#565d6d"/>
        </linearGradient>
        <filter id="esShadow" x="-40%" y="-40%" width="180%" height="180%">
          <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#000" flood-opacity="0.45"/>
        </filter>
      </defs>`;

      const svg = `<svg viewBox="0 0 ${VB.w} ${VB.h}" role="img" aria-label="${txt.title}">
        ${defs}
        ${stars}
        ${edges}
        <g>${night ? moonGlyph(SUN.x, SUN.y) : sunGlyph(SUN.x, SUN.y)}</g>
        ${lbl(SUN.x, SUN.y - 58, (txt.pv || "").toUpperCase(), vu(pvE) || "0", sunSub, "sun")}
        <g>${pylonGlyph(GRID.x, GRID.y)}</g>
        ${lbl(GRID.x, GRID.y - 58, (txt.grid || "").toUpperCase(), gW === null ? "—" : vu(gridPE), gridSub, "grid")}
        <g>${houseGlyph(H.x, H.y)}</g>
        ${lbl(H.x, H.y - 60, (c.home_name || txt.home).toUpperCase(), loadE ? vu(loadE) : "", statusLabel)}
        <g>${battGlyph(BAT.x, BAT.y)}</g>
        ${lbl(BAT.x, BAT.y - 56, (txt.battery || "").toUpperCase(), soc !== null ? Math.round(soc) + "%" : "—", battSub)}
        <g class="${charging ? "charging" : ""}">${carGlyph(CAR.x, CAR.y)}</g>
        ${lbl(CAR.x, CAR.y + 28, (txt.car || "").toUpperCase(), vu(powerE) || "0", carSub)}
      </svg>`;

      return `<div class="flow ${charging ? "charging" : ""}">
        ${svg}
        <div class="legend"><span><i class="sun"></i>${txt.pv}</span><span><i class="grid"></i>${txt.grid}</span></div>
      </div>`;
    }

    set hass(hass) {
      this._hass = hass;
      // Skip the rebuild while a tooltip is open, so it doesn't flicker.
      if (this._hovering) {
        this._pending = true;
        return;
      }
      this._render();
    }
    getCardSize() {
      return 4;
    }
    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }

    // --- Config element, entity map, service calls ---
    static getConfigElement() {
      return document.createElement("solar-surplus-charging-card-editor");
    }
    static getStubConfig(hass) {
      const reg = (hass && hass.entities) || {};
      for (const ent of Object.values(reg)) {
        if (ent.platform === DOMAIN && ent.device_id) return { device: ent.device_id };
      }
      return { device: "" };
    }

    _entities() {
      const reg = (this._hass && this._hass.entities) || {};
      const dev = this._config.device;
      const out = {};
      for (const [eid, ent] of Object.entries(reg)) {
        if (ent.platform !== DOMAIN) continue;
        if (dev && ent.device_id !== dev) continue;
        const domain = eid.split(".")[0];
        const key = ent.translation_key;
        if (domain === "switch") out[key === "auto_start" ? "auto_start" : "enabled"] = eid;
        else if (domain === "select") out.mode = eid;
        else if (domain === "sensor") out.status = eid;
        else if (domain === "number" && key) out[key] = eid;
      }
      return out;
    }

    _call(domain, service, data) {
      this._hass.callService(domain, service, data);
    }

    // Car style: the car's own metrics, shown only when car_soc_entity is mapped.
    // All entities are generic card options, so it works for any car integration.
    _car(txt, S, attrs) {
      const c = this._config;
      const g = (eid) => eid && S[eid];
      const socSt = g(c.car_soc_entity);
      const soc = socSt ? num(socSt) : null;
      const chgSt = g(c.car_charging_entity);
      const parkedSt = g(c.car_parked_entity);
      const charging = chgSt ? String(chgSt.state).toLowerCase() === "on" : false;
      const parked = parkedSt ? String(parkedSt.state).toLowerCase() === "on" : null;

      // Some car integrations keep the last values when the car is off instead of
      // going "unavailable" (so "charging" can stay on, etc.). Treat the car as
      // offline when its last-update timestamp is older than car_stale_minutes
      // (default 15; set 0 or leave the sensor empty to disable the check).
      const luSt = g(c.car_last_update_entity);
      const staleMin =
        c.car_stale_minutes != null ? Number(c.car_stale_minutes) : 15;
      let stale = false;
      if (luSt && staleMin > 0 && !UNAVAIL(luSt)) {
        const t = Date.parse(luSt.state);
        if (!Number.isNaN(t)) stale = Date.now() - t > staleMin * 60000;
      }
      // Status: no SOC data / stale -> unavailable; else charging > parked > driving.
      const offline = !socSt || UNAVAIL(socSt) || stale;
      const label = offline
        ? txt.car_unavailable
        : charging
          ? txt.car_charging
          : parked === true
            ? txt.car_parked
            : parked === false
              ? txt.car_driving
              : txt.car_parked;

      const pct = offline || soc === null ? 0 : Math.max(0, Math.min(100, soc));

      const carScale = Number(c.car_scale) || 100;
      const carPic = c.car_image
        ? `<img class="car-img" style="width:${(carScale * 0.62).toFixed(1)}%" src="${c.car_image}${c.car_image.includes("?") ? "&" : "?"}v=1" alt="">`
        : `<ha-icon class="car-ph" icon="mdi:car-electric"></ha-icon>`;

      // Charge as a straight bar: a fixed three-zone background (Low -> Fuel) with
      // a grey overlay hiding the part above the current charge.
      const bar = `<div class="car-soc">
        <div class="car-soc-num">${offline || soc === null ? "—" : Math.round(soc)}<span class="u">%</span></div>
        <div class="car-bar" role="img" aria-label="${pct}%"><div class="car-bar-empty" style="left:${pct}%"></div></div>
        <div class="car-bar-ends"><span>${txt.low}</span><span>${txt.fuel}</span></div>
      </div>`;

      // One metric tile per mapped entity; missing/unavailable values show "—".
      const ct = (eid, lab, icon, digits = 0) => {
        const st = g(eid);
        if (!st) return "";
        const u = st.attributes.unit_of_measurement || "";
        const v = num(st);
        const val =
          offline || UNAVAIL(st)
            ? "—"
            : v === null
              ? st.state
              : `${Number(v.toFixed(digits))} ${u}`.trim();
        return `<div class="tile">${icon ? `<ha-icon icon="${icon}"></ha-icon>` : ""}<div class="k">${lab}</div><div class="v">${val}</div></div>`;
      };
      let tiles = ct(c.car_power_entity, txt.power, "mdi:flash", 2);
      tiles += ct(c.car_current_entity, txt.cur, "mdi:sine-wave", 1);
      tiles += ct(c.car_range_entity, txt.range, "mdi:map-marker-distance", 0);
      tiles += ct(c.car_odometer_entity, txt.odometer, "mdi:counter", 0);
      tiles += ct(c.car_temp_entity, txt.temp, "mdi:thermometer", 0);

      return `<div class="viz car ${charging && !offline ? "charging" : ""}">
        <div class="car-hero">${carPic}</div>
        ${bar}
        <span class="state ${offline ? "na" : ""}"><span class="dot"></span>${label}</span>
        ${tiles ? `<div class="tiles">${tiles}</div>` : ""}
      </div>`;
    }

    _tile(txt, label, state, opts = {}) {
      if (!state) return "";
      const { signed = false, sign = "discharge_positive", icon = "", tone = "" } = opts;
      const unit = state.attributes.unit_of_measurement || "";
      const ic = icon ? `<ha-icon icon="${icon}"></ha-icon>` : "";
      const v = num(state);
      if (signed && v !== null) {
        let flow = v;
        if (sign === "charge_positive") flow = -flow;
        // flow > 0 => discharging, < 0 => charging
        const mag = Math.abs(Math.round(flow));
        let cls = "";
        let extra = txt.idle;
        if (flow > 50) {
          cls = "neg";
          extra = txt.discharging;
        } else if (flow < -50) {
          cls = "pos";
          extra = txt.charging;
        }
        return `<div class="tile">${ic}<div class="k">${label}</div><div class="v ${cls}">${mag} ${unit}</div><div class="k">${extra}</div></div>`;
      }
      // No data (unavailable/unknown) collapses to the `—` placeholder.
      const vtxt = UNAVAIL(state)
        ? "—"
        : `${v === null ? state.state : Math.round(v * 10) / 10} ${unit}`.trim();
      return `<div class="tile ${tone}">${ic}<div class="k">${label}</div><div class="v">${vtxt}</div></div>`;
    }

    // --- Main render: pick the view, draw the card chrome ---
    _render() {
      if (!this._hass || !this._config) return;
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      const txt = t(this._hass, this._config);
      const S = this._hass.states;
      const e = this._entities();
      const statusState = e.status ? S[e.status] : null;

      if (!this._config.device || !statusState) {
        this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div class="empty">${txt.no_device}</div></ha-card>`;
        return;
      }

      const attrs = statusState.attributes || {};
      const enabled = e.enabled && S[e.enabled] && S[e.enabled].state === "on";
      const autoStart = !!(e.auto_start && S[e.auto_start] && S[e.auto_start].state === "on");
      const mode = e.mode && S[e.mode] ? S[e.mode].state : "off";
      const statusKey = statusState.state;
      this._lastStatusKey = statusKey;
      const statusLabel = txt.status[statusKey] || statusKey;
      if (!this._fsHooked) {
        this._fsHooked = true;
        document.addEventListener("fullscreenchange", () => this._render());
        document.addEventListener("webkitfullscreenchange", () => this._render());
      }
      const style = this._curStyle();
      const viz =
        this._config.show_visual === false
          ? ""
          : style === "flow"
            ? this._flow(txt, S, attrs)
            : style === "car"
              ? this._car(txt, S, attrs)
              : this._visual(txt, S, attrs);
      const graphEnt =
        this._config.show_graph === false
          ? null
          : this._config.current_entity || this._chargerReadouts(attrs).current;

      // source tiles
      let tiles = "";
      if (this._config.show_tiles) {
        if (e.max_current && S[attrs.charger_current_entity])
          tiles += this._tile(txt, txt.charging_current, S[attrs.charger_current_entity], {
            icon: "mdi:ev-station",
          });
        if (attrs.battery_power_entity && S[attrs.battery_power_entity])
          tiles += this._tile(txt, txt.battery, S[attrs.battery_power_entity], {
            signed: true,
            sign: attrs.battery_power_sign,
            icon: "mdi:home-battery",
          });
        if (attrs.battery_soc_entity && S[attrs.battery_soc_entity])
          tiles += this._tile(txt, txt.soc, S[attrs.battery_soc_entity], {
            icon: "mdi:battery-high",
          });
        if (attrs.pv_power_entity && S[attrs.pv_power_entity])
          tiles += this._tile(txt, txt.pv, S[attrs.pv_power_entity], {
            icon: "mdi:solar-power",
            tone: "sun",
          });
      }

      // settings sliders (only keys relevant to the current mode)
      let settings = "";
      let setChips = "";
      if (this._config.show_settings) {
        const keys = NUMBER_KEYS.filter((k) => {
          if (k === "min_soc") return mode === "balance";
          if (k === "soc_start") return mode === "solar_only";
          if (k === "auto_start_soc") return autoStart;
          return true;
        });
        const rows = [];
        for (const k of keys) {
          const eid = e[k];
          const st = eid ? S[eid] : null;
          if (!st) continue;
          rows.push({ k, eid, st });
        }
        let autoSlider = "";
        let socSlider = "";
        rows.forEach(({ k, eid, st }, i) => {
          const a = st.attributes;
          const unit = a.unit_of_measurement || "";
          // Alternate colours between sliders, counting from the bottom:
          // bottom = amber, next up = blue, next amber, …
          const fill = (rows.length - 1 - i) % 2 === 0 ? "var(--fill-a)" : "var(--fill-b)";
          const min = Number(a.min),
            max = Number(a.max),
            v = Number(st.state);
          const pct = max > min ? ((v - min) / (max - min)) * 100 : 0;
          const slider = `<div class="slider" data-eid="${eid}" data-unit="${unit}">
            <span class="lab">${txt.names[k] || k}${this._info(k, txt)}</span>
            <span class="val">${st.state} ${unit}</span>
            <div class="track">
              <span class="bubble"></span>
              <input type="range" min="${a.min}" max="${a.max}" step="${a.step}" value="${st.state}" style="--fill: ${fill}; --pct: ${pct}%">
            </div>
          </div>`;
          setChips += `<span class="set-chip"><b>${txt.names[k] || k}</b> ${Number(st.state)} ${unit}</span>`;
          // the SOC-floor and auto-start sliders live inside the grouped box
          if (k === "auto_start_soc") {
            autoSlider = slider;
            return;
          }
          if (k === "min_soc" || k === "soc_start") {
            socSlider = slider;
            settings += "\u0000AUTOBOX\u0000"; // box takes this slot
            return;
          }
          settings += slider;
        });
        const toggleRow = e.auto_start
          ? `<div class="row">
               <span class="lbl">${txt.auto_start}${this._info("auto_start", txt)}</span>
               <button class="toggle ${autoStart ? "on" : ""}" data-auto="1" aria-label="${txt.auto_start}"></button>
             </div>`
          : "";
        const autoBox = socSlider
          ? `<div class="auto-wrap">${socSlider}${toggleRow}${autoSlider}</div>`
          : "";
        settings = settings.replace("\u0000AUTOBOX\u0000", autoBox);
      }

      const modeBtns = MODES.map(
        (m) =>
          `<button data-mode="${m}" class="${m === mode ? "sel" : ""}"><ha-icon icon="${MODE_ICON[m]}"></ha-icon>${txt[m]}</button>`
      ).join("");

      const tone = ["active", "balanced"].includes(statusKey)
        ? "good"
        : ["waiting_sun", "paused_soc", "phase_limited"].includes(statusKey)
          ? "warn"
          : "idle";

      this.shadowRoot.innerHTML = `
        <style>${STYLE}</style>
        <ha-card>
          <div class="head">
            <span class="title">${this._config.title || txt.title}</span>
            <div class="head-meta">
              ${this._config.subtitle ? `<span class="subtitle">${this._config.subtitle}</span>` : ""}
              <span class="chip ${tone}">${statusLabel}</span>
              <span class="tools">
                <span class="wx"><span class="forecast"></span>${this._weather(S)}</span>
                <button class="tool" data-style aria-label="${txt.style}"><ha-icon icon="${style === "flow" ? "mdi:ev-station" : style === "car" ? "mdi:car-electric" : "mdi:transit-connection-variant"}"></ha-icon></button>
                <button class="tool" data-fs aria-label="${txt.fullscreen}"><ha-icon icon="${this._fsOn() ? "mdi:fullscreen-exit" : "mdi:fullscreen"}"></ha-icon></button>
              </span>
            </div>
          </div>
          ${viz}
          <div class="row">
            <span class="lbl">${txt.enable}${this._info("enable", txt)}</span>
            <button class="toggle ${enabled ? "on" : ""}" data-toggle="1" aria-label="${txt.enable}"></button>
          </div>
          <div class="row"><span class="lbl">${txt.mode}${this._info("mode", txt)}</span></div>
          <div class="modes">${modeBtns}</div>
          ${tiles ? `<div class="tiles">${tiles}</div>` : ""}
          ${graphEnt ? this._graphDetails(txt) : ""}
          ${
            settings
              ? `<details class="settings-wrap">
                   <summary>
                     <ha-icon icon="mdi:tune-vertical"></ha-icon>
                     <span class="set-title">${txt.settings}</span>
                     <div class="set-chips">${setChips}</div>
                     <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
                   </summary>
                   <div class="settings">${settings}</div>
                 </details>`
              : ""
          }
        </ha-card>
      `;

      const root = this.shadowRoot;
      const toggle = root.querySelector('[data-toggle]');
      if (toggle && e.enabled)
        toggle.onclick = () => this._call("switch", "toggle", { entity_id: e.enabled });
      const autoToggle = root.querySelector('[data-auto]');
      if (autoToggle && e.auto_start)
        autoToggle.onclick = () =>
          this._call("switch", "toggle", { entity_id: e.auto_start });
      const fsBtn = root.querySelector("[data-fs]");
      if (fsBtn) fsBtn.onclick = () => this._toggleFs();
      const stBtn = root.querySelector("[data-style]");
      if (stBtn)
        stBtn.onclick = () => {
          const order = this._styleOrder();
          this._style = order[(order.indexOf(this._curStyle()) + 1) % order.length];
          try {
            localStorage.setItem("solar_surplus_charging_style", this._style);
          } catch (err) {
            /* storage may be unavailable */
          }
          this._render();
        };
      if (this._config.weather_entity) this._ensureForecast(this._config.weather_entity);
      root.querySelectorAll('.modes button').forEach((btn) => {
        btn.onclick = () =>
          e.mode &&
          this._call("select", "select_option", {
            entity_id: e.mode,
            option: btn.dataset.mode,
          });
      });
      const leave = () => {
        this._hovering = false;
        if (this._pending) {
          this._pending = false;
          this._render();
        }
      };
      root.querySelectorAll('.slider').forEach((sl) => {
        const inp = sl.querySelector('input');
        const track = sl.querySelector('.track');
        const bubble = sl.querySelector('.bubble');
        const valPill = sl.querySelector('.val');
        const unit = sl.dataset.unit || "";
        const THUMB = 16; // approximate native thumb width (px)
        const place = () => {
          const min = Number(inp.min),
            max = Number(inp.max),
            v = Number(inp.value);
          const frac = max > min ? (v - min) / (max - min) : 0;
          bubble.textContent = `${inp.value} ${unit}`.trim();
          bubble.style.left = `calc(${frac * 100}% + ${(0.5 - frac) * THUMB}px)`;
          inp.style.setProperty("--pct", `${frac * 100}%`);
          if (valPill) valPill.textContent = `${inp.value} ${unit}`.trim();
        };
        place();
        inp.addEventListener("input", () => {
          this._hovering = true; // don't let a re-render snap the thumb back mid-drag
          track.classList.add("dragging");
          place();
        });
        const commit = () => {
          track.classList.remove("dragging");
          this._call("number", "set_value", {
            entity_id: sl.dataset.eid,
            value: Number(inp.value),
          });
          leave();
        };
        inp.addEventListener("change", commit);
      });
      root.querySelectorAll('.info').forEach((el) => {
        el.addEventListener("pointerenter", () => (this._hovering = true));
        el.addEventListener("focusin", () => (this._hovering = true));
        el.addEventListener("pointerleave", leave);
        el.addEventListener("focusout", leave);
      });
      // Click the car graphic to cycle through the vector variants (not when a
      // custom image is set — then there is just the one picture).
      const carPick = root.querySelector('.viz .car-pick');
      if (carPick && !this._config.car_image) {
        carPick.style.cursor = "pointer";
        carPick.onclick = () => {
          this._car = ((this._car || 0) + 1) % 5;
          try {
            localStorage.setItem("solar_surplus_charging_car", String(this._car));
          } catch (e) {
            /* storage may be unavailable */
          }
          this._render();
        };
      }
      if (graphEnt) {
        const det = root.querySelector(".graph-wrap");
        if (det) {
          if (this._graphOpen === undefined) {
            try {
              this._graphOpen =
                localStorage.getItem("solar_surplus_charging_graph_open") === "1";
            } catch (e) {
              this._graphOpen = false;
            }
          }
          det.open = this._graphOpen;
          det.addEventListener("toggle", () => {
            this._graphOpen = det.open;
            try {
              localStorage.setItem(
                "solar_surplus_charging_graph_open",
                det.open ? "1" : "0"
              );
            } catch (e) {
              /* storage may be unavailable */
            }
            if (det.open) this._ensureGraph(graphEnt, attrs, txt);
          });
          if (det.open) this._ensureGraph(graphEnt, attrs, txt);
        }
      }
      const setDet = root.querySelector(".settings-wrap");
      if (setDet) {
        if (this._setOpen === undefined) {
          try {
            this._setOpen =
              localStorage.getItem("solar_surplus_charging_settings_open") === "1";
          } catch (e) {
            this._setOpen = false;
          }
        }
        setDet.open = this._setOpen;
        setDet.addEventListener("toggle", () => {
          this._setOpen = setDet.open;
          try {
            localStorage.setItem(
              "solar_surplus_charging_settings_open",
              setDet.open ? "1" : "0"
            );
          } catch (e) {
            /* storage may be unavailable */
          }
        });
      }
    }
  }

  // ══ Editor element (GUI config form) ══════════════════════════════════════════
  class SolarSurplusChargingCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = config;
      this._render();
    }
    set hass(hass) {
      this._hass = hass;
      this._render();
    }
    _render() {
      if (!this._hass) return;
      if (!this._form) {
        this._form = document.createElement("ha-form");
        this._form.addEventListener("value-changed", (ev) => {
          this.dispatchEvent(
            new CustomEvent("config-changed", { detail: { config: ev.detail.value } })
          );
        });
        this.appendChild(this._form);
      }
      this._form.hass = this._hass;
      this._form.data = this._config;
      const uk = (this._hass.language || "").slice(0, 2) === "uk";
      this._form.schema = [
        { name: "device", selector: { device: { integration: DOMAIN } } },
        { name: "title", selector: { text: {} } },
        {
          name: "language",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "auto", label: "Auto" },
                { value: "en", label: "English" },
                { value: "uk", label: "Українська" },
              ],
            },
          },
        },
        {
          name: "visual_style",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "station", label: "Station" },
                { value: "flow", label: "Energy flow" },
                { value: "car", label: "Car" },
              ],
            },
          },
        },
        // The rest is grouped into collapsible sections (collapsed by default).
        // Every group uses flatten:true so its values stay at the top level and
        // the card reads the same keys — no config nesting.
        {
          name: "sections",
          type: "expandable",
          flatten: true,
          expanded: false,
          title: uk ? "Розділи картки" : "Card sections",
          icon: "mdi:view-dashboard-outline",
          schema: [
            { name: "show_visual", selector: { boolean: {} } },
            { name: "show_tiles", selector: { boolean: {} } },
            { name: "show_settings", selector: { boolean: {} } },
            { name: "show_graph", selector: { boolean: {} } },
            { name: "show_flow_values", selector: { boolean: {} } },
          ],
        },
        {
          name: "appearance",
          type: "expandable",
          flatten: true,
          expanded: false,
          title: uk ? "Вигляд" : "Appearance",
          icon: "mdi:palette-outline",
          schema: [
            { name: "home_name", selector: { text: {} } },
            { name: "subtitle", selector: { text: {} } },
            { name: "weather_entity", selector: { entity: { domain: "weather" } } },
            { name: "max_power", selector: { number: { min: 1, max: 100, step: 0.5, unit_of_measurement: "kW", mode: "box" } } },
          ],
        },
        {
          name: "diagram_sources",
          type: "expandable",
          flatten: true,
          expanded: false,
          title: uk ? "Схема: джерела даних" : "Diagram data sources",
          icon: "mdi:transmission-tower",
          schema: [
            { name: "grid_power_entity", selector: { entity: { domain: "sensor" } } },
            { name: "grid_import_today_entity", selector: { entity: { domain: "sensor" } } },
            { name: "grid_export_today_entity", selector: { entity: { domain: "sensor" } } },
            { name: "load_power_entity", selector: { entity: { domain: "sensor" } } },
            { name: "microinverter_entity", selector: { entity: { domain: "sensor" } } },
            { name: "sun_today_entity", selector: { entity: { domain: "sensor" } } },
          ],
        },
        {
          name: "charger_readouts",
          type: "expandable",
          flatten: true,
          expanded: false,
          title: uk ? "Показники зарядки (перекриття)" : "Charger readouts (override)",
          icon: "mdi:ev-station",
          schema: [
            { name: "power_entity", selector: { entity: { domain: "sensor" } } },
            { name: "current_entity", selector: { entity: { domain: "sensor" } } },
            { name: "session_energy_entity", selector: { entity: { domain: "sensor" } } },
            { name: "session_time_entity", selector: { entity: { domain: "sensor" } } },
            { name: "connected_entity", selector: { entity: { domain: "binary_sensor" } } },
          ],
        },
        {
          // All car-view options in one collapsible group, collapsed by default.
          // flatten keeps the values at the top level (car_soc_entity, …) so the
          // card reads them as before instead of nesting them under "car".
          name: "car",
          type: "expandable",
          flatten: true,
          expanded: false,
          title: uk ? "Вигляд «Авто» та показники" : "Car view & metrics",
          icon: "mdi:car-electric",
          schema: [
            { name: "car_image", selector: { text: {} } },
            {
              name: "car_scale",
              selector: {
                number: { min: 40, max: 260, step: 5, mode: "slider", unit_of_measurement: "%" },
              },
            },
            { name: "car_soc_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_charging_entity", selector: { entity: { domain: "binary_sensor" } } },
            { name: "car_parked_entity", selector: { entity: { domain: "binary_sensor" } } },
            { name: "car_power_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_current_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_range_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_odometer_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_temp_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_last_update_entity", selector: { entity: { domain: "sensor" } } },
            { name: "car_stale_minutes", selector: { number: { min: 1, max: 240, step: 1, mode: "box", unit_of_measurement: "min" } } },
          ],
        },
      ];
      const LABELS = uk
        ? {
            device: "Екземпляр контролера",
            title: "Заголовок картки",
            language: "Мова картки",
            visual_style: "Головний вигляд",
            show_visual: "Показувати діаграму",
            show_tiles: "Показувати плитки показників",
            show_settings: "Показувати налаштування",
            show_graph: "Показувати графік історії",
            show_flow_values: "Показувати значення на схемі потоку",
            car_image: "Картинка авто",
            car_scale: "Розмір картинки авто",
            home_name: "Підпис дому",
            subtitle: "Підзаголовок",
            weather_entity: "Сутність погоди",
            grid_power_entity: "Сенсор потужності мережі",
            grid_import_today_entity: "Імпорт з мережі сьогодні",
            grid_export_today_entity: "Експорт у мережу сьогодні",
            load_power_entity: "Сенсор споживання дому",
            microinverter_entity: "Сенсор потужності мікроінвертора",
            max_power: "Максимум шкали діаграми",
            sun_today_entity: "Сонячна енергія сьогодні",
            power_entity: "Потужність зарядки (показ)",
            current_entity: "Струм зарядки (показ)",
            session_energy_entity: "Енергія сесії (показ)",
            session_time_entity: "Час сесії (показ)",
            connected_entity: "Сенсор під'єднання авто",
            car_soc_entity: "Заряд батареї авто (SOC)",
            car_charging_entity: "Сенсор заряджання авто",
            car_parked_entity: "Сенсор паркування авто",
            car_power_entity: "Потужність зарядки авто",
            car_current_entity: "Струм зарядки авто",
            car_range_entity: "Запас ходу авто",
            car_odometer_entity: "Пробіг авто",
            car_temp_entity: "Температура батареї авто",
            car_last_update_entity: "Сенсор останнього оновлення авто",
            car_stale_minutes: "Вважати офлайн через (хв)",
          }
        : {
            device: "Controller instance",
            title: "Card title",
            language: "Card language",
            visual_style: "Main view",
            show_visual: "Show the diagram",
            show_tiles: "Show metric tiles",
            show_settings: "Show settings",
            show_graph: "Show history graph",
            show_flow_values: "Show values on the flow diagram",
            car_image: "Car picture",
            car_scale: "Car picture size",
            home_name: "Home label",
            subtitle: "Subtitle",
            weather_entity: "Weather entity",
            grid_power_entity: "Grid power sensor",
            grid_import_today_entity: "Grid imported today",
            grid_export_today_entity: "Grid exported today",
            load_power_entity: "House load power sensor",
            microinverter_entity: "Microinverter power sensor",
            max_power: "Diagram full scale",
            sun_today_entity: "Solar energy today",
            power_entity: "Charging power (readout)",
            current_entity: "Charging current (readout)",
            session_energy_entity: "Session energy (readout)",
            session_time_entity: "Session time (readout)",
            connected_entity: "Car plugged-in sensor",
            car_soc_entity: "Car battery SOC",
            car_charging_entity: "Car charging sensor",
            car_parked_entity: "Car parked sensor",
            car_power_entity: "Car charging power",
            car_current_entity: "Car charging current",
            car_range_entity: "Car range",
            car_odometer_entity: "Car odometer",
            car_temp_entity: "Car battery temperature",
            car_last_update_entity: "Car last-update sensor",
            car_stale_minutes: "Mark offline after (min)",
          };
      this._form.computeLabel = (s) => LABELS[s.name] || s.name;
      const HELP = uk
        ? {
            device: "Який екземпляр Solar Surplus Charging показує ця картка.",
            title: "Текст заголовка. Порожнє — назва за замовчуванням.",
            language: "Мова тексту. «Auto» — як у Home Assistant.",
            visual_style: "Головна діаграма: «Станція», «Потік енергії» або «Авто».",
            show_visual: "Показувати головну діаграму.",
            show_tiles: "Показувати ряд плиток показників під діаграмою.",
            show_settings: "Показувати згортний блок повзунків (мертва зона, SOC, ліміти…).",
            show_graph: "Показувати графік історії.",
            show_flow_values: "Показувати числові значення (Вт) на схемі «Потік енергії».",
            car_image:
              "Картинка авто замість малюнка. Поклади файл у /config/www/ (через Файловий редактор або SMB) і впиши шлях /local/назва.png — напр. /local/car.png. Можна й повний URL (https://…). Порожнє поле — векторне авто (клік по ньому перемикає вигляд). PNG із прозорим фоном виглядає найкраще.",
            car_scale:
              "Розмір картинки авто у відсотках відносно блоку. Перетягни повзунок (деф. 110%).",
            home_name: "Підпис під вузлом «Дім» (деф. «Дім»).",
            subtitle: "Дрібний текст під заголовком картки.",
            weather_entity:
              "Сутність погоди для чипа в шапці, прогнозу та неба день/ніч.",
            grid_power_entity:
              "Сенсор потужності мережі (Вт) — значення вузла «Мережа» (+імпорт / −експорт). Необовʼязково; лише показ.",
            grid_import_today_entity:
              "Імпортована енергія за сьогодні (кВт·год), під вузлом «Мережа».",
            grid_export_today_entity:
              "Експортована енергія за сьогодні (кВт·год), під вузлом «Мережа».",
            load_power_entity:
              "Сенсор споживання дому (Вт) — значення вузла «Дім».",
            microinverter_entity:
              "Потужність мікроінвертора (Вт), напр. порт GEN Deye — показується згори в хаб.",
            max_power: "Максимум шкали гейджів/дуг діаграми, кВт.",
            sun_today_entity:
              "Сонячна енергія за сьогодні (кВт·год), під вузлом «Сонце».",
            power_entity:
              "Виміряна потужність зарядки (Вт). Перекриває авто-значення із зарядки.",
            current_entity:
              "Виміряний струм зарядки (А). Перекриває авто-значення із зарядки.",
            session_energy_entity:
              "Енергія сесії зарядки (кВт·год). Перекриває авто-значення.",
            session_time_entity:
              "Тривалість сесії зарядки. Перекриває авто-значення.",
            connected_entity:
              "Сенсор під'єднання авто; показує «Під'єднано» vs «Очікування», коли заряд не йде. Перекриває авто-значення.",
            car_soc_entity:
              "Сенсор заряду батареї авто (%) з інтеграції твого авто. Щойно він заданий — у перемикачі вигляду та в полі «Стиль» зʼявляється режим «Авто» (велике кільце SOC + стан + плитки). Решта полів car_* — необовʼязкові, кожне додає свою плитку.",
            car_charging_entity:
              "Власний сенсор заряджання авто (стан у вигляді «Авто»).",
            car_parked_entity:
              "Сенсор паркування/дому авто (стан у вигляді «Авто»).",
            car_power_entity: "Потужність зарядки авто — додає плитку у вигляді «Авто».",
            car_current_entity: "Струм зарядки авто — додає плитку у вигляді «Авто».",
            car_range_entity: "Запас ходу авто — додає плитку у вигляді «Авто».",
            car_odometer_entity: "Пробіг авто — додає плитку у вигляді «Авто».",
            car_temp_entity:
              "Температура батареї авто — додає плитку у вигляді «Авто».",
            car_last_update_entity:
              "Сенсор-позначка часу останнього оновлення авто. Якщо він старіший за ліміт нижче — авто вважається офлайн (статус «недоступне», SOC і плитки показують «—»). Корисно, коли інтеграція тримає старі значення, поки авто вимкнене.",
            car_stale_minutes:
              "Наскільки давнім може бути останнє оновлення, перш ніж авто показується офлайн (деф. 15 хв). Залиш сенсор оновлення порожнім, щоб вимкнути перевірку.",
          }
        : {
            device: "Which Solar Surplus Charging instance this card shows.",
            title: "Header text. Leave empty for the default name.",
            language: "Text language. Auto follows Home Assistant.",
            visual_style:
              "The main diagram: Station gauges, Energy flow, or the Car view.",
            show_visual: "Show the main diagram.",
            show_tiles: "Show the row of metric tiles under the diagram.",
            show_settings:
              "Show the collapsible tuning sliders (deadband, SOC, limits…).",
            show_graph: "Show the history graph.",
            show_flow_values: "Show numeric watt values on the Energy flow diagram.",
            car_image:
              "Car picture instead of the drawing. Put the file in /config/www/ and enter /local/name.png — e.g. /local/car.png. A full URL (https://…) also works. Leave empty for the vector car (click it to switch). A transparent PNG looks best.",
            car_scale:
              "Car picture size as a percent of the panel. Drag to taste (default 110%).",
            home_name: "Label under the Home node (default 'Home').",
            subtitle: "Small text under the card title.",
            weather_entity:
              "Weather entity for the header chip, forecast and day/night sky.",
            grid_power_entity:
              "Grid power sensor (W) — the Grid node value (+import / −export). Optional; display only.",
            grid_import_today_entity:
              "Today's imported energy (kWh), shown under the Grid node.",
            grid_export_today_entity:
              "Today's exported energy (kWh), shown under the Grid node.",
            load_power_entity:
              "House load power sensor (W) — the Home node value.",
            microinverter_entity:
              "Microinverter power (W), e.g. Deye GEN port — shown entering the hub from the top.",
            max_power: "Full scale of the diagram gauges/arcs, in kW.",
            sun_today_entity:
              "Today's solar energy (kWh), shown under the Sun node.",
            power_entity:
              "Measured charging power (W). Overrides the value auto-filled from the charger.",
            current_entity:
              "Measured charging current (A). Overrides the value auto-filled from the charger.",
            session_energy_entity:
              "Charging-session energy (kWh). Overrides the auto-filled value.",
            session_time_entity:
              "Charging-session duration. Overrides the auto-filled value.",
            connected_entity:
              "Car plugged-in sensor; shows 'Plugged in' vs 'Standby' when not charging. Overrides the auto-filled value.",
            car_soc_entity:
              "Your car's battery-SOC sensor (%) from your car integration. Once set, a third 'Car' view appears in the style toggle and picker (big SOC ring + status + tiles). The other car_* fields are optional; each adds its own tile.",
            car_charging_entity: "Car's own charging sensor (Car view status).",
            car_parked_entity: "Car parked/home sensor (Car view status).",
            car_power_entity: "Car charging power — adds a tile in the Car view.",
            car_current_entity: "Car charging current — adds a tile in the Car view.",
            car_range_entity: "Car range — adds a tile in the Car view.",
            car_odometer_entity: "Car odometer — adds a tile in the Car view.",
            car_temp_entity:
              "Car battery temperature — adds a tile in the Car view.",
            car_last_update_entity:
              "Timestamp sensor of the car's last update. If it's older than the limit below, the car is treated as offline (status 'unavailable', SOC and tiles show '—') — useful when the integration keeps stale values while the car is off.",
            car_stale_minutes:
              "How old the last update may be before the car is shown offline (default 15 min). Leave the last-update sensor empty to disable this check.",
          };
      this._form.computeHelper = (s) => HELP[s.name] || "";
    }
  }

  if (!customElements.get("solar-surplus-charging-card")) {
    // ══ Registration ══════════════════════════════════════════════════════════════
    customElements.define("solar-surplus-charging-card", SolarSurplusChargingCard);
    customElements.define(
      "solar-surplus-charging-card-editor",
      SolarSurplusChargingCardEditor
    );
    window.customCards = window.customCards || [];
    window.customCards.push({
      type: "solar-surplus-charging-card",
      name: "Solar Surplus Charging",
      description: "Control solar-surplus EV charging (Eveus + any inverter).",
      preview: true,
      documentationURL: "https://github.com/Fant0m771/ha_solar_surplus_charging",
    });
    console.info(`%c solar-surplus-charging-card %c ${CARD_VERSION} `, "background:#1b5e20;color:#fff;border-radius:3px 0 0 3px", "background:#333;color:#fff;border-radius:0 3px 3px 0");
  }
})();
