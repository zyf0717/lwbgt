#!/usr/bin/env python3
"""Measure v1 and v2 with the same prepacked native batch."""

from __future__ import annotations

import argparse
import csv
import ctypes
import json
import math
import os
from collections import Counter
from statistics import median
from time import perf_counter

from lwbgt._ffi import _InputV1, _OutputV1, _configure_library


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library")
    parser.add_argument("cases")
    args = parser.parse_args()

    with open(args.cases, newline="", encoding="ascii") as stream:
        rows = list(csv.DictReader(stream))
    inputs = (_InputV1 * len(rows))(*(
        _InputV1(
            *(int(row[key]) for key in ("year", "month", "day", "hour", "minute", "gmt", "avg", "urban")),
            *(float(row[key]) for key in ("lat", "lon", "solar", "pressure", "air", "rh",
                                         "wind", "wind_height", "vertical_delta")),
        )
        for row in rows
    ))
    library = ctypes.CDLL(args.library)
    _configure_library(library)
    solvers = (library.lwbgt_calc_batch_ex_v1, library.lwbgt_calc_batch_ex_v2)
    buffers = [(_OutputV1 * len(rows))() for _ in solvers]
    rates: list[list[float]] = [[], []]
    cpu = None
    if hasattr(os, "sched_setaffinity"):
        cpu = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})

    for solve, output in zip(solvers, buffers):
        if solve(inputs, output, len(rows), 0):
            raise RuntimeError("batch rejected the corpus")
    for run in range(7):
        for index in (run % 2, 1 - run % 2):
            start = perf_counter()
            status = solvers[index](inputs, buffers[index], len(rows), 0)
            elapsed = perf_counter() - start
            if status:
                raise RuntimeError("batch rejected the corpus")
            rates[index].append(len(rows) / elapsed)

    v1, v2 = buffers
    pairs = list(zip(v1, v2))
    differences = {}
    for field, _ in _OutputV1._fields_[1:]:
        values = [(getattr(a, field), getattr(b, field)) for a, b in pairs if a.status == b.status == 0]
        delta = [abs(x - y) for x, y in values if math.isfinite(x) and math.isfinite(y)
                 and x != -9999 and y != -9999]
        differences[field] = {"count": len(delta), "median": median(delta), "max": max(delta)}

    print(json.dumps({
        "rows": len(rows),
        "cpu": cpu,
        "v1": {"wbgt_successes": sum(row.status == 0 for row in v1), "rows_per_second": median(rates[0])},
        "v2": {"wbgt_successes": sum(row.status == 0 for row in v2), "rows_per_second": median(rates[1])},
        "wbgt_recovered": Counter(row["cohort"] for row, (a, b) in zip(rows, pairs) if a.status != 0 and b.status == 0),
        "wbgt_lost": Counter(row["cohort"] for row, (a, b) in zip(rows, pairs) if a.status == 0 and b.status != 0),
        "psychrometric_failures": {
            f"v{index}": sum(row.psychrometric_wet_bulb_c == -9999 for row in output)
            for index, output in enumerate(buffers, 1)
        },
        "absolute_difference": differences,
    }, indent=2))


if __name__ == "__main__":
    main()
