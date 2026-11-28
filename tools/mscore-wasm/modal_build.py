"""MuseScore 4.7.7 engraving as WebAssembly (MusicXML -> PDF in the app), built on Modal, never on the dev PC.

Two jobs, both ephemeral (`modal run` stops the app when it returns):

  build   compiles webmscore (MuseScore's own libmscore + MusicXML importer + PDF writer, no UI) at the pinned
          MuseScore v4.7.7 rebase, with patches/*.patch applied (Dockerfile + build.sh: the same recipe the public
          source repo github.com/officalsheetly/sheetly-mscore-engine documents), and writes the three engine files to --out.
  oracle  runs the official desktop MuseScore Studio 4.7.7 AppImage headless (`mscore -f -S style.mss -o x.pdf`)
          on a folder of MusicXML files: the reference the parity harness compares the WASM output against.

  modal run tools/mscore-wasm/modal_build.py::build_main --out <dir>
  modal run tools/mscore-wasm/modal_build.py::oracle_main --inp <dir of .musicxml> --mss <style.mss> --out <dir>

Why webmscore: it is MuseScore's engraving code itself (src/engraving, src/importexport/musicxml, the PdfWriter),
compiled with emscripten + Qt for WebAssembly (offscreen QPA), so the layout is the desktop layout. The fork
crespinl/webmscore (partitioncloud/webmscore lineage) rebased it onto v4.7.7; its src/engraving differs from
upstream only in resource paths. Our patch: the same .otf fonts desktop embeds (Leland, Edwin, Bravura fallback,
nothing else), MusicXML import settings at desktop defaults, and `setImportStyle()` = desktop `-S style.mss`.
Licence: GPL-3 (MuseScore's licence; the engine, this recipe and the patch are published under it).
"""

import os
import pathlib
import subprocess
import time

import modal

WEBMSCORE_REPO = "https://github.com/crespinl/webmscore.git"
WEBMSCORE_SHA = "7414586f43f8068a94b6059dc6cf2049336491db"  # "Rebase to v4.7.7"
MSCORE_APPIMAGE = (
    "https://github.com/musescore/MuseScore/releases/download/v4.7.7/"
    "MuseScore-Studio-4.7.7.261109195-x86_64.AppImage"
)

HERE = pathlib.Path(__file__).parent
app = modal.App("sheetly-mscore-build")
cache = modal.Volume.from_name("sheetly-mscore-cache", create_if_missing=True)

# The toolchain: ./Dockerfile (the same recipe the public source repo documents for Docker).
build_image = modal.Image.from_dockerfile(str(HERE / "Dockerfile"), context_dir=str(HERE))

oracle_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "curl", "libgl1", "libegl1", "libopengl0", "libfontconfig1", "libfreetype6", "libxkbcommon0",
        "libxkbcommon-x11-0", "libdbus-1-3", "libglib2.0-0", "libasound2", "libnss3", "libxcb-cursor0",
        "libx11-xcb1", "libxrender1", "libxi6", "libsm6", "libice6", "libxcb-icccm4", "libxcb-image0",
        "libxcb-keysyms1", "libxcb-randr0", "libxcb-render-util0", "libxcb-shape0", "libxcb-xinerama0",
        "libxcb-xkb1", "libpulse0", "libjack-jackd2-0", "libpipewire-0.3-0", "poppler-utils",
    )
    .run_commands(
        f"curl -fsSL -o /opt/ms.AppImage {MSCORE_APPIMAGE} && chmod +x /opt/ms.AppImage"
        " && cd /opt && ./ms.AppImage --appimage-extract >/dev/null && mv squashfs-root mscore && rm ms.AppImage",
    )
)


def _sh(cmd: str, cwd: str | None = None, env: dict | None = None) -> None:
    print(f"$ {cmd}", flush=True)
    subprocess.run(["bash", "-lc", cmd], cwd=cwd, env={**os.environ, **(env or {})}, check=True)


