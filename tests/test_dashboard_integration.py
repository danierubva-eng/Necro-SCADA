import importlib
import sys
import unittest
from unittest.mock import patch


class ModbusResult:
    def __init__(self, registers=None, is_error=False):
        self.registers = registers or []
        self._is_error = is_error

    def isError(self):
        return self._is_error


class FakeModbus:
    def __init__(self):
        self.registers = {112: 4}
        self.writes = []

    def connect(self):
        return True

    def read_holding_registers(self, address, count):
        return ModbusResult([self.registers.get(address, 0)] * count)

    def write_register(self, address, value):
        self.writes.append((address, value))
        self.registers[address] = value
        return ModbusResult()


class DashboardIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modbus = FakeModbus()
        cls.patcher = patch(
            "pymodbus.client.ModbusTcpClient",
            return_value=cls.modbus,
        )
        cls.patcher.start()
        sys.modules.pop("demo.dashboard", None)
        cls.dashboard = importlib.import_module("demo.dashboard")
        cls.dashboard.plc = cls.modbus

    @classmethod
    def tearDownClass(cls):
        cls.patcher.stop()
        sys.modules.pop("demo.dashboard", None)

    def test_dashboard_schema_writes_setpoint_and_heartbeat(self):
        request = self.dashboard.WriteRequest(register=100, value=200)

        result = self.dashboard.write_register(request)

        self.assertEqual(result, {"status": "ok", "register": 100, "value": 200})
        self.assertEqual(self.modbus.writes[-2:], [(100, 200), (112, 5)])

    def test_dashboard_rejects_non_operator_registers(self):
        request = self.dashboard.WriteRequest(register=201, value=1)

        with self.assertRaises(self.dashboard.HTTPException) as raised:
            self.dashboard.write_register(request)

        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
