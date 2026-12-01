import { cpus, release } from "node:os";
import { performance } from "node:perf_hooks";
import fixtures from "./fixtures.json" with { type: "json" };

const importStart = performance.now();
const { createLWBGT } = await import("../dist/index.js");
const importMs = performance.now() - importStart;
const start = performance.now();
const model = await createLWBGT();
const coldInitMs = performance.now() - start;

const { readWeather } = await import("./corpus.mjs");
const { bind } = await import("../dist/abi.js");
const { default: initialize } = await import("../dist/kernel.mjs");
const kernel = await initialize();
const measured = bind(kernel);
const initialWasmBytes = kernel.HEAPU8.byteLength;
const corpus = readWeather(process.argv[2]).map(([, row]) => row);

function measure(sample) {
    sample();
    const elapsed = [];
    for (let i = 0; i < 5; i++) {
        global.gc();
        const before = performance.now();
        sample();
        elapsed.push(performance.now() - before);
    }
    return elapsed.sort((a, b) => a - b)[2];
}

const scalarCalls = 10_000;
let sink;
const scalarMs = measure(() => {
    for (let i = 0; i < scalarCalls; i++) sink = model.calculate(fixtures.singapore);
});
const batches = [];
for (const count of [1000, 10_000, corpus.length]) {
    const rows = corpus.slice(0, count);
    const medianMs = measure(() => { sink = measured.calculate_batch(rows); });
    sink = undefined;
    global.gc();
    batches.push({ count, medianMs, rowsPerSecond: count * 1000 / medianMs,
        wasmBytes: kernel.HEAPU8.byteLength, rssBytes: process.memoryUsage.rss() });
}
console.log(JSON.stringify({
    platform: `${process.platform} ${process.arch} ${release()}`, cpu: cpus()[0].model,
    node: process.version, importMs, coldInitMs, scalarCalls,
    scalarUsPerRow: scalarMs * 1000 / scalarCalls, initialWasmBytes, batches,
}, null, 2));
