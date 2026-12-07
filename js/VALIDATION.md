# WebAssembly and npm validation

## Results

The initial validation used the v1.2.1 source version and ABI v1, on Linux
x86-64 with Emscripten 4.0.20 and GCC 15.2.0. See the
[v1.3.0 release verification](../tests/RELEASE-1.3.0.md) for the release checks.

| Gate | Coverage | Result |
|---|---|---|
| A | 35,976 WBGT rows, 1,682 water/ice `esat` cases and 996 branch diagnostics | Exact finite float32 and status agreement, with 4,775 documented corrections to the retained scalar's unwritten 2 m wind output. |
| B | Same corpus plus 15 threshold cases, 5 regression fixtures and 64 invalid-weather rows | 100% exact output-field match locally. Maximum and p50, p95 and p99 absolute/ULP differences were zero for every compared finite field. WBGT statuses were 32,900 successes and 3,076 failures in the main corpus. Statuses and sentinels agreed. |
| C | Full WBGT and invalid-weather corpora, thresholds, the Singapore day/night, solver failure and invalid-year fixtures, and both `esat` phases | JS matches the raw WASM finite bits and nonfinite classes. Scalar and batch order and skip flags agree. Allocation tests exercise growth, cleanup, independent heaps, repeated calls and growth during a nested call. |
| D | Fresh tarball installs, TypeScript NodeNext/Bundler, Vite production and module workers | Node 22/24, Chromium, Firefox and WebKit smoke tests. Browser initialization uses embedded bytes under `connect-src 'none'`. |
| E | CTest, Python built wheel/sdist, R package check, SwiftPM consumer and Julia integration | 15 CTest and 21 Python tests, R check, 4 SwiftPM tests, and Julia unit/corpus tests passed. Julia uses its independently released JLL. |

The retained K&R translation unit builds in GNU89 with the original text and
a renamed demo entry point. The typed C harness passes promoted double
arguments on wasm32. The linker treats signature warnings as errors, and
two existing known-answer rows independently check the oracle's output
against fixed float32 bits. The test build includes the retained original.
The package links the optimized C11 sources and SDK runtime.

The fixed threshold probes start with the Singapore night fixture and vary
humidity and air temperature to give native WBGT at 21, 25, 28, 31 and
32 °C and each adjacent float32. There were no classification crossings
using `>=` at each threshold and no observed changes in the targeted solar
or wind-stability diagnostics. These comparisons cover sampled inputs and
compilers. The per-field stats and any raw differences are CI artifacts.
Nonfinite classes are compared at the JS boundary. NaN payloads can vary
by platform.

## Reproduce

Install the SDK pinned in [emsdk.env](scripts/emsdk.env) and source its
`emsdk_env.sh`. On Linux with Node 22 or 24, Python 3, CMake and a C compiler,
run from the repository root:

```sh
python3 tests/check_versions.py --npm
npm ci --prefix js --ignore-scripts
bash js/scripts/pack.sh build/npm-tarball
npm test --prefix js
cmake -S . -B build/native-wasm-check -DCMAKE_BUILD_TYPE=Release
cmake --build build/native-wasm-check --parallel
ctest --test-dir build/native-wasm-check --output-on-failure
bash js/scripts/build-wasm.sh probes build/wasm-probes
python3 js/scripts/validate.py build/native-wasm-check build/wasm-probes build/npm-validation/numeric
bash js/scripts/consumer.sh build/npm-tarball/*.tgz node
(cd js && npx --no-install playwright install --with-deps chromium firefox webkit)
bash js/scripts/consumer.sh build/npm-tarball/*.tgz browser
bash js/scripts/benchmark.sh build/native-wasm-check/cases.csv \
  build/native-wasm-check/lwbgt_benchmark build/npm-validation/benchmarks \
  build/npm-validation/numeric/fixtures.csv
```

Repeat the Node check with Node 22 and 24. The WASM build pins the SDK checkout
and checks the compiler revision. Kernel flags are `-std=c11 -O2
-fno-fast-math -ffp-contract=off -fno-strict-aliasing -Wall -Wextra -Werror`.
The test-only probes reuse those numerical flags. The shared corpus uses
seed 20261001 and 10,000 seeded cases. `numeric.json` records the source
commit, compilers, versions, flags, corpus and output hashes, distributions,
and thresholds. The same directory retains raw CSV and `mismatches.jsonl`.

`pack.sh` builds and packs twice with identical inputs and checks the raw
tarball bytes. The local archive was reproducible. The `npm-tarball` CI
artifact includes the checksum, licence audit, binary import/export inventory
and linker map. Numerical and consumer reports have their own artifacts.
The Node 24 consumer job also runs the browser checks.
The browser test intercepts requests and allows only the built page and
scripts. It verifies a 4,097-row batch in a module worker with a strict CSP.

## Size and performance

The test archive is about 59 kB compressed and 140 kB unpacked, including
notices. Runtime ESM totals about 56 kB with the embedded 33.5 kB WASM,
or about 29 kB gzip. A Vite consumer that includes a page and module worker
typically ships a separate copy in each entry point. See `package-audit.json`
for exact sizes and hashes.

On an Intel Core i9-13900HK Linux x86-64 host pinned to CPU 0, median
Node 24.23.0 import and initialization times were 1.29 ms and 2.84 ms.
The Singapore scalar took 5.60 µs per row in JS and 3.55 µs in native C.
For JS, the table reports medians across three process runs, each with
five warm samples. Native timings use the scalar benchmark on the same
corpus prefixes.

| Rows | JS median | JS rows/s | Native rows/s | WASM linear memory |
|---:|---:|---:|---:|---:|
| 1,000 | 9.09 ms | 110,026 | 196,584 | 256 KiB |
| 10,000 | 68.65 ms | 145,666 | 197,659 | 640 KiB |
| 35,976 | 283.42 ms | 126,937 | 171,516 | 640 KiB |

The package uses the pinned SDK's default allocator, dlmalloc. In the same
batch sequence, emmalloc saved 2,061 bytes of gzipped runtime code and used
768 KiB of linear memory at the largest batch. Both allocators started at
128 KiB and reused their heaps on repeated calls. The benchmark reports
process RSS separately. JS RSS includes Node, source rows and result objects.
Native RSS is peak RSS of the standalone C benchmark.
Rates depend on the hardware, runtime and input cohort.

## Licensing inventory

| Archive file | Material |
|---|---|
| `LICENSE`, `NOTICE`, `CITATION.cff` | Apache 2.0 project licence, attribution and citation |
| `LICENSES/LicenseRef-UChicago-Argonne-WBGT-1.1.txt` | Full UChicago Argonne WBGT terms for the kernel |
| `LICENSES/Emscripten.txt`, `LICENSES/Emscripten-AUTHORS.txt` | Emscripten JS glue and runtime, MIT or University of Illinois/NCSA terms and credits |
| `LICENSES/musl.txt`, `LICENSES/musl-libm.txt` | Linked musl libc and libm, including per-source Arm, SunPro and SunSoft notices |
| `LICENSES/compiler-rt.txt` | Linked SDK stack support, LLVM compiler-rt licence |
| `LICENSES/dlmalloc.txt` | Allocator public-domain notice and CC0 reference |

The link map accounts for `libc.a`, `libcompiler_rt.a` and `libdlmalloc.a`.
The audit inspects the embedded bytes actually instantiated by the packaged
JS and checks archive contents and runtime dependencies. Maintainer tools,
native test probes and browser test dependencies stay in the repository.
