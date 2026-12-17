#include "ota.h"

#include <atomic>
#include <cstring>

#include "esp_app_desc.h"
#include "esp_app_format.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {

const char* TAG = "update";
constexpr int64_t LIMIT_US = 5 * 60 * 1'000'000LL;
constexpr size_t HEAD = sizeof(esp_image_header_t) + sizeof(esp_image_segment_header_t) + sizeof(esp_app_desc_t);

sfms::Update wanted;
std::string server;
const esp_partition_t* place;
std::atomic<bool> done{false};
std::atomic<const char*> problem{nullptr};
char block[2048];

// The signature covers these fields. The command is only a message, so the image itself must fit.
const char* check_head(const char* data) {
    esp_app_desc_t app;
    memcpy(&app, data + sizeof(esp_image_header_t) + sizeof(esp_image_segment_header_t), sizeof app);
    if (data[0] != static_cast<char>(ESP_IMAGE_HEADER_MAGIC) || app.magic_word != ESP_APP_DESC_MAGIC_WORD) return "not_firmware";
    if (strncmp(app.project_name, esp_app_get_description()->project_name, sizeof app.project_name)) return "wrong_device_type";
    app.version[sizeof app.version - 1] = 0;
    const int64_t version = sfms::version_number(app.version);
    if (version < 0 || version <= sfms::version_number(esp_app_get_description()->version)) return "older_version";
    return wanted.version == app.version ? nullptr : "other_version";
}

// Reads until the block is full or the file ends
int read_block(esp_http_client_handle_t client) {
    int length = 0;
    while (length < static_cast<int>(sizeof block)) {
        const int part = esp_http_client_read(client, block + length, sizeof block - length);
        if (part < 0) return -1;
        if (part == 0) break;
        length += part;
    }
    return length;
}

const char* copy(esp_http_client_handle_t client, esp_ota_handle_t image) {
    const int64_t end = esp_timer_get_time() + LIMIT_US;
    int total = 0;
    while (total < wanted.size) {
        const int length = read_block(client);
        if (length <= 0 || esp_timer_get_time() > end) return "download";
        if (total == 0) {
            if (length < static_cast<int>(HEAD)) return "not_firmware";
            if (const char* reason = check_head(block)) return reason;
        }
        total += length;
        if (total > wanted.size) return "download";
        if (esp_ota_write(image, block, length) != ESP_OK) return "storage";
        vTaskDelay(1);  // leaves time for the messages of the node
    }
    return nullptr;
}

const char* load() {
    place = esp_ota_get_next_update_partition(nullptr);
    if (!place) return "storage";
    esp_http_client_config_t config = {};
    config.host = server.c_str();
    config.path = wanted.path.c_str();
    config.port = wanted.port;
    config.transport_type = HTTP_TRANSPORT_OVER_TCP;  // the signature protects the image, not the connection
    config.timeout_ms = 10000;
    config.disable_auto_redirect = true;
    esp_http_client_handle_t client = esp_http_client_init(&config);
    if (!client) return "download";
    const char* reason = "download";
    esp_ota_handle_t image = 0;
    if (esp_http_client_open(client, 0) == ESP_OK && esp_http_client_fetch_headers(client) == wanted.size && esp_http_client_get_status_code(client) == 200) {
        if (esp_ota_begin(place, OTA_WITH_SEQUENTIAL_WRITES, &image) != ESP_OK) {
            reason = "storage";
        } else if ((reason = copy(client, image))) {
            esp_ota_abort(image);
        } else if (esp_ota_end(image) != ESP_OK) {  // checks the hash and the signature
            reason = "signature";
        }
    }
    esp_http_client_cleanup(client);
    return reason;
}

void task(void*) {
    const char* reason = load();
    if (reason) ESP_LOGW(TAG, "firmware %s refused: %s", wanted.version.c_str(), reason);
    else ESP_LOGI(TAG, "firmware %s is good", wanted.version.c_str());
    problem = reason;
    done = true;
    vTaskDelete(nullptr);
}

}  // namespace

bool ota::on_trial() {
    esp_ota_img_states_t state;
    return esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK && state == ESP_OTA_IMG_PENDING_VERIFY;
}

void ota::start(const sfms::Update& update, const std::string& address) {
    wanted = update;
    server = address;
    // Below the network task, and on the other processor than the control loop
    if (xTaskCreatePinnedToCore(task, "update", 8192, nullptr, 2, nullptr, 0) != pdPASS) {
        problem = "storage";
        done = true;
    }
}

bool ota::finished(const char*& reason) {
    if (!done.exchange(false)) return false;
    reason = problem;
    return true;
}

bool ota::activate() { return esp_ota_set_boot_partition(place) == ESP_OK; }

void ota::accept() { ESP_ERROR_CHECK_WITHOUT_ABORT(esp_ota_mark_app_valid_cancel_rollback()); }

void ota::go_back() {
    esp_ota_mark_app_invalid_rollback_and_reboot();
    esp_restart();  // only when there is no old firmware
}
