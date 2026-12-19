// Live messages change the loaded data in place. Loading everything again for each sensor value would overload the Raspberry Pi.

type Item = Record<string, unknown>;
export interface LiveEvent {
  event: string;
  data?: Item;
}

const COUNTDOWNS = ["remaining_sec", "lockout_sec", "maintenance_sec"];
const isItem = (v: unknown): v is Item => typeof v === "object" && v !== null && !Array.isArray(v);
const isNode = (v: Item) => "readings" in v && "heartbeat" in v;
const ms = (ts: unknown) => new Date(String(ts)).getTime();

function some(value: unknown, test: (item: Item) => boolean): boolean {
  if (Array.isArray(value)) return value.some((v) => some(v, test));
  return isItem(value) && (test(value) || Object.values(value).some((v) => typeof v === "object" && some(v, test)));
}

/** Copy only what `change` replaces, so unchanged parts stay the same objects. */
function map(value: unknown, change: (item: Item) => Item): unknown {
  if (Array.isArray(value)) {
    const next = value.map((v) => map(v, change));
    return next.some((v, i) => v !== value[i]) ? next : value;
  }
  if (!isItem(value)) return value;
  let next = change(value);
  for (const [key, child] of Object.entries(next)) {
    if (typeof child !== "object" || child === null) continue;
    const changed = map(child, change);
    if (changed !== child) next = { ...next, [key]: changed };
  }
  return next;
}

/** Equal, except for the time and for countdowns that only went on. */
function same(a: unknown, b: unknown, passed: number, key = ""): boolean {
  if (key === "ts") return true;
  if (COUNTDOWNS.includes(key) && typeof a === "number" && typeof b === "number" && a > 0 && b > 0) return Math.abs(a - passed - b) <= 3;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => same(v, b[i], passed));
  if (isItem(a) && isItem(b)) return [...new Set([...Object.keys(a), ...Object.keys(b)])].every((k) => same(a[k], b[k], passed, k));
  return (a ?? null) === (b ?? null);
}

/** The data with this message applied, or "reload" when the server must work out the new data. */
export function applyLive<T>(data: T, { event, data: body }: LiveEvent): T | "reload" {
  const id = body?.device_id;
  if (!body || !id || (event !== "sensor.reading" && event !== "device.state") || !some(data, isNode)) return "reload";
  if (!some(data, (v) => v.id === id && isNode(v))) return data; // a node that this page does not show
  if (event === "sensor.reading") {
    const { metric, value, quality, ts, unit } = body;
    const isBed = (v: Item) => "moisture_fault" in v && v.parent_id === id && isItem(v.probe) && v.probe.key === metric;
    if (some(data, (v) => isBed(v) && v.moisture_fault !== (quality === "fault"))) return "reload"; // the server works out the next start again
    return map(data, (v) => {
      if (v.id === id && isNode(v)) return { ...v, last_seen_at: ts, readings: { ...(v.readings as Item), [String(metric)]: { value, quality, ts, unit } } };
      if (isBed(v)) return { ...v, moisture: value };
      if (metric === "level" && "level_litres" in v && isItem(v.node) && v.node.id === id && isItem(v.settings))
        return { ...v, level_litres: typeof value === "number" ? Math.round((value * Number(v.settings.tank_capacity_l)) / 10) / 10 : null };
      return v;
    }) as T;
  }
  const state = body.state as Item;
  const passed = (before: unknown) => (ms(state.ts) - ms(before)) / 1000;
  const changed = some(data, (v) => v.id === id && isNode(v) && !same(v.state, state, passed((v.state as Item).ts)));
  if (changed) return "reload";
  return map(data, (v) => {
    if (v.id === id && isNode(v)) return { ...v, state, last_seen_at: state.ts };
    if (v.parent_id === id && "state_ts" in v)
      return { ...v, state_ts: state.ts, remaining_sec: typeof v.remaining_sec === "number" ? Math.max(0, Math.round(v.remaining_sec - passed(v.state_ts))) : v.remaining_sec };
    return v;
  }) as T;
}
