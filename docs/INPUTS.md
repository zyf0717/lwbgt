# Input sourcing and fallback assumptions

`lwbgt` does not supply defaults. Callers must record any fallback as part of
their application policy.

| Input | Recommendation when unavailable |
|---|---|
| Date, time, GMT offset, latitude, longitude | No fallback; derive them from the observation and site metadata. |
| `averaging_minutes` | Use the source observation interval; use `0` only for instantaneous or already centered observations. |
| `solar_w_m2` | Use `0` only when the time and location confirm nighttime; there is no general daytime fallback. |
| `pressure_hpa` | Prefer an elevation-derived station-pressure estimate. Use `1013.25` only as an explicit sea-level screening assumption. |
| `air_temperature_c`, `relative_humidity_percent`, `wind_speed_m_s` | No general fallback; these directly control the result. Humidity may instead be derived from suitable source observations such as dew point. |
| `wind_height_m` | Use instrument metadata. Use `10` only when the source specifies a 10 m wind measurement. |
| `vertical_temperature_difference_c` | Use `1` to assume a nighttime inversion. Only `< 0` versus `>= 0` matters. At heights other than 2 m, it can affect rural nighttime scaling below 2.5 m/s and v2 urban nighttime scaling from 2.0 to below 2.5 m/s. |
| `urban` | Use `0` for rural or `1` for urban based on the site. If unknown, evaluate both and retain the higher WBGT for screening; neither value is always conservative. The input is ignored at 2 m. |

Examples demonstrate complete inputs; their values are not universal defaults.

## Batch calculation from pandas or Polars

Install the [NumPy extra](../README.md#numpy-arrays) and either pandas or Polars.
This example uses one station and minute-aligned UTC timestamps marking the end
of 30-minute observations. The solver subtracts half of `averaging_minutes` to
evaluate solar position at the midpoint. Pass `0` for instantaneous or already
centered observations. Normalize timestamps to UTC using the source timezone
before deriving the calendar fields. [Timestamp contract](ABI.md#scalar-calls)

Export each weather column with `Series.to_numpy()`. Whole-frame conversion can
promote mixed numeric columns to a common dtype. Resolve missing integer fields
before export, since nulls can turn an integer column into a float or object
array. The example drops rows with missing required observations. Use the field
names and units in the [input contract](ABI.md#lwbgt_input_v1).

Run this common setup, then run the block for your DataFrame library.

```python
import numpy as np

from lwbgt.numpy import calculate_batch

data = {
    "timestamp_utc": np.array(
        ["2024-04-15T06:30", "2024-04-15T07:00", "2024-04-15T07:30"],
        dtype="datetime64[ms]",
    ),
    "solar_w_m2": [742.0, 760.0, 765.0],
    "pressure_hpa": [1008.4, 1008.3, 1008.2],
    "air_temperature_c": [32.1, 32.6, None],
    "relative_humidity_percent": [68.0, 66.0, 65.0],
    "wind_speed_m_s": [2.8, 3.0, 3.1],
}
weather_fields = (
    "solar_w_m2", "pressure_hpa", "air_temperature_c",
    "relative_humidity_percent", "wind_speed_m_s",
)
required = ["timestamp_utc", *weather_fields]


def calculate_station(frame):
    time = frame["timestamp_utc"].to_numpy().astype("datetime64[m]")
    date = time.astype("datetime64[D]")
    month = date.astype("datetime64[M]")
    minutes = (time - date).astype(np.int64)
    weather = {name: frame[name].to_numpy() for name in weather_fields}
    return calculate_batch(
        year=date.astype("datetime64[Y]").astype(np.int64) + 1970,
        month=month.astype(np.int64) % 12 + 1,
        day=(date - month.astype("datetime64[D]")).astype(np.int64) + 1,
        hour=minutes // 60,
        minute=minutes % 60,
        gmt_offset_hours=0,
        averaging_minutes=30,
        latitude_deg_north=1.3521,
        longitude_deg_east=103.8198,
        wind_height_m=10.0,
        urban=1,
        vertical_temperature_difference_c=-0.4,
        psychrometric=False,
        **weather,
    )
```

Results follow the order of the filtered frame. Keep `status` when attaching
the results and mark failed WBGT values as missing before aggregating.

### pandas

```python
import pandas as pd

frame = pd.DataFrame(data).dropna(subset=required)
result = calculate_station(frame)
wbgt_c = np.where(result["status"] == 0, result["wbgt_c"], np.nan)
frame = frame.assign(wbgt_c=wbgt_c, status=result["status"])
```

### Polars

```python
import polars as pl

frame = pl.DataFrame(data).drop_nulls(subset=required).drop_nans(subset=weather_fields)
result = calculate_station(frame)
wbgt_c = np.where(result["status"] == 0, result["wbgt_c"], np.nan)
frame = frame.with_columns(
    pl.Series("wbgt_c", wbgt_c).fill_nan(None),
    pl.Series("status", result["status"]),
)
```
