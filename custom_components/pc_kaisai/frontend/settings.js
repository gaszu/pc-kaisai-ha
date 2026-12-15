// Use the same Home Assistant reconfiguration flow as the native integration menu.
const domain = "pc_kaisai";
const flowRoute = "config/config_entries/flow";
const translation = `component.${domain}.config`;

function node(tag, text) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  return element;
}

function entityDomains(selector) {
  const domains = selector.domain || selector.filter?.flatMap((filter) => filter.domain || []);
  return typeof domains === "string" ? [domains] : domains || [];
}

export function settingsValues(fields, form) {
  const values = {};
  for (const field of fields) {
    const input = form.elements.namedItem(field.name);
    if (input.value === "" && !field.required && (field.selector?.entity || input.type === "number")) {
      continue;
    }
    // An empty text value can intentionally disable the mirrored dashboard.
    values[field.name] = input.type === "number" ? input.valueAsNumber : input.value;
  }
  return values;
}

export class SettingsDialog {
  constructor(getHass) {
    this.getHass = getHass;
    this.element = node("dialog");
    this.element.className = "settings-dialog";
    this.element.setAttribute("aria-label", "Ustawienia PC Kaisai");
    this.message = node("p");
    this.message.setAttribute("role", "status");
    this.form = node("form");
    this.fields = node("div");
    this.fields.className = "settings-fields";
    this.cancel = node("button", "Anuluj");
    this.cancel.type = "button";
    this.save = node("button", "Zapisz");
    this.save.type = "submit";
    this.save.className = "settings-save";
    const footer = node("footer");
    footer.append(this.cancel, this.save);
    this.form.append(this.fields, footer);
    this.element.append(node("h2", "Ustawienia PC Kaisai"), this.message, this.form);
    this.form.addEventListener("submit", (event) => {
      event.preventDefault();
      this.submit();
    });
    this.cancel.addEventListener("click", () => this.close());
    this.element.addEventListener("cancel", (event) => {
      if (this.session?.saving) event.preventDefault();
    });
    this.element.addEventListener("close", () => {
      if (!this.element.open) this.close();
    });
  }

  close() {
    const session = this.session;
    this.session = null;
    if (this.element.open) this.element.close();
    if (session?.id && !session.saving) this.discard(session.id, session.hass);
  }

  discard(id, hass) {
    hass.callApi("DELETE", `${flowRoute}/${id}`).catch(() => {});
  }

  async open(entryId) {
    if (!entryId || this.element.open) return;
    const session = { hass: this.getHass() };
    this.session = session;
    this.fields.replaceChildren();
    this.message.textContent = "Wczytuję ustawienia…";
    this.cancel.textContent = "Anuluj";
    this.cancel.disabled = false;
    this.save.disabled = true;
    this.element.showModal();
    try {
      const step = await session.hass.callApi("POST", flowRoute, { handler: domain, entry_id: entryId });
      if (this.session !== session) {
        if (step.type === "form") this.discard(step.flow_id, session.hass);
        return;
      }
      if (step.type !== "form" || step.step_id !== "reconfigure") {
        if (step.type === "form") this.discard(step.flow_id, session.hass);
        this.message.textContent = "Home Assistant nie udostępnił formularza ustawień.";
        return;
      }
      session.id = step.flow_id;
      if (session.hass.loadBackendTranslation) {
        await session.hass.loadBackendTranslation("config", [domain]).catch(() => {});
      }
      if (this.session === session) this.render(step);
    } catch {
      if (this.session === session) this.message.textContent = "Nie udało się otworzyć ustawień.";
    }
  }

  render(step) {
    const hass = this.getHass();
    const lists = new Map();
    this.fields.replaceChildren();
    this.session.fields = step.data_schema;
    this.message.textContent = step.errors?.base
      ? (hass.localize(`${translation}.error.${step.errors.base}`) || "Sprawdź ustawienia.")
      : "";
    for (const field of step.data_schema) {
      const key = `${translation}.step.${step.step_id}`;
      const input = node("input");
      input.name = field.name;
      input.required = Boolean(field.required);
      input.value = field.description?.suggested_value ?? field.default ?? "";
      const selector = field.selector?.entity;
      if (selector) {
        const domains = entityDomains(selector);
        const listKey = domains.join("-");
        if (!lists.has(listKey)) {
          const list = node("datalist");
          list.id = `pc-select-${listKey}`;
          const entities = Object.keys(hass.states).filter(
            (id) => !domains.length || domains.includes(id.split(".")[0]),
          ).sort();
          for (const id of entities) {
            const option = node("option");
            option.value = id;
            option.label = hass.states[id].attributes.friendly_name || id;
            list.append(option);
          }
          lists.set(listKey, list);
          this.fields.append(list);
        }
        input.setAttribute("list", lists.get(listKey).id);
      }
      if (field.type === "integer" || field.type === "float") {
        input.type = "number";
        input.step = field.type === "integer" ? "1" : "any";
        if (field.valueMin != null) input.min = field.valueMin;
        if (field.valueMax != null) input.max = field.valueMax;
      }
      const title = hass.localize(`${key}.data.${field.name}`) || field.name;
      const label = node("label");
      label.append(node("span", title), input);
      const description = hass.localize(`${key}.data_description.${field.name}`);
      if (description) label.append(node("small", description));
      const error = step.errors?.[field.name];
      if (error) {
        input.setAttribute("aria-invalid", "true");
        label.append(node("small", hass.localize(`${translation}.error.${error}`) || "Sprawdź wartość."));
      }
      this.fields.append(label);
    }
    this.save.disabled = false;
  }

  async submit() {
    const session = this.session;
    if (!session?.id || session.saving) return;
    session.saving = true;
    this.cancel.disabled = true;
    this.save.disabled = true;
    this.message.textContent = "Zapisuję ustawienia…";
    try {
      const step = await session.hass.callApi(
        "POST", `${flowRoute}/${session.id}`, settingsValues(session.fields, this.form),
      );
      if (this.session !== session) {
        if (step.type === "form") this.discard(step.flow_id, session.hass);
        return;
      }
      if (step.type === "form") {
        this.render(step);
      } else {
        session.id = null;
        this.fields.replaceChildren();
        this.cancel.textContent = "Zamknij";
        this.message.textContent = step.reason === "reconfigure_successful"
          ? "Zapisano ustawienia PC Kaisai."
          : "Home Assistant zamknął formularz bez potwierdzenia zapisu.";
      }
    } catch {
      if (this.session === session) {
        this.message.textContent = "Nie udało się zapisać ustawień. Wprowadzone wartości są nadal w formularzu.";
        this.save.disabled = false;
      } else {
        this.discard(session.id, session.hass);
      }
    } finally {
      session.saving = false;
      if (this.session === session) this.cancel.disabled = false;
    }
  }
}
