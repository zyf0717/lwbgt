import { bind } from "./abi.js";
import initialize from "./kernel.mjs";

export { version, abiVersion } from "./version.js";

export interface Input {
    readonly year: number;
    readonly month: number;
    readonly day: number;
    readonly hour: number;
    readonly minute: number;
    readonly gmt_offset_hours: number;
    readonly averaging_minutes: number;
    readonly urban: 0 | 1;
    readonly latitude_deg_north: number;
    readonly longitude_deg_east: number;
    readonly solar_w_m2: number;
    readonly pressure_hpa: number;
    readonly air_temperature_c: number;
    readonly relative_humidity_percent: number;
    readonly wind_speed_m_s: number;
    readonly wind_height_m: number;
    readonly vertical_temperature_difference_c: number;
}

export interface Result {
    readonly status: number;
    readonly estimated_wind_speed_m_s: number;
    readonly globe_temperature_c: number;
    readonly natural_wet_bulb_c: number;
    readonly psychrometric_wet_bulb_c: number;
    readonly wbgt_c: number;
}

export interface CalculateOptions {
    /** Defaults to v1. Select v2 for the corrected calculation. */
    readonly kernel?: "v1" | "v2";
    /** Defaults to true. Skipping this solve returns -9999 for its field. */
    readonly psychrometric?: boolean;
}

export interface LWBGT {
    calculate(input: Input, options?: CalculateOptions): Result;
    calculate_batch(inputs: readonly Input[], options?: CalculateOptions): Result[];
    /** Returns saturation vapor pressure in hPa over water (0) or ice (1). */
    esat(temperature_k: number, phase: 0 | 1): number;
}

/** Initializes an independent lwbgt WebAssembly instance. */
export async function createLWBGT(): Promise<LWBGT> {
    return bind(await initialize());
}
