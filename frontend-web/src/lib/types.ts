export interface Paged<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
export interface Named {
  name_en: string;
  name_km: string;
}
export type Severity = "info" | "warning" | "critical";
export type ZoneType = "house" | "poultry" | "hydroponic" | "irrigation";
export type Channel = "ph_up" | "ph_down" | "nutrient_a" | "nutrient_b";

export interface Reading {
  value: number | null;
  quality: "good" | "fault";
  ts: string;
  unit: string;
}
export interface Loop {
  auto: boolean;
  state: string;
  reason: string | null;
}
export interface NodeState {
  ts?: string;
  maintenance_sec?: number;
  update?: "downloading" | "checking" | null;
  circulation?: { on: boolean; state: string; remaining_sec: number | null };
  flow?: boolean;
  flow_fault?: boolean;
  tank?: "ok" | "low";
  supply?: { mains: boolean; battery: "ok" | "low" | "disconnected"; battery_v: number | null };
  time_valid?: boolean;
  failsafes?: string[];
  setpoint?: number | null;
  probes?: string[];
  dosing?: { ph: Loop; ec: Loop; active: Channel | null; lockout_sec: number; used_ms: Record<Channel, number>; limited: string[] };
  topup?: { state: "off" | "ready" | "waiting" | "filling" | "fault"; fill_sec: number | null; wait_sec: number | null };
}
export interface Live {
  online: boolean;
  last_seen_at: string | null;
  readings: Record<string, Reading>;
  state: NodeState;
  heartbeat: { rssi?: number; uptime_sec?: number; firmware?: string; restart_reason?: string };
  applied_version: number | null;
}
export interface Device extends Named {
  id: string;
  parent_id: string | null;
  device_uid: string | null;
  zone_id: string;
  type: string;
  channel: string | null;
  unit: string | null;
  safety_class: string;
  is_enabled: boolean;
  config_version: number;
  calibrated_at: string | null;
  max_runtime_sec: number | null;
  restore_last: boolean;
  button: string | null;
}
export type SwitchAction = "on" | "off" | "auto";
/** A lamp, fan, appliance, heat lamp or coop light with the state that its node reported. */
export interface Output extends Device {
  online: boolean;
  state_ts: string | null;
  maintenance: boolean;
  on: boolean | null;
  source: string | null;
  remaining_sec: number | null;
  cutoff: boolean;
}
export type Node = Device & Live;
export interface HydroSettings {
  programme_mode: "continuous" | "interval";
  day_on_min: number;
  day_off_min: number;
  night_on_min: number | null;
  night_off_min: number | null;
  day_start: string;
  night_start: string;
  max_interruption_min: number;
  ph_min: number;
  ph_max: number;
  ec_min: number;
  ec_max: number;
  temp_warning: number;
  temp_critical: number;
  tank_capacity_l: number;
  tank_depth_cm: number;
  sensor_gap_cm: number;
  battery_low_v: number;
  auto_ph: boolean;
  auto_ec: boolean;
  pulse_sec: number;
  lockout_min: number;
  ab_wait_sec: number;
  daily_limit_sec: number;
  calibration_reminder_days: number;
  auto_topup: boolean;
  topup_start_pct: number;
}
export interface HydroZone extends Named {
  id: string;
  node: Node | null;
  settings: HydroSettings;
  level_litres: number | null;
  calibration: Partial<Record<"ph" | "ec", { calibrated_at: string | null; due: boolean }>>;
  settings_applied: boolean;
}
export interface PoultrySettings {
  fan_on: number;
  fan_off: number;
  fan_on_fault: boolean;
  lamp_setpoint: number;
  lights_on: string;
  light_hours: number;
  brooder_probe: string | null;
  water_probe: string | null;
  brooding_enabled: boolean;
  brooding_start: string | null;
  brooding_steps: { day: number; setpoint: number }[];
}
export interface PoultryZone extends Named {
  id: string;
  node: Node | null;
  settings: PoultrySettings;
  outputs: Output[];
  sensors: Device[];
  flock_day: number | null;
  settings_applied: boolean;
}
export type BedMode = "timer" | "moisture" | "moisture_timer";
export type BedState = "idle" | "queued" | "opening" | "watering" | "closing" | "soaking";
export interface StartTime {
  at: string;
  days: number[];
  minutes: number;
}
/** How one bed is watered (FR-IRR-24) */
export interface BedSettings {
  mode: BedMode;
  probe: string | null;
  run_limit_min: number;
  daily_limit_min: number;
  times: StartTime[];
  start_pct: number;
  stop_pct: number;
  rest_min: number;
  from: string;
  to: string;
  cycle_on_min: number;
  cycle_off_min: number;
}
export interface IrrigationSettings {
  source: "pump" | "mains";
  beds_at_once: number;
  rain_hold_h: number;
}
export interface Bed extends Device {
  key: string;
  settings: BedSettings;
  state: BedState | null;
  trigger: string | null;
  remaining_sec: number | null;
  used_sec: number | null;
  valve_on: boolean | null;
  moisture: number | null;
  moisture_fault: boolean;
  probe: (Device & { key: string }) | null;
  next: string[];
  dry_runs: number;
}
export interface IrrigationZone extends Named {
  id: string;
  node: Node | null;
  settings: IrrigationSettings;
  status: {
    source: "pump" | "mains" | null;
    pump: boolean | null;
    main_valve: boolean | null;
    tank: "ok" | "low" | null;
    flow: boolean | null;
    leak: boolean | null; // flow while every valve is closed
    rain: boolean | null;
    rain_hold_sec: number | null;
  };
  beds: Bed[];
  parts: (Device & { key: string })[];
  settings_applied: boolean;
}
export interface Schedule {
  id: string;
  device_id: string;
  device: Named;
  device_type: string;
  safety_class: string;
  zone: Named & { id: string; type: ZoneType };
  action: SwitchAction;
  days_of_week: number[];
  time_local: string;
  duration_sec: number | null;
  is_enabled: boolean;
  next: string[];
  last: { result: string; reason: string | null; due: string } | null;
}
export interface ZoneEvent {
  id: string;
  ts: string;
  type: string;
  result: string | null;
  details: Record<string, unknown>;
}
export interface Zone extends Named {
  id: string;
  type: ZoneType;
  nodes: Node[];
  hydro?: HydroZone;
  poultry?: PoultryZone;
  irrigation?: IrrigationZone;
  outputs?: Output[];
}
export interface Camera extends Named {
  id: string;
  zone: (Named & { id: string; type: ZoneType }) | null;
  online: boolean | null; // null: not checked yet
  reason: string | null;
  last_seen_at: string | null;
  photo_ts: string | null;
  two_streams: boolean;
}
export interface AdminCamera extends Omit<Camera, "photo_ts" | "two_streams"> {
  raw_name_en: string | null;
  raw_name_km: string | null;
  address: string;
  address_small: string | null;
  username: string;
  has_password: boolean;
  alert_photos: boolean;
  telegram_photos: boolean;
  sort_order: number;
  is_enabled: boolean;
}
export interface AlertPhoto extends Named {
  id: string | null; // null: no photo, or it is no longer kept
  ts: string;
  expired: boolean;
}
export interface Alert {
  photos: AlertPhoto[];
  id: string;
  severity: Severity;
  raised_at: string;
  cleared_at: string | null;
  acked_at: string | null;
  acked_by: string | null;
  zone_id: string | null;
  device_id: string | null;
  details: {
    code?: string;
    title_en: string;
    title_km: string;
    hint_en?: string;
    hint_km?: string;
    names?: Record<string, string>;
    value?: number | null;
    threshold?: number | null;
    unit?: string;
    operator?: string | null;
    count?: number;
    devices_en?: string[];
    devices_km?: string[];
  };
}
export interface HealthItem {
  value: number | string | null;
  status: "ok" | "warning" | "critical" | "unknown";
}
export interface Health {
  host: Record<string, HealthItem>;
  services: Record<string, HealthItem>;
  backup: { finished_at: string | null; size_bytes: number | null; result: string; status: HealthItem["status"] };
  checked_at: string;
}
