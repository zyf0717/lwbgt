"""Derive JS build metadata and copy notices from the pinned SDK."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "js"


def prepare_metadata() -> None:
    header = (ROOT / "include/lwbgt.h").read_text(encoding="utf-8")
    macros = dict(re.findall(r"^#define (LWBGT_\w+) (\d+)$", header, re.M))
    version = ".".join(macros[f"LWBGT_VERSION_{part}"] for part in ("MAJOR", "MINOR", "PATCH"))
    abi = macros["LWBGT_FFI_ABI_VERSION"]
    if abi != "1":
        raise SystemExit(f"The JS marshaller implements ABI v1, header has v{abi}")
    manifest = json.loads((PACKAGE / "package.json").read_text(encoding="utf-8"))
    if manifest["version"] != version:
        raise SystemExit(f"npm manifest version must match lwbgt.h ({version})")
    (PACKAGE / "src/version.ts").write_text(
        f'// Generated from include/lwbgt.h.\nexport const version = "{version}";\n'
        f"export const abiVersion = {abi};\n", encoding="utf-8"
    )


def copy_licenses() -> None:
    sdk = Path(subprocess.check_output(["em-config", "EMSCRIPTEN_ROOT"], text=True).strip())
    library = sdk / "system/lib"
    musl = library / "libc/musl"
    licenses = PACKAGE / "LICENSES"
    licenses.mkdir(exist_ok=True)
    for name in ("LICENSE", "NOTICE", "CITATION.cff"):
        shutil.copyfile(ROOT / name, PACKAGE / name)
    for source, name in (
        (ROOT / "src/LicenseRef-UChicago-Argonne-WBGT-1.1.txt", "LicenseRef-UChicago-Argonne-WBGT-1.1.txt"),
        (sdk / "LICENSE", "Emscripten.txt"),
        (sdk / "AUTHORS", "Emscripten-AUTHORS.txt"),
        (musl / "COPYRIGHT", "musl.txt"),
        (library / "compiler-rt/LICENSE.TXT", "compiler-rt.txt"),
    ):
        shutil.copyfile(source, licenses / name)

    # Preserve per-file libm notices, including the SunPro and SunSoft grants.
    link_map = (ROOT / "build/wasm-npm-link.map").read_text(encoding="utf-8")
    linked = set(re.findall(r"(lib[^\s/]+\.a)\(([^)]+)\.o\)", link_map))
    archives = {archive for archive, _ in linked}
    if archives != {"libc.a", "libdlmalloc.a", "libcompiler_rt.a"}:
        raise SystemExit(f"Review license inventory for linked archives: {sorted(archives)}")
    notices = []
    for archive, name in sorted(linked):
        if archive != "libc.a":
            continue
        source = musl / "src/math" / f"{name}.c"
        if source.is_file():
            header = source.read_text(encoding="utf-8").split("#include", 1)[0]
            for comment in re.findall(r"/\*.*?\*/", header, re.S):
                if re.search("copyright", comment, re.I):
                    notices.append(f"{source.relative_to(musl)}\n{comment}\n")
    (licenses / "musl-libm.txt").write_text("\n".join(notices), encoding="utf-8")
    allocator = (library / "dlmalloc.c").read_text(encoding="utf-8")
    grant, = (comment for comment in re.findall(r"/\*.*?\*/", allocator, re.S)
              if "released to the public domain" in comment)
    paragraph, = re.findall(r"(?ms)^ This is a version .*?(?=^[ \t]*$)", grant, re.S)
    (licenses / "dlmalloc.txt").write_text(paragraph.strip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare_metadata()
    copy_licenses()
