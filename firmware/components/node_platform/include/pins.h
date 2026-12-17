// Digital pins of every node
#pragma once

namespace pins {

// Lets go of every possible output pin, so that the external resistors switch everything OFF. Runs first
// in a crash, at a restart and at every start (NFR-REL-12).
void release_outputs();

bool outputs_work();             // the output pins have the level that was last set
void start_output(int pin);      // OFF, without an ON pulse
void set(int pin, bool on);      // -1: not fitted, does nothing
void release(int pin);           // OFF, then no longer an output
void start_input(int pin);       // contact to GND, with the internal pull-up where the pin has one
bool closed(int pin);            // a cut cable reads false
void status_led(bool on);

}  // namespace pins
