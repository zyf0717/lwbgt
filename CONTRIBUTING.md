# Contributing

Keep changes small, readable, and scientifically justified. Explain the problem,
resulting behavior, and validation. Record units, timestamp conventions,
numerical assumptions, and data provenance where relevant.

## Commits

Use Conventional Commits: `<type>[optional scope]: <description>`.
Common types are `fix`, `feat`, `test`, `perf`, `docs`, `refactor`, `ci`, and
`chore`. Keep each commit focused and use a short imperative description:

```text
test(numerics): cover adjacent float wind thresholds
docs: explain oracle comparison limits
```

Describe rationale and validation in the body when needed. Mark breaking
changes with `!` or a `BREAKING CHANGE:` footer and follow the
[ABI contract](docs/ABI.md).

## Numerical changes

Preserve the v1 calculation, native floating-point flags, intermediate rounding,
and [compatibility policy](docs/COMPATIBILITY.md). Do not edit the retained
oracle, `upstream/wbgt.c.original`.

Add regression cases and compare statuses and output bits in matched builds.
While v2 is under development, quantify numerical differences from the
previous v2 kernel and check component validity and threshold crossings.
Rejected solar and non-finite weather inputs need separate API checks; see
[tests/BASELINE.md](tests/BASELINE.md). Extend the shared corpus in
`tests/generate_cases.py` and refresh `tests/baseline.json`. Rerun throughput
measurements when the corpus changes. Keep the R copies of the shared
kernel sources and headers byte-identical to their canonical sources.

## CI

| Workflow | Role |
|---|---|
| [CI](.github/workflows/ci.yml) | Runs the validation workflows on PRs, after merges, and on manual dispatch |
| [Native checks](.github/workflows/native.yml) | Reusable C/C++, Rust, and SwiftPM build, numerical, ABI, and installation checks |
| [Python package](.github/workflows/python.yml) | Reusable wheel, source-distribution, and installed-package checks |
| [R package](.github/workflows/r.yml) | Reusable compiler/platform and R-release/R-devel package checks |
| [WebAssembly and npm](.github/workflows/wasm.yml) | Reproducible package builds, numerical comparisons, and installed Node and browser consumers |
| [PyPI release](.github/workflows/pypi-release.yml) | Tag-triggered release checks, TestPyPI verification, and PyPI publication |
| [npm release](.github/workflows/npm-release.yml) | Tag-triggered npm validation and publication |
| [crates.io release](.github/workflows/crates-io-release.yml) | Tag-triggered Cargo package tests, publication, and registry verification |
| [GitHub Release](.github/workflows/release.yml) | Publishes release notes and assets after all three registries succeed |

**CI** runs native, Rust, Swift, Python, R, and WebAssembly checks when a PR targeting `main`
is opened, updated with new commits, or reopened, and again after it is merged.
PR checks test GitHub's merge ref; the post-merge run tests the merged commit.
Closing a PR without merging skips all validation jobs. Direct branch pushes,
including pushes to `main`, do not trigger validation unless they update an
open PR targeting `main`.

To validate a selected branch manually, use **Actions → CI → Run workflow**.
Manual runs test the selected commit. Review the tested commit and results in
Actions before merging. A new run cancels older validation for the same PR or
manually selected branch.

Validation does not write commits or publish. See [RELEASING.md](docs/RELEASING.md)
for release preparation and tag-triggered publication.

The Linux Clang / R-devel job selects its compiler through
[Makevars.clang](.github/r/Makevars.clang), using `R_MAKEVARS_USER`.

```sh
python3 tests/check_versions.py
python3 tests/check_r_sources.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

For Python changes, build and install a wheel in a clean environment, then run
`python -m unittest discover -s tests/python -v`. For R changes, run
`R CMD build r` and `R CMD check` on the archive. For Rust changes, run
`cargo fmt --check`, `cargo clippy --locked --all-targets -- -D warnings`,
and `cargo test --locked`. Verify the crate with `cargo package --locked`
from a clean checkout.

For C interface or packaging changes, compare the Rust and SwiftPM
bindings with the native build above.

```sh
build/lwbgt_probe build/cases.csv > build/native-expected.csv
export LWBGT_CASES="$PWD/build/cases.csv"
export LWBGT_EXPECTED="$PWD/build/native-expected.csv"
cargo test --locked --release -- --include-ignored
swift test --package-path tests/swiftpm -c release -Xcc -march=native
```

Performance claims require the [benchmark method](benchmarks/README.md).
Windows CI also tests an opt-in MSVC build (`LWBGT_EXPERIMENTAL_MSVC=ON`) and
uploads cross-compiler numerical reports. Finite values must match exactly;
NaN payload differences are allowed. Inspect those reports before claiming
compatibility beyond the tested corpus and platform.
Report the compiler/platform and any checks you could not run in the PR.
Follow [RELEASING.md](docs/RELEASING.md) for publication.
