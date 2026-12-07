# v1.4.0 release verification

This release adds the optional Python NumPy batch API, which packs broadcastable
columns for the existing C batch function and returns a structured array. See
the [NumPy benchmark](../docs/COMPATIBILITY.md#python-numpy-batch) for bitwise
comparison and performance measurements in both psychrometric modes.

## Compatibility

- The C kernel, ABI v1 layouts, and `liblwbgt.so.0` SONAME are carried forward.
- The base Python installation uses the standard library. Install
  `lwbgt[numpy]` for the array API.
- R and npm carry updated package metadata and documentation.

## Local verification

- Shared version and vendored R source checks passed.
- All 15 native CTests and four SwiftPM consumer tests passed.
- The Python source archive and source-built wheel passed distribution checks.
  The base wheel passed 21 tests, and the wheel with NumPy passed all 24.
- The R source package passed `R CMD check --no-manual`.
- Two npm builds produced identical tarballs. All seven unit tests passed,
  and a clean Node 24 install passed the ESM and CommonJS smoke tests.

## Release checks

- Verify synchronized C, Python, R, SwiftPM and npm metadata with
  `python3 tests/check_versions.py --npm` and check the vendored R sources.
- Require the release PR and post-merge CI to pass. Check native C/Swift,
  Python, R and npm artifacts before tagging.
- Verify both the base Python wheel and its NumPy extra in clean environments.
- Follow [RELEASING.md](../docs/RELEASING.md) for artifact validation,
  publication, and registry smoke tests.

The shared numerical corpus retains its original provenance in
[BASELINE.md](BASELINE.md). See [RELEASE-1.3.0.md](RELEASE-1.3.0.md)
for the previous release verification.
