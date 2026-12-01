"""Audit the packed npm package and the WASM bytes it actually loads."""
from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "README.md", "package.json", "LICENSE", "NOTICE", "CITATION.cff",
    "LICENSES/LicenseRef-UChicago-Argonne-WBGT-1.1.txt", "LICENSES/Emscripten.txt",
    "LICENSES/Emscripten-AUTHORS.txt", "LICENSES/musl.txt", "LICENSES/musl-libm.txt",
    "LICENSES/compiler-rt.txt", "LICENSES/dlmalloc.txt", "dist/kernel.mjs",
} | {f"dist/{name}.{extension}" for name in ("index", "abi", "types", "version")
     for extension in ("js", "d.ts")}
NO_LIFECYCLE_SCRIPTS = {
    "prepare", "prepublish", "prepublishOnly", "prepack", "postpack",
    "preinstall", "install", "postinstall",
}


def check(path: Path) -> dict:
    with tarfile.open(path, "r:gz") as tar:
        members = tar.getmembers()
        if any(not item.isfile() or not item.name.startswith("package/") for item in members):
            raise ValueError("npm archive must contain only files under package/")
        names = [item.name.removeprefix("package/") for item in members]
        if set(names) != FILES or len(names) != len(FILES):
            raise ValueError(f"npm archive files differ from expected: {sorted(names)}")
        files = {name: tar.extractfile(f"package/{name}").read() for name in names}
    if any(not item for item in files.values()):
        raise ValueError("npm archive contains empty files")
    manifest = json.loads(files["package.json"])
    if manifest["name"] != "lwbgt" or manifest.get("private", False):
        raise ValueError("npm package must be public and unscoped")
    if manifest["repository"]["url"] != "git+https://github.com/zyf0717/lwbgt.git":
        raise ValueError("unexpected npm repository URL")
    for key in ("dependencies", "optionalDependencies", "peerDependencies", "bundledDependencies"):
        if manifest.get(key):
            raise ValueError(f"unexpected npm runtime dependencies ({key})")
    if NO_LIFECYCLE_SCRIPTS.intersection(manifest.get("scripts", {})):
        raise ValueError("unexpected npm lifecycle scripts")
    for name in FILES - {"README.md", "package.json"}:
        if files[name] != (ROOT / "js" / name).read_bytes():
            raise ValueError(f"npm tarball disagrees with the build for {name}")
    with tempfile.TemporaryDirectory() as directory:
        kernel = Path(directory, "kernel.mjs")
        kernel.write_bytes(files["dist/kernel.mjs"])
        binary = json.loads(subprocess.check_output(
            ["node", ROOT / "js/scripts/inspect-kernel.mjs", kernel], text=True,
        ))
    runtime_js = b"".join(files[name] for name in sorted(names)
                          if name.endswith((".js", ".mjs")))
    return {
        "name": manifest["name"], "version": manifest["version"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "packed_tarball_bytes": path.stat().st_size,
        "unpacked_archive_bytes": sum(map(len, files.values())),
        "runtime_js_bytes_including_wasm": len(runtime_js),
        "runtime_js_gzip_bytes": len(gzip.compress(runtime_js, mtime=0)),
        "files": {name: len(files[name]) for name in sorted(names)},
        **binary,
    }


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
