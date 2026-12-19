# lwbgt — Outdoor WBGT calculator for JavaScript and TypeScript

`lwbgt` calculates outdoor wet bulb globe temperature (WBGT), an environmental
heat stress index, from weather observations. The npm package runs the
Liljegren model in Node.js and modern browsers using a C kernel compiled to
WebAssembly (WASM). It ships TypeScript declarations and has zero runtime
dependencies.

## Install and calculate WBGT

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
for synchronous calls to `calculate()` for one weather record or
`calculate_batch()` for a series of records. The named exports `version` and
`abiVersion` identify the package and v1 FFI layout.

## Inputs and results

All `Input` fields are required. Weather inputs include air temperature (°C),
relative humidity (%), wind speed (m/s) and measurement height (m), solar
radiation (W/m²), station pressure (hPa), and vertical temperature difference
(°C). Also supply the observation's date and time, latitude and longitude,
averaging interval, and urban or rural setting.

Timestamps use local standard time with an integer GMT offset. The kernel
centers the interval by half of `averaging_minutes`. `esat()` takes kelvin
and returns saturation vapor pressure in hPa over water (`0`) or ice (`1`).
For units and conventions, see the
[input guide](https://github.com/zyf0717/lwbgt/blob/main/docs/INPUTS.md) and
[ABI field tables](https://github.com/zyf0717/lwbgt/blob/main/docs/ABI.md).

Use `{ kernel: "v2" }` to opt in to the corrected kernel. v2 is under
development and its numerical results can change between releases.
Both the local date and UTC midpoint must be in 1950–2099. Solar-position
accuracy for 2050–2099 is unvalidated. The default is `"v1"`.

Each calculation returns fresh records with the native `status` and five
binary32 outputs.

| `Result` field | Meaning | Unit |
|---|---|---|
| `wbgt_c` | Outdoor wet bulb globe temperature (WBGT) | °C |
| `globe_temperature_c` | Globe temperature | °C |
| `natural_wet_bulb_c` | Natural wet bulb temperature | °C |
| `psychrometric_wet_bulb_c` | Psychrometric wet bulb temperature | °C |
| `estimated_wind_speed_m_s` | Estimated wind speed at 2 m | m/s |

Status `0` means WBGT converged. Status `-1` can still include valid
components. Solar rejection, including unsupported years,
sets all five outputs to `-9999`. The independent psychrometric solve can
return `-9999` even with status `0`. Set `psychrometric: false` to skip it.

Malformed inputs, options and `esat` phases throw `TypeError`. The C kernel
receives NaN and infinities in double fields. An out-of-int32
`hour - gmt_offset_hours` difference, oversized batch or allocation failure
throws `RangeError`.

Batches preserve order, return `[]` for empty arrays, and accept up to
1,000,000 rows. The wrapper reuses buffers in chunks of up to 4,096 rows.
Calls run synchronously on the current thread. WebAssembly execution is single-threaded.

## Runtime support

| Runtime | Entry point |
|---|---|
| Node.js 22 and 24 | Native ESM or dynamic `import('lwbgt')` from CommonJS |
| Modern Chromium, Firefox and WebKit | ESM via a browser bundler such as Vite |
| Browser Web Workers | The same import from a module worker |

The embedded bundle is about 56 kB (29 kB gzip) and initializes without a
fetch or Node polyfills. Under a strict CSP, allow `'wasm-unsafe-eval'` in
`script-src` where required. Allow the worker module through `worker-src`
and apply the WASM policy to its response. The package works with
`connect-src 'none'`.

Use a dedicated module worker for large batches.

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

The archive includes the project's Apache 2.0 licence, `NOTICE` and
third-party terms in `LICENSES/`. See the
[validation report and licence inventory](https://github.com/zyf0717/lwbgt/blob/main/js/VALIDATION.md).

Cite Liljegren et al. (2008), *Modeling the Wet Bulb Globe Temperature Using
Standard Meteorological Measurements*, and the software release as
described in [CITATION.cff](https://github.com/zyf0717/lwbgt/blob/main/CITATION.cff).
