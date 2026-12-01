# lwbgt for JavaScript and TypeScript

`lwbgt` computes outdoor wet-bulb globe temperature with the Liljegren C
kernel compiled to WebAssembly. The package includes the WASM and TypeScript
declarations. It has zero runtime npm dependencies.

## Install and calculate

```sh
npm install lwbgt
```

```ts
import { createLWBGT, type Input, type Result } from 'lwbgt';

const lwbgt = await createLWBGT();
const weather: Input = {
  year: 2024, month: 4, day: 15, hour: 14, minute: 30,
  gmt_offset_hours: 8, averaging_minutes: 60, urban: 1,
  latitude_deg_north: 1.3521, longitude_deg_east: 103.8198,
  solar_w_m2: 742, pressure_hpa: 1008.4,
  air_temperature_c: 32.1, relative_humidity_percent: 68,
  wind_speed_m_s: 2.8, wind_height_m: 10,
  vertical_temperature_difference_c: -0.4,
};
const result: Result = lwbgt.calculate(weather);
console.log(result.status, result.wbgt_c);
const results = lwbgt.calculate_batch([weather, weather]);
const pressure_hpa = lwbgt.esat(273.15, 0);
const wbgtOnly = lwbgt.calculate(weather, { psychrometric: false });
```

`createLWBGT()` asynchronously initializes an independent instance. Reuse it
for synchronous calculations. The named exports `version` and `abiVersion`
identify the package and v1 FFI layout.

Every `Input` field is required. Use local standard time with an integer
GMT offset in hours. The kernel centers observations by half the averaging
interval. Use month `0` for day-of-year dates. `urban` is `0` for rural and
`1` for urban wind scaling. The field names specify units. `esat` takes
kelvin and returns hPa for water (phase `0`) or ice (phase `1`).
See the [input guide](https://github.com/zyf0717/lwbgt/blob/main/docs/INPUTS.md)
and [ABI](https://github.com/zyf0717/lwbgt/blob/main/docs/ABI.md).

## Results and errors

| Result field | Meaning |
|---|---|
| `status` | Native status, `0` for success or `-1` for solar rejection or required solver failure |
| `estimated_wind_speed_m_s` | Effective wind speed at 2 m |
| `globe_temperature_c` | Globe temperature |
| `natural_wet_bulb_c` | Natural wet-bulb temperature |
| `psychrometric_wet_bulb_c` | Independent psychrometric wet-bulb temperature |
| `wbgt_c` | Outdoor WBGT |

Each result is an independent record. All five outputs retain native
binary32 precision, as JS numbers. A failed or skipped component can be
`-9999`. A solar rejection, such as a year outside 1950–2049, returns
status `-1` and five sentinel values. Solver failures can retain valid
components. The default `psychrometric: true` includes the independent
solve, which can fail even when status is `0`. Set it to `false` to skip
that solve and receive `-9999` for its field. Check the status and the
components your application consumes.

JS validates argument shape and ABI representation. Missing fields,
non-number inputs, non-int32 integer fields, invalid `urban`/phase
values and malformed options throw `TypeError`. An `hour - gmt_offset_hours`
difference outside int32 throws `RangeError` because the C time arithmetic
uses signed int. NaN and infinities in double fields, including `esat`
temperature, reach the C implementation. WASM platforms can differ in
NaN payloads and in math-library behavior. The [compatibility
report](https://github.com/zyf0717/lwbgt/blob/main/docs/COMPATIBILITY.md)
records the scope of the numerical comparisons.

`calculate_batch` accepts a regular array (including readonly arrays in
TypeScript), preserves row order and returns `[]` for an empty array.
The limit is 1,000,000 rows per call. Internally each call reuses one WASM
buffer across chunks of up to 4,096 rows, with one bounded JS staging buffer. A size limit or failed allocation
throws `RangeError`. The whole call is synchronous and blocks its thread.

## Runtime support

| Runtime | Entry point |
|---|---|
| Node.js 22 and 24 | Native ESM or dynamic `import('lwbgt')` from CommonJS |
| Modern Chromium, Firefox and WebKit | ESM via a browser bundler such as Vite |
| Browser Web Workers | The same import from a module worker |

WASM initializes from bytes embedded in the ESM glue, with no fetch at
initialization and no Node polyfills in browser builds. Runtime JS is about
55 kB with the embedded WASM (about 29 kB gzip). Sites with a strict
Content Security Policy need to authorize WebAssembly compilation with
`'wasm-unsafe-eval'` in `script-src` where required. Allow the worker
module through `worker-src` and apply the WASM policy to its response as
needed. A policy with `connect-src 'none'` works for the package. Node's
`require()`, React Native/Hermes, Deno, Bun, edge runtimes and WASM threads
are outside the initial support matrix.

For a large workload, use a dedicated module worker. The page can create one
with Vite and send its own rows.

```ts
const worker = new Worker(new URL('./wbgt.worker.ts', import.meta.url), { type: 'module' });
worker.onmessage = ({ data }) => console.log(data);
worker.postMessage([weather]);
```

```ts
// wbgt.worker.ts
import { createLWBGT, type Input } from 'lwbgt';

const lwbgt = createLWBGT();
self.onmessage = async ({ data }: MessageEvent<Input[]>) => {
  self.postMessage((await lwbgt).calculate_batch(data));
};
```

## Licence and citation

The archive includes the project's Apache 2.0 terms and `NOTICE`, the
full UChicago Argonne WBGT licence, and notices for the embedded Emscripten
runtime, musl/libm, compiler-rt and dlmalloc. See `LICENSES/` in the
tarball and the [validation and licence inventory](https://github.com/zyf0717/lwbgt/blob/main/js/VALIDATION.md).

Cite Liljegren et al. (2008), *Modeling the Wet Bulb Globe Temperature Using
Standard Meteorological Measurements*, and the software release as
described in [CITATION.cff](https://github.com/zyf0717/lwbgt/blob/main/CITATION.cff).
