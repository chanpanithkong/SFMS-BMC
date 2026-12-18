"""The firmware logic of all nodes, compiled for the PC, behind the interface of the simulated nodes."""
import ctypes as c
import json
import os
import uuid
from typing import Any, Dict, List, Optional

P, S, I, U64, D = c.c_void_p, c.c_char_p, c.c_int, c.c_uint64, c.c_double


class IrrigationInputs(c.Structure):
    _fields_ = [("water", c.c_int32), ("flow", c.c_int32), ("rain", c.c_int32), ("ok", c.c_int32 * 6), ("value", D * 6)]


class HydroInputs(c.Structure):
    _fields_ = [("water", c.c_int32), ("flow", c.c_int32), ("mains", c.c_int32), ("ok", c.c_int32 * 5), ("value", D * 5), ("room", c.c_int32)]


def load() -> c.CDLL:
    library = c.CDLL(os.environ["SFMS_FIRMWARE_LIB"])
    for name, result, *args in (
        ("flash_new", P), ("flash_free", None, P), ("flash_fail", None, P, I, I), ("flash_saves", I, P), ("flash_get", S, P, I, S), ("flash_set", None, P, I, S, S),
        ("node_free", None, P), ("node_command", None, P, S, I, I), ("node_config", None, P, S, I), ("node_time", None, P, c.c_int64), ("node_connected", None, P, I),
        ("node_state", S, P), ("node_message", S, P), ("node_event", S, P, c.POINTER(c.c_uint32)), ("node_load_events", I, P, I), ("node_confirm", None, P, c.c_uint32),
        ("node_stored", I, P), ("time_parse", c.c_int64, S),
        ("flash_firmware", None, P, S, I), ("node_next_update", S, P), ("node_update_failed", None, P, S), ("node_save_update", I, P), ("node_trial", I, P), ("node_trial_without_outputs", I, P),
        ("node_end_trial", None, P, I), ("version_parse", c.c_int64, S),
        ("hydro_new", P, P, S), ("hydro_tick", None, P, c.c_uint32, c.POINTER(HydroInputs)), ("hydro_outputs", I, P), ("hydro_dose_left", I, P), ("hydro_pin", I, P, I),
        ("hydro_config_json", S, P), ("distance_parse", D, S, I),
        ("house_new", P, P, S), ("house_tick", None, P, c.c_uint32, U64), ("house_pins", U64, P), ("house_config_json", S, P),
        ("irrigation_new", P, P, S), ("irrigation_tick", None, P, c.c_uint32, c.POINTER(IrrigationInputs)), ("irrigation_pins", U64, P),
        ("irrigation_config_json", S, P),
        ("poultry_new", P, P, S), ("poultry_tick", None, P, c.c_uint32, D, D, c.POINTER(U64), c.POINTER(D), I), ("poultry_outputs", I, P),
        ("poultry_reading", D, P, I), ("poultry_config_json", S, P), ("poultry_pins_differ", I, S, S), ("sht31_parse", I, S, c.POINTER(D)), ("bme280_parse", I, S, S, S, c.POINTER(D)),
    ):
        getattr(library, name).restype, getattr(library, name).argtypes = result, args
    return library


lib: Any = load() if os.environ.get("SFMS_FIRMWARE_LIB") else None


class Firmware:
    """Mixed into a simulated node: messages, records and settings come from the C++ code instead."""

    prefix = ""  # of the C functions
    c_node: Any = None

    def _power_on(self, flash: Any, time_valid: bool, load_events: bool = True) -> None:
        self.flash = flash or lib.flash_new()
        self.events: List[Dict[str, Any]] = []
        self.keep_events = False
        self.c_node = getattr(lib, self.prefix + "_new")(self.flash, uuid.uuid4().hex[:8].encode())
        if load_events:
            lib.node_load_events(self.c_node, 200)
        if time_valid:
            lib.node_time(self.c_node, self.epoch())
        lib.node_connected(self.c_node, 1)
        self.outbox.clear()

    def epoch(self) -> int:
        return round(self.now.timestamp() * 1000)

    def _event(self, kind: str, data: Dict[str, Any]) -> None:
        pass  # the C++ code writes the records

    @property
    def nvs(self) -> Dict[str, Any]:
        return self._nvs() if self.c_node else self._start_nvs

    @nvs.setter
    def nvs(self, value: Dict[str, Any]) -> None:
        self._start_nvs = value

    def _nvs(self) -> Dict[str, Any]:
        return {"version": self.state()["config_version"], "events": self.events}

    def stored_config(self) -> Dict[str, Any]:
        return json.loads(getattr(lib, self.prefix + "_config_json")(self.c_node))

    def state(self) -> Dict[str, Any]:
        return json.loads(lib.node_state(self.c_node))

    def saved(self, key: str) -> Optional[bytes]:
        return lib.flash_get(self.flash, 0, key.encode())

    def _collect(self) -> None:
        while message := lib.node_message(self.c_node):
            topic, self.qos, self.retain, payload = message.decode().split(" ", 3)
            self.outbox.append((topic, json.loads(payload)))
        seq = c.c_uint32()
        while not self.keep_events and (record := lib.node_event(self.c_node, c.byref(seq))):
            self.events.append(json.loads(record))
            lib.node_confirm(self.c_node, seq)

    def on_config(self, body: Dict[str, Any]) -> None:
        raw = json.dumps(body).encode()
        lib.node_config(self.c_node, raw, len(raw))
        self._collect()

    def on_command(self, body: Any, retained: bool = False) -> None:
        raw = json.dumps(body).encode()
        lib.node_command(self.c_node, raw, len(raw), retained)
        self._collect()

    def __del__(self) -> None:
        if self.c_node and lib:
            lib.node_free(self.c_node)
