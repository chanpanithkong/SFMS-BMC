#include "network.h"

#include <atomic>
#include <cstring>

#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "mqtt_client.h"
#include "sdkconfig.h"
#include "storage.h"
#if CONFIG_SFMS_QEMU_NETWORK
#include "esp_eth.h"
#endif

namespace network {

namespace {

const char* TAG = "network";
#if CONFIG_SFMS_MQTT_TLS
// The certificate authority of the Pi; a broker with another certificate is refused (NFR-SEC-03)
extern const char ca_start[] asm("_binary_ca_crt_start");
#endif
constexpr size_t MAX_PAYLOAD = 4096;

Access login;
std::string prefix;  // shf/v1/{uid}/
QueueHandle_t inbox, outbox;
esp_mqtt_client_handle_t client;
std::atomic<bool> link_up{false}, mqtt_open{false}, ready{false}, clock_set{false};
std::atomic<int> signal{0};

struct Outgoing {
    enum Kind { MESSAGE, PUBLISHED } kind;
    const char* topic;
    std::string* payload;
    int qos, id;
    bool retain;
    uint32_t seq;
};

// Random wait of 1 to 60 s, so that all nodes do not return at the same moment (NFR-REL-05)
int64_t retry_time() { return esp_timer_get_time() + (1000 + esp_random() % 59001) * 1000LL; }

void on_link(void*, esp_event_base_t base, int32_t id, void*) {
    if (base == IP_EVENT && (id == IP_EVENT_STA_GOT_IP || id == IP_EVENT_ETH_GOT_IP)) {
        link_up = true;
        ESP_LOGI(TAG, "address received");
    } else if ((base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) || (base == IP_EVENT && id == IP_EVENT_STA_LOST_IP)) {
        link_up = false;
    }
}

void take_message(esp_mqtt_event_handle_t event) {
    // Larger messages arrive in parts and are ignored; the limit of the contract is 4 KB
    if (event->data_len != event->total_data_len || event->data_len > static_cast<int>(MAX_PAYLOAD)) return;
    const std::string topic(event->topic, event->topic_len);
    Incoming message{};
    if (topic == prefix + "config") message.kind = Incoming::CONFIG;
    else if (topic == prefix + "cmd") message.kind = Incoming::COMMAND;
    else return;
    message.retained = event->retain;
    message.payload = new std::string(event->data, event->data_len);
    if (xQueueSend(inbox, &message, 0) != pdTRUE) delete message.payload;
}

void on_mqtt(void*, esp_event_base_t, int32_t id, void* data) {
    auto* event = static_cast<esp_mqtt_event_handle_t>(data);
    if (id == MQTT_EVENT_CONNECTED) {
        mqtt_open = true;
    } else if (id == MQTT_EVENT_DISCONNECTED) {
        mqtt_open = ready = false;
    } else if (id == MQTT_EVENT_DATA) {
        take_message(event);
    } else if (id == MQTT_EVENT_PUBLISHED) {
        Outgoing done{};
        done.kind = Outgoing::PUBLISHED;
        done.id = event->msg_id;
        xQueueSend(outbox, &done, 0);  // when it is lost, the record is sent again and the server keeps one
    }
}

void start_link() {
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, ESP_EVENT_ANY_ID, on_link, nullptr));
#if CONFIG_SFMS_QEMU_NETWORK
    esp_netif_config_t config = ESP_NETIF_DEFAULT_ETH();
    esp_netif_t* interface = esp_netif_new(&config);
    eth_mac_config_t mac = ETH_MAC_DEFAULT_CONFIG();
    eth_phy_config_t phy = ETH_PHY_DEFAULT_CONFIG();
    phy.autonego_timeout_ms = 100;
    esp_eth_config_t ethernet = ETH_DEFAULT_CONFIG(esp_eth_mac_new_openeth(&mac), esp_eth_phy_new_dp83848(&phy));
    esp_eth_handle_t handle = nullptr;
    ESP_ERROR_CHECK(esp_eth_driver_install(&ethernet, &handle));
    ESP_ERROR_CHECK(esp_netif_attach(interface, esp_eth_new_netif_glue(handle)));
    ESP_ERROR_CHECK(esp_eth_start(handle));
#else
    esp_netif_t* interface = esp_netif_create_default_wifi_sta();
    esp_netif_set_hostname(interface, login.uid.c_str());
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_link, nullptr));
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));  // the login is kept in our own storage
    wifi_config_t config = {};
    strncpy(reinterpret_cast<char*>(config.sta.ssid), login.ssid.c_str(), sizeof config.sta.ssid);
    strncpy(reinterpret_cast<char*>(config.sta.password), login.wifi_password.c_str(), sizeof config.sta.password);
    config.sta.threshold.authmode = login.wifi_password.empty() ? WIFI_AUTH_OPEN : WIFI_AUTH_WPA2_PSK;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &config));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));  // commands must arrive at once
#endif
}

void start_time() {
    static std::string server = login.time_server.empty() ? login.server : login.time_server;
    esp_sntp_config_t config = ESP_NETIF_SNTP_DEFAULT_CONFIG(server.c_str());
    config.sync_cb = [](timeval*) { clock_set = true; };
    ESP_ERROR_CHECK(esp_netif_sntp_init(&config));
}

