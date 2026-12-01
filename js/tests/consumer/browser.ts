import { abiVersion, createLWBGT, version } from "lwbgt";
import type { CalculateOptions, Input, LWBGT, Result } from "lwbgt";
import fixtures from "./fixtures.json" with { type: "json" };

async function run() {
    const weather: Input = { ...fixtures.singapore, urban: 1 };
    const options: CalculateOptions = { psychrometric: false };
    const local: LWBGT = await createLWBGT();
    const result: Result = local.calculate(weather);
    const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    try {
        const rows: readonly Input[] = Array(4097).fill(weather);
        const response = await new Promise<{
            length: number; first: Result; last: Result; abiVersion: number; version: string;
        }>((resolve, reject) => {
            worker.onmessage = (event) => resolve(event.data);
            worker.onerror = (event) => reject(new Error(event.message));
            worker.postMessage({ rows, options });
        });
        return { result, esat: local.esat(273.15, 0), abiVersion, version, worker: response };
    } finally {
        worker.terminate();
    }
}

run().then((result) => {
    document.body.dataset.result = JSON.stringify(result);
}).catch((error: unknown) => {
    document.body.dataset.error = String(error);
});
