import assert from "node:assert/strict";
import fixtures from "./fixtures.json" with { type: "json" };

export async function verify(api) {
    assert.deepEqual(Object.keys(api).sort(), ["abiVersion", "createLWBGT", "version"]);
    assert.equal(api.abiVersion, 1);
    if (process.env.LWBGT_EXPECTED_VERSION) {
        assert.equal(api.version, process.env.LWBGT_EXPECTED_VERSION);
    }
    globalThis.fetch = () => { throw new Error("Initializes without network access"); };
    const model = await api.createLWBGT();
    const result = model.calculate(fixtures.singapore);
    assert.equal(result.status, 0);
    assert.equal(result.wbgt_c, 32.50229263305664);
    const without = model.calculate_batch([fixtures.singapore], { psychrometric: false });
    assert.deepEqual(without, [{ ...result, psychrometric_wet_bulb_c: -9999 }]);
    assert.equal(model.esat(273.15, 0), 6.136545658111572);
    const dry = { ...fixtures.night, year: 2099, relative_humidity_percent: 0 };
    const corrected = model.calculate(dry, { kernel: "v2" });
    assert.equal(corrected.status, 0);
    assert.notEqual(corrected.natural_wet_bulb_c, -9999);
    assert.deepEqual(model.calculate_batch([dry], { kernel: "v2" }), [corrected]);
}
