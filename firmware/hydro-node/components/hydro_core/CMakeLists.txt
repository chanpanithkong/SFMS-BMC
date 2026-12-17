idf_component_register(SRCS "hydro_node.cpp" "config.cpp" INCLUDE_DIRS "include" REQUIRES node_core)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra)
