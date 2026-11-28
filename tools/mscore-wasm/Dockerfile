# The toolchain Sheetly's PDF engine (MuseScore Studio 4.7.7 engraving -> WebAssembly) is built with.
# modal_build.py builds its Modal image from this very file, so Docker and Modal run the same recipe.
# From a checkout of https://github.com/officalsheetly/sheetly-mscore-engine (webmscore/ = the source tree):
#
#   docker build -t sheetly-mscore-build tools/mscore-wasm
#   docker run --rm -v "$PWD:/work" sheetly-mscore-build \
#     sheetly-mscore-build /work/webmscore /work/tools/mscore-wasm/patches /work/out
#
# Needs ~16 GB RAM for the link step. Debian 13 (trixie): its fonts-dejavu-core gives the exact DejaVu bytes the
# shipped engine has (built 2026-11-28 from this recipe: all three files byte-identical to SHA256SUMS).
FROM python:3.12-slim-trixie

RUN apt-get update && apt-get install -y \
      git ca-certificates curl xz-utils bzip2 cmake ninja-build ccache build-essential perl pkg-config \
      libicu-dev libglib2.0-0 libgl1 libfontconfig1 libxkbcommon0 libdbus-1-3 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

ARG NODE_VER=24.11.1
ARG EM_VER=4.0.7
ARG QT_VER=6.10.2
ENV QT_VER=${QT_VER}

RUN curl -fsSL https://nodejs.org/dist/v${NODE_VER}/node-v${NODE_VER}-linux-x64.tar.xz | tar -xJ -C /opt \
    && ln -sf /opt/node-v${NODE_VER}-linux-x64/bin/* /usr/local/bin/
RUN git clone --depth 1 https://github.com/emscripten-core/emsdk.git /opt/emsdk \
    && cd /opt/emsdk && ./emsdk install ${EM_VER} && ./emsdk activate ${EM_VER}
RUN pip install aqtinstall==3.3.0 \
    && aqt install-qt linux desktop ${QT_VER} linux_gcc_64 --outputdir /opt/qt \
         --archives qtbase qtdeclarative qtsvg icu --modules qt5compat \
    && aqt install-qt all_os wasm ${QT_VER} wasm_singlethread --outputdir /opt/qt \
         --archives qtbase qtdeclarative qtsvg --modules qt5compat
# the upstream CI's ICU symlinks for the host Qt tools
RUN for l in libicui18n libicudata libicuuc; do f=/usr/lib/x86_64-linux-gnu/$l.so; \
      [ -e $f ] && ln -sf $f $f.56 || true; done

COPY build.sh /usr/local/bin/sheetly-mscore-build
RUN chmod +x /usr/local/bin/sheetly-mscore-build
