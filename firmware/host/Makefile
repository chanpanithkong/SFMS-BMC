# Builds the firmware logic of all nodes as a library for the PC. Needs g++ and cJSON (part of ESP-IDF).
#   make test       all node rules on the firmware logic
#   make coverage   the same, with line and branch coverage of the *_core components
CJSON ?= $(IDF_PATH)/components/json/cJSON
BUILD ?= build
CORES := ../components/node_core ../hydro-node/components/hydro_core ../house-node/components/house_core ../poultry-node/components/poultry_core ../irrigation-node/components/irrigation_core
FLAGS := -std=gnu++17 -fPIC -Wall -Wextra -Werror -fno-exceptions -fno-rtti $(CORES:%=-I%/include) -I$(CJSON)
SOURCES := $(foreach core,$(CORES),$(wildcard $(core)/*.cpp))
# hydro_core/config.cpp -> build/hydro_core-config.o, because two cores have a file config.cpp
object = $(BUILD)/$(notdir $(patsubst %/,%,$(dir $(1))))-$(basename $(notdir $(1))).o
OBJECTS := $(foreach source,$(SOURCES),$(call object,$(source)))
ROOT := $(abspath ../..)
TESTS := $(ROOT)/backend/tests/test_node_logic.py $(ROOT)/backend/tests/test_farm_logic.py $(ROOT)/backend/tests/test_irrigation_logic.py $(abspath test_firmware.py) $(abspath test_farm_firmware.py) $(abspath test_updates.py)
PYTEST := PYTHONPATH=$(ROOT):$(abspath .) SFMS_FIRMWARE_LIB=$(abspath $(BUILD))/libnodes.so python3 -m pytest -q -p no:cacheprovider --noconftest -c /dev/null

$(BUILD)/libnodes.so: $(SOURCES) capi.cpp $(foreach core,$(CORES),$(wildcard $(core)/include/*.h))
	mkdir -p $(BUILD)
	gcc -fPIC -O1 -c $(CJSON)/cJSON.c -o $(BUILD)/cJSON.o
	$(foreach source,$(SOURCES),g++ $(FLAGS) $(EXTRA) -c $(source) -o $(call object,$(source)) &&) true
	g++ $(FLAGS) -shared capi.cpp $(OBJECTS) $(BUILD)/cJSON.o -o $@ $(EXTRA)

test: $(BUILD)/libnodes.so
	$(PYTEST) $(TESTS)

coverage:
	rm -rf $(BUILD)
	$(MAKE) $(BUILD)/libnodes.so EXTRA="--coverage -O0"
	$(PYTEST) $(TESTS)
	gcov -b -r -s $(abspath ..) -o $(BUILD) $(OBJECTS)
	mv *.gcov $(BUILD)

clean:
	rm -rf $(BUILD)

.PHONY: test coverage clean
