idf_component_register(SRCS "app_main.cpp" "hal.cpp" "storage.cpp" "network.cpp" "console.cpp"
                       PRIV_REQUIRES hydro_core nvs_flash mqtt esp_wifi esp_netif esp_event esp_eth console esp_adc esp_timer
                                     esp_driver_gpio esp_driver_pcnt esp_driver_uart esp_app_format app_update esp_rom soc)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler,--wrap=esp_restart_noos")
