#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source js/scripts/emsdk.env

compiler=$(emcc --version)
if [[ $compiler != *" $EMSDK_VERSION ($EMSCRIPTEN_REVISION)"* ]]; then
    printf 'Expected Emscripten %s (%s)\n%s\n' "$EMSDK_VERSION" "$EMSCRIPTEN_REVISION" "$compiler" >&2
    exit 1
fi
flags=(-O2 -fno-fast-math -ffp-contract=off -fno-strict-aliasing)
production=(-std=c11 -Wall -Wextra -Werror -Iinclude)
case "${1:-product}" in
    product)
        mkdir -p js/dist build
        emcc "${flags[@]}" "${production[@]}" src/wbgt.c src/wbgt_v2.c src/lwbgt_ffi.c \
            --no-entry -sMODULARIZE=1 -sEXPORT_ES6=1 -sSINGLE_FILE=1 \
            -sENVIRONMENT=web,worker -sFILESYSTEM=0 -sDYNAMIC_EXECUTION=0 \
            -sALLOW_MEMORY_GROWTH=1 -sABORTING_MALLOC=0 -sINITIAL_MEMORY=131072 \
            -sEXPORTED_FUNCTIONS=_lwbgt_calc_batch_ex_v1,_lwbgt_calc_batch_ex_v2,_esat,_malloc,_free \
            -sEXPORTED_RUNTIME_METHODS=HEAPU8 -Wl,-Map=build/wasm-npm-link.map \
            -o js/dist/kernel.mjs
        ;;
    probes)
        out=${2:?expected probe output directory}
        mkdir -p "$out"
        emcc "${flags[@]}" -std=gnu89 -Wno-implicit-int -Wno-implicit-function-declaration \
            -Wno-deprecated-non-prototype -Dmain=lwbgt_reference_demo_main \
            -x c upstream/wbgt.c.original -c -o "$out/reference.o"
        node_probe=(-sENVIRONMENT=node -sNODERAWFS=1)
        for probe in probe esat_probe branch_probe; do
            sources=(src/wbgt.c src/wbgt_v2.c src/lwbgt_ffi.c)
            if [[ $probe == branch_probe ]]; then
                sources=()
            fi
            emcc "${flags[@]}" "${production[@]}" "${node_probe[@]}" \
                "tests/$probe.c" "${sources[@]}" -o "$out/$probe.cjs"
            emcc "${flags[@]}" "${production[@]}" "${node_probe[@]}" -Wl,--fatal-warnings -DLWBGT_REFERENCE \
                "tests/$probe.c" "$out/reference.o" -o "$out/reference-$probe.cjs"
        done
        emcc "${flags[@]}" "${production[@]}" "${node_probe[@]}" -sSTACK_SIZE=262144 \
            tests/batch.c src/wbgt.c src/wbgt_v2.c src/lwbgt_ffi.c -o "$out/batch.cjs"
        ;;
    *)
        printf 'Usage: %s [product | probes OUTPUT_DIR]\n' "$0" >&2
        exit 2
        ;;
esac