@app.function(image=build_image, cpu=16, memory=32768, timeout=3 * 3600, volumes={"/cache": cache})
def build(patches: dict[str, bytes]) -> dict[str, bytes]:
    t0 = time.time()
    src = "/build/in"
    snap = f"/cache/src-{WEBMSCORE_SHA}.tar"
    os.makedirs(src, exist_ok=True)
    if os.path.exists(snap):  # keep our own copy of the pinned source (forks get force-pushed)
        _sh(f"tar -xf {snap} -C {src}")
    else:
        _sh(f"git init -q {src} && cd {src} && git remote add origin {WEBMSCORE_REPO}"
            f" && git fetch -q --depth 1 origin {WEBMSCORE_SHA} && git checkout -q FETCH_HEAD"
            " && (git submodule update -q --init --depth 1 || git submodule update -q --init)")
        _sh(f"tar -cf {snap} -C {src} .")
        cache.commit()
    os.makedirs("/build/patches", exist_ok=True)
    for name in sorted(patches):
        pathlib.Path("/build/patches", name).write_bytes(patches[name])
    try:
        # build.sh (Dockerfile's sheetly-mscore-build): patches, DejaVu fallback, Qt wasm tweaks, make release
        _sh("sheetly-mscore-build /build/in /build/patches /build/out", env={"CCACHE_LINK": "/cache/ccache", "CCACHE_MAXSIZE": "8G"})
    finally:
        _sh("ccache -s || true", env={"CCACHE_DIR": "/cache/ccache"})
        cache.commit()
    print(f"build done in {time.time() - t0:.0f} s", flush=True)
    return {f.name: f.read_bytes() for f in sorted(pathlib.Path("/build/out").iterdir())}


@app.function(image=oracle_image, cpu=4, memory=8192, timeout=1800)
def oracle(files: dict[str, bytes], mss: bytes) -> dict[str, dict]:
    work = pathlib.Path("/work")
    work.mkdir(exist_ok=True)
    (work / "style.mss").write_bytes(mss)
    # MuseScore forces xcb unless MU_QT_QPA_PLATFORM says otherwise (src/app/main.cpp)
    env = {**os.environ, "MU_QT_QPA_PLATFORM": "offscreen", "QT_QPA_PLATFORM": "offscreen", "HOME": "/work/home", "LANG": "C.UTF-8"}
    out: dict[str, dict] = {}
    for name, data in sorted(files.items()):
        stem = pathlib.Path(name).stem
        src = work / name
        src.write_bytes(data)
        pdf = work / f"{stem}.pdf"
        t = time.time()
        r = subprocess.run(["/opt/mscore/AppRun", "-f", "-S", str(work / "style.mss"), "-o", str(pdf), str(src)],
                           env=env, capture_output=True, text=True, timeout=300)
        dt = time.time() - t
        out[name] = {
            "pdf": pdf.read_bytes() if pdf.exists() else b"",
            "rc": r.returncode,
            "secs": round(dt, 2),
            "log": (r.stdout + r.stderr)[-3000:],
        }
        print(f"{name}: rc={r.returncode} {dt:.1f}s pdf={len(out[name]['pdf'])}", flush=True)
    return out


@app.local_entrypoint()
def build_main(out: str):
    patches = {p.name: p.read_bytes() for p in sorted((HERE / "patches").glob("*.patch"))}
    files = build.remote(patches)
    dest = pathlib.Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (dest / name).write_bytes(body)
        print(f"{len(body):>10}  {name}")


@app.local_entrypoint()
def oracle_main(inp: str, mss: str, out: str):
    files = {p.name: p.read_bytes() for p in sorted(pathlib.Path(inp).iterdir())
             if p.suffix in (".musicxml", ".xml", ".mxl")}
    res = oracle.remote(files, pathlib.Path(mss).read_bytes())
    dest = pathlib.Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    import json
    meta = {}
    for name, r in res.items():
        stem = pathlib.Path(name).stem
        if r["pdf"]:
            (dest / f"{stem}.pdf").write_bytes(r["pdf"])
        meta[name] = {"rc": r["rc"], "secs": r["secs"], "pdf_bytes": len(r["pdf"]), "log": r["log"]}
    (dest / "oracle.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: {kk: v[kk] for kk in ("rc", "secs", "pdf_bytes")} for k, v in meta.items()}, indent=1))
