"""Run gates A–C against the existing probe and corpus, retaining raw evidence."""
from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import io
import json
import math
import platform
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from compare import compatibility  # noqa: E402
from generate_cases import HEADER, SAMPLES, SEED, write_csv  # noqa: E402

TOLERANCE = 1e-4
THRESHOLDS = (21, 25, 28, 31, 32)
SENTINEL = -9999.0
SENTINEL_HEX = "c61c3c00"
EXPECTED_COUNTS = {"wbgt": 35_976, "esat": 1_682, "branches": 996, "weather": 64,
                   "fixtures": 5, "thresholds": 15}


def command(*args: str | Path) -> str:
    return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.STDOUT, text=True).strip()


def produce(path: Path, *args: str | Path) -> Path:
    print(f"Collecting {path.name}", flush=True)
    with path.open("w", encoding="ascii") as stream:
        subprocess.run(args, cwd=ROOT, stdout=stream, check=True)
    return path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream)
        return next(rows), list(rows)


def f32(bits: str) -> float:
    return struct.unpack(">f", bytes.fromhex(bits))[0]


def u32(value: float) -> int:
    return struct.unpack(">I", struct.pack(">f", value))[0]


def ordered(bits: str) -> int:
    value = int(bits, 16)
    return 0xFFFFFFFF - value if value >= 0x80000000 else value + 0x80000000


def quantiles(values: list[float] | list[int]) -> dict:
    if not values:
        return {}
    values = sorted(values)
    return {
        f"p{percentile}": values[max(0, math.ceil(len(values) * percentile / 100) - 1)]
        for percentile in (50, 95, 99, 100)
    }


def kind(value: float) -> str:
    if value == SENTINEL:
        return "sentinel"
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "+inf" if value > 0 else "-inf"
    return "finite"


def classify(value: float) -> int | None:
    if kind(value) != "finite":
        return None
    return sum(value >= threshold for threshold in THRESHOLDS)


def compare_outputs(
    reference: Path, candidate: Path, cases: int, mismatches: list[dict],
    label: str, *, skipped: bool = False, exact: bool = False,
    tolerance: float | None = None,
) -> dict:
    header, rows = read(reference)
    other_header, others = read(candidate)
    if header != other_header or len(rows) != cases or len(others) != cases:
        raise ValueError(f"{label}: headers or row counts differ from the contract")
    fields = header[2:] if header[1] == "status" else header[1:]
    start = len(header) - len(fields)
    counts = {field: Counter() for field in fields}
    absolute = {field: [] for field in fields}
    ulps = {field: [] for field in fields}
    statuses = Counter()
    failures = Counter()
    crossings = []
    for left, right in zip(rows, others, strict=True):
        if len(left) != len(header) or len(right) != len(header) or left[0] != right[0]:
            raise ValueError(f"{label}: malformed or out-of-order row {left[0]}")
        row_id = left[0]
        if "status" in header:
            statuses[left[1]] += 1
            if left[1] != right[1]:
                failures["status"] += 1
                mismatches.append(dict(comparison=label, case=row_id, field="status",
                                       reference=left[1], candidate=right[1]))
        for field, want, got in zip(fields, left[start:], right[start:], strict=True):
            if skipped and field == "Tpsy":
                want = SENTINEL_HEX
            a, b = f32(want), f32(got)
            left_kind, right_kind = kind(a), kind(b)
            counts[field]["exact_bits"] += want == got
            counts[field][left_kind] += 1
            reason = None
            if left_kind != right_kind:
                reason = f"{left_kind}_to_{right_kind}"
            elif left_kind == "finite":
                delta = abs(a - b)
                distance = abs(ordered(want) - ordered(got))
                absolute[field].append(delta)
                ulps[field].append(distance)
                if exact and want != got:
                    reason = "bits"
                elif tolerance is not None and delta > tolerance:
                    reason = "tolerance"
                if field == "WBGT" and classify(a) != classify(b):
                    crossings.append(dict(case=row_id, reference=a, candidate=b,
                                          reference_bin=classify(a), candidate_bin=classify(b)))
                if field == "cza_or_radiation" and row_id.startswith("horizon-"):
                    if (a < 0, a < 0.00873) != (b < 0, b < 0.00873):
                        reason = "horizon_branch"
            if reason:
                failures[reason] += 1
            if want != got or reason:
                mismatches.append(dict(comparison=label, case=row_id, field=field,
                                       reference=want, candidate=got, failure=reason))
    return {
        "cases": cases,
        "status_counts": dict(statuses),
        "failures": dict(failures),
        "threshold_crossings": crossings,
        "fields": {
            field: {
                **dict(counts[field]),
                "exact_rate": counts[field]["exact_bits"] / cases,
                "absolute_error": quantiles(absolute[field]),
                "ulp_error": quantiles(ulps[field]),
                "finite_ulp_histogram": dict(sorted(Counter(ulps[field]).items())),
            }
            for field in fields
        },
    }


