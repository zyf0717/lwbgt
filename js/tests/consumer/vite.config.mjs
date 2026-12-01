import { isBuiltin } from "node:module";

function rejectNodeBuiltins() {
    return {
        name: "reject-node-builtins",
        enforce: "pre",
        resolveId(id) {
            if (isBuiltin(id)) this.error(`Browser build imported Node built-in ${id}`);
        },
    };
}

export default {
    plugins: [rejectNodeBuiltins()],
    worker: { format: "es", plugins: () => [rejectNodeBuiltins()] },
};
