/* Eveus Solar Surplus — dashboard card (no build step). */
(() => {
  "use strict";

  const CARD_VERSION = "0.1.0";
  const DOMAIN = "eveus_solar_surplus";

  const NUMBER_KEYS = [
    "deadband",
    "max_current",
    "soc_start",
    "min_soc",
    "pv_threshold",
    "phase_limit",
    "step_max",
  ];
  const MODES = ["solar_only", "balance", "off"];

  const TEXT = {
    en: {
      title: "Solar surplus charging",
      enable: "Surplus diversion",
      mode: "Mode",
      solar_only: "Solar only",
      balance: "Balance",
      off: "Off",
      charging_current: "Charging current",
      battery: "Battery",
      soc: "Battery SOC",
      pv: "Solar",
      charging: "charging",
      discharging: "discharging",
      idle: "idle",
      settings: "Settings",
      no_device: "Pick an Eveus Solar Surplus device in the card settings.",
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
        soc_start: "Start SOC",
        min_soc: "Min SOC (floor)",
        pv_threshold: "Solar threshold",
        phase_limit: "Phase limit",
        step_max: "Max step",
      },
    },
    uk: {
      title: "Зарядка від надлишку сонця",
      enable: "Злив надлишку",
      mode: "Режим",
      solar_only: "Лише сонце",
      balance: "Баланс",
      off: "Вимк.",
      charging_current: "Струм зарядки",
      battery: "Батарея",
      soc: "Заряд батареї",
      pv: "Сонце",
      charging: "заряд",
      discharging: "розряд",
      idle: "спокій",
      settings: "Налаштування",
      no_device: "Оберіть пристрій Eveus Solar Surplus у налаштуваннях картки.",
      status: {
        active: "Регулює",
        balanced: "Баланс",
        waiting_sun: "Чекає сонця",
        no_car: "Авто не заряджається",
        paused_soc: "Пауза (SOC)",
        phase_limited: "Обмеження фази",
        disabled: "Вимкнено",
      },
      names: {
        deadband: "Мертва зона",
        max_current: "Макс. струм",
        soc_start: "SOC старту",
        min_soc: "Мін. SOC",
        pv_threshold: "Поріг сонця",
        phase_limit: "Ліміт фази",
        step_max: "Макс. крок",
      },
    },
  };

  const t = (hass, cfg) => {
    const lang = cfg.language && cfg.language !== "auto" ? cfg.language : hass.language;
    return TEXT[(lang || "en").slice(0, 2)] || TEXT.en;
  };

  const num = (state) => {
    if (!state) return null;
    const v = Number(state.state);
    return Number.isFinite(v) ? v : null;
  };

  const STYLE = `
    :host { display: block; }
    ha-card { padding: 16px; display: flex; flex-direction: column; gap: 14px; }
    .head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .title { font-size: 1.15rem; font-weight: 600; }
    .chip { font-size: .8rem; padding: 3px 10px; border-radius: 999px;
            background: var(--secondary-background-color); color: var(--primary-text-color); }
    .chip.on { background: var(--state-switch-active-color, var(--primary-color)); color: var(--text-primary-color, #fff); }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
    .modes { display: flex; gap: 6px; }
    .modes button { flex: 1; border: 1px solid var(--divider-color); background: var(--card-background-color);
            color: var(--primary-text-color); border-radius: 10px; padding: 8px 4px; cursor: pointer; font-size: .85rem; }
    .modes button.sel { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
    .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(90px, 1fr)); gap: 8px; }
    .tile { background: var(--secondary-background-color); border-radius: 12px; padding: 10px; text-align: center; }
    .tile .k { font-size: .72rem; color: var(--secondary-text-color); }
    .tile .v { font-size: 1.05rem; font-weight: 600; margin-top: 2px; }
    .tile .v.neg { color: var(--error-color, #d9534f); }
    .tile .v.pos { color: var(--success-color, #43a047); }
    .toggle { position: relative; width: 52px; height: 30px; border-radius: 999px; border: none;
            background: var(--switch-unchecked-track-color, #9e9e9e); cursor: pointer; flex: none; }
    .toggle.on { background: var(--state-switch-active-color, var(--primary-color)); }
    .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 24px; height: 24px;
            border-radius: 50%; background: #fff; transition: transform .15s; }
    .toggle.on::after { transform: translateX(22px); }
    .settings { display: flex; flex-direction: column; gap: 10px; }
    .slider { display: grid; grid-template-columns: 1fr auto; gap: 2px 8px; align-items: center; }
    .slider .lab { font-size: .82rem; color: var(--secondary-text-color); }
    .slider .val { font-size: .82rem; font-weight: 600; }
    .slider input { grid-column: 1 / 3; width: 100%; }
    .section { font-size: .78rem; text-transform: uppercase; letter-spacing: .04em;
            color: var(--secondary-text-color); margin-top: 2px; }
    .empty { color: var(--secondary-text-color); font-size: .9rem; }
  `;

  class EveusSolarSurplusCard extends HTMLElement {
    setConfig(config) {
      this._config = { show_tiles: true, show_settings: true, ...config };
      this._render();
    }
    set hass(hass) {
      this._hass = hass;
      this._render();
    }
    getCardSize() {
      return 4;
    }
    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }
    static getConfigElement() {
      return document.createElement("eveus-solar-surplus-card-editor");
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
        if (domain === "switch") out.enabled = eid;
        else if (domain === "select") out.mode = eid;
        else if (domain === "sensor") out.status = eid;
        else if (domain === "number" && key) out[key] = eid;
      }
      return out;
    }

    _call(domain, service, data) {
      this._hass.callService(domain, service, data);
    }

    _tile(txt, label, state, { signed = false, sign = "discharge_positive" } = {}) {
      if (!state) return "";
      const unit = state.attributes.unit_of_measurement || "";
      let v = num(state);
      let cls = "";
      let extra = "";
      if (signed && v !== null) {
        let flow = v;
        if (sign === "charge_positive") flow = -flow;
        // flow > 0 => discharging, < 0 => charging
        const mag = Math.abs(Math.round(flow));
        if (flow > 50) { cls = "neg"; extra = ` ${txt.discharging}`; }
        else if (flow < -50) { cls = "pos"; extra = ` ${txt.charging}`; }
        else extra = ` ${txt.idle}`;
        return `<div class="tile"><div class="k">${label}</div><div class="v ${cls}">${mag} ${unit}</div><div class="k">${extra.trim()}</div></div>`;
      }
      const shown = v === null ? state.state : Math.round(v * 10) / 10;
      return `<div class="tile"><div class="k">${label}</div><div class="v">${shown} ${unit}</div></div>`;
    }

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
      const mode = e.mode && S[e.mode] ? S[e.mode].state : "off";
      const statusKey = statusState.state;
      const statusLabel = txt.status[statusKey] || statusKey;

      // source tiles
      let tiles = "";
      if (this._config.show_tiles) {
        if (e.max_current && S[attrs.eveus_current_entity])
          tiles += this._tile(txt, txt.charging_current, S[attrs.eveus_current_entity]);
        if (attrs.battery_power_entity && S[attrs.battery_power_entity])
          tiles += this._tile(txt, txt.battery, S[attrs.battery_power_entity], {
            signed: true,
            sign: attrs.battery_power_sign,
          });
        if (attrs.battery_soc_entity && S[attrs.battery_soc_entity])
          tiles += this._tile(txt, txt.soc, S[attrs.battery_soc_entity]);
        if (attrs.pv_power_entity && S[attrs.pv_power_entity])
          tiles += this._tile(txt, txt.pv, S[attrs.pv_power_entity]);
      }

      // settings sliders (only keys relevant to the current mode)
      let settings = "";
      if (this._config.show_settings) {
        const keys = NUMBER_KEYS.filter((k) => {
          if (k === "min_soc") return mode === "balance";
          if (k === "soc_start") return mode === "solar_only";
          return true;
        });
        for (const k of keys) {
          const eid = e[k];
          const st = eid ? S[eid] : null;
          if (!st) continue;
          const a = st.attributes;
          const unit = a.unit_of_measurement || "";
          settings += `<div class="slider" data-eid="${eid}">
            <span class="lab">${txt.names[k] || k}</span>
            <span class="val">${st.state} ${unit}</span>
            <input type="range" min="${a.min}" max="${a.max}" step="${a.step}" value="${st.state}">
          </div>`;
        }
      }

      const modeBtns = MODES.map(
        (m) => `<button data-mode="${m}" class="${m === mode ? "sel" : ""}">${txt[m]}</button>`
      ).join("");

      this.shadowRoot.innerHTML = `
        <style>${STYLE}</style>
        <ha-card>
          <div class="head">
            <span class="title">${this._config.title || txt.title}</span>
            <span class="chip ${enabled ? "on" : ""}">${statusLabel}</span>
          </div>
          <div class="row">
            <span>${txt.enable}</span>
            <button class="toggle ${enabled ? "on" : ""}" data-toggle="1" aria-label="${txt.enable}"></button>
          </div>
          <div class="modes">${modeBtns}</div>
          ${tiles ? `<div class="tiles">${tiles}</div>` : ""}
          ${settings ? `<div class="section">${txt.settings}</div><div class="settings">${settings}</div>` : ""}
        </ha-card>
      `;

      const root = this.shadowRoot;
      const toggle = root.querySelector('[data-toggle]');
      if (toggle && e.enabled)
        toggle.onclick = () => this._call("switch", "toggle", { entity_id: e.enabled });
      root.querySelectorAll('.modes button').forEach((btn) => {
        btn.onclick = () =>
          e.mode &&
          this._call("select", "select_option", {
            entity_id: e.mode,
            option: btn.dataset.mode,
          });
      });
      root.querySelectorAll('.slider input').forEach((inp) => {
        inp.onchange = () =>
          this._call("number", "set_value", {
            entity_id: inp.parentElement.dataset.eid,
            value: Number(inp.value),
          });
      });
    }
  }

  class EveusSolarSurplusCardEditor extends HTMLElement {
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
        { name: "show_tiles", selector: { boolean: {} } },
        { name: "show_settings", selector: { boolean: {} } },
      ];
      this._form.computeLabel = (s) => s.name;
    }
  }

  if (!customElements.get("eveus-solar-surplus-card")) {
    customElements.define("eveus-solar-surplus-card", EveusSolarSurplusCard);
    customElements.define(
      "eveus-solar-surplus-card-editor",
      EveusSolarSurplusCardEditor
    );
    window.customCards = window.customCards || [];
    window.customCards.push({
      type: "eveus-solar-surplus-card",
      name: "Eveus Solar Surplus",
      description: "Control solar-surplus EV charging (Eveus + any inverter).",
      preview: true,
      documentationURL: "https://github.com/Fant0m771/ha_eveus_solar_surplus",
    });
    console.info(`%c eveus-solar-surplus-card %c ${CARD_VERSION} `, "background:#1b5e20;color:#fff;border-radius:3px 0 0 3px", "background:#333;color:#fff;border-radius:0 3px 3px 0");
  }
})();
