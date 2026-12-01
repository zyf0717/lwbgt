(async () => {
    const api = await import("lwbgt");
    const { verify } = await import("./verify.mjs");
    await verify(api);
    console.log(JSON.stringify({ node: process.version, cjsDynamicImport: "passed" }));
})().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
