#!/usr/bin/env bash
# Run a real install in a fresh consumer directory outside the repository.
set -euo pipefail
cd "$(dirname "$0")/../.."
tarball=$(realpath "${1:?expected npm tarball path}")
mode=${2:-node}
version=$(node -p "require('./js/package.json').version")
consumer=$(mktemp -d)
trap 'rm -rf "$consumer"' EXIT
export LWBGT_EXPECTED_VERSION=$version

cp js/tests/consumer/{node.mjs,node.cjs,verify.mjs} js/tests/fixtures.json "$consumer"
printf '{"name":"lwbgt-test-consumer","private":true,"type":"module"}\n' > "$consumer/package.json"
npm install --prefix "$consumer" --offline --no-audit --no-fund "$tarball" >&2
test ! -L "$consumer/node_modules/lwbgt"
node "$consumer/node.mjs"
node "$consumer/node.cjs"
if [[ $mode == browser ]]; then
    cp js/tests/consumer/{index.html,browser.ts,worker.ts,vite.config.mjs} "$consumer"
    tsc=js/node_modules/typescript/bin/tsc
    for resolution in NodeNext Bundler; do
        module=NodeNext
        if [[ $resolution == Bundler ]]; then
            module=ESNext
        fi
        node "$tsc" --ignoreConfig --noEmit --target ES2022 --module "$module" \
            --moduleResolution "$resolution" --resolveJsonModule --strict \
            "$consumer/browser.ts" "$consumer/worker.ts"
        printf '{"typescript":"%s","resolution":"%s","result":"passed"}\n' \
            "$(node "$tsc" --version)" "$resolution"
    done
    # Keep dev tools in the maintainer checkout. Only the packed package is installed here.
    node js/node_modules/vite/bin/vite.js build "$consumer" >&2
    node js/tests/consumer/browsers.mjs "$consumer/dist" "$version"
elif [[ $mode != node ]]; then
    printf 'Unknown consumer mode %s\n' "$mode" >&2
    exit 2
fi
