// English source text for the codes that nodes and the server report. Shown with tr().
import { msg } from "@/i18n/key";

export const ROLE_NAMES: Record<string, string> = { admin: msg("Admin"), user: msg("User"), viewer: msg("Viewer") };

export const ZONE_TYPES: Record<string, string> = { house: msg("House"), poultry: msg("Poultry"), hydroponic: msg("Hydroponic") };

export const NODE_TYPES: Record<string, string> = {
  hydroponic_node: msg("Hydroponic node"),
  house_node: msg("House node"),
  poultry_node: msg("Poultry node"),
};

export const SEVERITIES: Record<string, string> = { info: msg("Info"), warning: msg("Warning"), critical: msg("Critical") };

export const METRICS: Record<string, string> = {
  ph: msg("pH"),
  ec: msg("EC"),
  solution_temp: msg("Solution temperature"),
  level: msg("Tank level"),
  temperature: msg("Air temperature"),
  humidity: msg("Humidity"),
};

export const CIRCULATION: Record<string, string> = {
  running: msg("Running by programme"),
  manual_run: msg("Manual run"),
  off_interval: msg("Resting by programme"),
  paused: msg("Paused"),
  tank_low: msg("Stopped: tank water low"),
  maintenance: msg("Stopped: maintenance mode"),
  starting: msg("Starting"),
};

export const DOSING: Record<string, string> = {
  off: msg("Automatic dosing off"),
  ready: msg("Ready"),
  lockout: msg("Waiting for mixing"),
  blocked: msg("Blocked"),
  no_effect: msg("Stopped: doses have no effect"),
};

export const REASONS: Record<string, string> = {
  tank_low: msg("Tank water low"),
  maintenance_active: msg("Maintenance mode"),
  maintenance: msg("Maintenance mode"),
  dosing_blocked: msg("No circulation flow"),
  sensor_fault: msg("Sensor fault"),
  daily_limit: msg("Daily limit reached"),
  dosing_lockout: msg("Waiting for mixing"),
  off_interval: msg("Resting by programme"),
  paused: msg("Paused"),
  manual_run: msg("Manual run"),
  running: msg("Programme"),
  power_on: msg("Power on"),
  restart: msg("Normal restart"),
  watchdog: msg("Program stopped, restarted by the watchdog"),
  crash: msg("Program error"),
  low_voltage: msg("Supply voltage too low"),
  unknown: msg("Unknown"),
  storage: msg("Node storage error"),
  flow: msg("Pump on without flow"),
  ph_dosing_no_effect: msg("pH doses have no effect"),
  ec_dosing_no_effect: msg("Nutrient doses have no effect"),
  starting: msg("Starting"),
  manual: msg("Manual"),
  auto: msg("Automatic"),
  ok: msg("OK"),
  started: msg("Started"),
  stopped: msg("Stopped"),
  ended: msg("Ended"),
  interrupted: msg("Interrupted"),
  done: msg("Completed"),
};

export const LIQUIDS: Record<string, string> = {
  ph_up: msg("pH up"),
  ph_down: msg("pH down"),
  nutrient_a: msg("Nutrient A"),
  nutrient_b: msg("Nutrient B"),
};

export const HYDRO_EVENTS: Record<string, string> = {
  dose: msg("Dose"),
  dosing_blocked: msg("Dose blocked"),
  circulation: msg("Circulation"),
  calibration: msg("Calibration"),
  maintenance: msg("Maintenance"),
  fault: msg("Fault"),
  boot: msg("Node start"),
  settings_changed: msg("Settings changed"),
};

export const EVENT_GROUPS: Record<string, string> = {
  auth: msg("Sign-in"),
  user: msg("Users"),
  zone: msg("Zones"),
  device: msg("Devices"),
  command: msg("Commands"),
  hydro: msg("Hydroponics"),
  rule: msg("Alert rules"),
  alert: msg("Alerts"),
  audit: msg("Audit log"),
};

export const HEALTH: Record<string, string> = {
  cpu: msg("CPU load"),
  cpu_temp: msg("CPU temperature"),
  ram: msg("Memory"),
  disk: msg("Disk"),
  postgres: msg("PostgreSQL database"),
  redis: msg("Redis"),
  mqtt: msg("MQTT broker"),
  worker: msg("Background worker"),
};

export const HEALTH_STATUS: Record<string, string> = { ok: msg("OK"), warning: msg("Warning"), critical: msg("Critical"), unknown: msg("Not available") };
