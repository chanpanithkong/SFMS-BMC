// ESP32 firmware of the hydroponic node. The rules are in components/hydro_core; this file runs them 50 times a second.
#include <sys/time.h>

#include <cstdio>

#include "console.h"
#include "esp_app_desc.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal.h"
#include "network.h"
#include "soc/gpio_reg.h"
#include "storage.h"

namespace {

const char* TAG = "node";
constexpr int64_t SECOND_US = 1'000'000;

const char* restart_reason() {
    switch (esp_reset_reason()) {
        case ESP_RST_POWERON: return "power_on";
        case ESP_RST_SW: return "restart";
        case ESP_RST_PANIC: return "crash";
        case ESP_RST_INT_WDT:
        case ESP_RST_TASK_WDT:
        case ESP_RST_WDT: return "watchdog";
        case ESP_RST_BROWNOUT: return "low_voltage";
        default: return "unknown";
    }
}

void set_clock(hydro::HydroNode& node) {
    timeval now;
    gettimeofday(&now, nullptr);
    node.set_time(now.tv_sec * 1000LL + now.tv_usec / 1000);
}

void take_messages(hydro::HydroNode& node, bool& event_sent) {
    network::Incoming message;
    while (network::receive(message)) {
        if (message.kind == network::Incoming::CONFIG) {
            node.on_config(message.payload->data(), message.payload->size());
        } else if (message.kind == network::Incoming::COMMAND) {
            node.on_command(message.payload->data(), message.payload->size(), message.retained);
        } else {
            node.confirm_event(message.seq);
            event_sent = false;
        }
        delete message.payload;
    }
}

void send_messages(hydro::HydroNode& node, bool& event_sent, int64_t& event_at) {
    while (!node.outbox().empty()) {
        const hydro::Message& message = node.outbox().front();
        if (!network::send(message.topic, message.payload, message.qos, message.retain)) return;  // again in 20 ms
        node.outbox().pop_front();
    }
    // One stored record at a time; it is deleted when the broker has confirmed it (FR-HYDRO-22)
    const int64_t now = esp_timer_get_time();
    if (event_sent && now - event_at < 15 * SECOND_US) return;
    uint32_t seq;
    std::string payload;
    if (!node.next_event(seq, payload) || !network::send("event", payload, 1, false, seq)) return;
    event_sent = true;
    event_at = now;
}

void control_task(void*) {
    char boot_id[9];
    snprintf(boot_id, sizeof boot_id, "%08x", static_cast<unsigned>(esp_random()));
    static hydro::HydroNode node(storage::settings, storage::events, boot_id, restart_reason(), esp_app_get_description()->version, CONFIG_SFMS_UTC_OFFSET_MIN);
    const hydro::Channels channels = node.config().channels;
    hal::start(channels);
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));

    hydro::Inputs inputs;
    bool event_sent = false, events_loaded = false;
    int64_t last = esp_timer_get_time(), event_at = 0, clock_at = 0, health_at = 0;
    uint32_t rest_us = 0;
    TickType_t wake = xTaskGetTickCount();
    while (true) {
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(20));
        esp_task_wdt_reset();
        const int64_t now = esp_timer_get_time();
        const uint32_t passed = static_cast<uint32_t>(now - last) + rest_us;
        last = now;
        rest_us = passed % 1000;

        if (!events_loaded && storage::events_ready()) events_loaded = node.load_events(2);
        if (network::time_valid() && now >= clock_at) {
            set_clock(node);
            clock_at = now + 60 * SECOND_US;
        }
        if (now >= health_at) {
            node.set_health(network::rssi(), esp_get_free_heap_size());
            health_at = now + 5 * SECOND_US;
        }
        if (!network::connected()) event_sent = false;
        node.set_connected(network::connected());
        hal::read(inputs);
        node.tick(passed / 1000, inputs);
        take_messages(node, event_sent);
        hal::write(node.outputs());
        if (network::connected()) send_messages(node, event_sent, event_at);
        console::publish(node);
        console::stall_if_asked();

        if (!(node.config().channels == channels)) {
            // The new pins are stored. A restart is the safest way to move outputs.
            ESP_LOGW(TAG, "channels changed: restarting");
            hal::all_off();
            vTaskDelay(pdMS_TO_TICKS(500));
            esp_restart();
        }
    }
}

}  // namespace

extern "C" void app_main() {
#if CONFIG_SFMS_BENCH
    ESP_LOGI(TAG, "enabled pins at start: %08lx", static_cast<unsigned long>(REG_READ(GPIO_ENABLE_REG)));
#endif
    hal::release_outputs();
    ESP_ERROR_CHECK(esp_register_shutdown_handler(hal::release_outputs));
    ESP_LOGI(TAG, "firmware %s, start: %s", esp_app_get_description()->version, restart_reason());
    storage::start();
    network::prepare();
    // The control task starts first and alone on its core, so circulation never waits for the network (FR-HYDRO-02)
    xTaskCreatePinnedToCore(control_task, "control", 8192, nullptr, 10, nullptr, 1);
    storage::start_events();
    network::Access access;
    access.load();
    network::start(access);
    console::start();
}
