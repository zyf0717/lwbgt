#!/usr/bin/env bash
# Build twice and audit the exact tarball consumed by downstream jobs.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(realpath -m "${1:?expected output directory}")
mkdir -p "$out"
version=$(node -p "require('./js/package.json').version")
tarball="lwbgt-$version.tgz"
first=$(mktemp -d)
trap 'rm -rf "$first"' EXIT

for destination in "$first" "$out"; do
    npm run build --prefix js
    (cd js && npm pack --pack-destination "$destination" --ignore-scripts)
done
cmp "$first/$tarball" "$out/$tarball"
cp build/wasm-npm-link.map "$out/wasm-link.map"
(cd "$out" && sha256sum "$tarball" > SHA256SUMS)
python3 js/scripts/check-package.py "$out/$tarball" > "$out/package-audit.json"
printf 'Two builds produced identical archives.\n'
