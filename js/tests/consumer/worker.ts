import { abiVersion, createLWBGT, version, type CalculateOptions, type Input } from "lwbgt";

const model = createLWBGT();
self.onmessage = async (event: MessageEvent<{ rows: Input[]; options: CalculateOptions }>) => {
    const { rows, options } = event.data;
    const results = (await model).calculate_batch(rows, options);
    self.postMessage({ length: results.length, first: results[0], last: results.at(-1), abiVersion, version });
};
