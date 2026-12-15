import { SettingsDialog } from "./settings.js?v=0.2.1";

const sources = {
  heat_pump: { title: "Pompa ciepła", brand: "Kaisai", icon: "mdi:heat-pump",
    roles: ["heat_pump_power", "heat_pump_energy", "compressor_frequency", "heat_pump_mode",
      "supply_temperature", "return_temperature", "outdoor_temperature"] },
  gas_boiler: { title: "Kocioł gazowy", brand: "Bosch · CT200", icon: "mdi:fire",
    roles: ["boiler_modulation", "boiler_pump_modulation", "boiler_power", "outdoor_temperature"] },
};

const labels = {
  heat_pump_power: "Moc elektryczna",
  heat_pump_energy: "Energia pobrana",
  compressor_frequency: "Częstotliwość sprężarki",
  heat_pump_mode: "Tryb pracy",
  supply_temperature: "Temperatura zasilania",
  return_temperature: "Temperatura powrotu",
  outdoor_temperature: "Temperatura zewnętrzna",
  boiler_modulation: "Modulacja palnika",
  boiler_pump_modulation: "Modulacja pompy obiegowej",
  boiler_power: "Moc kotła",
};
const compactRoles = {
  heat_pump: ["heat_pump_mode", "heat_pump_power", "compressor_frequency"],
  gas_boiler: ["boiler_modulation", "boiler_pump_modulation", "boiler_power"],
};

const messages = {
  relays_missing: "Sprawdź dostępność obu przekaźników w Home Assistant.",
  preset_missing: "Sterownik CT200 nie udostępnia skonfigurowanego programu.",
  measurements_missing: "Brakuje aktualnych pomiarów potrzebnych do przełączenia.",
  stop_not_confirmed: "Upłynął czas na potwierdzenie zatrzymania poprzedniego źródła.",
  start_not_confirmed: "Nie udało się potwierdzić stanu przekaźników po wysłaniu polecenia.",
  service_timeout: "Home Assistant nie zakończył polecenia w wyznaczonym czasie.",
  service_failed: "Home Assistant zgłosił błąd podczas wykonywania polecenia.",
};
const phases = {
  idle: "Odczyt stanu instalacji",
  checking: "Sprawdzanie warunków przełączenia",
  stopping: "Wyłączanie poprzedniego źródła",
  waiting: "Oczekiwanie na zatrzymanie",
  starting: "Uruchamianie wybranego źródła",
  ready: "Potwierdzono wybór źródła",
  blocked: "Przełączenie zatrzymane",
};

