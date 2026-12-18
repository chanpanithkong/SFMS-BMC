// Run with `npm test` (Node 22.18 or newer reads the TypeScript file directly).
import assert from "node:assert/strict";
import test from "node:test";
import { applyLive } from "../src/lib/live-data.ts";

const node = (id) => ({ id, parent_id: null, online: true, last_seen_at: "2026-12-17T01:00:00Z", heartbeat: {}, readings: { ph: { value: 6, quality: "good" } }, state: { ts: "2026-12-17T01:00:00Z", maintenance_sec: 0, outputs: { gpio23: { on: true, remaining_sec: 60 } } } });
const data = () => [
  { id: "z1", nodes: [node("a")], hydro: { node: node("a"), level_litres: 50, settings: { tank_capacity_l: 200 } }, outputs: [{ id: "o", parent_id: "a", state_ts: "2026-12-17T01:00:00Z", remaining_sec: 60 }] },
  { id: "z2", nodes: [node("b")] },
];
const reading = (device_id, metric, value) => ({ event: "sensor.reading", data: { device_id, metric, value, quality: "good", ts: "2026-12-17T01:00:30Z", unit: "" } });
const state = (over, ts = "2026-12-17T01:00:30Z") => ({ event: "device.state", data: { device_id: "a", state: { ts, maintenance_sec: 0, outputs: { gpio23: { on: true, remaining_sec: 30 } }, ...over } } });

test("a sensor value goes to every copy of its node and nowhere else", () => {
  const before = data();
  const after = applyLive(before, reading("a", "ph", 6.2));
  assert.equal(after[0].nodes[0].readings.ph.value, 6.2);
  assert.equal(after[0].hydro.node.readings.ph.value, 6.2);
  assert.equal(after[1], before[1]);
  assert.equal(before[0].nodes[0].readings.ph.value, 6);
});
test("the water level changes the litres", () => {
  assert.equal(applyLive(data(), reading("a", "level", 40.26))[0].hydro.level_litres, 80.5);
  assert.equal(applyLive(data(), reading("a", "level", null))[0].hydro.level_litres, null);
});
test("a node that the page does not show changes nothing", () => {
  const before = data();
  assert.equal(applyLive(before, reading("x", "ph", 1)), before);
});
test("a state that only counts down needs no request", () => {
  const after = applyLive(data(), state({}));
  assert.equal(after[0].nodes[0].state.outputs.gpio23.remaining_sec, 30);
  assert.deepEqual([after[0].outputs[0].state_ts, after[0].outputs[0].remaining_sec], ["2026-12-17T01:00:30Z", 30]);
});
test("a real change loads the data again", () => {
  assert.equal(applyLive(data(), state({ outputs: { gpio23: { on: false, remaining_sec: null } } })), "reload");
  assert.equal(applyLive(data(), state({ outputs: { gpio23: { on: true, remaining_sec: 60 } } })), "reload"); // a longer run
  assert.equal(applyLive(data(), state({ maintenance_sec: 300 })), "reload");
  assert.equal(applyLive(data(), state({ update: "downloading" })), "reload");
});
test("other events and pages without nodes load again", () => {
  assert.equal(applyLive(data(), { event: "device.status", data: { device_id: "a", online: false } }), "reload");
  assert.equal(applyLive({ items: [] }, state({})), "reload");
});
