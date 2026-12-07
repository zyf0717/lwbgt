# v1.3.0 release verification

Prepared on 2026-12-01. This release adds the JavaScript and TypeScript
binding for Node.js, browsers and module workers. It packages the existing
C11 kernel as embedded WebAssembly with ABI v1. The
[binding validation report](../js/VALIDATION.md) describes numerical coverage,
consumer checks and licensing.

## Local verification

- All 15 native CTests and four SwiftPM tests passed, including the WBGT corpus.
- The Python source archive and source-built wheel passed distribution checks.
  All 21 tests passed with the installed wheel. The R source package check
  finished with `Status: OK`.
- Two npm builds produced an identical tarball with the same embedded WASM hash
  as the initial binding. Numerical gates A–C and all seven unit tests passed.
  Clean installs passed on Node 22 and 24, with TypeScript, Vite and module
  workers verified in Chromium, Firefox and WebKit.

## Release checks

- Verify synchronized C, Python, R, SwiftPM and npm metadata with
  `python3 tests/check_versions.py --npm` and check the vendored R sources.
- Require the release PR and post-merge CI to pass. Check native C/Swift,
  Python, R and npm artifacts before tagging.
- On the approved annotated tag, verify the Python/TestPyPI and R artifacts
  and the reproducible npm tarball. Compare the npm WASM hash with the
  validated binding build.
- Follow [RELEASING.md](../docs/RELEASING.md) for publication and registry
  smoke tests. The first npm release requires package registration and
  Trusted Publishing setup.

The shared numerical corpus retains its original provenance in
[BASELINE.md](BASELINE.md). See [RELEASE-1.2.1.md](RELEASE-1.2.1.md)
for the previous release verification.
