#!/usr/bin/env bash
# Verify a published version against the exact tested archive.
set -euo pipefail
cd "$(dirname "$0")/../.."
tarball=$(realpath "${1:?expected tested tarball}")
version=$(node -p "require('./js/package.json').version")
export LWBGT_EXPECTED_VERSION=$version
registry=https://registry.npmjs.org
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp js/tests/consumer/{node.mjs,node.cjs,verify.mjs} js/tests/fixtures.json "$work"
printf '{"name":"lwbgt-registry-smoke","private":true,"type":"module"}\n' > "$work/package.json"

for attempt in {1..12}; do
    if [[ $(npm view lwbgt version --registry "$registry" --prefer-online) == "$version" ]]; then
        break
    fi
    if [[ $attempt == 12 ]]; then
        printf 'Expected registry latest lwbgt@%s\n' "$version" >&2
        exit 1
    fi
    sleep 5
done
npm view "lwbgt@$version" repository dist --json --registry "$registry" > "$work/registry.json"
node - "$work/registry.json" <<'JS'
const assert = require("node:assert/strict");
const { repository, dist } = require(process.argv[2]);
assert.equal(repository.url, "git+https://github.com/zyf0717/lwbgt.git");
assert.match(dist.attestations.provenance.predicateType, /^https:\/\/slsa\.dev\/provenance\//);
JS
(
    cd "$work"
    npm pack "lwbgt@$version" --ignore-scripts --registry "$registry"
    cmp "lwbgt-$version.tgz" "$tarball"
    npm install lwbgt --registry "$registry" --no-audit --no-fund
    npm audit signatures --registry "$registry"
    node node.mjs
    node node.cjs
)