const styles = `
  :host { display:block; min-height:100%; color:#f0f3ff; font-family:var(--primary-font-family,system-ui,sans-serif); }
  * { box-sizing:border-box; }
  .page { min-height:100vh; padding:24px clamp(14px,4vw,48px) 48px; background:#14172a;
    background:radial-gradient(ellipse at 2% 5%,#1d3f59 0,transparent 52%),
      radial-gradient(ellipse at 100% 30%,#472d52 0,transparent 58%),#151829; }
  main { max-width:1100px; margin:auto; }
  header { display:flex; align-items:center; justify-content:space-between; gap:18px; margin-bottom:22px; }
  .heading { display:flex; align-items:center; gap:6px; min-width:0; }
  h1,h2,p { margin:0; } h1 { font-size:clamp(24px,4vw,36px); } h2 { font-size:18px; }
  .settings-trigger { color:#bcd8ff; padding:8px 13px; border:1px solid #53667c; border-radius:9px;
    background:#202d42; cursor:pointer; }
  .settings-trigger:disabled { opacity:.62; cursor:default; }
  .settings-dialog { width:min(660px,calc(100vw - 24px)); max-height:calc(100dvh - 24px);
    padding:22px; color:#f0f3ff; border:1px solid #53667c; border-radius:16px;
    background:linear-gradient(145deg,#25334b,#1b2539); }
  .settings-dialog::backdrop { background:#08101bcc; }
  .settings-dialog p { margin:10px 0; color:#d5dced; }
  .settings-fields { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
  .settings-fields label { display:grid; gap:5px; align-content:start; }
  .settings-fields input { min-width:0; color:inherit; font:inherit; background:#142036;
    padding:8px; border:1px solid #69788f; border-radius:7px; color-scheme:dark; }
  .settings-fields input[aria-invalid="true"] { border-color:#ffb36b; }
  .settings-fields small { color:#d5dced; }
  .settings-dialog footer { display:flex; justify-content:flex-end; gap:10px; margin-top:18px; }
  .settings-dialog footer button { padding:8px 13px; border:1px solid #69788f;
    border-radius:8px; background:#26364b; cursor:pointer; }
  .settings-dialog footer .settings-save { background:#15585b; }
  .settings-dialog footer button:disabled { opacity:.6; cursor:default; }
  .card { margin-bottom:16px; padding:20px; border:1px solid #49556b; border-radius:17px;
    background:linear-gradient(145deg,#222d42,#192236); box-shadow:0 12px 32px #10121e55; }
  .status p { margin-top:7px; color:#c5cde3; line-height:1.55; }
  .status[data-tone="error"] { border-color:#f0ae88; background:linear-gradient(125deg,#4d2e3b,#2a2438); }
  .status[data-tone="wait"] { border-color:#e5c27b; background:linear-gradient(125deg,#49402f,#292b3d); }
  .controls,.values { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
  button { color:inherit; font:inherit; }
  .controls button { text-align:left; padding:18px; min-height:105px; display:flex; align-items:center;
    gap:14px; border:1px solid #53667c; border-radius:15px; background:linear-gradient(140deg,#2c384b,#202939);
    cursor:pointer; }
  button small { display:block; color:#d5dced; margin-top:4px; }
  button strong { display:block; font-size:19px; } button ha-icon { --mdc-icon-size:30px; }
  .controls button[data-active="true"][data-source="heat_pump"], .detail[data-source="heat_pump"] {
    border-color:#62e1dd; background:linear-gradient(135deg,#15585b,#223447); }
  .controls button[data-active="true"][data-source="gas_boiler"], .detail[data-source="gas_boiler"] {
    border-color:#ffb36b; background:linear-gradient(135deg,#71452c,#3a2a3b); }
  .controls button[data-active="true"] { box-shadow:0 0 0 2px #ffffff42; }
  .controls button:disabled { cursor:default; opacity:.72; }
  .controls button:hover:not(:disabled) { filter:brightness(1.2); }
  button:focus-visible, a:focus-visible { outline:2px solid #bcd8ff; outline-offset:3px; }
  .values { margin-top:18px; }
  .reading { text-align:left; padding:12px; min-height:69px; cursor:pointer; border:1px solid #b5c5e05c;
    border-radius:10px; background:#142036a8; min-width:0; overflow-wrap:anywhere; }
  .reading span { color:#d7e0f2; display:block; font-size:12px; margin-bottom:5px; }
  .empty { color:#c5cde3; margin-top:12px; }
  :host([compact]) .page { min-height:0; padding:0; background:none; }
  :host([compact]) main { max-width:none; }
  :host([compact]) header { margin-bottom:12px; }
  :host([compact]) h1 { font-size:clamp(20px,3vw,26px); }
  :host([compact]) ha-menu-button { display:none; }
  :host([compact]) .detail { margin:12px 0 0; }
  :host([compact]) .values { grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr)); }
  @media(max-width:620px) { .controls,.values,.settings-fields { grid-template-columns:1fr; } header { align-items:flex-start; } }
`;

