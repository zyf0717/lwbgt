import assert from "node:assert/strict";
import * as api from "lwbgt";
import { verify } from "./verify.mjs";

await verify(api);
await assert.rejects(import("lwbgt/dist/kernel.mjs"), { code: "ERR_PACKAGE_PATH_NOT_EXPORTED" });
console.log(JSON.stringify({ node: process.version, esm: "passed" }));
