from __future__ import annotations

import unittest
from dataclasses import asdict, astuple, replace

from _fixtures import SINGAPORE
from lwbgt import calculate_batch

try:
    import numpy as np
    from lwbgt.numpy import calculate_batch as calculate_array_batch
except ModuleNotFoundError as error:
    if error.name != "numpy":
        raise
    raise unittest.SkipTest("NumPy extra is not installed") from error


class NumPyTests(unittest.TestCase):
    def test_broadcast_batch_matches_record_api(self) -> None:
        temperatures = np.array([32.1, 33.5])[::-1]
        years = np.array([2024, 2050], dtype=np.int64)
        columns = dict(
            asdict(SINGAPORE), year=years, air_temperature_c=temperatures[:, None]
        )
        records = [
            replace(SINGAPORE, year=int(year), air_temperature_c=float(temperature))
            for temperature in temperatures
            for year in years
        ]
        for kernel in ("v1", "v2"):
            for psychrometric in (True, False):
                with self.subTest(kernel=kernel, psychrometric=psychrometric):
                    options = {"kernel": kernel, "psychrometric": psychrometric}
                    result = calculate_array_batch(**columns, **options)
                    expected = calculate_batch(records, **options)
                    self.assertEqual(result.shape, (2, 2))
                    self.assertEqual(result["status"].dtype, np.dtype(np.int32))
                    self.assertEqual(result["wbgt_c"].dtype, np.dtype(np.float32))
                    expected_array = np.array(
                        [astuple(record) for record in expected], dtype=result.dtype
                    )
                    self.assertEqual(result.tobytes(), expected_array.tobytes())

    def test_scalar_and_empty_inputs(self) -> None:
        columns = asdict(SINGAPORE)
        self.assertEqual(calculate_array_batch(**columns).shape, ())
        columns["solar_w_m2"] = []
        self.assertEqual(calculate_array_batch(**columns, kernel="v2").shape, (0,))
        with self.assertRaisesRegex(ValueError, "kernel"):
            calculate_array_batch(**columns, kernel="v3")

    def test_rejects_invalid_columns(self) -> None:
        columns = asdict(SINGAPORE)
        with self.assertRaisesRegex(TypeError, "unexpected=.*temperature"):
            calculate_array_batch(**columns, temperature=[32.1])
        with self.assertRaisesRegex(TypeError, "year must contain integers"):
            calculate_array_batch(**dict(columns, year=[2024.5]))
        with self.assertRaisesRegex(OverflowError, "year.*int32"):
            years = np.array([2**32 + 2024], dtype=np.uint64)
            calculate_array_batch(**dict(columns, year=years))
        with self.assertRaises(ValueError):
            calculate_array_batch(
                **dict(columns, year=[2024, 2025], solar_w_m2=[0, 100, 200])
            )
