#include "console.h"

#include <atomic>
#include <cstdio>
#include <cstring>

#include "esp_console.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "network.h"
#include "nvs_flash.h"
#include "storage.h"

namespace {

SemaphoreHandle_t lock;
std::string state;
size_t records;
Board* board;
std::atomic<bool> wanted{false}, stall{false};

int save(const network::Access& access) {
    if (!access.save()) {
        printf("Not saved: the storage does not work.\n");
        return 1;
    }
    printf("Saved. Use `restart` to apply it.\n");
    return 0;
}

int wifi(int count, char** args) {
    if (count < 2 || count > 3 || strlen(args[1]) > 32 || (count == 3 && (strlen(args[2]) < 8 || strlen(args[2]) > 63))) {
        printf("wifi <name> [password of 8 to 63 characters]. Use \"...\" around text with spaces.\n");
        return 1;
    }
    network::Access access;
    access.load();
    access.ssid = args[1];
    access.wifi_password = count == 3 ? args[2] : "";
    return save(access);
}

int server(int count, char** args) {
    if (count < 4 || count > 5) {
        printf("server <address of the Pi> <device ID> <device password> [time server, default: the Pi]\n");
        return 1;
    }
    network::Access access;
    access.load();
    access.server = args[1];
    access.uid = args[2];
    access.mqtt_password = args[3];
    access.time_server = count == 5 ? args[4] : "";
    return save(access);
}

int show(int, char**) {
    network::Access access;
    access.load();
    printf("Wi-Fi: %s\nServer: %s\nDevice ID: %s\nConnected: %s\nClock set: %s\n", access.ssid.c_str(), access.server.c_str(), access.uid.c_str(),
           network::connected() ? "yes" : "no", network::time_valid() ? "yes" : "no");  // passwords are never shown
    wanted = true;
    for (int tries = 0; wanted && tries < 100; ++tries) vTaskDelay(pdMS_TO_TICKS(20));  // the control loop fills it in
    xSemaphoreTake(lock, portMAX_DELAY);
    printf("Records waiting: %u\nState: %s\n", static_cast<unsigned>(records), state.c_str());
    xSemaphoreGive(lock);
    return 0;
}

int restart(int, char**) {
    esp_restart();
    return 0;
}

int factory_reset(int count, char** args) {
    if (count != 2 || strcmp(args[1], "ERASE")) {
        printf("factory_reset ERASE deletes the logins, settings, calibration, counters and stored records.\n");
        return 1;
    }
    board->all_off();
    nvs_flash_deinit();
    nvs_flash_erase();
    nvs_flash_deinit_partition("events");
    nvs_flash_erase_partition("events");
    esp_restart();
    return 0;
}

#if CONFIG_SFMS_BENCH
int input(int count, char** args) {
    if (count == 3 && board->input(args[1], args[2])) return 0;
    printf("%s\n", board->input_help());
    return 1;
}

int do_stall(int, char**) {
    stall = true;
    return 0;
}
#endif

void add(const char* name, const char* help, esp_console_cmd_func_t function) {
    esp_console_cmd_t command = {};
    command.command = name;
    command.help = help;
    command.func = function;
    ESP_ERROR_CHECK(esp_console_cmd_register(&command));
}

}  // namespace

void console::publish(const sfms::BaseNode& node) {
    if (!wanted || xSemaphoreTake(lock, 0) != pdTRUE) return;
    state = node.state_json();
    records = node.stored_events();
    wanted = false;
    xSemaphoreGive(lock);
}

void console::stall_if_asked() {
    if (!stall) return;
    printf("control loop stopped at %lld ms\n", esp_timer_get_time() / 1000);
    while (true) {
    }
}

void console::start(Board& node_board) {
    board = &node_board;
    lock = xSemaphoreCreateMutex();
    esp_console_repl_t* repl = nullptr;
    esp_console_repl_config_t config = ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    config.prompt = "node>";
    config.max_cmdline_length = 256;
    esp_console_dev_uart_config_t uart = ESP_CONSOLE_DEV_UART_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_console_new_repl_uart(&uart, &config, &repl));
    add("wifi", "Store the Wi-Fi name and password", wifi);
    add("server", "Store the address of the Pi and the device login", server);
    add("show", "Show the connection and the state of the node", show);
    add("restart", "Restart the node", restart);
    add("factory_reset", "Delete everything that is stored", factory_reset);
#if CONFIG_SFMS_BENCH
    add("input", "Set a test input", input);
    add("stall", "Stop the control loop to test the watchdog", do_stall);
#endif
    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}
