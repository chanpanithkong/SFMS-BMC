/// English source text for the codes of the nodes and the server, as in frontend-web/src/lib/labels.ts.
/// Show them with `app.tr()`. The test `i18n_test.dart` checks that each one has a Khmer text.
library;

const roleNames = {'admin': 'Admin', 'user': 'User', 'viewer': 'Viewer'};

const severityNames = {'info': 'Info', 'warning': 'Warning', 'critical': 'Critical'};

const nodeTypes = {
  'hydroponic_node': 'Hydroponic node',
  'house_node': 'House node',
  'poultry_node': 'Poultry node',
  'irrigation_node': 'Irrigation node',
};

const circulationStates = {
  'running': 'Running by programme',
  'manual_run': 'Manual run',
  'off_interval': 'Resting by programme',
  'paused': 'Paused',
  'tank_low': 'Stopped: tank water low',
  'maintenance': 'Stopped: maintenance mode',
  'starting': 'Starting',
};

const bedStates = {
  'idle': 'Idle',
  'queued': 'Waiting its turn',
  'opening': 'Opening',
  'watering': 'Watering',
  'closing': 'Closing',
  'soaking': 'Soaking',
};

const bedModes = {
  'timer': 'By the clock',
  'moisture': 'When the soil is dry',
  'moisture_timer': 'When the soil is dry, by the clock if the probe fails',
};

/// Why an output has its state
const sources = {
  'auto': 'Automatic',
  'override': 'By hand',
  'command': 'Switched from the app or by a schedule',
  'button': 'By the push-button',
  'timer': 'Timer ended',
  'boot': 'Off after a restart',
  'restored': 'Last state after a restart',
  'maintenance': 'Maintenance mode',
  'disabled': 'Disabled',
};

/// Rules in the coop node that have priority over every command
const failsafes = {
  'hot': 'The coop is too hot: the fan runs',
  'fan_hot': 'The coop is too hot: the fan runs',
  'air_sensor': 'The air sensor does not work: the fan follows its fault setting',
  'brooder_probe': 'The brooder probe does not work: the heat lamp stays off',
  'brooder_hot': 'The brooder is too hot: the heat lamp stays off',
  'air_hot': 'The coop is too hot: the heat lamp stays off',
  'no_time': 'The device has no valid time: the lights stay off',
};

const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const actions = {'on': 'Turn on', 'off': 'Turn off', 'auto': 'Back to automatic'};

const liquids = {'ph_up': 'pH up', 'ph_down': 'pH down', 'nutrient_a': 'Nutrient A', 'nutrient_b': 'Nutrient B'};

const cameraReasons = {
  'unreachable': 'The camera cannot be reached. Check its address, its power and the network.',
  'refused': 'The camera refused the sign-in. Check the user name and the password.',
  'format': 'This video format is not supported. Set the camera to H.264.',
  'path': 'The camera answers, but has no video at this address. Check the part after the port number.',
  'no_picture': 'The camera answers, but gives no picture.',
  'service': 'The camera service is not running.',
};

const healthNames = {
  'cpu': 'Processor',
  'cpu_temp': 'Processor temperature',
  'ram': 'Memory',
  'disk': 'Disk',
  'postgres': 'Database',
  'redis': 'Cache and queue',
  'mqtt': 'Device messages (MQTT)',
  'worker': 'Background worker',
  'clock': 'Server clock',
  'cameras': 'Camera service',
};

const healthStates = {'ok': 'OK', 'warning': 'Warning', 'critical': 'Critical', 'unknown': 'Unknown'};

const eventGroups = {
  'auth': 'Sign-in',
  'user': 'Users',
  'zone': 'Zones',
  'device': 'Devices',
  'node': 'Devices',
  'command': 'Commands',
  'alert': 'Alerts',
  'rule': 'Alert rules',
  'schedule': 'Schedules',
  'camera': 'Cameras',
  'hydro': 'Hydroponics',
  'poultry': 'Poultry',
  'irrigation': 'Irrigation',
  'firmware': 'Firmware',
};
