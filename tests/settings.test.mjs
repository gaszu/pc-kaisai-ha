import assert from "node:assert/strict";
import test from "node:test";
import { SettingsDialog, settingsValues } from "../custom_components/pc_kaisai/frontend/settings.js";

test("keeps an intentionally empty dashboard path and omits cleared optional entities", () => {
  const fields = [
    { name: "source_dashboard_view", selector: { text: {} } },
    { name: "boiler_power", selector: { entity: { domain: ["sensor"] } } },
    { name: "heat_pump_stop_w", type: "integer", required: true },
  ];
  const controls = {
    source_dashboard_view: { value: "", type: "text" },
    boiler_power: { value: "", type: "text" },
    heat_pump_stop_w: { value: "25", valueAsNumber: 25, type: "number" },
  };
  const form = { elements: { namedItem: (name) => controls[name] } };
  assert.deepEqual(settingsValues(fields, form), {
    source_dashboard_view: "",
    heat_pump_stop_w: 25,
  });
});

test("Settings starts a HA reconfigure flow for the current entry and submits to that flow", async () => {
  const calls = [];
  const snapshot = {
    type: "form",
    flow_id: "flow-1",
    step_id: "reconfigure",
    data_schema: [{ name: "heat_pump_stop_w", type: "integer", required: true }],
  };
  const hass = {
    async callApi(...args) {
      calls.push(args);
      return calls.length === 1 ? snapshot : { type: "abort", reason: "reconfigure_successful" };
    },
  };
  const dialog = Object.create(SettingsDialog.prototype);
  dialog.getHass = () => hass;
  dialog.element = { open: false, showModal() { this.open = true; } };
  dialog.fields = { replaceChildren() {} };
  dialog.message = {};
  dialog.cancel = {};
  dialog.save = {};
  dialog.render = (step) => { dialog.session.fields = step.data_schema; };
  dialog.form = {
    elements: { namedItem: () => ({ value: "30", valueAsNumber: 30, type: "number" }) },
  };

  await dialog.open("entry-1");
  await dialog.submit();

  assert.deepEqual(calls, [
    ["POST", "config/config_entries/flow", { handler: "pc_kaisai", entry_id: "entry-1" }],
    ["POST", "config/config_entries/flow/flow-1", { heat_pump_stop_w: 30 }],
  ]);
  assert.equal(dialog.session.id, null);
  assert.equal(dialog.message.textContent, "Zapisano ustawienia PC Kaisai.");
});
