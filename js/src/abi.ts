import type { CalculateOptions, Input, LWBGT, Result } from "./index.js";

export interface Kernel {
    HEAPU8: Uint8Array;
    _malloc(bytes: number): number;
    _free(pointer: number): void;
    _lwbgt_calc_batch_ex_v1(input: number, output: number, count: number, flags: number): number;
    _lwbgt_calc_batch_ex_v2(input: number, output: number, count: number, flags: number): number;
    _esat(temperature: number, phase: number): number;
}

const integerFields = [
    "year", "month", "day", "hour", "minute", "gmt_offset_hours", "averaging_minutes",
] as const;
const doubleFields = [
    "latitude_deg_north", "longitude_deg_east", "solar_w_m2", "pressure_hpa",
    "air_temperature_c", "relative_humidity_percent", "wind_speed_m_s", "wind_height_m",
    "vertical_temperature_difference_c",
] as const;

const hourOffset = integerFields.indexOf("hour") * 4;
const gmtOffset = integerFields.indexOf("gmt_offset_hours") * 4;
const urbanOffset = integerFields.length * 4;
const doubleStart = urbanOffset + 4;
const inputSize = doubleStart + doubleFields.length * 8;
const outputSize = 24;
const chunkRows = 4096;
const maxRows = 1_000_000;

function isInt32(value: number): boolean {
    return Number.isInteger(value) && value >= -2147483648 && value <= 2147483647;
}

function writeInput(view: DataView, offset: number, input: Input, row: number): void {
    if (typeof input !== "object" || input === null || Array.isArray(input)) {
        throw new TypeError(`inputs[${row}] must be an Input record`);
    }
    for (let index = 0; index < integerFields.length; index++) {
        const field = integerFields[index];
        const value = input[field];
        if (!isInt32(value)) throw new TypeError(`inputs[${row}].${field} must be an int32`);
        view.setInt32(offset + index * 4, value, true);
    }
    const urban = input.urban;
    if (urban !== 0 && urban !== 1) throw new TypeError(`inputs[${row}].urban must be 0 or 1`);
    view.setInt32(offset + urbanOffset, urban, true);

    // The C scalar computes this difference in signed int before using it as a double.
    const hour = view.getInt32(offset + hourOffset, true);
    const gmt = view.getInt32(offset + gmtOffset, true);
    if (!isInt32(hour - gmt)) {
        throw new RangeError(`inputs[${row}] hour minus gmt_offset_hours must fit in an int32`);
    }
    for (let index = 0; index < doubleFields.length; index++) {
        const field = doubleFields[index];
        const value = input[field];
        if (typeof value !== "number") {
            throw new TypeError(`inputs[${row}].${field} must be a number`);
        }
        view.setFloat64(offset + doubleStart + index * 8, value, true);
    }
}

function readResult(view: DataView, offset: number): Result {
    return {
        status: view.getInt32(offset, true),
        estimated_wind_speed_m_s: view.getFloat32(offset + 4, true),
        globe_temperature_c: view.getFloat32(offset + 8, true),
        natural_wet_bulb_c: view.getFloat32(offset + 12, true),
        psychrometric_wet_bulb_c: view.getFloat32(offset + 16, true),
        wbgt_c: view.getFloat32(offset + 20, true),
    };
}

export function bind(kernel: Kernel): LWBGT {
    function calculate_batch(inputs: readonly Input[], options?: CalculateOptions): Result[] {
        if (options !== undefined &&
            (typeof options !== "object" || options === null || Array.isArray(options) ||
             Object.keys(options).some((key) => key !== "psychrometric" && key !== "kernel"))) {
            throw new TypeError("options must be a CalculateOptions record");
        }
        const { psychrometric, kernel: version } = options ?? {};
        if (psychrometric !== undefined && typeof psychrometric !== "boolean") {
            throw new TypeError("options.psychrometric must be a boolean");
        }
        if (version !== undefined && version !== "v1" && version !== "v2") {
            throw new TypeError('options.kernel must be "v1" or "v2"');
        }
        const flags = psychrometric === false ? 1 : 0; // LWBGT_SKIP_PSYCHROMETRIC_WET_BULB
        const solve = version === "v2" ? kernel._lwbgt_calc_batch_ex_v2 : kernel._lwbgt_calc_batch_ex_v1;
        if (!Array.isArray(inputs)) throw new TypeError("inputs must be an array");
        const count = inputs.length;
        if (!Number.isInteger(count) || count < 0 || count > maxRows) {
            throw new RangeError(`input array length must be between 0 and ${maxRows}`);
        }
        if (count === 0) return [];

        // One aligned allocation. The output starts after whole 104-byte records.
        const capacity = Math.min(count, chunkRows);
        const inputBytes = capacity * inputSize;
        const pointer = kernel._malloc(inputBytes + capacity * outputSize);
        if (pointer === 0) throw new RangeError("WASM allocation failed");
        const output = pointer + inputBytes;
        try {
            const results = new Array<Result>(count);
            // Property getters can re-enter the API and grow WASM memory.
            const staged = new Uint8Array(inputBytes);
            const inputView = new DataView(staged.buffer);
            for (let start = 0; start < count; start += capacity) {
                const length = Math.min(capacity, count - start);
                for (let i = 0; i < length; i++) {
                    writeInput(inputView, i * inputSize, inputs[start + i], start + i);
                }
                kernel.HEAPU8.set(staged.subarray(0, length * inputSize), pointer);
                const status = solve.call(kernel, pointer, output, length, flags);
                if (status !== 0) throw new Error(`lwbgt batch ABI returned ${status}`);
                const outputView = new DataView(kernel.HEAPU8.buffer, output, length * outputSize);
                for (let i = 0; i < length; i++) {
                    results[start + i] = readResult(outputView, i * outputSize);
                }
            }
            return results;
        } finally {
            kernel._free(pointer);
        }
    }

    return {
        calculate(input, options) {
            return calculate_batch([input], options)[0];
        },
        calculate_batch,
        esat(temperature_k, phase) {
            if (typeof temperature_k !== "number") throw new TypeError("temperature_k must be a number");
            if (phase !== 0 && phase !== 1) throw new TypeError("phase must be 0 (water) or 1 (ice)");
            return kernel._esat(temperature_k, phase);
        },
    };
}
