// The native harness CSV puts urban after the doubles. Keep this reader independent of ABI packing.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { createLWBGT } from "../dist/index.js";

const resultFields = [
    "estimated_wind_speed_m_s", "globe_temperature_c", "natural_wet_bulb_c",
    "psychrometric_wet_bulb_c", "wbgt_c",
];

function number(value) {
    if (value === "inf") return Infinity;
    if (value === "-inf") return -Infinity;
    return Number(value);
}

function readRows(path) {
    return readFileSync(path, "ascii").trimEnd().split("\n").slice(1).map((row) => row.split(","));
}

export function readWeather(path) {
    return readRows(path).map(([id, _cohort, ...values]) => {
        const [year, month, day, hour, minute, gmt_offset_hours, averaging_minutes,
            latitude_deg_north, longitude_deg_east, solar_w_m2, pressure_hpa,
            air_temperature_c, relative_humidity_percent, wind_speed_m_s, wind_height_m,
            vertical_temperature_difference_c, urban] = values.map(number);
        return [id, {
            year, month, day, hour, minute, gmt_offset_hours, averaging_minutes,
            urban, latitude_deg_north, longitude_deg_east, solar_w_m2, pressure_hpa,
            air_temperature_c, relative_humidity_percent, wind_speed_m_s, wind_height_m,
            vertical_temperature_difference_c,
        }];
    });
}

const bits = new DataView(new ArrayBuffer(4));
function floatHex(value) {
    bits.setFloat32(0, value, true);
    return bits.getUint32(0, true).toString(16).padStart(8, "0");
}

async function probe([kind, path, ...options]) {
    const api = await createLWBGT();
    if (kind === "esat") {
        console.log("case_id,esat");
        for (const [index, [temperature, phase]] of readRows(path).entries()) {
            const id = `esat-${String(index + 1).padStart(5, "0")}`;
            console.log(`${id},${floatHex(api.esat(number(temperature), Number(phase)))}`);
        }
        return;
    }

    const rows = readWeather(path);
    const flags = { psychrometric: !options.includes("skip") };
    const results = api.calculate_batch(rows.map(([, input]) => input), flags);
    console.log("case_id,status,estimated_wind,Tg,Tnwb,Tpsy,WBGT,esat");
    let output = "";
    for (const [index, [id, input]] of rows.entries()) {
        const result = results[index];
        assert.deepEqual(api.calculate(input, flags), result, id);
        const components = resultFields.map((field) => floatHex(result[field]));
        const saturation = floatHex(api.esat(input.air_temperature_c + 273.15, 0));
        output += [id, result.status, ...components, saturation].join(",") + "\n";
    }
    process.stdout.write(output);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
    await probe(process.argv.slice(2));
}
