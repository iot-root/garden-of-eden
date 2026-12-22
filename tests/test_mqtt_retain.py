"""Which MQTT topics are retained (offline).

Home Assistant only learns a sensor's value from a message. Without the retain
flag, entities read "unknown" after a Home Assistant restart until
the next publish, up to 30 minutes later. Button presses and log lines are
events, so replaying them to a new subscriber would be wrong.
"""

import logging
import unittest
from unittest import mock


class RetainClient:
    """Records the retain flag of every publish, keyed by topic."""

    def __init__(self):
        self.retained = {}

    def is_connected(self):
        return True

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.retained.setdefault(topic, []).append((payload, retain))


class FakeMsg:
    def __init__(self, topic, payload=""):
        self.topic = topic
        self.payload = payload.encode()


class LoopDone(Exception):
    """Raised from the patched sleep to leave a publish loop after one pass."""


class MqttRetainTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mqtt

        cls.mqtt = mqtt
        cls.base = mqtt.BASE_TOPIC

    def setUp(self):
        self.client = RetainClient()
        for name, value in {
            "client": self.client,
            "temperature_sensor": mock.Mock(read=lambda: 21.5),
            "humidity_sensor": mock.Mock(read=lambda: 55.0),
            "get_pcb_temperature": lambda: 30.0,
            "safe_distance_measure": lambda: 7.25,
            "evaluate_water_low": lambda client: 7.25,
        }.items():
            patcher = mock.patch.object(self.mqtt, name, value, create=name == "client")
            patcher.start()
            self.addCleanup(patcher.stop)

    def published(self, suffix):
        return self.client.retained.get(f"{self.base}/{suffix}")

    def test_periodic_readings_are_retained(self):
        loops = {
            "pcb/temperature": (self.mqtt.publish_pcb_temperature, "30.00"),
            "temperature": (self.mqtt.publish_temperature, "21.50"),
            "humidity": (self.mqtt.publish_humidity, "55.00"),
            "water/level": (self.mqtt.publish_water_level, "7.25"),
        }
        for suffix, (loop, value) in loops.items():
            with self.subTest(topic=suffix):
                with mock.patch.object(self.mqtt, "sleep", side_effect=LoopDone):
                    with self.assertRaises(LoopDone):
                        loop(self.client)
                self.assertEqual(self.published(suffix), [(value, True)])

    def test_on_demand_readings_are_retained(self):
        readings = {
            "pcb/temperature": "30.00",
            "temperature": "21.50",
            "humidity": "55.00",
            "water/level": "7.25",
        }
        for suffix, value in readings.items():
            with self.subTest(topic=suffix):
                self.mqtt.on_message(self.client, None, FakeMsg(f"{self.base}/{suffix}/get"))
                self.assertEqual(self.published(suffix), [(value, True)])

    def test_button_events_are_not_retained(self):
        self.mqtt.publish_button_event("single")
        self.assertEqual(self.published("button/event"), [('{"event_type": "single"}', False)])

    def test_log_lines_are_not_retained(self):
        handler = self.mqtt.MqttLogHandler(self.client, self.mqtt.LOG_TOPIC)
        handler.emit(logging.LogRecord("t", logging.WARNING, __file__, 1, "low", None, None))
        self.assertEqual(self.published("log"), [("low", False)])


if __name__ == "__main__":
    unittest.main()
