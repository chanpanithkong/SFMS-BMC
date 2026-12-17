idf_component_register(SRCS "node.cpp" INCLUDE_DIRS "include" REQUIRES json)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra)
