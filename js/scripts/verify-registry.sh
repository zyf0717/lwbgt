#!/usr/bin/env bash
# Verify a published version against the exact tested archive.
set -euo pipefail
cd "$(dirname "$0")/../.."
tarball=$(realpath "${1:?expected tested tarball}")
version=$(node -p "require('./js/package.json').version")
package="lwbgt@$version"
registry=https://registry.npmjs.org
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# The download can lag behind a successful upload.
timeout=360
deadline=$((SECONDS + timeout))
until npm pack "$package" --pack-destination "$work" --ignore-scripts --registry "$registry" \
    --prefer-online --fetch-retries=0 --fetch-timeout=10000; do
    if (( SECONDS >= deadline )); then
        printf 'Could not download %s from npm after %ss\n' "$package" "$timeout" >&2
        exit 1
    fi
    sleep 10
done

download="$work/lwbgt-$version.tgz"
cmp "$download" "$tarball"
bash js/scripts/consumer.sh "$download"