const numberFormat = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 2 });
const display = (measurement) => {
  if (!measurement || ["unknown", "unavailable"].includes(measurement.value)) return "Brak odczytu";
  if (measurement.value === "") return "Brak odczytu";
  const number = Number(measurement.value);
  return [Number.isFinite(number) ? numberFormat.format(number) : measurement.value, measurement.unit]
    .filter(Boolean).join(" ");
};

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function waitingMessage(data) {
  if (data.phase !== "waiting") return "";
  const recent = (role) => {
    const reading = data.readings[role];
    const age = reading ? Date.now() / 1000 - reading.reported : Infinity;
    return age <= data.measurement_max_age ? display(reading) : "Brak aktualnego odczytu";
  };
  if (data.requested === "heat_pump") {
    return `Czekam na odczyty 0% dla palnika i pompy obiegowej Bosch. Palnik ${recent("boiler_modulation")}, pompa ${recent("boiler_pump_modulation")}.`;
  }
  return `Czekam na pobór pompy Kaisai poniżej ${data.heat_pump_stop_w} W. Odczyt ${recent("heat_pump_power")}.`;
}

class PCKaisaiPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const style = element("style", styles);
    const page = element("div", null, "page");
    const main = element("main");
    const header = element("header");
    const heading = element("div", null, "heading");
    this.menu = element("ha-menu-button");
    this.panelTitle = element("h1", "PC Kaisai");
    heading.append(this.menu, this.panelTitle);
    this.settings = new SettingsDialog(() => this._hass);
    this.settingsButton = element("button", "Ustawienia", "settings-trigger");
    this.settingsButton.type = "button";
    this.settingsButton.disabled = true;
    this.settingsButton.addEventListener("click", () => this.settings.open(this.entryId));
    header.append(heading, this.settingsButton);

    this.status = element("section", null, "card status");
    this.status.setAttribute("aria-live", "polite");
    this.heading = element("h2", "Łączenie z Home Assistant…");
    this.message = element("p");
    this.status.append(this.heading, this.message);
    this.controls = element("div", null, "controls");
    this.buttons = {};
    for (const [source, info] of Object.entries(sources)) {
      const button = element("button");
      button.type = "button";
      button.dataset.source = source;
      const icon = element("ha-icon");
      icon.setAttribute("icon", info.icon);
      icon.setAttribute("aria-hidden", "true");
      const description = element("span");
      const state = element("small", info.brand);
      description.append(element("strong", info.title), state);
      button.append(icon, description);
      button.addEventListener("click", () => this.select(source));
      button.disabled = true;
      this.buttons[source] = { button, state };
      this.controls.append(button);
    }

    this.detail = element("section", null, "card detail");
    this.detailTitle = element("h2", "Pomiary");
    this.values = element("div", null, "values");
    this.detailEmpty = element("p", null, "empty");
    this.detail.append(this.detailTitle, this.values, this.detailEmpty);
    main.append(header, this.status, this.controls, this.detail);
    page.append(main);
    this.shadowRoot.append(style, page, this.settings.element);
    this.detail.hidden = true;
    this.controls.style.display = "none";
  }

  set hass(hass) {
    this._hass = hass;
    this.menu.hass = hass;
    if (this.isConnected && this.connection !== hass.connection) this.connect();
  }

  set narrow(narrow) { this.menu.narrow = narrow; }
  connectedCallback() { if (this._hass) this.connect(); }
  disconnectedCallback() {
    this.settings.close();
    this.disconnect();
  }

  disconnect() {
    this.subscription?.then((unsubscribe) => unsubscribe()).catch(() => {});
    this.subscription = null;
    this.connection = null;
  }

  connect() {
    this.disconnect();
    const connection = this._hass.connection;
    this.connection = connection;
    this.render(null);
    const subscription = connection.subscribeMessage(
      (snapshot) => { if (this.subscription === subscription) this.render(snapshot); },
      { type: "pc_kaisai/watch" },
    );
    this.subscription = subscription;
    subscription.catch(() => {
      if (this.subscription === subscription) {
        this.heading.textContent = "Brak połączenia z integracją";
        this.message.textContent = "Sprawdź stan integracji i odśwież panel.";
      }
    });
  }

  async select(source) {
    try {
      await this._hass.callWS({ type: "pc_kaisai/select", source });
    } catch {
      this.heading.textContent = "Nie przyjęto polecenia";
      this.message.textContent = "Sprawdź stan integracji w Ustawieniach.";
      this.status.dataset.tone = "error";
    }
  }

  render(data) {
    this.entryId = data?.entry_id;
    this.settingsButton.disabled = !this.entryId;
    this.controls.style.display = data?.configured ? "" : "none";
    this.detail.hidden = !data?.configured;
    if (!data?.configured) {
      this.status.dataset.tone = "";
      this.heading.textContent = data ? "Skonfiguruj integrację PC Kaisai" : "Łączenie z Home Assistant…";
      this.message.textContent = "";
      return;
    }
    const readings = data.readings;
    const both = readings.heat_pump_relay?.value === "on" && readings.boiler_relay?.value === "on";
    const known = ["heat_pump_relay", "boiler_relay"]
      .every((role) => ["on", "off"].includes(readings[role]?.value));
    const waiting = waitingMessage(data);
    const actual = both ? "Oba przekaźniki są włączone."
      : !known ? "Stan przekaźników jest nieznany."
        : data.active ? `Wybrane źródło: ${sources[data.active].title}.`
          : "Oba przekaźniki są wyłączone.";
    this.status.dataset.tone = both || data.phase === "blocked" ? "error" : data.busy ? "wait" : "";
    this.heading.textContent = phases[data.phase] || phases.idle;
    this.message.textContent = [actual, data.busy && data.requested
      ? `Cel: ${sources[data.requested].title}.` : "", waiting || messages[data.reason],
      data.preset ? `Program CT200: ${data.preset}.` : ""].filter(Boolean).join(" ");

    for (const [source, { button, state }] of Object.entries(this.buttons)) {
      const active = source === data.active;
      const pending = data.busy && source === data.requested;
      button.dataset.active = String(active);
      button.setAttribute("aria-pressed", String(active));
      button.disabled = pending;
      state.textContent = [sources[source].brand, active && "Wybrane", pending && "Przełączanie"]
        .filter(Boolean).join(" · ");
    }
    const source = data.active || (data.busy ? data.requested : null);
    const info = sources[source];
    this.detail.dataset.source = source || "";
    this.detailTitle.textContent = info ? `Pomiary · ${info.title}` : "Pomiary";
    const visibleRoles = this.hasAttribute("compact") ? compactRoles[source] : info?.roles;
    const roles = (visibleRoles || []).filter((role) => data.entities[role]);
    if (this.renderedSource !== source || this.renderedRoles !== roles.join(",")) {
      this.renderedSource = source;
      this.renderedRoles = roles.join(",");
      this.readingNodes = {};
      this.values.replaceChildren();
      for (const role of roles) {
        const button = element("button", null, "reading");
        button.type = "button";
        const value = element("strong");
        this.readingNodes[role] = value;
        button.append(element("span", labels[role]), value);
        button.addEventListener("click", () => this.openHistory(this.entityIds[role]));
        this.values.append(button);
      }
    }
    this.entityIds = data.entities;
    for (const role of roles) this.readingNodes[role].textContent = display(readings[role]);
    this.detailEmpty.textContent = roles.length ? "" : "Pomiary pojawią się po wybraniu źródła.";
    this.detailEmpty.hidden = Boolean(roles.length);
  }

  openHistory(entityId) {
    if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", {
      detail: { entityId }, bubbles: true, composed: true,
    }));
  }
}

if (!customElements.get("pc-kaisai-panel")) customElements.define("pc-kaisai-panel", PCKaisaiPanel);

class PCKaisaiControlCard extends PCKaisaiPanel {
  setConfig() {
    this.setAttribute("compact", "");
    this.panelTitle.textContent = "Przełączanie ogrzewania";
  }

  getCardSize() { return 5; }
  getGridOptions() { return { columns: 12, rows: "auto" }; }
}

if (!customElements.get("pc-kaisai-control-card")) {
  customElements.define("pc-kaisai-control-card", PCKaisaiControlCard);
}
