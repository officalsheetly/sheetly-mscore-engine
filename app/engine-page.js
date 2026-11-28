// Sheetly PDF engine: the script the Sheetly app runs in the engine page (index.html next to
// webmscore.lib.js / .wasm / .data) to start MuseScore and engrave the MusicXML it is sent.
// Generated from the app (buildMscorePageScript()); the app injects exactly this text.
//
// Copyright (C) 2026 Sheetly. Free software under the GNU General Public License, version 3
// (COPYING in this repository), like the engine it drives. ABSOLUTELY NO WARRANTY.


(function (g) {
  function boot(factory, options) {
    return Promise.resolve(factory(options || {})).then(function (M) {
      M.ccall("init");
      M.ccall("setLogLevel", null, ["number"], [0]);
      var enc = new TextEncoder();
      function u32(p) {
        var h = M.HEAPU8;
        return (h[p] | (h[p + 1] << 8) | (h[p + 2] << 16) | (h[p + 3] << 24)) >>> 0;
      }
      function res(p, kind) {
        var code = u32(p), size = u32(p + 4), d = p + 8, out;
        if (code !== 0) {
          var msg = M.UTF8ToString(d);
          M._free(p);
          throw new Error("MuseScore error " + code + ": " + msg);
        }
        if (kind === "num") out = u32(d);
        else if (kind === "text") out = M.UTF8ToString(d);
        else out = M.HEAPU8.slice(d, d + size);
        M._free(p);
        return out;
      }
      function bytes(u8) {
        var p = M._malloc(u8.length || 1);
        M.HEAPU8.set(u8, p);
        return p;
      }
      function str(s) {
        var n = s.length * 4 + 1, p = M._malloc(n);
        M.stringToUTF8(s, p, n);
        return p;
      }
      function systemsOf(pos) {
        var H = (pos.pageSize && pos.pageSize.height) || 1;
        var map = {}, list = [];
        (pos.elements || []).forEach(function (e) {
          var key = e.page + ":" + Math.round(e.y);
          var s = map[key];
          if (!s) {
            s = map[key] = { page: e.page, top: e.y / H, bottom: (e.y + e.sy) / H, bars: 0 };
            list.push(s);
          }
          s.bars += 1;
        });
        list.sort(function (a, b) { return a.page - b.page || a.top - b.top; });
        return list;
      }
      function render(xml, mss) {
        var m = enc.encode(mss || ""), mp = bytes(m);
        M.ccall("setImportStyle", null, ["number", "number"], [mp, m.length]);
        M._free(mp);
        var f = str("musicxml"), x = enc.encode(xml), xp = bytes(x);
        var t0 = Date.now(), score;
        try {
          score = res(M.ccall("load", "number", ["number", "number", "number", "boolean"], [f, xp, x.length, true]), "num");
        } finally {
          M._free(f);
          M._free(xp);
        }
        try {
          var t1 = Date.now();
          var pages = res(M.ccall("npages", "number", ["number", "number"], [score, -1]), "num");
          var pos = JSON.parse(res(M.ccall("savePositions", "number", ["number", "boolean", "number"], [score, false, -1]), "text"));
          var ink = pages > 0 && typeof M._pageInkBottom === "function" ? res(M.ccall("pageInkBottom", "number", ["number", "number", "number"], [score, pages - 1, -1]), "num") / 1e6 : 0;
          var pdf = res(M.ccall("savePdf", "number", ["number", "number"], [score, -1]), "bytes");
          return { pdf: pdf, pages: pages, systems: systemsOf(pos), inkBottom: ink, loadMs: t1 - t0, pdfMs: Date.now() - t1 };
        } finally {
          M.ccall("destroy", null, ["number"], [score]);
        }
      }
      return { render: render };
    });
  }
  g.SheetlyMscore = { boot: boot };
})(typeof globalThis !== "undefined" ? globalThis : self);

