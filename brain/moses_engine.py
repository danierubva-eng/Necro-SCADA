"""MQTT-connected MOSES-style charging optimizer for the SIL demo."""
import json
import logging
import math
import os
import re
import time

from brain.charging_optimizer import ChargingOptimizer

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [MOSES] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("moses")

CHEMISTRY_LIMITS = {
    "NMC": (45.0, 60.0),
    "LFP": (50.0, 65.0),
    "LeadAcid": (40.0, 50.0),
}
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
BATTERY_TOPIC_PREFIX = "necro-grid/agents/battery/"
SOLAR_TOPIC_PREFIX = "necro-grid/agents/solar/"


def _finite_number(data, key, *, minimum=None, default=None):
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")
    if minimum is not None and value < minimum:
        raise ValueError(f"{key} must be at least {minimum}")
    return float(value)


class RealMOSESEngine:
    def __init__(self, chemistry="NMC"):
        if chemistry not in CHEMISTRY_LIMITS:
            raise ValueError(f"unsupported battery chemistry: {chemistry}")
        self.chemistry = chemistry
        self.derate_temp, self.max_temp = CHEMISTRY_LIMITS[chemistry]
        self.temp = None
        self.battery_id = os.getenv("NECRO_BATTERY_ID", "battery_001")
        self.max_current_a = float(os.getenv("NECRO_BATTERY_MAX_CURRENT_A", "10"))
        if not math.isfinite(self.max_current_a) or self.max_current_a <= 0:
            raise ValueError("NECRO_BATTERY_MAX_CURRENT_A must be positive and finite")
        self.battery_max_current_a = self.max_current_a
        self.plc_critical_temp_c = 50.0
        self.solar_max_current_a = None
        self.solar_updated_at = None
        self.last_battery_update = None
        self.stale_stop_published = False
        self.hold_until = 0.0
        self.tick = 0
        self.optimizer = ChargingOptimizer()
        self.last_result = None

        try:
            from hyperon import MeTTa
        except ImportError as exc:
            self.metta = None
            log.warning(
                "Hyperon bindings unavailable; using the explicit Python "
                "chemistry limits and disabling MeTTa proof storage: %s",
                exc,
            )
        else:
            self.metta = MeTTa()
            self._load_knowledge()

        import paho.mqtt.client as mqtt

        self.mq = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="moses-real",
        )
        self.mq.on_connect = self._on_connect
        self.mq.on_message = self._on_message
        self.mq.connect(
            os.getenv("NECRO_MQTT_HOST", "localhost"),
            int(os.getenv("NECRO_MQTT_PORT", "1883")),
            60,
        )
        self.mq.loop_start()
        log.info(
            "Optimizer ready for %s: derate=%.1fC max=%.1fC max-current=%.1fA",
            chemistry,
            self.derate_temp,
            self.max_temp,
            self.max_current_a,
        )

    def _load_knowledge(self):
        if self.metta is None:
            return
        knowledge = "\n".join(
            f'(= (derate-temp "{chemistry}") {limits[0]})\n'
            f'(= (max-temp "{chemistry}") {limits[1]})'
            for chemistry, limits in CHEMISTRY_LIMITS.items()
        )
        self.metta.run(knowledge)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("MQTT connection failed: %s", reason_code)
            return
        client.subscribe(
            [
                (f"{BATTERY_TOPIC_PREFIX}+/telemetry", 1),
                (f"{SOLAR_TOPIC_PREFIX}+/telemetry", 1),
                ("necro-grid/demo/hold", 1),
            ]
        )
        log.info("Subscribed to battery, solar, and demo-control topics")

    def _current_limit(self):
        limit = min(self.battery_max_current_a, self.max_current_a)
        if self.solar_updated_at is not None:
            if time.monotonic() - self.solar_updated_at > 30:
                return 0.0
            limit = min(limit, self.solar_max_current_a)
        return limit

    def _publish_setpoint(self, target, reason, predicted_temp=None):
        target = max(0.0, min(float(target), self.battery_max_current_a))
        payload = {
            "battery_id": self.battery_id,
            "strategy": "MOSES_EVOLVED",
            "reason": reason,
            "current_amps": round(target, 2),
            "current_int": int(round(target * 10)),
            "predicted_temperature_c": predicted_temp,
            "generation": self.tick,
            "timestamp": time.time(),
        }
        self.mq.publish(
            "necro-grid/moses/setpoint",
            json.dumps(payload),
            qos=1,
        )

    def _assert_proof(self, value):
        if self.metta is None:
            return "MeTTa proof storage disabled"
        self.metta.run(f'(= (evolved-strategy "{self.battery_id}") {value})')
        result = self.metta.run(
            f'(evolved-strategy "{self.battery_id}")'
        )
        return str(result[0]) if result else "unavailable"

    def _evolve(self):
        if self.temp is None:
            return
        self.tick += 1
        critical_temp = min(self.max_temp, self.plc_critical_temp_c)
        if self.temp >= critical_temp:
            self.last_result = None
            self._publish_setpoint(0.0, "CRITICAL_TEMPERATURE", self.temp)
            log.warning(
                "Temperature %.1fC reached critical limit %.1fC; charging halted",
                self.temp,
                critical_temp,
            )
            return

        limit = self._current_limit()
        result = self.optimizer.optimize(
            temperature_c=self.temp,
            derate_temp_c=min(self.derate_temp, critical_temp - 0.1),
            max_temp_c=critical_temp,
            current_limit_a=limit,
        )
        self.last_result = result
        proof = self._assert_proof(result.target_current_a)
        self._publish_setpoint(
            result.target_current_a,
            "EVOLVED",
            result.predicted_temperature_c,
        )
        log.info(
            "tick#%d | battery=%s temp=%.1fC | target=%.2fA | "
            "predicted=%.2fC | progress=%s | AtomSpace=%s",
            self.tick,
            self.battery_id,
            self.temp,
            result.target_current_a,
            result.predicted_temperature_c,
            " -> ".join(f"{score:.2f}" for score in result.fitness_history),
            proof,
        )

    def _on_message(self, client, userdata, message):
        try:
            data = json.loads(message.payload.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("MQTT payload must be a JSON object")
            if message.topic == "necro-grid/demo/hold":
                seconds = _finite_number(data, "seconds", minimum=0, default=15)
                self.hold_until = time.monotonic() + min(seconds, 300.0)
                log.info("Demo hold engaged for %.1fs", seconds)
                return
            if message.topic.startswith(SOLAR_TOPIC_PREFIX):
                self.solar_max_current_a = _finite_number(
                    data, "max_charge_current_a", minimum=0
                )
                self.solar_updated_at = time.monotonic()
                if self.temp is not None and time.monotonic() >= self.hold_until:
                    self._evolve()
                return
            if not message.topic.startswith(BATTERY_TOPIC_PREFIX):
                log.warning("Ignoring unrecognized topic %s", message.topic)
                return
            chemistry = data.get("chemistry", self.chemistry)
            if not isinstance(chemistry, str) or chemistry not in CHEMISTRY_LIMITS:
                raise ValueError(f"unsupported battery chemistry: {chemistry}")
            temperature = _finite_number(
                data, "temperature_c", minimum=-50
            )
            battery_id = data.get("battery_id", self.battery_id)
            if not isinstance(battery_id, str) or not IDENTIFIER_PATTERN.fullmatch(battery_id):
                raise ValueError("battery_id must contain only letters, digits, '_' or '-'")
            self.battery_id = battery_id
            self.chemistry = chemistry
            self.derate_temp, self.max_temp = CHEMISTRY_LIMITS[chemistry]
            self.temp = temperature
            self.plc_critical_temp_c = _finite_number(
                data,
                "plc_critical_temp_c",
                minimum=1,
                default=self.plc_critical_temp_c,
            )
            self.battery_max_current_a = min(
                self.max_current_a,
                _finite_number(
                    data,
                    "max_current_a",
                    minimum=0,
                    default=self.max_current_a,
                ),
            )
            self.last_battery_update = time.monotonic()
            self.stale_stop_published = False
            if bool(data.get("overtemp_alarm", False)):
                self._publish_setpoint(0.0, "PLC_OVERTEMP_ALARM", temperature)
                return
            if bool(data.get("comm_lost", False)):
                self._publish_setpoint(0.0, "PLC_COMMUNICATION_ALARM", temperature)
                return
            if time.monotonic() >= self.hold_until:
                self._evolve()
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            log.warning("Discarding invalid MQTT telemetry: %s", exc)

    def check_stale_telemetry(self, timeout=10.0):
        if (
            self.last_battery_update is not None
            and time.monotonic() - self.last_battery_update > timeout
            and not self.stale_stop_published
        ):
            self._publish_setpoint(0.0, "STALE_BATTERY_TELEMETRY")
            self.stale_stop_published = True
            log.error("Battery telemetry stale; charging setpoint set to zero")


def main():
    engine = RealMOSESEngine()
    try:
        while True:
            engine.check_stale_telemetry()
            time.sleep(1)
    except KeyboardInterrupt:
        engine.mq.loop_stop()
        engine.mq.disconnect()
        log.info("Stopped cleanly.")


if __name__ == "__main__":
    main()