def write_fixtures(path: Path) -> None:
    fixtures = json.loads((ROOT / "js/tests/fixtures.json").read_text(encoding="utf-8"))
    fixtures["year-1949"] = fixtures["singapore"] | {"year": 1949}
    fixtures["year-2050"] = fixtures["singapore"] | {"year": 2050}
    fields = (
        "year", "month", "day", "hour", "minute", "gmt_offset_hours", "averaging_minutes",
        "latitude_deg_north", "longitude_deg_east", "solar_w_m2", "pressure_hpa",
        "air_temperature_c", "relative_humidity_percent", "wind_speed_m_s",
        "wind_height_m", "vertical_temperature_difference_c", "urban",
    )
    write_csv(path, HEADER, [
        (name, "regression-fixtures", *(row[key] for key in fields))
        for name, row in fixtures.items()
    ])


def validate(native: Path, probes: Path, out: Path) -> bool:
    cases = {
        "wbgt": native / "cases.csv", "esat": native / "esat-cases.csv",
        "weather": native / "weather-cases.csv", "fixtures": out / "fixtures.csv",
        "thresholds": ROOT / "js/tests/thresholds.csv",
    }
    write_fixtures(cases["fixtures"])
    kind_to_probe = {"esat": "esat_probe", "branches": "branch_probe"}
    raw = {}
    original = {}
    platform_outputs = {}
    mismatches = []
    for name, count in EXPECTED_COUNTS.items():
        probe = kind_to_probe.get(name, "probe")
        args = [cases[name]] if name in cases else []
        raw[name] = produce(out / f"{name}-wasm.csv", "node", probes / f"{probe}.cjs", *args)
        platform_outputs[name] = produce(out / f"{name}-native.csv", native / f"lwbgt_{probe}", *args)
        if name in ("wbgt", "esat", "branches"):
            original[name] = produce(out / f"{name}-original.csv", "node",
                                     probes / f"reference-{probe}.cjs", *args)
        if len(read(raw[name])[1]) != count:
            raise ValueError(f"{name}: unexpected corpus size")

    gate_a = {}
    gate_b = {}
    gate_c = {}
    for name, count in EXPECTED_COUNTS.items():
        raw_wasm = raw[name]
        if name in ("esat", "branches"):
            gate_a[name] = compare_outputs(original[name], raw_wasm, count, mismatches,
                                           f"A-{name}", exact=True)
        gate_b[name] = compare_outputs(
            platform_outputs[name], raw_wasm, count, mismatches, f"B-{name}",
            tolerance=None if name in ("branches", "weather") else TOLERANCE,
        )
        if name != "branches":
            for options in ([], ["skip"]) if name != "esat" else ([],):
                label = f"{name}-skip" if options else name
                wrapped = produce(out / f"{label}-js.csv", "node", "js/tests/corpus.mjs",
                                  "esat" if name == "esat" else "wbgt", cases[name], *options)
                gate_c[label] = compare_outputs(
                    raw_wasm, wrapped, count, mismatches, f"C-{label}",
                    skipped=bool(options), exact=True,
                )

    # Reuse the native check's explicit 2 m wind exception and convergence checks.
    compatibility_output = io.StringIO()
    try:
        with contextlib.redirect_stdout(compatibility_output):
            compatibility(str(original["wbgt"]), str(raw["wbgt"]), str(cases["wbgt"]),
                          runner=lambda args: Path(args[0]).read_bytes())
        gate_a["wbgt"] = json.loads(compatibility_output.getvalue())
    except SystemExit as error:
        gate_a["wbgt"] = {"failures": {"comparison": str(error)}}

    marker = "c49a5000"  # The existing harness initializes unwritten output to -1234.5f.
    known = {
        "case-000001": ["0", marker, "422617f6", "41dbf95d", "41d7d92d", "41fe7437", "42a9a58b"],
        "case-000002": ["0", marker, "4201fb26", "4180f97d", "416165ba", "419e726d", "41be3ff7"],
    }
    original_rows = read(original["wbgt"])[1]
    gate_a["knr_known_answers"] = {row[0]: row[1:] == known[row[0]] for row in original_rows[:2]}
    gate_a["legacy_unwritten_2m_rows"] = sum(row[2] == marker for row in original_rows)
    threshold_values = []
    for row in read(platform_outputs["thresholds"])[1]:
        _, threshold, step = row[0].split("-", 2)
        expected = u32(float(threshold)) + int(step)
        threshold_values.append(dict(case=row[0], expected_bits=f"{expected:08x}",
                                     native_bits=row[6], matches=int(row[6], 16) == expected))
    gate_b["threshold_fixture"] = threshold_values

    for name in ("wbgt", "weather"):
        path = produce(out / f"raw-batch-{name}.txt", "node", probes / "batch.cjs", cases[name])
        gate_c[f"raw_batch_{name}"] = path.read_text(encoding="ascii").strip()

    # Weather with nonfinite inputs is characterized separately from the finite platform gate.
    ok = {
        "A": not any(gate_a[name].get("failures") for name in original)
             and all(gate_a["knr_known_answers"].values())
             and gate_a["legacy_unwritten_2m_rows"] == gate_a["wbgt"].get("corrected_2m_wind_cases"),
        "B": not any(gate_b[name]["failures"] for name in EXPECTED_COUNTS if name != "weather")
             and all(row["matches"] for row in threshold_values),
        "C": not any(result["failures"] for result in gate_c.values() if isinstance(result, dict)),
    }
    cache = dict(line.split("=", 1) for line in (native / "CMakeCache.txt").read_text().splitlines()
                 if line.startswith(("CMAKE_C_COMPILER:", "CMAKE_C_FLAGS:", "CMAKE_C_FLAGS_RELEASE:")))
    report = {
        "passed": ok,
        "source_commit": command("git", "rev-parse", "HEAD"),
        "platform": platform.platform(),
        "node": command("node", "--version"),
        "python": platform.python_version(),
        "emscripten": command("emcc", "--version").splitlines()[0],
        "emsdk_pin": (ROOT / "js/scripts/emsdk.env").read_text().splitlines(),
        "wasm_compiler": command("emcc", "-v").splitlines(),
        "native_compiler": command(cache["CMAKE_C_COMPILER:FILEPATH"], "--version").splitlines()[0],
        "native_c_flags": cache["CMAKE_C_FLAGS:STRING"],
        "native_c_flags_release": cache["CMAKE_C_FLAGS_RELEASE:STRING"],
        "native_kernel_options": [
            line.strip() for line in (ROOT / "CMakeLists.txt").read_text().splitlines()
            if "set(LWBGT_FP_OPTIONS -O2" in line or "set(LWBGT_WARNING_OPTIONS -Wall" in line
        ],
        "wasm_flags": (ROOT / "js/scripts/build-wasm.sh").read_text(),
        "seed": SEED, "seeded_samples": SAMPLES,
        "corpus_sha256": {name: digest(path) for name, path in cases.items()},
        "probe_output_sha256": {path.name: digest(path) for path in out.glob("*.csv")},
        "finite_platform_max_absolute_error": TOLERANCE,
        "thresholds_degrees_c": THRESHOLDS,
        "A_reference": gate_a, "B_platform": gate_b, "C_binding": gate_c,
    }
    (out / "numeric.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    with (out / "mismatches.jsonl").open("w", encoding="utf-8") as stream:
        for item in mismatches:
            stream.write(json.dumps(item) + "\n")
    print(f"Numeric gates {ok}. See {out / 'numeric.json'}.")
    return all(ok.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for parameter in ("native", "probes", "out"):
        parser.add_argument(parameter, type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if not validate(args.native, args.probes, args.out):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
