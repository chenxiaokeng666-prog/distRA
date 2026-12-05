"""Unit tests verifying that the thermal cooldown guard actually pauses when hot."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from distra import medicavet_team


class TestThermalGuard(unittest.TestCase):
    def test_waits_when_gpu_or_cpu_exceeds_threshold(self) -> None:
        readings = iter(
            [
                {"gpu_temp_c": 76.5, "cpu_temp_c": 70.0},
                {"gpu_temp_c": 73.0, "cpu_temp_c": 70.0},
                {"gpu_temp_c": 69.0, "cpu_temp_c": 68.0},
            ]
        )
        sleep_calls: list[float] = []

        with (
            patch.object(medicavet_team, "read_thermals", side_effect=lambda: next(readings)),
            patch.object(medicavet_team.time, "sleep", side_effect=lambda s: sleep_calls.append(s)),
        ):
            res = medicavet_team.wait_for_thermal_cooldown(
                max_gpu_c=72.0, max_cpu_c=78.0, max_wait_s=30.0, poll_interval_s=3.0
            )

        self.assertEqual(len(sleep_calls), 2)
        self.assertEqual(res["waited_s"], 6.0)
        self.assertEqual(res["gpu_temp_c"], 69.0)


if __name__ == "__main__":
    unittest.main()
