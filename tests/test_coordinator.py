import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util

import custom_components.pitpat.coordinator as coordinator

NOW = datetime(2026, 9, 9, 12, 0, tzinfo=timezone.utc)

TIME_ZONES = [
    'UTC',
    'Europe/London',
    'Europe/Berlin',
    'America/New_York',
    'America/Chicago',
    'America/Los_Angeles',
    'Pacific/Auckland',
]


@contextmanager
def local_time_zone(name: str):
    original = dt_util.DEFAULT_TIME_ZONE
    dt_util.set_default_time_zone(ZoneInfo(name))
    try:
        yield ZoneInfo(name)
    finally:
        dt_util.set_default_time_zone(original)


class DayIsTodayUnitTests(unittest.TestCase):

    def test_day_is_today(self):
        inputs = [
            (None, False),
            ('', False),
            ('2026-13-99', False),
            ('2026-09-08', False),
            ('2026-09-08T23:59:59Z', False),
            ('2026-09-10', False),
            ('2026-09-09', True),
            ('2026-09-09T00:00:00Z', True),
            ('2026-09-09T23:00:00Z', True),
        ]

        for raw_input, expected in inputs:
            with self.subTest(raw_input):
                result = coordinator._day_is_today(raw_input, NOW)
                self.assertEqual(expected, result)

    def test_day_is_today_without_reference(self):
        today = dt_util.now().date()

        self.assertTrue(coordinator._day_is_today(today.isoformat()))
        self.assertFalse(coordinator._day_is_today((today - timedelta(days=1)).isoformat()))

    def test_day_is_today_in_local_time_zones(self):
        # The API labels each day as midnight UTC, regardless of the local time zone
        for name in TIME_ZONES:
            with self.subTest(name), local_time_zone(name) as tz:
                for hour in (0, 12, 23):
                    reference = datetime(2026, 11, 29, hour, 30, tzinfo=tz)
                    self.assertTrue(coordinator._day_is_today('2026-11-29T00:00:00Z', reference))
                    self.assertFalse(coordinator._day_is_today('2026-11-28T00:00:00Z', reference))
                    self.assertFalse(coordinator._day_is_today('2026-11-30T00:00:00Z', reference))


class IsTrackingActiveUnitTests(unittest.TestCase):

    @staticmethod
    def _dog(reason):
        return {'monitor_details': {'Value': {'Monitor': {'LiveTrackingReason': reason}}}}

    def test_is_tracking_active(self):
        inputs = [
            (None, False),
            ({}, False),
            ({'a': {}}, False),
            ({'a': {'monitor_details': None}}, False),
            ({'a': {'monitor_details': {'LiveTrackingReason': 1}}}, False),
            ({'a': self._dog(0)}, False),
            ({'a': self._dog(1)}, True),
            ({'a': self._dog(0), 'b': self._dog(2)}, True),
        ]

        for raw_input, expected in inputs:
            with self.subTest(raw_input):
                self.assertEqual(expected, coordinator._is_tracking_active(raw_input))


class GetActivityTodayUnitTests(unittest.TestCase):

    def test_no_data(self):
        inputs = [None, []]

        for raw_input in inputs:
            with self.subTest(raw_input):
                self.assertIsNone(coordinator._get_activity_today(raw_input, NOW))

    def test_no_today(self):
        days = [
            {'Date': '2026-09-08', 'TotalSteps': 100},
            {'Date': '2026-09-07', 'TotalSteps': 200},
        ]

        self.assertIsNone(coordinator._get_activity_today(days, NOW))

    def test_today(self):
        days = [
            {'Date': '2026-09-08', 'TotalSteps': 100},
            {'Date': '2026-09-09', 'TotalSteps': 200},
        ]

        result = coordinator._get_activity_today(days, NOW)
        self.assertEqual(200, result.get('TotalSteps'))

    def test_most_recent_picked(self):
        days = [
            {'Date': '2026-09-07', 'TotalSteps': 100},
            {'Date': '2026-09-09', 'TotalSteps': 200},
        ]

        result = coordinator._get_activity_today(days, NOW)
        self.assertEqual(200, result.get('TotalSteps'))

    def test_invalid_dates(self):
        days = [
            {'Date': 'not-a-date', 'TotalSteps': 100},
            {'Date': None, 'TotalSteps': 100},
        ]

        self.assertIsNone(coordinator._get_activity_today(days, NOW))

    def test_today_in_local_time_zones(self):
        days = [
            {'Date': '2026-11-28T00:00:00Z', 'TotalSteps': 100},
            {'Date': '2026-11-29T00:00:00Z', 'TotalSteps': 200},
        ]

        for name in TIME_ZONES:
            with self.subTest(name), local_time_zone(name) as tz:
                reference = datetime(2026, 11, 29, 12, 0, tzinfo=tz)
                result = coordinator._get_activity_today(days, reference)
                self.assertIsNotNone(result)
                self.assertEqual(200, result.get('TotalSteps'))


if __name__ == '__main__':
    unittest.main()
