/* Tidy Byte Tools: runs our free Python command line tools in your browser with Pyodide.
   Nothing is uploaded. Files you open stay in this tab. */
"use strict";
var PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
var RUNNER = [
  "import sys, io, os, json, importlib, contextlib, traceback",
  "os.makedirs('/tbt', exist_ok=True); os.makedirs('/work', exist_ok=True)",
  "sys.path.insert(0, '/tbt')",
  "def tbt_run(module, argv_json):",
  "    argv = json.loads(argv_json)",
  "    os.chdir('/work')",
  "    out, err = io.StringIO(), io.StringIO()",
  "    code = 0",
  "    sys.stdin = io.TextIOWrapper(io.BytesIO(b''))",
  "    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):",
  "        try:",
  "            mod = importlib.import_module(module)",
  "            r = mod.main(argv)",
  "            code = r if isinstance(r, int) else 0",
  "        except SystemExit as e:",
  "            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)",
  "            if isinstance(e.code, str): err.write(e.code)",
  "        except Exception:",
  "            traceback.print_exc(); code = 1",
  "    return json.dumps({'code': code, 'stdout': out.getvalue(), 'stderr': err.getvalue()})",
].join("\n");

var ready = null;
var loaded = {};

function boot() {
  if (!ready) {
    ready = (async function () {
      importScripts(PYODIDE_URL + "pyodide.js");
      var py = await loadPyodide({ indexURL: PYODIDE_URL });
      py.runPython(RUNNER);
      return py;
    })();
    ready.catch(function () { ready = null; });
  }
  return ready;
}

async function addFile(py, url) {
  if (loaded[url]) return;
  var res = await fetch(url);
  if (!res.ok) throw new Error("Could not load " + url + " (" + res.status + ")");
  var buf = new Uint8Array(await res.arrayBuffer());
  var name = url.split("/").pop();
  if (/\.whl$/.test(name)) {
    py.unpackArchive(buf, "zip", { extractDir: "/tbt" });
  } else {
    py.FS.writeFile("/tbt/" + name, buf);
  }
  loaded[url] = true;
}

self.onmessage = async function (ev) {
  var m = ev.data || {};
  if (m.warm) { boot().catch(function () {}); return; }
  var t0 = Date.now();
  try {
    var first = !ready;
    if (first) self.postMessage({ id: m.id, type: "status", text: "Loading Python for your browser (one time)..." });
    var py = await boot();
    if ((m.packages || []).length) { self.postMessage({ id: m.id, type: "status", text: "Loading libraries (one time)..." }); await py.loadPackage(m.packages); }
    for (var i = 0; i < (m.files || []).length; i++) await addFile(py, m.files[i]);
    py.FS.writeFile("/work/" + m.inputName, m.input);
    self.postMessage({ id: m.id, type: "status", text: "Running..." });
    var run = py.globals.get("tbt_run");
    var res = JSON.parse(run(m.module, JSON.stringify(m.argv || [])));
    run.destroy && run.destroy();
    res.id = m.id; res.type = "done"; res.ms = Date.now() - t0;
    self.postMessage(res);
  } catch (err) {
    self.postMessage({ id: m.id, type: "error", text: String(err && err.message || err) });
  }
};
