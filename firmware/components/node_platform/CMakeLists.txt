set(certificates)
if(CONFIG_SFMS_MQTT_TLS)
    set(certificates "../../ca.crt")  # copied from nginx/certs/ca.crt by build.sh (NFR-SEC-03)
endif()
idf_component_register(SRCS "app.cpp" "console.cpp" "network.cpp" "ota.cpp" "pins.cpp" "storage.cpp" INCLUDE_DIRS "include"
                       EMBED_TXTFILES ${certificates}
                       REQUIRES node_core nvs_flash esp_timer
                       PRIV_REQUIRES mqtt esp_wifi esp_netif esp_event esp_eth console esp_driver_gpio esp_app_format app_update esp_http_client bootloader_support esp_rom soc)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler,--wrap=esp_restart_noos")
