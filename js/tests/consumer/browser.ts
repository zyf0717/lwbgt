import { abiVersion, createLWBGT, version } from "lwbgt";
import type { CalculateOptions, Input, LWBGT, Result } from "lwbgt";
import fixtures from "./fixtures.json" with { type: "json" };

async function run() {
    const weather: Input = { ...fixtures.singapore, urban: 1 };
    const options: CalculateOptions = { kernel: "v2", psychrometric: false };
    const local: LWBGT = await createLWBGT();
    const result: Result = local.calculate(weather);
    const dry: Input = { ...fixtures.night, urban: 1, year: 2099, relative_humidity_percent: 0 };
    const corrected = local.calculate(dry, { kernel: "v2" });
    const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    try {
        const rows: readonly Input[] = Array(4097).fill(dry);
        const response = await new Promise<{
            length: number; first: Result; last: Result; abiVersion: number; version: string;
        }>((resolve, reject) => {
            worker.onmessage = (event) => resolve(event.data);
            worker.onerror = (event) => reject(new Error(event.message));
            worker.postMessage({ rows, options });
        });
        return { result, corrected, esat: local.esat(273.15, 0), abiVersion, version, worker: response };
    } finally {
        worker.terminate();
    }
}

run().then((result) => {
    document.body.dataset.result = JSON.stringify(result);
}).catch((error: unknown) => {
    document.body.dataset.error = String(error);
});
