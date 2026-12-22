// English source text for the codes that nodes and the server report. Shown with tr().
import { msg } from "@/i18n/key";

export const ROLE_NAMES: Record<string, string> = { admin: msg("Admin"), user: msg("User"), viewer: msg("Viewer") };

export const ZONE_TYPES: Record<string, string> = { house: msg("House"), poultry: msg("Poultry"), hydroponic: msg("Hydroponic"), irrigation: msg("Irrigation") };

export const NODE_TYPES: Record<string, string> = {
  hydroponic_node: msg("Hydroponic node"),
  house_node: msg("House node"),
  poultry_node: msg("Poultry node"),
  irrigation_node: msg("Irrigation node"),
};

export const SEVERITIES: Record<string, string> = { info: msg("Info"), warning: msg("Warning"), critical: msg("Critical") };

export const METRICS: Record<string, string> = {
  ph: msg("pH"),
  ec: msg("EC"),
  solution_temp: msg("Solution temperature"),
  level: msg("Tank level"),
  temperature: msg("Air temperature"),
  humidity: msg("Humidity"),
  brooder_temp: msg("Brooder temperature"),
  water_temp: msg("Drinking water temperature"),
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

/** Kinds of output that an admin can add to a house node */
export const OUTPUT_TYPES: Record<string, string> = { lamp: msg("Lamp"), fan: msg("Fan"), appliance: msg("Strong appliance") };

export const PART_TYPES: Record<string, string> = {
  ...OUTPUT_TYPES,
  heat_lamp: msg("Heat lamp"),
  lights: msg("Lights"),
  temperature: METRICS.temperature,
  humidity: METRICS.humidity,
  brooder_temp: METRICS.brooder_temp,
  water_temp: METRICS.water_temp,
  pump: msg("Water pump"),
  main_valve: msg("Main valve"),
  bed: msg("Bed valve"),
  moisture: msg("Soil moisture probe"),
  float: msg("Tank float switch"),
  flow: msg("Flow sensor"),
  rain: msg("Rain sensor"),
};

/** Parts that an admin can add to an irrigation node (FR-IRR-22), with the pins they may use */
export const IRRIGATION_PARTS: Record<string, { label: string; hint: string }> = {
  bed: { label: msg("Bed valve"), hint: msg("Output pin, for example gpio16. Up to 12 beds.") },
  moisture: { label: msg("Soil moisture probe"), hint: msg("Analogue pin: gpio32 to gpio36 or gpio39. Up to 6 probes.") },
  pump: { label: msg("Water pump"), hint: msg("Output pin of the pump relay, for example gpio23.") },
  main_valve: { label: msg("Main valve"), hint: msg("Output pin, for example gpio22.") },
  float: { label: msg("Tank float switch"), hint: msg("Input pin, for example gpio33. Needed with a pump.") },
  flow: { label: msg("Flow sensor"), hint: msg("Input pin, for example gpio26.") },
  rain: { label: msg("Rain sensor"), hint: msg("Input pin, for example gpio27.") },
};

export const BED_MODES: Record<string, string> = {
  timer: msg("By the clock"),
  moisture: msg("When the soil is dry"),
  moisture_timer: msg("When the soil is dry, by the clock if the probe fails"),
};

export const BED_STATES: Record<string, string> = {
  idle: msg("Idle"),
  queued: msg("Waiting its turn"),
  opening: msg("Opening"),
  watering: msg("Watering"),
  closing: msg("Closing"),
  soaking: msg("Soaking"),
};

export const TRIGGERS: Record<string, string> = {
  timer: msg("By the clock"),
  moisture: msg("Dry soil"),
  manual: msg("By hand"),
  schedule: msg("Schedule"),
};

export const IRRIGATION_EVENTS: Record<string, string> = {
  irrigation: msg("Watering"),
  calibration: msg("Calibration"),
  maintenance: msg("Maintenance"),
  boot: msg("Node start"),
  settings_changed: msg("Settings changed"),
  update: msg("Firmware"),
  fault: msg("Fault"),
};

/** Why an output has its state */
export const SOURCES: Record<string, string> = {
  auto: msg("Automatic"),
  override: msg("By hand"),
  command: msg("Switched from the app or by a schedule"),
  button: msg("By the push-button"),
  timer: msg("Timer ended"),
  boot: msg("Off after a restart"),
  restored: msg("Last state after a restart"),
  maintenance: msg("Maintenance mode"),
  disabled: msg("Disabled"),
};

/** Rules in the coop node that have priority over every command (FR-POULTRY-06, -09) */
export const FAILSAFES: Record<string, string> = {
  hot: msg("The coop is too hot: the fan runs"),
  fan_hot: msg("The coop is too hot: the fan runs"),
  air_sensor: msg("The air sensor does not work: the fan follows its fault setting"),
  brooder_probe: msg("The brooder probe does not work: the heat lamp stays off"),
  brooder_hot: msg("The brooder is too hot: the heat lamp stays off"),
  air_hot: msg("The coop is too hot: the heat lamp stays off"),
  no_time: msg("The device has no valid time: the lights stay off"),
};

export const ACTIONS: Record<"on" | "off" | "auto", string> = { on: msg("Turn on"), off: msg("Turn off"), auto: msg("Back to automatic") };

export const DAYS = [msg("Mon"), msg("Tue"), msg("Wed"), msg("Thu"), msg("Fri"), msg("Sat"), msg("Sun")];

export const SCHEDULE_RESULTS: Record<string, string> = {
  success: msg("Done"),
  skipped: msg("Skipped"),
  missed: msg("Missed"),
  rejected: msg("Refused by the device"),
  timeout: msg("No answer from the device"),
  device_offline: msg("Device was offline"),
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
  run_limit: msg("Stopped at the run limit"),
  no_flow: msg("Stopped: no water flow"),
  skipped: msg("Skipped"),
  skipped_rain: msg("Skipped: rain"),
  rain_hold: msg("Waiting after rain"),
  already_running: msg("Already watering"),
  settings: msg("Settings changed"),
  failsafe_active: msg("Stopped by a safety rule"),
  disabled: msg("Disabled"),
  updating: msg("Installing new firmware"),
  installed: msg("Installed"),
  failed: msg("Failed"),
  rolled_back: msg("Returned to the old version"),
  download: msg("The file could not be loaded"),
  signature: msg("The signature is not valid"),
  not_firmware: msg("The file is not firmware"),
  wrong_device_type: msg("The file is for another type of device"),
  older_version: msg("The version is not newer"),
  other_version: msg("The file has another version"),
  start_failed: msg("The new version did not start"),
  no_server: msg("The new version found no server"),
  self_check: msg("A sensor or output did not work with the new version"),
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
  update: msg("Firmware"),
  topup: msg("Top-up"),
};

// Top-up valve (FR-HYDRO-11)
export const TOPUP: Record<string, string> = {
  off: msg("Off"),
  ready: msg("Ready"),
  waiting: msg("Waiting: one fill per hour"),
  filling: msg("Filling"),
  fault: msg("Stopped: the tank did not fill in 600 s"),
};

export const POULTRY_EVENTS: Record<string, string> = {
  failsafe: msg("Safety rule"),
  setpoint: msg("Heat lamp target"),
  maintenance: msg("Maintenance"),
  fault: msg("Fault"),
  boot: msg("Node start"),
  settings_changed: msg("Settings changed"),
  update: msg("Firmware"),
};

/** Why a camera gives no picture (FR-CAM-02) */
export const CAMERA_REASONS: Record<string, string> = {
  unreachable: msg("The camera cannot be reached. Check its address, its power and the network."),
  refused: msg("The camera refused the sign-in. Check the user name and the password."),
  format: msg("This video format is not supported. Set the camera to H.264."),
  path: msg("The camera answers, but has no video at this address. Check the part after the port number."),
  no_picture: msg("The camera answers, but gives no picture."),
  service: msg("The camera service is not running."),
};

/** Why a live view ended, by the code of the server */
export const VIEW_ENDS: Record<number, string> = {
  4000: msg("The live view ends after 10 minutes."),
  4401: msg("Please sign in again."),
  4404: msg("This camera was switched off or changed."),
  4408: msg("The connection to the camera was lost."),
  4409: msg("This camera was opened in another window."),
};

export const EVENT_GROUPS: Record<string, string> = {
  auth: msg("Sign-in"),
  user: msg("Users"),
  zone: msg("Zones"),
  device: msg("Devices"),
  firmware: msg("Firmware"),
  command: msg("Commands"),
  hydro: msg("Hydroponics"),
  house: msg("House"),
  poultry: msg("Poultry"),
  irrigation: msg("Irrigation"),
  schedule: msg("Schedules"),
  camera: msg("Cameras"),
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
  clock: msg("Server clock"),
  cameras: msg("Camera service"),
};

export const HEALTH_STATUS: Record<string, string> = { ok: msg("OK"), warning: msg("Warning"), critical: msg("Critical"), unknown: msg("Not available") };