void start_mqtt() {
    static const std::string will = prefix + "status";
    esp_mqtt_client_config_t config = {};
    config.broker.address.hostname = login.server.c_str();
#if CONFIG_SFMS_MQTT_TLS
    config.broker.address.port = 8883;
    config.broker.address.transport = MQTT_TRANSPORT_OVER_SSL;
    config.broker.verification.certificate = ca_start;  // text file: ends with a zero, so no length is needed
#else
    config.broker.address.port = 1883;
    config.broker.address.transport = MQTT_TRANSPORT_OVER_TCP;
#endif
    config.credentials.username = login.uid.c_str();
    config.credentials.client_id = login.uid.c_str();
    config.credentials.authentication.password = login.mqtt_password.c_str();
    config.session.keepalive = 30;
    config.session.last_will.topic = will.c_str();
    config.session.last_will.msg = "{\"v\":1,\"status\":\"offline\"}";
    config.session.last_will.qos = 1;
    config.session.last_will.retain = 1;
    config.network.disable_auto_reconnect = true;  // the library waits a fixed time; see retry_time()
    config.network.timeout_ms = 5000;
    config.buffer.size = MAX_PAYLOAD + 256;
    config.outbox.limit = 32 * 1024;
    client = esp_mqtt_client_init(&config);
    ESP_ERROR_CHECK(esp_mqtt_client_register_event(client, MQTT_EVENT_ANY, on_mqtt, nullptr));
}

void hello() {
    esp_mqtt_client_publish(client, (prefix + "status").c_str(), "{\"v\":1,\"status\":\"online\"}", 0, 1, 1);
    esp_mqtt_client_subscribe_single(client, (prefix + "cmd").c_str(), 1);
    esp_mqtt_client_subscribe_single(client, (prefix + "config").c_str(), 1);
    ready = mqtt_open.load();
    ESP_LOGI(TAG, "connected to the broker");
}

void handle(const Outgoing& item, int& record_id, uint32_t& record_seq) {
    if (item.kind == Outgoing::PUBLISHED) {
        if (item.id != record_id) return;
        record_id = -1;
        Incoming done{Incoming::CONFIRMED, false, record_seq, nullptr};
        xQueueSend(inbox, &done, 0);
        return;
    }
    if (ready) {
        const int id = esp_mqtt_client_publish(client, (prefix + item.topic).c_str(), item.payload->data(), item.payload->size(), item.qos, item.retain);
        if (item.seq && id > 0) {
            record_id = id;
            record_seq = item.seq;
        }
    }
    delete item.payload;
}

void network_task(void*) {
    start_link();
    start_time();
    start_mqtt();
    int64_t wifi_at = 0, mqtt_at = 0, signal_at = 0;
    bool started = false, was_linked = false, was_open = false;
    int record_id = -1;
    uint32_t record_seq = 0;
    while (true) {
        Outgoing item;
        if (xQueueReceive(outbox, &item, pdMS_TO_TICKS(100)) == pdTRUE) handle(item, record_id, record_seq);
        const int64_t now = esp_timer_get_time();
        if (was_linked && !link_up) wifi_at = retry_time();
        if (was_open && !mqtt_open) mqtt_at = retry_time();
        was_linked = link_up;
        was_open = mqtt_open;
#if !CONFIG_SFMS_QEMU_NETWORK
        if (!link_up && now >= wifi_at) {
            esp_wifi_connect();
            wifi_at = retry_time();
        }
        if (link_up && now >= signal_at) {
            int dbm = 0;
            if (esp_wifi_sta_get_rssi(&dbm) == ESP_OK) signal = dbm;
            signal_at = now + 10'000'000;
        }
#else
        (void)wifi_at, (void)signal_at;
#endif
        if (mqtt_open && !ready) hello();
        if (!mqtt_open && link_up && now >= mqtt_at) {  // at once after the start, later after a random wait
            if (started) esp_mqtt_client_reconnect(client);
            else started = esp_mqtt_client_start(client) == ESP_OK;
            mqtt_at = retry_time();
        }
    }
}

}  // namespace

void Access::load() {
    const struct { const char* key; std::string* value; } items[] = {{"ssid", &ssid}, {"wifi_pw", &wifi_password}, {"server", &server},
                                                                     {"uid", &uid}, {"mqtt_pw", &mqtt_password}, {"ntp", &time_server}};
    for (const auto& item : items)
        if (storage::access.load(item.key, *item.value) != sfms::Load::ok) item.value->clear();
}

bool Access::save() const {
    return storage::access.save("ssid", ssid) && storage::access.save("wifi_pw", wifi_password) && storage::access.save("server", server) &&
           storage::access.save("uid", uid) && storage::access.save("mqtt_pw", mqtt_password) && storage::access.save("ntp", time_server);
}

bool Access::complete() const {
#if CONFIG_SFMS_QEMU_NETWORK
    return !server.empty() && !uid.empty();
#else
    return !ssid.empty() && !server.empty() && !uid.empty();
#endif
}

void prepare() {
    inbox = xQueueCreate(8, sizeof(Incoming));
    outbox = xQueueCreate(24, sizeof(Outgoing));
}

void start(const Access& access) {
    login = access;
    prefix = "shf/v1/" + login.uid + "/";
    if (!login.complete()) {
        ESP_LOGW(TAG, "no login stored: the node works alone. Use `wifi` and `server` on this console.");
        return;
    }
    xTaskCreatePinnedToCore(network_task, "network", 6144, nullptr, 4, nullptr, 0);
}

bool connected() { return ready; }
bool time_valid() { return clock_set; }
int rssi() { return signal; }
const std::string& server() { return login.server; }

bool receive(Incoming& message) { return xQueueReceive(inbox, &message, 0) == pdTRUE; }

bool send(const char* topic, const std::string& payload, int qos, bool retain, uint32_t seq) {
    Outgoing item{Outgoing::MESSAGE, topic, new std::string(payload), qos, 0, retain, seq};
    if (xQueueSend(outbox, &item, 0) == pdTRUE) return true;
    delete item.payload;
    return false;
}

}  // namespace network
