import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { createServer } from "node:http";
import { join } from "node:path";
import { chromium, firefox, webkit } from "playwright";

const dist = process.argv[2];
const version = process.argv[3];
const allow = new Map([["/", "index.html"]]);
for (const name of await readdir(join(dist, "assets"))) {
    if (name.endsWith(".js")) allow.set(`/assets/${name}`, `assets/${name}`);
}
const server = createServer(async (request, response) => {
    const asset = allow.get(request.url);
    if (!asset) {
        response.writeHead(404).end();
        return;
    }
    response.writeHead(200, {
        "Content-Type": asset.endsWith(".js") ? "text/javascript" : "text/html",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'none'",
    }).end(await readFile(join(dist, asset)));
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;

try {
    for (const [name, engine] of Object.entries({ chromium, firefox, webkit })) {
        const browser = await engine.launch();
        try {
            const context = await browser.newContext({ serviceWorkers: "block" });
            const page = await context.newPage();
            const rejected = [];
            const errors = [];
            const requests = [];
            page.on("pageerror", (error) => errors.push(error.message));
            await context.route("**/*", async (route) => {
                const request = route.request();
                const url = new URL(request.url());
                requests.push({ path: url.pathname, type: request.resourceType() });
                if (url.origin === origin && allow.has(url.pathname)) {
                    await route.continue();
                } else {
                    rejected.push(request.url());
                    await route.abort();
                }
            });
            await page.goto(origin);
            await page.waitForFunction(() => document.body.dataset.result || document.body.dataset.error);
            const state = await page.locator("body").evaluate((body) => ({ ...body.dataset }));
            assert.deepEqual(errors, [], name);
            assert.deepEqual(rejected, [], name);
            assert.deepEqual(requests.map(({ path }) => path).sort(), [...allow.keys()].sort(), name);
            assert.equal(state.error, undefined, name);
            const result = JSON.parse(state.result);
            assert.equal(result.version, version);
            assert.equal(result.abiVersion, 1);
            assert.equal(result.result.status, 0);
            assert.equal(result.result.wbgt_c, 32.50229263305664);
            assert.equal(result.esat, 6.136545658111572);
            assert.equal(result.corrected.status, 0);
            assert.notEqual(result.corrected.psychrometric_wet_bulb_c, -9999);
            assert.deepEqual(result.worker, {
                length: 4097,
                first: { ...result.corrected, psychrometric_wet_bulb_c: -9999 },
                last: { ...result.corrected, psychrometric_wet_bulb_c: -9999 },
                version, abiVersion: 1,
            });
            console.log(JSON.stringify({
                browser: name, version: browser.version(), page: "passed", moduleWorker: "passed",
                csp: "wasm-unsafe-eval; connect-src none", externalRequests: rejected.length, requests,
            }));
        } finally {
            await browser.close();
        }
    }
} finally {
    server.close();
}
