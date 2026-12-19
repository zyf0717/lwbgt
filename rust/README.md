# lwbgt

Compute outdoor wet-bulb globe temperature (WBGT) with the Liljegren model.
Cargo compiles the bundled C11 sources. Building requires Rust 1.85 or later
and a C compiler. No separate lwbgt installation is needed.

```rust
use lwbgt::{Input, Kernel, Options, Phase, calculate, calculate_batch, esat};

let weather = Input {
    year: 2024, month: 4, day: 15, hour: 14, minute: 30,
    gmt_offset_hours: 8, averaging_minutes: 60, urban: 1,
    latitude_deg_north: 1.3521, longitude_deg_east: 103.8198,
    solar_w_m2: 742.0, pressure_hpa: 1008.4,
    air_temperature_c: 32.1, relative_humidity_percent: 68.0,
    wind_speed_m_s: 2.8, wind_height_m: 10.0,
    vertical_temperature_difference_c: -0.4,
};

let result = calculate(&weather);
assert_eq!(result.status, 0);
println!("WBGT = {} °C", result.wbgt_c);

let rows = calculate_batch(&[weather, weather]);
assert_eq!(rows, [result, result]);
println!("Saturation pressure = {} hPa", esat(273.15, Phase::Water));

let options = Options { kernel: Kernel::V2, psychrometric: false };
let row = options.calculate(&weather);
assert_eq!(row.psychrometric_wet_bulb_c, -9999.0);
```

The default v1 kernel accepts years 1950–2049 and computes all outputs.
For v2, both the local date and centered UTC instant must fall in 1950–2099.
Solar-position accuracy after 2049 is unvalidated. Pin the package version
for reproducible v2 analyses while that kernel is under development.

Check each row's `status` before using `wbgt_c`. A status of -1 indicates
solar rejection or a failed globe or natural wet-bulb solve. Unavailable
fields are -9999. Skipping or failing the psychrometric solve leaves WBGT
and its status unchanged. Use `Options::calculate_batch_into` to reuse an
output slice of the same length as the input.

See the [input guide](https://github.com/zyf0717/lwbgt/blob/main/docs/INPUTS.md)
and [native contract](https://github.com/zyf0717/lwbgt/blob/main/docs/ABI.md)
for units, timestamps and failure behavior.

## License

Project code is licensed under Apache-2.0 (`LICENSE`). The modified kernel
is distributed under the terms in `src/LicenseRef-UChicago-Argonne-WBGT-1.1.txt`.
See also `NOTICE`.

This product includes software produced by UChicago Argonne, LLC
under Contract No. DE-AC02-06CH11357 with the Department of Energy.
