idf_component_register(SRCS "poultry_node.cpp" "config.cpp" "air_sensor.cpp" INCLUDE_DIRS "include" REQUIRES node_core)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra)
