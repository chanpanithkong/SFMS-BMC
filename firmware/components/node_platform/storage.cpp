#include "storage.h"

#include <atomic>

#include "esp_log.h"
#include "nvs_flash.h"

using sfms::Load;

namespace storage {
FlashStore settings, events, access;
}

namespace {
const char* TAG = "storage";
std::atomic<bool> ready{false};
}

bool FlashStore::open(const char* partition, const char* name) {
    const esp_err_t result = nvs_open_from_partition(partition, name, NVS_READWRITE, &handle_);
    if (result != ESP_OK) {
        handle_ = 0;
        ESP_LOGE(TAG, "%s cannot be opened: %s", name, esp_err_to_name(result));
    }
    return result == ESP_OK;
}

Load FlashStore::load(const char* key, std::string& value) {
    size_t length = 0;
    if (!handle_) return Load::error;
    esp_err_t result = nvs_get_blob(handle_, key, nullptr, &length);
    if (result == ESP_ERR_NVS_NOT_FOUND) return Load::missing;
    if (result == ESP_OK) {
        value.resize(length);
        result = nvs_get_blob(handle_, key, value.data(), &length);
    }
    return result == ESP_OK ? Load::ok : Load::error;
}

bool FlashStore::save(const char* key, const std::string& value) {
    const bool saved = handle_ && nvs_set_blob(handle_, key, value.data(), value.size()) == ESP_OK && nvs_commit(handle_) == ESP_OK;
    if (!saved) ESP_LOGE(TAG, "%s was not saved", key);
    return saved;
}

bool FlashStore::erase(const char* key) { return handle_ && nvs_erase_key(handle_, key) == ESP_OK && nvs_commit(handle_) == ESP_OK; }

bool FlashStore::erase_all() { return handle_ && nvs_erase_all(handle_) == ESP_OK && nvs_commit(handle_) == ESP_OK; }

void storage::start(const char* name) {
    // Never erase the settings here: that would also clear the dosing total of a hydroponic node. The node then
    // runs with its defaults, and without dosing, until someone uses `factory_reset` on the serial console.
    const esp_err_t result = nvs_flash_init();
    if (result != ESP_OK) ESP_LOGE(TAG, "settings cannot be read: %s", esp_err_to_name(result));
    settings.open(NVS_DEFAULT_PART_NAME, name);
    access.open(NVS_DEFAULT_PART_NAME, "access");
}

void storage::start_events() {
    if (nvs_flash_init_partition("events") != ESP_OK) {  // only unsent records are lost
        nvs_flash_erase_partition("events");
        nvs_flash_init_partition("events");
    }
    events.open("events", "events");
    ready = true;
}

bool storage::events_ready() { return ready; }
