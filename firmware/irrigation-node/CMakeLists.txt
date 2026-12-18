cmake_minimum_required(VERSION 3.16)
if(NOT PROJECT_VER) # build.sh can give another one
    set(PROJECT_VER "1.0.0") # shown on the Devices page; a node installs only a higher version
endif()
set(EXTRA_COMPONENT_DIRS ../components)
if(NOT SDKCONFIG_DEFAULTS)
    set(SDKCONFIG_DEFAULTS ../sdkconfig.defaults)
endif()
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(sfms-irrigation-node)
