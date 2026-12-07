# Compatibility and performance

The v1 calculation remains the default throughout 1.x. Changes to defined
valid-input numerical results require explicit versioned APIs, with v1 still
available. Package versions and FFI ABI versions are independent.

## Numerical comparison

Under matched compiler and floating-point settings, 35,976 WBGT cases match
the retained original C bit for bit for `Tg`, `Tnwb`, `Tpsy`, WBGT, and `esat`.
Estimated wind also matches except for direct scalar calls at 2 m: the
original left that output unwritten; `lwbgt` writes the supplied speed rounded
to `float`. Batch and R callers already initialized that output.

The suite covers every supported year, targeted branches, and 10,000 seeded
inputs. Separate tests cover 1,682 water/ice `esat` cases and 996 internal
branch diagnostics. [tests/BASELINE.md](../tests/BASELINE.md) records ranges,
seeds, convergence counts, hashes, and reproduction commands.

These are sampled checks, not an all-input or all-platform guarantee.
Non-finite weather inputs have separate API consistency tests; their outputs
can differ from the original. See [DEVIATIONS.md](DEVIATIONS.md). The original
1950–2049 year guard and original date arithmetic are retained.

### WebAssembly and JavaScript

With Emscripten 4.0.20 targeting wasm32, the retained and optimized C
probes agree on all defined finite outputs and statuses in the reference
corpus, with the documented correction for the original's unwritten
2 m wind output. On the sampled Linux x86-64 GCC 15.2.0 build, the optimized
native and WASM probes matched bit for bit across the finite corpus and
both `esat` phases. All 996 branch diagnostics and 15 float32 WBGT
threshold probes agreed. The JS API reproduced the raw WASM outputs
at float32 precision, including the flagged psychrometric skip and
per-row failure outputs.

The proposed release gate for finite output differences is a maximum absolute
error of 1e-4 °C, 1e-4 m/s or 1e-4 hPa, with matching status and sentinel
classification. The measured maximum was zero on this build.
[JS validation](../js/VALIDATION.md) records the checks, tested platforms and
reproduction commands.

## Performance

Throughput comparisons use the same 35,976-row corpus at 1× and 10×:
35,976 and 359,760 scalar calls per measured run. All rows are timed,
including convergence failures. The current kernel measured about
1.45–1.67× throughput on GCC 13.3.0 across CPUs 0 and 12. Results
depend on hardware, compiler, and workload; these synthetic inputs are not
observed weather.

[benchmarks/README.md](../benchmarks/README.md) records the method and results.
[ABI.md](ABI.md) defines the public layouts, symbols, and API guarantees.

### Python NumPy batch

Both Python batch APIs were timed from the same preloaded NumPy columns for
the 35,976-row synthetic corpus. The record API timing includes building
`Input` records and returning `Result` objects. The NumPy API timing includes
packing the columns and returning a structured array. Each path makes one
call to the same C batch function. Status and all five numeric outputs matched
bit for bit in both modes. [Benchmark corpus](../tests/BASELINE.md)

Times are medians of five runs per path and mode on Linux x86-64, pinned to
CPU 0 of an Intel Core i9-13900HK, with CPython 3.14.7, NumPy 2.5.5, and a
GCC 15.2.0 build.

| Psychrometric wet-bulb | Record API | NumPy API | Speedup |
|---|---:|---:|---:|
| Enabled | 401.2 ms | 212.6 ms | 1.89× |
| Skipped | 321.2 ms | 135.6 ms | 2.37× |

Peak traced memory fell from 40.1 MiB with the record API to 4.4 MiB with
the NumPy API, an 89% reduction in both modes. These are medians of three
`tracemalloc` runs per path and mode, measured after loading the input
columns and warming up each path. The results were still live when the
peak was read.
