"""One error format for the whole API (IF-API-01): code, message_en, message_km, details."""
from typing import Any, Dict, Tuple

CATALOGUE: Dict[str, Tuple[int, str, str]] = {
    "invalid_credentials": (401, "Wrong username or password.", "ឈ្មោះអ្នកប្រើ ឬពាក្យសម្ងាត់មិនត្រឹមត្រូវ។"),
    "otp_required": (401, "Enter the 6-digit code from your authenticator app.", "សូមបញ្ចូលលេខកូដ ៦ ខ្ទង់ពីកម្មវិធីផ្ទៀងផ្ទាត់របស់អ្នក។"),
    "invalid_otp": (401, "The 6-digit code is wrong or has expired.", "លេខកូដ ៦ ខ្ទង់មិនត្រឹមត្រូវ ឬផុតកំណត់។"),
    "unauthenticated": (401, "Please sign in again.", "សូមចូលប្រើម្តងទៀត។"),
    "too_many_attempts": (429, "Too many failed sign-ins. Try again later.", "ព្យាយាមចូលខុសច្រើនដងពេក។ សូមព្យាយាមម្តងទៀតនៅពេលក្រោយ។"),
    "forbidden": (403, "You do not have permission for this action.", "អ្នកមិនមានសិទ្ធិធ្វើសកម្មភាពនេះទេ។"),
    "password_change_required": (403, "Change your password before you continue.", "សូមប្តូរពាក្យសម្ងាត់មុនពេលបន្ត។"),
    "not_found": (404, "Not found.", "រកមិនឃើញ។"),
    "validation_error": (422, "Some values are not valid.", "តម្លៃមួយចំនួនមិនត្រឹមត្រូវ។"),
    "weak_password": (422, "Use 12 to 128 characters, and avoid common passwords.", "សូមប្រើ ១២ ដល់ ១២៨ តួអក្សរ ហើយជៀសវាងពាក្យសម្ងាត់ដែលគេប្រើញឹកញាប់។"),
    "duplicate": (409, "This name or ID is already used.", "ឈ្មោះ ឬលេខសម្គាល់នេះត្រូវបានប្រើរួចហើយ។"),
    "last_admin": (409, "The last active admin cannot be removed, disabled or changed.", "មិនអាចលុប បិទ ឬប្តូរតួនាទីអ្នកគ្រប់គ្រងសកម្មចុងក្រោយបានទេ។"),
    "zone_not_empty": (409, "Remove or move the devices in this zone first.", "សូមដក ឬផ្លាស់ទីឧបករណ៍ក្នុងតំបន់នេះជាមុនសិន។"),
    "zone_has_node": (409, "This zone already has a controller.", "តំបន់នេះមានឧបករណ៍បញ្ជារួចហើយ។"),
    "zone_has_cameras": (409, "Remove or move the cameras in this zone first.", "សូមដក ឬផ្លាស់ទីកាមេរ៉ាក្នុងតំបន់នេះជាមុនសិន។"),
    "camera_limit": (422, "There are already 16 cameras. Remove one first.", "មានកាមេរ៉ា ១៦ រួចហើយ។ សូមដកមួយចេញជាមុនសិន។"),
    "camera_address": (422, "This address cannot be used. It must look like rtsp://192.168.1.50:554/stream1, be on your own network, not belong to this server, and contain no user name or password. Both streams must be on the same camera.", "មិនអាចប្រើអាសយដ្ឋាននេះបានទេ។ វាត្រូវមានទម្រង់ដូច rtsp://192.168.1.50:554/stream1 ស្ថិតក្នុងបណ្តាញរបស់អ្នក មិនមែនជារបស់ម៉ាស៊ីនបម្រើនេះ ហើយគ្មានឈ្មោះអ្នកប្រើ ឬពាក្យសម្ងាត់ក្នុងនោះ។ វីដេអូទាំងពីរត្រូវមកពីកាមេរ៉ាតែមួយ។"),
    "camera_password_again": (422, "The camera has a new address. Enter its password again.", "កាមេរ៉ាមានអាសយដ្ឋានថ្មី។ សូមបញ្ចូលពាក្យសម្ងាត់របស់វាម្តងទៀត។"),
    "camera_key_missing": (409, "The server has no key for camera passwords. Run scripts/setup.sh and restart the backend.", "ម៉ាស៊ីនបម្រើគ្មានសោសម្រាប់ពាក្យសម្ងាត់កាមេរ៉ាទេ។ សូមដំណើរការ scripts/setup.sh រួចចាប់ផ្តើម backend ឡើងវិញ។"),
    "camera_service_down": (503, "The camera service is not running.", "សេវាកាមេរ៉ាមិនដំណើរការទេ។"),
    "camera_views_full": (409, "8 live views are open already. Close one, or try again later.", "មានការមើលផ្ទាល់ ៨ កំពុងបើករួចហើយ។ សូមបិទមួយ ឬព្យាយាមម្តងទៀតនៅពេលក្រោយ។"),
    "builtin_rule": (409, "Built-in alert rules can be adjusted but not deleted.", "ច្បាប់ជូនដំណឹងដែលមានស្រាប់អាចកែបាន ប៉ុន្តែមិនអាចលុបបានទេ។"),
    "telegram_not_configured": (409, "Telegram is not set up on this system.", "Telegram មិនទាន់បានកំណត់នៅក្នុងប្រព័ន្ធនេះទេ។"),
    "facebook_not_configured": (409, "Facebook Messenger is not set up on this system.", "Facebook Messenger មិនទាន់បានកំណត់នៅក្នុងប្រព័ន្ធនេះទេ។"),
    "confirmation_required": (428, "Confirm this action again. A confirmation is valid for 30 seconds and can be used once.", "សូមបញ្ជាក់សកម្មភាពនេះម្តងទៀត។ ការបញ្ជាក់មានសុពលភាព ៣០ វិនាទី ហើយប្រើបានតែម្តង។"),
    "unattended_warning": (428, "Accept the warning about unattended operation first.", "សូមទទួលយកការព្រមានអំពីការដំណើរការដោយគ្មានអ្នកមើលជាមុនសិន។"),
    "schedule_conflict": (409, "Another schedule sends a different action to this device at almost the same time.", "មានកាលវិភាគមួយទៀតផ្ញើសកម្មភាពផ្សេងទៅឧបករណ៍នេះ នៅម៉ោងស្ទើរតែដូចគ្នា។"),
    "too_many_outputs": (409, "This device has no room for more outputs.", "ឧបករណ៍នេះមិនអាចបន្ថែមឧបករណ៍ភ្ជាប់ទៀតបានទេ។"),
    "service_unavailable": (503, "A required service is not available. Try again soon.", "សេវាចាំបាច់មួយមិនដំណើរការ។ សូមព្យាយាមម្តងទៀតបន្តិចទៀត។"),
    "broker_unavailable": (503, "The message broker is not available.", "ម៉ាស៊ីនបម្រើសារមិនដំណើរការទេ។"),
    # Command results (FR-HOUSE-03, FR-HOUSE-04, FR-HYDRO)
    "device_offline": (409, "The device is offline. The command was not sent.", "ឧបករណ៍ដាច់ការតភ្ជាប់។ ពាក្យបញ្ជាមិនត្រូវបានផ្ញើទេ។"),
    "timeout": (504, "The device did not answer in time. Check its state before trying again.", "ឧបករណ៍មិនឆ្លើយតបទាន់ពេល។ សូមពិនិត្យស្ថានភាពមុនព្យាយាមម្តងទៀត។"),
    "tank_low": (409, "The tank water is low.", "ទឹកក្នុងធុងជិតអស់។"),
    "duration_out_of_range": (409, "The duration is outside the allowed range.", "រយៈពេលនៅក្រៅដែនកំណត់។"),
    "dosing_lockout": (409, "Wait for the solution to mix before the next dose.", "សូមរង់ចាំសូលុយស្យុងលាយគ្នាមុនពេលបន្ថែមម្តងទៀត។"),
    "daily_limit": (409, "The daily limit has been reached.", "បានដល់ដែនកំណត់ប្រចាំថ្ងៃ។"),
    "already_running": (409, "This bed is already watering or waiting its turn.", "រងនេះកំពុងស្រោចទឹក ឬកំពុងរង់ចាំវេនរួចហើយ។"),
    "rain_hold": (409, "Watering waits because of rain.", "ការស្រោចទឹករង់ចាំ ដោយសារភ្លៀង។"),
    "dosing_blocked": (409, "Dosing is blocked because a safety condition is not met.", "ការបន្ថែមត្រូវបានទប់ស្កាត់ ព្រោះលក្ខខណ្ឌសុវត្ថិភាពមិនគ្រប់គ្រាន់។"),
    "failsafe_active": (409, "A safety rule controls this device now, so the command was refused.", "ច្បាប់សុវត្ថិភាពកំពុងបញ្ជាឧបករណ៍នេះ ដូច្នេះពាក្យបញ្ជាត្រូវបានបដិសេធ។"),
    "maintenance_active": (409, "The device is in maintenance mode.", "ឧបករណ៍កំពុងស្ថិតក្នុងរបៀបថែទាំ។"),
    "sensor_fault": (409, "The sensor reading is not valid.", "តម្លៃពីឧបករណ៍វាស់មិនត្រឹមត្រូវ។"),
    "calibration_points_too_close": (409, "The two readings are too close. Check the probe and the solutions.", "តម្លៃទាំងពីរជិតគ្នាពេក។ សូមពិនិត្យឧបករណ៍វាស់ និងសូលុយស្យុង។"),
    "calibration_order": (409, "Do the first calibration step before this one.", "សូមធ្វើជំហានទីមួយជាមុនសិន។"),
    "updating": (409, "The device is installing new firmware. Try again in some minutes.", "ឧបករណ៍កំពុងដំឡើងកម្មវិធីថ្មី។ សូមព្យាយាមម្តងទៀតបន្តិចទៀត។"),
    "older_version": (409, "The device already has this version or a newer one.", "ឧបករណ៍មានកំណែនេះ ឬកំណែថ្មីជាងនេះរួចហើយ។"),
    "firmware_invalid": (422, "This is not a signed firmware file for a node.", "នេះមិនមែនជាឯកសារកម្មវិធីដែលមានហត្ថលេខាសម្រាប់ឧបករណ៍ទេ។"),
    "rejected": (409, "The device refused the command.", "ឧបករណ៍បានបដិសេធពាក្យបញ្ជា។"),
    "internal_error": (500, "Something went wrong on the server.", "មានបញ្ហានៅលើម៉ាស៊ីនបម្រើ។"),
}


class AppError(Exception):
    def __init__(self, code: str, details: Any = None, headers: Dict[str, str] | None = None):
        self.code = code if code in CATALOGUE else "rejected"
        self.status, self.message_en, self.message_km = CATALOGUE[self.code]
        self.details = details if code in CATALOGUE else {"reason": code}
        self.headers = headers
        super().__init__(code)

    def body(self) -> Dict[str, Any]:
        return {"code": self.code, "message_en": self.message_en, "message_km": self.message_km, "details": self.details}
