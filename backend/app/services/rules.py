"""Built-in alert rules (FR-ALERT-13): code, EN, KM, metric, operator, threshold, margin, hold, severity, hint EN, hint KM.

Rules with an operator are checked on each reading; the others are conditions reported by a node or by the server.
A missing threshold on a reading rule is taken from the zone settings.
"""
from typing import NamedTuple, Optional


class Builtin(NamedTuple):
    code: str
    name_en: str
    name_km: str
    metric: str
    operator: Optional[str]
    threshold: Optional[float]
    clear_margin: float
    hold_sec: int
    severity: str
    hint_en: str = ""
    hint_km: str = ""


BUILTINS = [
    Builtin("node_offline", "Device offline", "ឧបករណ៍ដាច់ការតភ្ជាប់", "condition", None, None, 0, 120, "critical",
            "Check the power and Wi-Fi of the device.", "សូមពិនិត្យចរន្តអគ្គិសនី និង Wi-Fi របស់ឧបករណ៍។"),
    Builtin("mass_offline", "Several devices offline", "ឧបករណ៍ច្រើនដាច់ការតភ្ជាប់", "condition", None, None, 0, 0, "critical",
            "Check the Wi-Fi router and the mains supply.", "សូមពិនិត្យឧបករណ៍ Wi-Fi និងភ្លើងរដ្ឋ។"),
    Builtin("broker_down", "Message broker not available", "ម៉ាស៊ីនបម្រើសារមិនដំណើរការ", "condition", None, None, 0, 30, "critical",
            "No device can be monitored until it returns.", "មិនអាចតាមដានឧបករណ៍បានទេ រហូតដល់វាដំណើរការវិញ។"),
    Builtin("tank_low", "Water tank low", "ទឹកក្នុងធុងជិតអស់", "condition", None, None, 0, 0, "critical",
            "The pump has stopped. Fill the tank now.", "ម៉ូទ័របានឈប់។ សូមបំពេញទឹកឥឡូវនេះ។"),
    Builtin("circulation_stopped", "Circulation stopped too long", "ចរន្តទឹកឈប់យូរពេក", "condition", None, None, 0, 0, "critical",
            "Roots dry out quickly. Check the pump and the device now.", "ឫសអាចស្ងួតឆាប់។ សូមពិនិត្យម៉ូទ័រ និងឧបករណ៍ឥឡូវនេះ។"),
    Builtin("flow_fault", "Pump is on but no flow", "ម៉ូទ័រដើរ ប៉ុន្តែគ្មានលំហូរ", "condition", None, None, 0, 0, "critical",
            "Check the pump, the pipe and the flow sensor.", "សូមពិនិត្យម៉ូទ័រ បំពង់ និងឧបករណ៍វាស់លំហូរ។"),
    Builtin("mains_loss", "Mains power lost", "ដាច់ភ្លើងរដ្ឋ", "condition", None, None, 0, 60, "warning",
            "Circulation is running from the backup battery.", "ចរន្តទឹកកំពុងដើរដោយអាគុយបម្រុង។"),
    Builtin("battery_low", "Backup battery low", "អាគុយបម្រុងខ្សោយ", "condition", None, None, 0, 0, "critical",
            "Circulation may stop soon if mains power is off.", "ចរន្តទឹកអាចឈប់ឆាប់ៗ ប្រសិនបើគ្មានភ្លើងរដ្ឋ។"),
    Builtin("battery_disconnected", "Backup battery disconnected", "អាគុយបម្រុងដាច់", "condition", None, None, 0, 0, "critical",
            "Circulation will stop if mains power fails.", "ចរន្តទឹកនឹងឈប់ ប្រសិនបើដាច់ភ្លើងរដ្ឋ។"),
    Builtin("ph_low", "pH too low", "pH ទាបពេក", "ph", "<", None, 0.1, 600, "warning"),
    Builtin("ph_high", "pH too high", "pH ខ្ពស់ពេក", "ph", ">", None, 0.1, 600, "warning"),
    Builtin("ec_low", "EC too low", "EC ទាបពេក", "ec", "<", None, 0.05, 600, "warning",
            "The solution needs more nutrients.", "សូលុយស្យុងត្រូវការជីបន្ថែម។"),
    Builtin("ec_high", "EC too high", "EC ខ្ពស់ពេក", "ec", ">", None, 0.05, 600, "warning",
            "Add water to dilute the solution.", "សូមបន្ថែមទឹក ដើម្បីបន្ថយកំហាប់សូលុយស្យុង។"),
    Builtin("solution_temp_warning", "Solution is warm", "សូលុយស្យុងក្តៅ", "solution_temp", ">", None, 0.5, 0, "warning",
            "Shade the tank.", "សូមបាំងម្លប់ធុងទឹក។"),
    Builtin("solution_temp_critical", "Solution is too hot", "សូលុយស្យុងក្តៅខ្លាំង", "solution_temp", ">", None, 0.5, 0, "critical",
            "Cool the tank now.", "សូមធ្វើឱ្យធុងទឹកត្រជាក់ឥឡូវនេះ។"),
    Builtin("dosing_limit", "Daily dosing limit reached", "ដល់ដែនកំណត់បន្ថែមប្រចាំថ្ងៃ", "condition", None, None, 0, 0, "critical",
            "Check the solution with a hand-held meter.", "សូមពិនិត្យសូលុយស្យុងដោយឧបករណ៍វាស់ដៃ។"),
    Builtin("dosing_no_effect", "Dosing has no effect", "ការបន្ថែមគ្មានប្រសិទ្ធភាព", "condition", None, None, 0, 0, "critical",
            "Automatic dosing has stopped. Check the bottles, tubes and probe.",
            "ការបន្ថែមស្វ័យប្រវត្តិបានឈប់។ សូមពិនិត្យដប បំពង់ និងឧបករណ៍វាស់។"),
    Builtin("topup_fault", "Top-up valve stopped at its time limit", "វ៉ាល់បំពេញទឹកឈប់ព្រោះដល់ដែនកំណត់ពេល", "condition", None, None, 0, 0, "critical",
            "The tank did not fill in 600 s. Check the water supply, the valve and the high-level switch, then enable top-up again.",
            "ធុងមិនពេញក្នុង ៦០០ វិនាទី។ សូមពិនិត្យប្រភពទឹក វ៉ាល់ និងកុងតាក់កម្រិតខ្ពស់ បន្ទាប់មកបើកការបំពេញទឹកម្តងទៀត។"),
    Builtin("sensor_fault", "Sensor fault", "ឧបករណ៍វាស់ខូច", "condition", None, None, 0, 0, "warning",
            "Check the probe and its cable.", "សូមពិនិត្យឧបករណ៍វាស់ និងខ្សែរបស់វា។"),
    Builtin("coop_hot", "Coop is too hot", "ទ្រុងក្តៅពេក", "condition", None, None, 0, 0, "warning",
            "The fan is on and the heat lamp is off until the air cools.", "កង្ហារកំពុងដើរ ហើយអំពូលកម្តៅបិទ រហូតដល់ខ្យល់ត្រជាក់។"),
    Builtin("coop_air_sensor", "Coop air sensor not working", "ឧបករណ៍វាស់ខ្យល់ក្នុងទ្រុងមិនដំណើរការ", "condition", None, None, 0, 0, "critical",
            "The fan can no longer follow the temperature. Check the sensor and the birds now.",
            "កង្ហារមិនអាចដើរតាមសីតុណ្ហភាពបានទៀតទេ។ សូមពិនិត្យឧបករណ៍វាស់ និងមាន់ឥឡូវនេះ។"),
    Builtin("brooder_probe", "Brooder probe not working", "ឧបករណ៍វាស់កន្លែងកូនមាន់មិនដំណើរការ", "condition", None, None, 0, 0, "critical",
            "The heat lamp is off for safety. Keep the chicks warm and check the probe.",
            "អំពូលកម្តៅបិទដើម្បីសុវត្ថិភាព។ សូមរក្សាកូនមាន់ឱ្យកក់ក្តៅ ហើយពិនិត្យឧបករណ៍វាស់។"),
    Builtin("brooder_hot", "Brooder is too hot", "កន្លែងកូនមាន់ក្តៅពេក", "condition", None, None, 0, 0, "critical",
            "The heat lamp is off. Check the chicks and the lamp now.", "អំពូលកម្តៅបានបិទ។ សូមពិនិត្យកូនមាន់ និងអំពូលឥឡូវនេះ។"),
    Builtin("node_time", "Device has no valid time", "ឧបករណ៍គ្មានម៉ោងត្រឹមត្រូវ", "condition", None, None, 0, 120, "warning",
            "Coop lights stay off until the device gets the time.", "ភ្លើងទ្រុងនៅបិទ រហូតដល់ឧបករណ៍ទទួលបានម៉ោង។"),
    Builtin("runtime_cutoff", "Appliance stopped at its time limit", "ឧបករណ៍ឈប់ព្រោះដល់ដែនកំណត់ពេល", "condition", None, None, 0, 0, "warning",
            "It ran for its full allowed time and was switched off.", "វាបានដើរពេញរយៈពេលអនុញ្ញាត ហើយត្រូវបានបិទ។"),
    Builtin("schedule_failed", "Scheduled action failed", "សកម្មភាពតាមកាលវិភាគបរាជ័យ", "condition", None, None, 0, 0, "critical",
            "Check the device and switch it by hand if needed.", "សូមពិនិត្យឧបករណ៍ ហើយបញ្ជាដោយដៃ ប្រសិនបើចាំបាច់។"),
    Builtin("clock_unsynchronised", "Server clock is not set", "ម៉ោងម៉ាស៊ីនបម្រើមិនទាន់ត្រឹមត្រូវ", "condition", None, None, 0, 0, "critical",
            "Schedules wait until the server gets the time from the Internet.", "កាលវិភាគរង់ចាំ រហូតដល់ម៉ាស៊ីនបម្រើទទួលបានម៉ោងពីអ៊ីនធឺណិត។"),
    Builtin("cpu_temp_warning", "Server is warm", "ម៉ាស៊ីនបម្រើក្តៅ", "cpu_temp", ">=", 75, 2, 0, "warning"),
    Builtin("cpu_temp_critical", "Server is too hot", "ម៉ាស៊ីនបម្រើក្តៅខ្លាំង", "cpu_temp", ">=", 80, 2, 0, "critical"),
    Builtin("disk_warning", "Server disk is filling", "ថាសម៉ាស៊ីនបម្រើជិតពេញ", "disk", ">=", 80, 1, 0, "warning"),
    Builtin("disk_critical", "Server disk almost full", "ថាសម៉ាស៊ីនបម្រើពេញស្ទើរទាំងស្រុង", "disk", ">=", 90, 1, 0, "critical"),
    Builtin("ram_warning", "Server memory is high", "អង្គចងចាំម៉ាស៊ីនបម្រើប្រើច្រើន", "ram", ">=", 85, 3, 300, "warning"),
    Builtin("ram_critical", "Server memory almost full", "អង្គចងចាំម៉ាស៊ីនបម្រើជិតពេញ", "ram", ">=", 95, 3, 300, "critical"),
    Builtin("worker_down", "Background worker stopped", "កម្មវិធីផ្ទៃខាងក្រោយឈប់", "condition", None, None, 0, 0, "critical",
            "Telegram messages are delayed until it returns.", "សារ Telegram នឹងយឺត រហូតដល់វាដំណើរការវិញ។"),
    Builtin("backup_failed", "Database backup missing or failed", "ការបម្រុងទុកទិន្នន័យបរាជ័យ", "condition", None, None, 0, 0, "critical"),
]
BY_CODE = {b.code: b for b in BUILTINS}
ONE_TIME = {"runtime_cutoff", "schedule_failed"}  # about one event, so acknowledgement closes them
SERVER_METRICS = {"cpu_temp", "disk", "ram"}
