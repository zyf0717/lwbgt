# v1.6.0 release verification

The first [Rust crate](../rust/README.md) builds the shared C sources with
Cargo. It supports both kernels, scalar and batch calls, reusable output
slices, the optional psychrometric solve, and `esat`.

The opt-in v2 kernel uses bracketed secant steps with bisection fallback
for the globe and both wet-bulb temperatures. Native batch throughput
roughly doubled on the [synthetic corpus](../benchmarks/README.md#v2-solver-comparison).

## Compatibility

- v1 remains the default. Results for valid inputs, the public C entry
  points, ABI v1 layouts and `liblwbgt.so.0` SONAME carry forward. GMT
  conversion now avoids signed integer overflow for extreme offsets.
- v2 is under development. Record the package version when reproducing
  results. Small temperature changes can affect comparisons near a cutoff.
- R reports an out-of-range v2 UTC midpoint as invalid input (status 2).
  The supported range remains 1950–2099 for both local and centered UTC dates.

## Local verification

On Linux x86_64, the shared version and R source checks passed.

- GCC 15.2.0 and Clang 21.1.8 each passed all 16 native tests and reproduced
  the v1 baseline hashes. Swift 6.2.4 passed all five consumer tests,
  including the full v1 corpus comparison.
- Rust 1.85.0 and 1.100.1 passed the API tests and documentation example.
  Rust matched the native v1 probe bit for bit on 35,976 reference rows
  and 64 invalid-weather rows. The crate passed `cargo publish --dry-run --locked`
  and built in a separate Cargo project.
- GCC, Clang and Emscripten 4.0.20 produced identical v2 output bytes in
  both psychrometric modes on the 35,976-row corpus, 50,000 additional
  seeded rows and 64 invalid-weather rows. Across the two finite datasets,
  statuses and component validity matched v1.5.0. The largest absolute
  WBGT change on paired successes was 0.00003815 °C.
- The Python source distribution and the wheel built from it passed the
  archive checks. The installed wheel passed 22 tests without NumPy and
  all 25 with NumPy.
- The R source package passed `R CMD check`, including the PDF manual.
- Two npm builds produced byte-identical tarballs. All eight JS tests,
  the three numerical checks and the installed Node, Chromium, Firefox and
  WebKit consumers passed.

## Release checks

Follow [RELEASING.md](../docs/RELEASING.md) for PR and post-merge CI,
tagging, registry checks and publication. [BASELINE.md](BASELINE.md)
records the v1 oracle and corpus provenance.
[RELEASE-1.5.0.md](RELEASE-1.5.0.md) records the previous release verification.
