import assert from "node:assert/strict";
import { test } from "node:test";
import { abiVersion, createLWBGT, version } from "../dist/index.js";
import manifest from "../package.json" with { type: "json" };
import fixtures from "./fixtures.json" with { type: "json" };

const { singapore, night, failure } = fixtures;

test("async initialization, metadata, scalar, batch and esat", async () => {
    const [first, second] = await Promise.all([createLWBGT(), createLWBGT()]);
    assert.notEqual(first, second);
    assert.equal(version, manifest.version);
    assert.equal(abiVersion, 1);
    const result = first.calculate(singapore);
    assert.equal(new Uint32Array(Float32Array.of(result.wbgt_c).buffer)[0], 0x42020259);
    const nightResult = second.calculate(night);
    assert.equal(nightResult.status, 0);
    const batch = first.calculate_batch([singapore, night, singapore]);
    assert.deepEqual(batch, [result, nightResult, result]);
    assert.notEqual(batch[0], batch[2]);
    assert.notEqual(batch[0], result);
    const [without] = second.calculate_batch([night], { psychrometric: false });
    assert.deepEqual(without, { ...nightResult, psychrometric_wet_bulb_c: -9999 });
    assert.deepEqual(first.calculate_batch([]), []);
    for (const [phase, bits] of [0x40c45e95, 0x40c459a5].entries()) {
        assert.equal(new Uint32Array(Float32Array.of(first.esat(273.15, phase)).buffer)[0], bits);
    }
});

test("solver outputs, unsupported years and nonfinite values pass through", async () => {
    const api = await createLWBGT();
    assert.deepEqual(api.calculate(failure), {
        status: -1,
        estimated_wind_speed_m_s: Math.fround(failure.wind_speed_m_s),
        globe_temperature_c: -9999,
        natural_wet_bulb_c: -9999,
        psychrometric_wet_bulb_c: 59.99999237060547,
        wbgt_c: -9999,
    });
    for (const year of [1949, 2050, -2147483648, 2147483647]) {
        assert.deepEqual(Object.values(api.calculate({ ...singapore, year })), [-1, -9999, -9999, -9999, -9999, -9999]);
    }
    const partial = api.calculate({ ...singapore, solar_w_m2: NaN, hour: 2 });
    assert.equal(partial.status, -1);
    assert.equal(partial.wbgt_c, -9999);
    assert.ok(Number.isFinite(partial.psychrometric_wet_bulb_c));
    assert.notEqual(partial.psychrometric_wet_bulb_c, -9999);
    assert.ok(Number.isNaN(api.esat(NaN, 0)));
});

test("v2 is opt-in for scalar and batch calculations", async () => {
    const api = await createLWBGT();
    const dry = { ...night, year: 2099, relative_humidity_percent: 0 };
    for (const psychrometric of [true, false]) {
        assert.deepEqual(api.calculate(night, { kernel: "v1", psychrometric }),
            api.calculate(night, { psychrometric }));
        const result = api.calculate(dry, { kernel: "v2", psychrometric });
        assert.equal(result.status, 0);
        assert.equal(result.psychrometric_wet_bulb_c === -9999, !psychrometric);
        assert.deepEqual(api.calculate_batch([dry], { kernel: "v2", psychrometric }), [result]);
    }
    assert.equal(api.calculate(dry).status, -1);
    assert.deepEqual(api.calculate_batch([], { kernel: "v2" }), []);
    assert.throws(() => api.calculate_batch([], { kernel: "v3" }), TypeError);
});

test("malformed arguments fail without implicit conversion", async () => {
    const api = await createLWBGT();
    for (const field of Object.keys(singapore)) {
        const missing = { ...singapore };
        delete missing[field];
        assert.throws(() => api.calculate(missing), TypeError);
        assert.throws(() => api.calculate({ ...singapore, [field]: String(singapore[field]) }), TypeError);
    }
    for (const change of [{ year: 2 ** 31 }, { year: -2147483649 }, { month: 4.5 }, { urban: 2 }, { urban: true }, { minute: Infinity }]) {
        assert.throws(() => api.calculate({ ...singapore, ...change }), TypeError);
    }
    assert.throws(() => api.calculate({ ...singapore, hour: 2147483647, gmt_offset_hours: -1 }), RangeError);
    for (const options of [null, false, [], { flags: 2 }, { psychrometric: 1 }]) {
        assert.throws(() => api.calculate_batch([], options), TypeError);
    }
    for (const inputs of [undefined, {}, [undefined], new Array(1)]) {
        assert.throws(() => api.calculate_batch(inputs), TypeError);
    }
    assert.throws(() => api.calculate_batch(new Array(1_000_001)), RangeError);
    const badLength = new Proxy([], { get: () => -1 });
    assert.throws(() => api.calculate_batch(badLength), RangeError);
    for (const args of [[273.15, 2], [273.15, "0"], [273.15], ["273.15", 0]]) {
        assert.throws(() => api.esat(...args), TypeError);
    }
});

test("input getters can trigger a nested calculation that grows WASM memory", async () => {
    const api = await createLWBGT();
    const expected = api.calculate(night);
    const input = {
        ...night,
        get latitude_deg_north() {
            const inner = api.calculate_batch(Array(4096).fill(night));
            assert.deepEqual(inner.at(-1), expected);
            return night.latitude_deg_north;
        },
    };
    assert.deepEqual(api.calculate(input), expected);
});
