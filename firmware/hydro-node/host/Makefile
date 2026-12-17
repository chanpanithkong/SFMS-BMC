# Builds the firmware logic as a library for the PC. Needs g++ and cJSON (part of ESP-IDF).
#   make test       all node rules on the firmware logic
#   make coverage   the same, with line and branch coverage of hydro_core
CJSON ?= $(IDF_PATH)/components/json/cJSON
CORE := ../components/hydro_core
BUILD ?= build
FLAGS := -std=gnu++17 -fPIC -Wall -Wextra -Werror -fno-exceptions -fno-rtti -I$(CORE)/include -I$(CJSON)
SOURCES := $(CORE)/hydro_node.cpp $(CORE)/config.cpp
ROOT := $(abspath ../../..)
TESTS := $(ROOT)/backend/tests/test_node_logic.py $(abspath test_firmware.py)
PYTEST := PYTHONPATH=$(ROOT):$(abspath .) SFMS_FIRMWARE_LIB=$(abspath $(BUILD))/libhydro.so python3 -m pytest -q -p no:cacheprovider --noconftest -c /dev/null

$(BUILD)/libhydro.so: $(SOURCES) capi.cpp $(CORE)/include/hydro_core.h
	mkdir -p $(BUILD)
	gcc -fPIC -O1 -c $(CJSON)/cJSON.c -o $(BUILD)/cJSON.o
	for f in $(SOURCES); do g++ $(FLAGS) $(EXTRA) -c $$f -o $(BUILD)/$$(basename $$f .cpp).o || exit 1; done
	g++ $(FLAGS) -shared capi.cpp $(BUILD)/hydro_node.o $(BUILD)/config.o $(BUILD)/cJSON.o -o $@ $(EXTRA)

test: $(BUILD)/libhydro.so
	$(PYTEST) $(TESTS)

coverage:
	rm -rf $(BUILD)
	$(MAKE) $(BUILD)/libhydro.so EXTRA="--coverage -O0"
	$(PYTEST) $(TESTS)
	cd $(BUILD) && gcov -b -r -s $(abspath $(CORE)) hydro_node.o config.o

clean:
	rm -rf $(BUILD)

.PHONY: test coverage clean
