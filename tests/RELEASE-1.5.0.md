# v1.5.0 release verification

This release adds an opt-in v2 kernel to C, SwiftPM, Python, R, and JavaScript.
v2 fixes Gregorian UTC centering, nighttime wind scaling, and the latent heat
fit. It also uses bracketed temperature solves that support 0% relative
humidity. The [benchmark results](../benchmarks/README.md#opt-in-v2-kernel)
record throughput and convergence on the shared synthetic corpus.

## Compatibility

- v1 is the default. The C v1 entry points, ABI v1 layouts, and
  `liblwbgt.so.0` SONAME carry forward.
- v2 accepts local dates and UTC midpoints in 1950–2099. Solar-position
  accuracy for 2050–2099 is unvalidated.

## Local verification

- All 16 native CTests and five SwiftPM consumer tests passed, including the v1
  corpus comparison and v2 regressions.
- The Python sdist and source-built wheel passed distribution checks. The base
  wheel passed 22 tests with the NumPy suite skipped. All 25 tests passed with
  NumPy installed.
- The R source package passed `R CMD check --no-manual`.
- Two npm builds produced identical tarballs. All eight JS tests and the
  installed Node, Chromium, Firefox, and WebKit consumers passed.

## Release checks

- Verify synchronized metadata with `python3 tests/check_versions.py --npm`
  and synchronized R sources with `python3 tests/check_r_sources.py`.
- Run the full v1 oracle comparison and the v2 regression tests.
- Check native and SwiftPM consumers, the installed Python wheel with and
  without NumPy, the R source archive, and the packed npm module.
- Follow [RELEASING.md](../docs/RELEASING.md) for CI, Trusted Publishing, and
  registry checks before tagging.

[BASELINE.md](BASELINE.md) records the v1 corpus and oracle provenance.
[RELEASE-1.4.0.md](RELEASE-1.4.0.md) records the previous release verification.
