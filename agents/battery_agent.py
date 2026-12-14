"""MQTT edge adapter that turns PLC telemetry into a battery state message."""
import json
import logging
import math
import os
import re
import time

from agents.mqtt_support import start_mqtt_client

log = logging.getLogger("battery-agent")
CHEMISTRIES = {"NMC", "LFP", "LeadAcid"}
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _number(payload, key, *, minimum=None, maximum=None, default=None):
    value = payload.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")
    if minimum is not None and value < minimum:
        raise ValueError(f"{key} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{key} must be at most {maximum}")
    return float(value)


def _boolean(payload, key):
    value = payload.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value


def normalize_battery_telemetry(payload, battery_id, chemistry, max_current_a):
    if not isinstance(payload, dict):
        raise ValueError("telemetry must be a JSON object")
    if not isinstance(battery_id, str) or not IDENTIFIER_PATTERN.fullmatch(battery_id):
        raise ValueError("battery_id must contain only letters, digits, '_' or '-'")
    if not isinstance(chemistry, str) or chemistry not in CHEMISTRIES:
        raise ValueError(f"unsupported battery chemistry: {chemistry}")

    temperature = _number(payload, "temperature_c", minimum=-50, maximum=150)
    actual_current = _number(payload, "actual_current_a", minimum=0, default=0.0)
    effective_target = _number(payload, "effective_target_a", minimum=0, default=0.0)
    timestamp = _number(payload, "timestamp", minimum=0, default=time.time())
    plc_max_current = _number(
        payload,
        "max_current_a",
        minimum=0,
        default=max_current_a,
    )
    plc_critical_temp = _number(
        payload,
        "plc_critical_temp_c",
        minimum=1,
        maximum=150,
        default=150.0,
    )
    max_current_a = _number(
        {"max_current_a": max_current_a},
        "max_current_a",
        minimum=0,
    )
    return {
        "battery_id": battery_id,
        "chemistry": chemistry,
        "temperature_c": temperature,
        "actual_current_a": actual_current,
        "effective_target_a": effective_target,
        "max_current_a": min(max_current_a, plc_max_current),
        "plc_critical_temp_c": plc_critical_temp,
        "clamp_alarm": _boolean(payload, "clamp_alarm"),
        "overtemp_alarm": _boolean(payload, "overtemp_alarm"),
        "comm_lost": _boolean(payload, "comm_lost"),
        "timestamp": timestamp,
    }


class BatteryAgent:
    def __init__(self, battery_id="battery_001", chemistry="NMC", max_current_a=10.0):
        if not isinstance(battery_id, str) or not IDENTIFIER_PATTERN.fullmatch(battery_id):
            raise ValueError("battery_id must contain only letters, digits, '_' or '-'")
        self.battery_id = battery_id
        self.chemistry = chemistry
        self.max_current_a = float(max_current_a)
        if not math.isfinite(self.max_current_a) or self.max_current_a <= 0:
            raise ValueError("max_current_a must be a positive finite number")
        self.input_topic = "necro-grid/telemetry"
        self.output_topic = f"necro-grid/agents/battery/{battery_id}/telemetry"

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("MQTT connection failed: %s", reason_code)
            return
        client.subscribe(self.input_topic, qos=1)
        log.info("Listening for PLC telemetry on %s", self.input_topic)

    def on_message(self, client, userdata, message):
        try:
            source = json.loads(message.payload.decode("utf-8"))
            state = normalize_battery_telemetry(
                source, self.battery_id, self.chemistry, self.max_current_a
            )
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            log.warning("Discarding invalid battery telemetry: %s", exc)
            return
        client.publish(self.output_topic, json.dumps(state), qos=1)
        log.info("Published battery state for %s", self.battery_id)


def main():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    agent = BatteryAgent(
        battery_id=os.getenv("NECRO_BATTERY_ID", "battery_001"),
        chemistry=os.getenv("NECRO_BATTERY_CHEMISTRY", "NMC"),
        max_current_a=float(os.getenv("NECRO_BATTERY_MAX_CURRENT_A", "10")),
    )
    start_mqtt_client(
        f"necro-battery-{agent.battery_id}",
        agent.on_connect,
        agent.on_message,
    )


if __name__ == "__main__":
    main()