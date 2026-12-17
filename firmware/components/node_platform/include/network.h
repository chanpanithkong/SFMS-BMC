// Wi-Fi, time and MQTT. Everything that can wait for the network runs in its own tasks, so a slow or lost
// connection never delays the control loop (NFR-REL-10).
#pragma once

#include <string>

namespace network {

struct Access {
    std::string ssid, wifi_password, server, uid, mqtt_password, time_server;
    void load();
    bool save() const;
    bool complete() const;
};

struct Incoming {
    enum Kind { CONFIG, COMMAND, CONFIRMED } kind;
    bool retained;
    uint32_t seq;          // CONFIRMED: number of the stored record
    std::string* payload;  // the receiver deletes it
};

void prepare();  // before the control task, which uses the queues from its first step
void start(const Access& access);
bool connected();
bool time_valid();
int rssi();
const std::string& server();

bool receive(Incoming& message);  // returns at once
// Returns false when the queue is full. `seq` is set for stored records only.
bool send(const char* topic, const std::string& payload, int qos, bool retain, uint32_t seq = 0);

}  // namespace network
