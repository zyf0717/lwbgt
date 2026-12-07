// Inspect the bytes actually instantiated by the packed ESM glue.
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const { default: initialize } = await import(pathToFileURL(process.argv[2]).href);
const instantiate = WebAssembly.instantiate;
let report;
WebAssembly.instantiate = async (bytes, imports) => {
    const result = await instantiate(bytes, imports);
    report = {
        wasmBytes: bytes.byteLength,
        wasmSha256: createHash("sha256").update(bytes).digest("hex"),
        imports: WebAssembly.Module.imports(result.module),
        exports: WebAssembly.Module.exports(result.module),
    };
    return result;
};
try {
    const kernel = await initialize();
    assert.deepEqual(Object.keys(kernel).filter((key) => key.startsWith("_")).sort(),
        ["_esat", "_free", "_lwbgt_calc_batch_ex_v1", "_lwbgt_calc_batch_ex_v2", "_malloc"]);
    assert.deepEqual(report.imports, [{ module: "env", name: "emscripten_resize_heap", kind: "function" }]);
    console.log(JSON.stringify(report));
} finally {
    WebAssembly.instantiate = instantiate;
}
