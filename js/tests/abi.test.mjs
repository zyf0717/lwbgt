import assert from "node:assert/strict";
import { test } from "node:test";
import { bind } from "../dist/abi.js";
import initialize from "../dist/kernel.mjs";
import fixtures from "./fixtures.json" with { type: "json" };

const { singapore, night } = fixtures;

test("v1 offsets, alignment, chunk bounds and refreshed views after growth", () => {
    const memory = new WebAssembly.Memory({ initial: 1 });
    const counts = [];
    const freed = [];
    const api = bind({
        get HEAPU8() { return new Uint8Array(memory.buffer); },
        _malloc(bytes) {
            assert.equal(bytes, 4096 * (104 + 24));
            memory.grow(8);
            return 32;
        },
        _free(pointer) { freed.push(pointer); },
        _lwbgt_calc_batch_ex_v1(input, output, count, flags) {
            assert.equal(input, 32);
            assert.equal(output, input + 4096 * 104);
            assert.equal(flags, 1);
            const view = new DataView(memory.buffer);
            const weather = counts.length === 0 ? singapore : night;
            assert.deepEqual(Array.from({ length: 8 }, (_, i) => view.getInt32(input + 4 * i, true)), [
                weather.year, weather.month, weather.day, weather.hour, weather.minute,
                weather.gmt_offset_hours, weather.averaging_minutes, weather.urban,
            ]);
            assert.deepEqual(Array.from({ length: 9 }, (_, i) => view.getFloat64(input + 32 + 8 * i, true)), [
                weather.latitude_deg_north, weather.longitude_deg_east, weather.solar_w_m2,
                weather.pressure_hpa, weather.air_temperature_c, weather.relative_humidity_percent,
                weather.wind_speed_m_s, weather.wind_height_m, weather.vertical_temperature_difference_c,
            ]);
            memory.grow(1);
            const grown = new DataView(memory.buffer);
            for (let i = 0; i < count; i++) {
                const offset = output + 24 * i;
                grown.setInt32(offset, -1, true);
                for (const [field, value] of [0.5, 2.5, 3.25, -9999, i + 4096 * counts.length].entries()) {
                    grown.setFloat32(offset + 4 + 4 * field, value, true);
                }
            }
            counts.push(count);
            return 0;
        },
    });
    const results = api.calculate_batch([...Array(4096).fill(singapore), night], { psychrometric: false });
    assert.deepEqual(counts, [4096, 1]);
    assert.deepEqual(freed, [32]);
    assert.deepEqual(results.map(({ wbgt_c }) => wbgt_c), Array.from({ length: 4097 }, (_, i) => i));
    assert.deepEqual(results[4096], {
        status: -1, estimated_wind_speed_m_s: 0.5, globe_temperature_c: 2.5,
        natural_wet_bulb_c: 3.25, psychrometric_wet_bulb_c: -9999, wbgt_c: 4096,
    });
});

test("allocation failure and cleanup on validation and native exceptions", () => {
    const freed = [];
    const kernel = {
        HEAPU8: new Uint8Array(512),
        _malloc: () => 0,
        _free(pointer) { freed.push(pointer); },
        _lwbgt_calc_batch_ex_v1: () => 1,
    };
    const api = bind(kernel);
    assert.throws(() => api.calculate(singapore), /allocation failed/);
    assert.deepEqual(freed, []);
    kernel._malloc = () => 16;
    assert.throws(() => api.calculate({}), TypeError);
    assert.throws(() => api.calculate(singapore), /batch ABI returned 1/);
    kernel._lwbgt_calc_batch_ex_v1 = () => { throw new WebAssembly.RuntimeError("trap"); };
    assert.throws(() => api.calculate(singapore), WebAssembly.RuntimeError);
    assert.deepEqual(freed, [16, 16, 16]);
});

test("real allocator grows once and reuses freed buffers", async () => {
    const kernel = await initialize();
    const other = await initialize();
    const api = bind(kernel);
    const before = kernel.HEAPU8.byteLength;
    const rows = Array(4097).fill(singapore);
    const result = api.calculate(singapore);
    assert.deepEqual(api.calculate_batch(rows).at(-1), result);
    const after = kernel.HEAPU8.byteLength;
    assert.ok(after > before);
    assert.equal(other.HEAPU8.byteLength, before);
    for (let i = 0; i < 5; i++) {
        assert.deepEqual(api.calculate_batch(rows).at(-1), result);
        assert.equal(kernel.HEAPU8.byteLength, after);
    }
});