(function () {
  if (window.sheetlyMscoreReceive) return;
  var FILES = {"lib":"webmscore.lib.js","wasm":"webmscore.lib.wasm","data":"webmscore.lib.data"};
  var TAG = "sheetly-mscore";
  var engine = null;
  var jobs = {};

  function post(message) {
    var text = JSON.stringify(message);
    if (window.ReactNativeWebView) window.ReactNativeWebView.postMessage(text);
    else if (window.parent && window.parent !== window) window.parent.postMessage({ source: TAG, message: text }, "*");
  }

  // One file next to the page. file:// answers status 0 on success.
  function read(name, type) {
    return new Promise(function (resolve, reject) {
      var x = new XMLHttpRequest();
      x.open("GET", name, true);
      x.responseType = type;
      x.onload = function () {
        var r = x.response;
        var size = r == null ? 0 : type === "text" ? r.length : r.byteLength;
        if ((x.status === 0 || x.status === 200) && size > 0) resolve(r);
        else reject(new Error("engine file " + name + " unreadable (" + x.status + ")"));
      };
      x.onerror = function () { reject(new Error("engine file " + name + " unreadable")); };
      x.send();
    });
  }

  // webmscore.lib.js is an ES module (emscripten EXPORT_ES6): its one export and
  // import.meta.url are the only module syntax in it, so it runs as a function.
  function factoryOf(source) {
    var url = new URL(FILES.lib, location.href).href;
    var body = source.split("import.meta.url").join(JSON.stringify(url));
    var parts = body.split("export default Module;");
    if (parts.length !== 2) throw new Error("engine module has an unexpected shape");
    return new Function(parts[0] + "return Module;")();
  }

  function boot() {
    var t0 = Date.now(), readMs = 0;
    Promise.all([read(FILES.lib, "text"), read(FILES.wasm, "arraybuffer"), read(FILES.data, "arraybuffer")]).then(function (b) {
      readMs = Date.now() - t0;
      var data = b[2];
      return SheetlyMscore.boot(factoryOf(b[0]), {
        wasmBinary: b[1],
        getPreloadedPackage: function () { return data; },
        locateFile: function (p) { return p; },
        print: function () {},
        printErr: function () {},
      });
    }).then(function (e) {
      engine = e;
      post({ type: "engine.ready", bootMs: Date.now() - t0, readMs: readMs });
    }).catch(function (error) {
      post({ type: "engine.error", message: String((error && error.message) || error) });
    });
  }

  var B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  function base64(bytes) {
    var out = "", i = 0;
    for (; i + 2 < bytes.length; i += 3) {
      var n = (bytes[i] << 16) | (bytes[i + 1] << 8) | bytes[i + 2];
      out += B64[n >> 18] + B64[(n >> 12) & 63] + B64[(n >> 6) & 63] + B64[n & 63];
    }
    if (i < bytes.length) {
      var m = bytes[i] << 16 | ((i + 1 < bytes.length ? bytes[i + 1] : 0) << 8);
      out += B64[m >> 18] + B64[(m >> 12) & 63] + (i + 1 < bytes.length ? B64[(m >> 6) & 63] : "=") + "=";
    }
    return out;
  }

  var CHUNK = 200000;
  window.sheetlyMscoreReceive = function (command) {
    if (!command || !command.type) return;
    if (command.type === "job.begin") { jobs[command.id] = { chunks: [], mss: command.mss || "" }; return; }
    var job = jobs[command.id];
    if (command.type === "job.chunk" && job) { job.chunks[command.index] = command.data; return; }
    if (command.type === "job.render" && job) {
      delete jobs[command.id];
      // a frame first, so the app hears from the page before the engine holds the thread
      setTimeout(function () {
        try {
          if (!engine) throw new Error("engine not started");
          var r = engine.render(job.chunks.join(""), job.mss);
          var b = base64(r.pdf);
          var total = Math.max(1, Math.ceil(b.length / CHUNK));
          for (var i = 0; i < total; i++) post({ type: "render.chunk", id: command.id, index: i, total: total, data: b.slice(i * CHUNK, (i + 1) * CHUNK) });
          post({ type: "render.done", id: command.id, pages: r.pages, systems: r.systems, inkBottom: r.inkBottom, loadMs: r.loadMs, pdfMs: r.pdfMs });
        } catch (error) {
          post({ type: "render.error", id: command.id, message: String((error && error.message) || error) });
        }
      }, 0);
    }
  };

  post({ type: "engine.hello" });
  boot();
})();
true;
