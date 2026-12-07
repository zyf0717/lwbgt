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

# Allow the registry metadata cache to expire after publishing.
timeout=360
deadline=$((SECONDS + timeout))
until latest=$(npm view lwbgt version --registry "$registry" --prefer-online \
    --fetch-retries=0 --fetch-timeout=10000) && [[ $latest == "$version" ]]; do
    if (( SECONDS >= deadline )); then
        printf 'Registry latest did not reach lwbgt@%s within %ss (last observed %s)\n' \
            "$version" "$timeout" "${latest:-no version}" >&2
        exit 1
    fi
    sleep 10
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
