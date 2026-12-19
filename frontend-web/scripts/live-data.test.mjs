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
test("a soil-moisture value goes to its bed, and a probe that fails or recovers loads again", () => {
  const bed = { id: "b1", parent_id: "a", moisture: 40, moisture_fault: false, next: [], probe: { id: "p1", key: "moisture_1" } };
  const garden = { id: "g", node: node("a"), beds: [bed, { ...bed, id: "b2", probe: { id: "p2", key: "moisture_2" } }, { ...bed, id: "b3", probe: null }] };
  const after = applyLive(garden, reading("a", "moisture_1", 44));
  assert.deepEqual(after.beds.map((b) => b.moisture), [44, 40, 40]);
  const broken = { event: "sensor.reading", data: { device_id: "a", metric: "moisture_1", value: null, quality: "fault", ts: "2026-12-17T01:00:30Z", unit: "%" } };
  assert.equal(applyLive(garden, broken), "reload"); // the start times of moisture_timer apply now
  const faulty = { ...garden, beds: [{ ...bed, moisture: null, moisture_fault: true }] };
  assert.equal(applyLive(faulty, reading("a", "moisture_1", 44)), "reload");
  assert.equal(applyLive(faulty, broken).beds[0].moisture_fault, true);
});
