#include "app.h"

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
#include "network.h"
#include "ota.h"
#include "pins.h"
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

void set_clock(sfms::BaseNode& node) {
    timeval now;
    gettimeofday(&now, nullptr);
    node.set_time(now.tv_sec * 1000LL + now.tv_usec / 1000);
}

void take_messages(sfms::BaseNode& node, bool& event_sent) {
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

void send_messages(sfms::BaseNode& node, bool& event_sent, int64_t& event_at) {
    while (!node.outbox().empty()) {
        const sfms::Message& message = node.outbox().front();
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

// Fast: the clock is not set, so commands and the lights programme wait (FR-POULTRY-11). Slow: no server. Steady: all is well.
void show_status(int64_t now) {
    const int64_t ms = now / 1000;
    pins::status_led(!network::time_valid() ? ms % 200 < 100 : network::connected() || ms % 2000 < 1000);
}

[[noreturn]] void restart(Board& board) {
    board.all_off();
    vTaskDelay(pdMS_TO_TICKS(500));
    esp_restart();
}

// Downloads new firmware when the server asks for it, and decides about a firmware on trial (FR-ADMIN-13)
void update_firmware(sfms::BaseNode& node, Board& board) {
    sfms::Update update;
    if (node.next_update(update)) ota::start(update, network::server());
    const char* reason = nullptr;
    if (ota::finished(reason)) {
        if (!reason && !(node.save_update() && ota::activate())) reason = "storage";
        if (reason) return node.update_failed(reason);
        ESP_LOGW(TAG, "new firmware: restarting");
        restart(board);
    }
    const sfms::Trial trial = node.trial(pins::outputs_work());
    if (trial == sfms::Trial::passed) {
        ota::accept();
        node.end_trial(true);
        ESP_LOGI(TAG, "new firmware accepted");
    } else if (trial == sfms::Trial::failed) {
        ESP_LOGE(TAG, "new firmware failed: going back");
        node.end_trial(false);
        board.all_off();
        ota::go_back();
    }
}

void control_task(void* argument) {
    Board& board = *static_cast<Board*>(argument);
    char boot_id[9];
    snprintf(boot_id, sizeof boot_id, "%08x", static_cast<unsigned>(esp_random()));
    sfms::BaseNode& node =
        board.make({storage::settings, storage::events, boot_id, restart_reason(), esp_app_get_description()->version, CONFIG_SFMS_UTC_OFFSET_MIN, ota::on_trial()});
    board.start();
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));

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
        board.step(passed / 1000);
        take_messages(node, event_sent);
        board.write();
        show_status(now);
        if (network::connected()) send_messages(node, event_sent, event_at);
        console::publish(node);
        console::stall_if_asked();

        update_firmware(node, board);

        // The new pins are stored. A restart is the safest way to move outputs, but it would end an update.
        if (board.pins_moved() && !node.updating()) {
            ESP_LOGW(TAG, "channels changed: restarting");
            restart(board);
        }
    }
}

}  // namespace

void run_node(Board& board) {
#if CONFIG_SFMS_BENCH
    ESP_LOGI(TAG, "enabled pins at start: %08lx", static_cast<unsigned long>(REG_READ(GPIO_ENABLE_REG)));
#endif
    pins::release_outputs();
    ESP_ERROR_CHECK(esp_register_shutdown_handler(pins::release_outputs));
    ESP_LOGI(TAG, "firmware %s, start: %s", esp_app_get_description()->version, restart_reason());
    storage::start(board.name());
    network::prepare();
    // The control task starts first and alone on its core, so its rules never wait for the network
    xTaskCreatePinnedToCore(control_task, "control", 8192, &board, 10, nullptr, 1);
    storage::start_events();
    network::Access access;
    access.load();
    network::start(access);
    console::start(board);
}
