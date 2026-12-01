import { bind } from "./abi.js";
import initialize from "./kernel.mjs";
import type { LWBGT } from "./types.js";

export type { CalculateOptions, Input, LWBGT, Result } from "./types.js";
export { version, abiVersion } from "./version.js";

/** Initializes an independent lwbgt WebAssembly instance. */
export async function createLWBGT(): Promise<LWBGT> {
    return bind(await initialize());
}
