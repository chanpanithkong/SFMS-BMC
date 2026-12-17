// The program of every node: it runs the rules 50 times a second and connects them with storage and network.
#pragma once

#include "node_core.h"
#include "sdkconfig.h"

// What one type of node adds: its rules and its hardware. Only the control task calls it, except all_off().
struct Board {
    virtual ~Board() = default;
    virtual const char* name() const = 0;  // place of its settings in the flash
    // Makes the rules with the stored settings. Called once.
    virtual sfms::BaseNode& make(const sfms::Start& start) = 0;
    virtual void start() = 0;               // switches every output OFF, then starts the sensors
    virtual void step(uint32_t dt_ms) = 0;  // reads the inputs and runs the rules
    virtual void write() = 0;               // drives the outputs
    virtual void all_off() = 0;
    virtual bool pins_moved() const { return false; }  // true: the node must restart to use the stored pins
#if CONFIG_SFMS_BENCH
    virtual bool input(const char* name, const char* value) = 0;  // test input from the console
    virtual const char* input_help() const = 0;
#endif
};

void run_node(Board& board);  // from app_main()
