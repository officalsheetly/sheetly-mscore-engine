<p align="center">
  <img src="assets/sheetly-icon.png" alt="Sheetly" width="96" height="96">
</p>

<h1 align="center">Sheetly MuseScore engine</h1>

The PDF export in the [Sheetly](https://www.trysheetly.com) iOS app is engraved by **MuseScore Studio 4.7.7**,
compiled to WebAssembly and shipped inside the app. This repository is the complete corresponding source of that
engine, as the GNU General Public License version 3 requires.

The engine takes a MusicXML file and a style (`.mss`) and writes a PDF. Nothing else: no audio, no UI, no network.

## What is here

| Path | What it is |
| --- | --- |
| `webmscore/` | The exact source tree the engine was built from: [webmscore](https://github.com/crespinl/webmscore) at commit `7414586f43f8068a94b6059dc6cf2049336491db` ("Rebase to v4.7.7": MuseScore v4.7.7 plus the webmscore WebAssembly layer, LibreScore / partitioncloud lineage), submodules included, unmodified. |
| `tools/mscore-wasm/patches/0001-sheetly-engrave.patch` | Our changes: the same `.otf` fonts desktop MuseScore 4.7.7 embeds (Leland, Leland Text, Edwin, Bravura as the fallback music font), DejaVu Sans as the text fallback, MusicXML import settings at desktop defaults, `setImportStyle()` (desktop `mscore -S style.mss`), `pageInkBottom()`, and the desktop PDF creator string. |
| `tools/mscore-wasm/Dockerfile`, `build.sh` | The build: emscripten 4.0.7, Qt 6.10.2 `wasm_singlethread`, Node 24. |
| `tools/mscore-wasm/modal_build.py` | The same build as we run it on [Modal](https://modal.com) (its image is built from the Dockerfile). |
| `app/engine-page.js` | The script the app runs in the engine's page: it reads the three files, starts the engine and engraves the MusicXML it is sent (GPL-3, like the engine it drives). |
| `style/sheetly-a4.mss` | The page style the app engraves with (A4, 15 mm margins, no first-system indent). |
| `licenses/` | The licences of the fonts inside the engine's data file. |
| `COPYING` | MuseScore's notice and the full GPL-3 text. |
| `SHA256SUMS` | The three engine files as the app ships them. |

## Build

Needs Docker, about 16 GB of RAM and some 15 GB of disk.

```sh
docker build -t sheetly-mscore-build tools/mscore-wasm
docker run --rm -v "$PWD:/work" sheetly-mscore-build \
  sheetly-mscore-build /work/webmscore /work/tools/mscore-wasm/patches /work/out
```

`out/` then holds `webmscore.lib.js`, `webmscore.lib.wasm` and `webmscore.lib.data`, the three files in the app.
`build.sh` copies the source to a scratch folder, applies the patch, adds DejaVu Sans from Debian 13 (trixie)
`fonts-dejavu-core`, and runs `npm run build:no-clean` in `web-public/`. Rebuilt with this recipe on 2026-11-28
(`modal_build.py`: the Dockerfile's image, this source tree and patch), all three files came out byte-identical to
the ones the app ships (`SHA256SUMS`). Qt 6.10.2 itself is the official Qt release, installed with `aqtinstall`;
its source is at https://download.qt.io/archive/qt/6.10/6.10.2/single/.

## In the app

The app puts the three files in its bundle, loads them into a hidden WebView, runs `app/engine-page.js` in it, and
sends it MusicXML and the style above. If the engine cannot make a PDF, the app falls back to its own print path. The app's open-source licences
page, [open-source-licenses](https://github.com/officalsheetly/open-source-licenses), links here.

## Licence

The engine is free software under the **GNU General Public License, version 3** (`COPYING`). It comes with
ABSOLUTELY NO WARRANTY. You may redistribute and modify it under the terms of the GPL-3.

- MuseScore: Copyright (C) 1999-2026 MuseScore Limited and others, https://github.com/musescore/MuseScore
- webmscore: LibreScore and contributors, GPL-3
- Qt 6.10.2: statically linked, used under the GPL-3
- Fonts in the data file: Leland, Leland Text, Edwin, Bravura and Bravura Text (SIL Open Font License 1.1);
  DejaVu Sans (Bitstream Vera / Arev / DejaVu licence). See `licenses/`.

The script that runs in the engine's page and calls into it (`app/engine-page.js`) is published here under the GPL-3.
The rest of the Sheetly app is not part of this work: it talks to that page only by messages, handing it a MusicXML
file and a style and reading back a PDF.

Questions, or a copy of this source on another medium: hello@trysheetly.com
