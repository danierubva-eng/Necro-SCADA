import json
import time
import unittest
from types import SimpleNamespace

from brain.charging_optimizer import ChargingOptimizer
from brain.moses_engine import RealMOSESEngine


class FakeMqtt:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos):
        self.published.append((topic, json.loads(payload), qos))


class FakeMeTTa:
    def run(self, expression):
        return []


class MosesMqttTests(unittest.TestCase):
    def setUp(self):
        self.engine = object.__new__(RealMOSESEngine)
        self.engine.chemistry = "NMC"
        self.engine.derate_temp = 45.0
        self.engine.max_temp = 60.0
        self.engine.temp = None
        self.engine.battery_id = "battery_001"
        self.engine.max_current_a = 10.0
        self.engine.battery_max_current_a = 10.0
        self.engine.plc_critical_temp_c = 50.0
        self.engine.solar_max_current_a = None
        self.engine.solar_updated_at = None
        self.engine.last_battery_update = None
        self.engine.stale_stop_published = False
        self.engine.hold_until = 0.0
        self.engine.tick = 0
        self.engine.optimizer = ChargingOptimizer(seed=3)
        self.engine.last_result = None
        self.engine.metta = FakeMeTTa()
        self.engine.mq = FakeMqtt()

    def send(self, topic, payload):
        message = SimpleNamespace(
            topic=topic,
            payload=json.dumps(payload).encode("utf-8"),
        )
        self.engine._on_message(None, None, message)

    def test_battery_and_solar_messages_produce_bounded_setpoints(self):
        self.send(
            "necro-grid/agents/battery/battery_001/telemetry",
            {
                "battery_id": "battery_001",
                "chemistry": "NMC",
                "temperature_c": 25.0,
                "max_current_a": 10.0,
            },
        )
        self.send(
            "necro-grid/agents/solar/solar_001/telemetry",
            {"max_charge_current_a": 5.0},
        )

        topic, payload, qos = self.engine.mq.published[-1]
        self.assertEqual(topic, "necro-grid/moses/setpoint")
        self.assertEqual(qos, 1)
        self.assertLessEqual(payload["current_amps"], 5.0)
        self.assertEqual(payload["current_int"], round(payload["current_amps"] * 10))

    def test_critical_temperature_publishes_zero_current(self):
        self.send(
            "necro-grid/agents/battery/battery_001/telemetry",
            {
                "battery_id": "battery_001",
                "chemistry": "NMC",
                "temperature_c": 50.0,
                "max_current_a": 10.0,
                "plc_critical_temp_c": 50.0,
            },
        )

        self.assertEqual(self.engine.mq.published[-1][1]["current_int"], 0)
        self.assertEqual(self.engine.mq.published[-1][1]["reason"], "CRITICAL_TEMPERATURE")

    def test_stale_solar_measurement_fails_closed(self):
        self.engine.temp = 25.0
        self.engine.solar_max_current_a = 5.0
        self.engine.solar_updated_at = time.monotonic() - 31

        self.engine._evolve()

        self.assertEqual(self.engine.mq.published[-1][1]["current_int"], 0)


if __name__ == "__main__":
    unittest.main()
